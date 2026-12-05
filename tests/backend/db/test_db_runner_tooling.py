"""Runner / fixture tooling checks for WO-001 (not TC-DB cases): name guard, rebuild identity, dev schema, app grants."""
from __future__ import annotations

import psycopg2
import psycopg2.errors as pgerr
import pytest


@pytest.mark.parametrize("bad", ["public", "test_1234567", "test_123456789", "test_ABCDEF12", "test_zzzzzzzz", "farm_db", "", "test_12345678; drop", "pg_catalog"])
def test_schema_name_guard_refuses(bad):
    from app.db import migrate
    from app.db.conn import SchemaNameError, drop_schema, guard_schema

    with pytest.raises(SchemaNameError):
        guard_schema(bad)
    with pytest.raises(SchemaNameError):
        drop_schema(bad)
    with pytest.raises(SchemaNameError):
        migrate.apply_all(bad)
    assert migrate.main(["--schema", bad]) == 2


def test_guard_accepts_generated_names():
    from app.db.conn import guard_schema, new_schema_name

    for _ in range(50):
        n = new_schema_name()
        assert guard_schema(n) == n


def test_001_skip_list_is_environment_statements_only():
    from app.db.migrate import ddl_files, prepare_sql

    first = ddl_files()[0]
    body, skipped = prepare_sql(first)
    assert len(skipped) == 27
    for _, text in skipped:
        assert text.strip() == "" or text.split()[0].upper() in {
            "CREATE", "\\CONNECT", "GRANT", "ALTER", "WITH", "ENCODING", "LC_COLLATE", "LC_CTYPE", "TEMPLATE"
        } or text.strip().startswith(("ENCODING", "LC_", "TEMPLATE", "WITH"))
    assert "CREATE EXTENSION" not in body.upper().replace("--", "")
    for p in ddl_files()[1:]:
        _, sk = prepare_sql(p)
        assert sk == [], p.name


def test_drop_recreate_reapply_gives_identical_schema(schema_factory):
    from app.db.conn import admin_connect, drop_schema
    from app.db.introspect import row_counts, schema_dump
    from app.db.migrate import apply_all, create_schema

    a = schema_factory()
    ca = admin_connect(a)
    dump_a, counts_a = schema_dump(ca, a), row_counts(ca, a)
    ca.close()
    drop_schema(a)
    b = schema_factory(build=False)
    apply_all(b)
    cb = admin_connect(b)
    try:
        assert schema_dump(cb, b) == dump_a
        assert row_counts(cb, b) == counts_a
    finally:
        cb.close()
    assert create_schema is not None


def test_failing_file_rolls_back_whole_file(schema_factory, tmp_path):
    """File-level transaction: a broken copy leaves nothing of its earlier statements behind."""
    from app.db.conn import admin_connect
    from app.db.migrate import MigrationError, apply_all, apply_file

    name = schema_factory(upto=1)
    bad = tmp_path / "020_broken_copy.sql"
    bad.write_text(
        "BEGIN;\nCREATE TABLE should_not_survive (id int);\nALTER TABLE field ADD COLUMN x_probe int;\n"
        "ALTER TABLE no_such_table ADD COLUMN y int;\nCOMMIT;\n",
        encoding="utf-8",
    )
    conn = admin_connect(name)
    try:
        with pytest.raises(MigrationError):
            apply_file(conn, name, bad)
        cur = conn.cursor()
        cur.execute("SELECT to_regclass(%s)", (f"{name}.should_not_survive",))
        assert cur.fetchone()[0] is None
        cur.execute("SELECT count(*) FROM information_schema.columns WHERE table_schema=%s AND column_name='x_probe'", (name,))
        assert cur.fetchone()[0] == 0
        cur.execute(f'SELECT count(*) FROM "{name}".schema_migrations WHERE filename=%s', (bad.name,))
        assert cur.fetchone()[0] == 0
        cur.close()
    finally:
        conn.close()
    # the runner continues to work after the failure
    assert apply_all(name, upto=4)[-1]["status"] in ("applied", "skipped")


def test_dev_search_path_requires_dev_schema():
    from app.db.conn import DevSchemaMissing, app_search_path_options

    with pytest.raises(DevSchemaMissing):
        app_search_path_options({})
    assert app_search_path_options({"DEV_SCHEMA": "test_0123abcd"}) == "-c search_path=test_0123abcd,public"
    with pytest.raises(ValueError):
        app_search_path_options({"DEV_SCHEMA": "public"})


def test_app_account_grants_on_temp_schema_only(schema_factory):
    """farm_app_user can use the granted temporary schema (DML) but cannot delete business rows or create objects."""
    from app.db.conn import admin_connect, app_connect
    from app.db.devschema import grant_app_user

    name = schema_factory()
    adm = admin_connect(name)
    grant_app_user(adm, name)
    adm.commit()
    adm.close()
    app = app_connect(name)
    try:
        cur = app.cursor()
        cur.execute(f'SELECT count(*) FROM "{name}".code_category')
        assert cur.fetchone()[0] == 12
        cur.execute(f'INSERT INTO "{name}".code_category (category_group, category_code, category_name) VALUES (%s,%s,%s)', ("T", "T", "t"))
        cur.execute(f'UPDATE "{name}".code_category SET category_name = %s WHERE category_group = %s', ("t2", "T"))
        cur.execute("SAVEPOINT s")
        with pytest.raises(pgerr.InsufficientPrivilege):
            cur.execute(f'DELETE FROM "{name}".code_category WHERE category_group = %s', ("T",))
        cur.execute("ROLLBACK TO SAVEPOINT s")
        with pytest.raises(psycopg2.Error):
            cur.execute(f'CREATE TABLE "{name}".app_must_not_create (x int)')
        app.rollback()
        # the app account's search_path is the temporary schema first, then public
        cur = app.cursor()
        cur.execute("SHOW search_path")
        assert cur.fetchone()[0].replace(" ", "") == f"{name},public"
    finally:
        app.rollback()
        app.close()


def test_ddl20_precheck_reports_violating_rows(schema_factory):
    """ADR-0159: existing rows that violate the new rules are reported and DDL 20 is rolled back as a whole."""
    from app.db.conn import admin_connect
    from app.db.migrate import apply_all
    from factories.db_rows import RowFactory

    name = schema_factory(upto=19)
    conn = admin_connect(name)
    try:
        f = RowFactory(conn, name)
        f.insert("crop_cycle", crop_cycle_id="2026-F-R-V-T-U-0001", season_year=2026)  # 7 parts, no CHECK before 020
        f.insert("field", field_code="A-01")
        conn.commit()
    finally:
        conn.close()
    res = apply_all(name, only=[20], stop_on_error=False)
    assert res[0]["status"] == "error_rolled_back"
    assert "2026-F-R-V-T-U-0001" in res[0]["error"] or "사전 검사" in res[0]["error"]
    conn = admin_connect(name)
    try:
        cur = conn.cursor()
        cur.execute("SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace "
                    "WHERE c.conname='chk_crop_cycle_id_format' AND n.nspname=%s", (name,))
        assert cur.fetchone()[0] == 0
        cur.execute("SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE t.tgname='trg_crop_cycle_identity_immutable' AND n.nspname=%s", (name,))
        assert cur.fetchone()[0] == 0
        cur.close()
    finally:
        conn.close()
