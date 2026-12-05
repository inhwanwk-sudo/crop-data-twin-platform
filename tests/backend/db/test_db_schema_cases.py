"""TC-DB-01 ~ TC-DB-11 (schema cases, WO-001). Expected values follow docs/traceability/test_cases.csv.

Every test name carries its TC-ID through the parametrize id (JUnit `name` = test_x[TC-DB-NN-IT]).
DB rules: only the temporary schema built by the fixtures is touched (PD-21).
"""
from __future__ import annotations

import re
from contextlib import contextmanager
from pathlib import Path

import psycopg2.errors as pgerr
import pytest
from factories.db_rows import RowFactory
from psycopg2 import sql

ROOT = Path(__file__).resolve().parents[3]
APP_SRC = ROOT / "backend" / "app"
CANCEL_TABLES = [
    "crop_master", "field", "field_lease_contract", "work_log", "cost_log", "harvest_log", "payment_log",
    "growth_observation", "pest_disease_log", "disaster_log", "quality_test", "storage_lot", "market_risk_log",
]


@contextmanager
def violates(conn, exc, constraint: str | None = None):
    """Run a statement in a savepoint and require the given PostgreSQL error (and constraint name)."""
    cur = conn.cursor()
    cur.execute("SAVEPOINT sp_expect")
    try:
        yield
    except exc as e:
        if constraint is not None:
            assert e.diag.constraint_name == constraint, f"expected {constraint}, got {e.diag.constraint_name}: {e}"
        cur.execute("ROLLBACK TO SAVEPOINT sp_expect")
    else:
        cur.execute("ROLLBACK TO SAVEPOINT sp_expect")
        pytest.fail(f"expected {exc} was not raised")
    finally:
        cur.close()


def q1(conn, sql_text: str, params=None):
    cur = conn.cursor()
    cur.execute(sql_text, params)
    row = cur.fetchone()
    cur.close()
    return row[0] if row else None


def business_tables(conn, schema: str) -> list[str]:
    cur = conn.cursor()
    cur.execute(
        """SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname=%s AND c.relkind IN ('r','p') AND c.relname <> 'schema_migrations' ORDER BY 1""",
        (schema,),
    )
    out = [r[0] for r in cur.fetchall()]
    cur.close()
    return out


def code_files(*roots: Path):
    for r in roots:
        if r.exists():
            yield from (p for p in r.rglob("*.py") if "__pycache__" not in p.parts)


# ------------------------------------------------------------------------------------------
@pytest.mark.trace("TC-DB-01-IT")
@pytest.mark.parametrize("tc", ["TC-DB-01-IT"])
def test_schema_build(tc, schema_factory, db_schema, db):
    from app.db.conn import admin_connect
    from app.db.migrate import ddl_files

    # the case: 001 + 004..018 => 76 business tables (spatial_ref_sys lives in public, never in the schema)
    upto18 = schema_factory(upto=18)
    c18 = admin_connect(upto18)
    try:
        t18 = business_tables(c18, upto18)
    finally:
        c18.close()
    assert len(t18) == 76, f"001+004~018 expected 76 tables, got {len(t18)}"
    assert "spatial_ref_sys" not in t18 and "idempotency_key" not in t18 and "phone_otp" not in t18

    # full build (001+004..029 (DDL 29 = columns, one code row, no table; DDL 24 = two phone_otp columns, DDL 27 = three client_temp_id columns, DDL 28 = one index, no table); DDL 22 only adds columns, DDL 23 only one role_permission row): 76 (001+004~018) + DDL 19 idempotency_key + DDL 21 phone_otp (ADR-0164) = 78.
    # DDL 20 adds constraints/trigger only, no table; DDL 21 also only alters audit_log/observation_photo.
    full = business_tables(db, db_schema)
    assert len(full) == 78, f"001+004~029 expected 78 tables, got {len(full)}"
    assert "idempotency_key" in full and "phone_otp" in full
    assert set(full) - set(t18) == {"idempotency_key", "phone_otp"}
    cur = db.cursor()
    cur.execute("SELECT filename FROM schema_migrations ORDER BY filename")
    applied = [r[0] for r in cur.fetchall()]
    cur.close()
    assert applied == [p.name for p in ddl_files()]
    assert [n[:3] for n in applied] == ["001"] + [f"{i:03d}" for i in range(4, 30)]


@pytest.mark.trace("TC-DB-02-IT")
@pytest.mark.parametrize("tc", ["TC-DB-02-IT"])
def test_fk_check_integrity(tc, db, db_schema):
    f = RowFactory(db, db_schema)
    with violates(db, pgerr.CheckViolation, "sales_log_approval_status_check"):
        f.insert("sales_log", approval_status="NOT_A_STATUS")
    with violates(db, pgerr.CheckViolation, "crop_cycle_status_check"):
        f.insert("crop_cycle", status="NOT_A_STATUS")
    # FK: a crop_cycle that points to a missing field is rejected
    with violates(db, pgerr.ForeignKeyViolation):
        f.insert("crop_cycle", field_id="00000000-0000-0000-0000-000000000000")
    # control: allowed values insert fine
    assert f.insert("crop_cycle", status="PLANNED")["status"] == "PLANNED"


@pytest.mark.trace("TC-DB-03-IT")
@pytest.mark.parametrize("tc", ["TC-DB-03-IT"])
@pytest.mark.parametrize("table", CANCEL_TABLES)
def test_cancel_reason_constraint(tc, table, db, db_schema):
    f = RowFactory(db, db_schema)
    cname = f"chk_{table}_cancel_reason"
    with violates(db, pgerr.CheckViolation, cname):  # INSERT: cancelled_at without reason
        f.insert(table, cancelled_at="2026-01-01T00:00:00+00:00", cancel_reason=None)
    ok = f.insert(table, cancelled_at="2026-01-01T00:00:00+00:00", cancel_reason="사유")  # control
    assert ok["cancel_reason"] == "사유"
    row = f.insert(table)  # UPDATE: set cancelled_at only
    pk = next(iter(f.meta(table)["cols"]))
    cur = db.cursor()
    with violates(db, pgerr.CheckViolation, cname):
        cur.execute(
            sql.SQL("UPDATE {} SET cancelled_at = now() WHERE {} = %s").format(sql.Identifier(table), sql.Identifier(pk)),
            (row[pk],),
        )
    cur.close()


@pytest.mark.trace("TC-DB-04-IT")
@pytest.mark.parametrize("tc", ["TC-DB-04-IT"])
def test_crop_cycle_id_format_and_immutability(tc, db, db_schema):
    """ADR-0159 / PD-23: format CHECK, no hyphen in component codes, identity UPDATE blocked, others allowed."""
    f = RowFactory(db, db_schema)
    good = "2026-FLD001-RICE-KOSHI-TRANSPLANT_GENERAL-0001"
    assert f.insert("crop_cycle", crop_cycle_id=good, season_year=2026)["crop_cycle_id"] == good
    # expected by the case: malformed ids are rejected
    for bad in ("not-a-valid-id", "26-F-R-V-T-0001", "2026-F-R-V-T-001", "2026-F-R-V-0001",
                "2026-F-R-V-T-U-0001", "2026--R-V-T-0001", "2026-F-R-V-T-0001x"):
        with violates(db, pgerr.CheckViolation, "chk_crop_cycle_id_format"):
            f.insert("crop_cycle", crop_cycle_id=bad, season_year=2026)
    # component codes may not contain a hyphen (CHECK on each code column)
    with violates(db, pgerr.CheckViolation, "chk_field_code_no_hyphen"):
        f.insert("field", field_code="A-01")
    with violates(db, pgerr.CheckViolation, "chk_crop_variety_code_no_hyphen"):
        f.insert("crop_variety", variety_code="SHIN-1")
    with violates(db, pgerr.CheckViolation, "chk_crop_master_code_no_hyphen"):
        f.insert("crop_master", crop_code="SWEET-POTATO")
    with violates(db, pgerr.CheckViolation, "chk_crop_cycle_cultivation_type_no_hyphen"):
        f.insert("crop_cycle", cultivation_type="DIRECT-DRY")
    # expected by the case: changing the id or any core identity attribute is rejected
    cur = db.cursor()
    other_field = f.insert("field")["field_id"]
    other_crop = f.insert("crop_master")["crop_id"]
    other_variety = f.insert("crop_variety")["variety_id"]
    for col, val in (
        ("crop_cycle_id", "2026-FLD001-RICE-KOSHI-TRANSPLANT_GENERAL-0002"), ("season_year", 2027),
        ("field_id", other_field), ("crop_id", other_crop), ("variety_id", other_variety),
        ("cultivation_type", "DIRECT_DRY"), ("cycle_seq", 2),
    ):
        with violates(db, pgerr.IntegrityConstraintViolation):
            cur.execute(sql.SQL("UPDATE crop_cycle SET {} = %s WHERE crop_cycle_id = %s").format(sql.Identifier(col)), (val, good))
    # control: non-identity updates are allowed (status, area, dates, extra_data)
    cur.execute("UPDATE crop_cycle SET status='IN_PROGRESS', cultivation_area_m2=1234, actual_start_date='2026-05-01', "
                "target_harvest_qty=5000, updated_at=now() WHERE crop_cycle_id=%s RETURNING status, cultivation_area_m2", (good,))
    assert cur.fetchone() == ("IN_PROGRESS", 1234)
    # a no-op write of identity columns (same values) is not a change
    cur.execute("UPDATE crop_cycle SET season_year = season_year WHERE crop_cycle_id=%s", (good,))
    assert cur.rowcount == 1
    # a normal insert with valid hyphen-free codes is allowed
    assert f.insert("field", field_code="A01")["field_code"] == "A01"
    cur.close()


@pytest.mark.trace("TC-DB-05-IT")
@pytest.mark.parametrize("tc", ["TC-DB-05-IT"])
def test_consent_log_hooks(tc, db, db_schema):
    f = RowFactory(db, db_schema)
    grant = f.insert("consent_log", consent_type="ANONYMOUS_STATISTICS", granted_at="2026-01-01T00:00:00+00:00")
    assert grant["scope_type"] == "FARM" and grant["scope_ref_id"] is None
    assert grant["terms_version"] is None and grant["data_category"] is None
    revoke = f.insert("consent_log", farm_business_id=grant["farm_business_id"], consent_type="ANONYMOUS_STATISTICS",
                      revoked_at="2026-02-01T00:00:00+00:00")
    assert revoke["consent_id"] != grant["consent_id"]  # append-only: revoke is a new row
    with violates(db, pgerr.CheckViolation, "chk_consent_log_scope_ref"):
        f.insert("consent_log", scope_type="FARM", scope_ref_id="00000000-0000-0000-0000-000000000001")
    with violates(db, pgerr.CheckViolation):
        f.insert("consent_log", scope_type="PLANET")
    with violates(db, pgerr.CheckViolation):
        f.insert("consent_log", data_category="NOT_A_CATEGORY")
    ok = f.insert("consent_log", scope_type="FIELD", scope_ref_id="00000000-0000-0000-0000-000000000001")
    assert ok["scope_type"] == "FIELD"
    # "UPDATE of an existing row is not allowed" is an application rule (case text: 앱 규칙):
    # the code base must not contain an UPDATE/DELETE of consent_log.
    pat = re.compile(r"(UPDATE\s+consent_log|DELETE\s+FROM\s+consent_log)", re.IGNORECASE)
    assert not [p for p in code_files(APP_SRC) if pat.search(p.read_text(encoding="utf-8"))]


@pytest.mark.trace("TC-DB-06-IT")
@pytest.mark.parametrize("tc", ["TC-DB-06-IT"])
def test_no_physical_delete_path(tc, schema_factory):
    from app.db.conn import admin_connect
    from app.db.devschema import grant_app_user

    name = schema_factory()
    conn = admin_connect(name)
    try:
        grant_app_user(conn, name)
        conn.commit()
        deletable = []
        cur = conn.cursor()
        for t in business_tables(conn, name):
            cur.execute("SELECT has_table_privilege('farm_app_user', %s, 'DELETE')", (f"{name}.{t}",))
            if cur.fetchone()[0]:
                deletable.append(t)
        # ADR-0157: idempotency_key is the only table the worker may physically delete from
        assert deletable == ["idempotency_key"], f"DELETE granted on {deletable}"
        cur.execute("SELECT has_table_privilege('farm_app_user', %s, 'INSERT')", (f"{name}.work_log",))
        assert cur.fetchone()[0], "DML grant for the app account is missing"
        cur.close()
    finally:
        conn.close()
    # and no DELETE path in application code (outside the migration tooling)
    pat = re.compile(r"\bDELETE\s+FROM\b|\.delete\(", re.IGNORECASE)
    # WO-216 (QA-D-043): the guard also catches a DELETE route that is registered WITHOUT the delete decorator
    # (add_api_route / api_route / methods=[..."DELETE"]), which is how WO-211 hid its route from the grep above.
    evasion = re.compile(
        r"""methods\s*=\s*[\[({][^\])}]*['"]DELETE['"]|\.(?:add_api_route|add_route|api_route|route)\([^)]*['"]DELETE['"]""",
        re.IGNORECASE | re.DOTALL,
    )
    # The ONE documented exception (ADR-0086 #3, ADR-0019, FR-AUTH-05; route lint DELETE_ALLOWED): a device releases its
    # own push subscription. It must be the plain decorator of exactly this path, and the service it calls must only
    # set ``is_active = FALSE`` (no DELETE statement), checked below.
    allowed_route = re.compile(
        r"""^@router\.delete\(\s*["']/me/push-subscriptions/\{subscription_id\}["'][^\n]*\)\s*$""", re.MULTILINE
    )
    release_file = APP_SRC / "modules" / "notification" / "router.py"
    offenders = []
    for p in code_files(APP_SRC):
        if p.relative_to(APP_SRC).parts[0] == "db" or "idempotency" in p.name:
            continue
        text = p.read_text(encoding="utf-8")
        if p == release_file:
            text = allowed_route.sub("", text)
        if pat.search(text) or evasion.search(text):
            offenders.append(str(p.relative_to(ROOT)))
    assert not offenders, offenders
    service_src = (APP_SRC / "modules" / "notification" / "service.py").read_text(encoding="utf-8")
    assert "is_active = FALSE" in service_src and not re.search(r"DELETE\s+FROM", service_src, re.IGNORECASE)


@pytest.mark.trace("TC-DB-07-IT")
@pytest.mark.parametrize("tc", ["TC-DB-07-IT"])
def test_audit_log_retention_no_auto_delete(tc, db, db_schema):
    cur = db.cursor()
    # no trigger on the audit/access log tables, and no function that deletes from them
    # (DDL 20 legitimately adds a crop_cycle identity trigger, so triggers in general are allowed)
    cur.execute(
        """SELECT c.relname FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
             JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname=%s AND NOT t.tgisinternal AND c.relname IN ('audit_log','access_log')""",
        (db_schema,),
    )
    assert cur.fetchall() == []
    cur.execute(
        r"""SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
            WHERE n.nspname=%s AND p.prosrc ~* '(delete\s+from|truncate)\s+(table\s+)?(audit_log|access_log)'""",
        (db_schema,),
    )
    assert cur.fetchall() == [], "schema defines a function that purges audit_log/access_log"
    cur.execute("SELECT count(*) FROM pg_extension WHERE extname = 'pg_cron'")
    assert cur.fetchone()[0] == 0
    cur.execute("SELECT count(*) FROM pg_rules WHERE schemaname=%s AND tablename IN ('audit_log','access_log')", (db_schema,))
    assert cur.fetchone()[0] == 0
    cur.close()
    # application / worker / ops code has no job deleting audit_log or access_log
    pat = re.compile(r"(DELETE\s+FROM\s+(audit_log|access_log)|TRUNCATE\s+(audit_log|access_log))", re.IGNORECASE)
    roots = [APP_SRC, ROOT / "backend" / "worker", ROOT / "ops"]
    assert not [str(p) for p in code_files(*roots) if pat.search(p.read_text(encoding="utf-8"))]


@pytest.mark.trace("TC-DB-08-IT")
@pytest.mark.parametrize("tc", ["TC-DB-08-IT"])
def test_migration_reapply_safety(tc, schema_factory):
    from app.db import migrate
    from app.db.conn import admin_connect
    from app.db.introspect import row_counts, schema_dump

    name = schema_factory()
    conn = admin_connect(name)
    try:
        f = RowFactory(conn, name)
        f.insert("work_log")
        f.insert("field_plot")
        conn.commit()
        dump_before, counts_before = schema_dump(conn, name), row_counts(conn, name)
    finally:
        conn.close()
    # default re-run is a no-op by SHA-256 history
    again = migrate.apply_all(name)
    assert all(r["status"] == "skipped" for r in again)
    # forced re-application of DDL 009..016: each file errors (rolled back) or changes nothing
    results = migrate.apply_all(name, only=range(9, 17), force=True, stop_on_error=False)
    assert [r["file"][:3] for r in results] == [f"{i:03d}" for i in range(9, 17)]
    conn = admin_connect(name)
    try:
        assert schema_dump(conn, name) == dump_before, "schema changed after re-applying 009~016"
        assert row_counts(conn, name) == counts_before, "data changed after re-applying 009~016"
    finally:
        conn.close()
    for r in results:
        assert r["status"] in ("error_rolled_back", "applied"), r
    # DDL 20 (ADR-0159) forced re-run: duplicate constraint -> whole file rolled back, nothing changes
    r20 = migrate.apply_all(name, only=[20], force=True, stop_on_error=False)
    assert [r["file"][:3] for r in r20] == ["020"] and r20[0]["status"] == "error_rolled_back", r20
    conn = admin_connect(name)
    try:
        assert schema_dump(conn, name) == dump_before and row_counts(conn, name) == counts_before
    finally:
        conn.close()
    # DDL 23 (ADR-0167) forced re-run: INSERT .. ON CONFLICT DO NOTHING -> applied, nothing changes
    r23 = migrate.apply_all(name, only=[23], force=True, stop_on_error=False)
    assert [r["file"][:3] for r in r23] == ["023"] and r23[0]["status"] == "applied", r23
    conn = admin_connect(name)
    try:
        assert schema_dump(conn, name) == dump_before and row_counts(conn, name) == counts_before
    finally:
        conn.close()
    # DDL 21 (ADR-0164) forced re-run: CREATE TABLE phone_otp fails -> whole file rolled back, nothing changes
    r21 = migrate.apply_all(name, only=[21], force=True, stop_on_error=False)
    assert [r["file"][:3] for r in r21] == ["021"] and r21[0]["status"] == "error_rolled_back", r21
    conn = admin_connect(name)
    try:
        assert schema_dump(conn, name) == dump_before and row_counts(conn, name) == counts_before
    finally:
        conn.close()
    # DDL 25 (ADR-0173) forced re-run: ADD COLUMN attempt_count fails -> whole file rolled back, nothing changes
    r25 = migrate.apply_all(name, only=[25], force=True, stop_on_error=False)
    assert [r["file"][:3] for r in r25] == ["025"] and r25[0]["status"] == "error_rolled_back", r25
    conn = admin_connect(name)
    try:
        assert schema_dump(conn, name) == dump_before and row_counts(conn, name) == counts_before
    finally:
        conn.close()
    # DDL 26 (ADR-0077, WO-206b) forced re-run: ADD COLUMN material_type fails -> whole file rolled back, nothing changes
    r26 = migrate.apply_all(name, only=[26], force=True, stop_on_error=False)
    assert [r["file"][:3] for r in r26] == ["026"] and r26[0]["status"] == "error_rolled_back", r26
    conn = admin_connect(name)
    try:
        assert schema_dump(conn, name) == dump_before and row_counts(conn, name) == counts_before
    finally:
        conn.close()
    # DDL 27 (ADR-0175, WO-204c) forced re-run: ADD COLUMN client_temp_id fails -> whole file rolled back, nothing changes
    r27 = migrate.apply_all(name, only=[27], force=True, stop_on_error=False)
    assert [r["file"][:3] for r in r27] == ["027"] and r27[0]["status"] == "error_rolled_back", r27
    conn = admin_connect(name)
    try:
        assert schema_dump(conn, name) == dump_before and row_counts(conn, name) == counts_before
    finally:
        conn.close()
    # DDL 28 (ADR-0176, WO-209b) forced re-run: CREATE INDEX idx_cost_log_source fails -> rolled back, nothing changes
    r28 = migrate.apply_all(name, only=[28], force=True, stop_on_error=False)
    assert [r["file"][:3] for r in r28] == ["028"] and r28[0]["status"] == "error_rolled_back", r28
    conn = admin_connect(name)
    try:
        assert schema_dump(conn, name) == dump_before and row_counts(conn, name) == counts_before
    finally:
        conn.close()


@pytest.mark.trace("TC-DB-10-IT")
@pytest.mark.parametrize("tc", ["TC-DB-10-IT"])
def test_ddl23_fieldworker_master_view(tc, db):
    """ADR-0167: FIELD_WORKER holds CODE_MASTER_VIEW (code lists, varieties) but not DATA_SOURCE_VIEW or any MANAGE."""
    cur = db.cursor()
    cur.execute("""SELECT p.permission_code FROM role_permission rp JOIN permission p USING (permission_id)
                    WHERE rp.role_code = 'FIELD_WORKER'""")
    held = {r[0] for r in cur.fetchall()}
    cur.close()
    assert "CODE_MASTER_VIEW" in held
    assert "DATA_SOURCE_VIEW" not in held and not {c for c in held if c.startswith(("CODE_MASTER_MANAGE", "DATA_SOURCE"))}
    for role in ("FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        assert q1(db, f"""SELECT count(*) FROM role_permission rp JOIN permission p USING (permission_id)
                           WHERE rp.role_code = '{role}' AND p.permission_code = 'CODE_MASTER_VIEW'""") == 1


@pytest.mark.trace("TC-DB-09-IT")
@pytest.mark.parametrize("tc", ["TC-DB-09-IT"])
def test_adr0156_constraints(tc, db, db_schema):
    f = RowFactory(db, db_schema)
    with violates(db, pgerr.CheckViolation):
        f.insert("field", drainage_type="BAD")
    field = f.insert("field", drainage_type="GOOD")
    fid = field["field_id"]
    p1 = f.insert("field_plot", field_id=fid, plot_code="A1", area_m2=100)
    with violates(db, pgerr.UniqueViolation, "uq_field_plot_code_active"):
        f.insert("field_plot", field_id=fid, plot_code="A1", area_m2=50)
    with violates(db, pgerr.CheckViolation):
        f.insert("field_plot", field_id=fid, plot_code="A2", area_m2=0)
    with violates(db, pgerr.CheckViolation, "chk_field_plot_cancel_reason"):
        f.insert("field_plot", field_id=fid, plot_code="A3", area_m2=10, cancelled_at="2026-01-01T00:00:00+00:00")
    # cancel A1 (with reason) then reuse its code
    cur = db.cursor()
    cur.execute("UPDATE field_plot SET cancelled_at=now(), cancel_reason='정정' WHERE plot_id=%s", (p1["plot_id"],))
    cur.close()
    assert f.insert("field_plot", field_id=fid, plot_code="A1", area_m2=70)["plot_code"] == "A1"
    # single active OTP provider
    f.insert("otp_provider_config", is_active=True)
    with violates(db, pgerr.UniqueViolation, "uq_otp_provider_single_active"):
        f.insert("otp_provider_config", is_active=True)
    assert f.insert("otp_provider_config", is_active=False)["is_active"] is False


@pytest.mark.trace("TC-DB-10-IT")
@pytest.mark.parametrize("tc", ["TC-DB-10-IT"])
def test_seed_ddl18(tc, db):
    expect = {"code_category": 12, "code_detail": 107, "crop_master": 5, "work_code": 28, "permission": 71,
              "role_permission": 190, "role_data_scope": 7}  # 189 (DDL 18) + FIELD_WORKER x CODE_MASTER_VIEW (DDL 23, ADR-0167); code_detail 106 (DDL 18) + LAND_RENT_COST (DDL 29, ADR-0181)
    for t, n in expect.items():
        assert q1(db, f"SELECT count(*) FROM {t}") == n, t
    assert q1(db, "SELECT count(*) FROM nav_menu WHERE parent_id IS NOT NULL") == 26
    assert q1(db, "SELECT count(*) FROM work_code WHERE work_area_detail_id IS NULL OR crop_id IS NULL") == 0
    assert q1(db, "SELECT count(*) FROM work_code WHERE growth_stage_detail_id IS NOT NULL") == 24
    assert q1(db, "SELECT count(*) FROM work_code WHERE growth_stage_detail_id IS NULL") == 4
    assert q1(db, """SELECT count(*) FROM code_detail d JOIN code_detail p ON p.detail_id=d.parent_detail_id
                      WHERE p.category_id <> d.category_id""") == 0
    # cost: 14 detail codes (+ LAND_RENT_COST from DDL 29 = 15), each with exactly one parent that is a top-level (6) category
    cost_cat = "(SELECT category_id FROM code_category WHERE category_group='COST_CATEGORY')"
    assert q1(db, f"SELECT count(*) FROM code_detail WHERE category_id={cost_cat} AND parent_detail_id IS NULL") == 6
    # ADR-0053 adds 5 third-level equipment sub-codes under EQUIPMENT_COST (6 + 14 + 5 = 25 rows; 26 with LAND_RENT_COST of DDL 29, ADR-0181)
    assert q1(db, f"SELECT count(*) FROM code_detail WHERE category_id={cost_cat}") == 26
    assert q1(db, f"""SELECT count(*) FROM code_detail d JOIN code_detail p ON p.detail_id=d.parent_detail_id
                       WHERE d.category_id={cost_cat} AND p.parent_detail_id IS NULL""") == 15
    # PEST_TYPE: no duplicate codes; the two catch-alls are distinct codes
    pest = "(SELECT category_id FROM code_category WHERE category_group='PEST_TYPE')"
    assert q1(db, f"""SELECT count(*) FROM (SELECT detail_code FROM code_detail WHERE category_id={pest}
                       GROUP BY detail_code HAVING count(*)>1) x""") == 0
    assert q1(db, f"SELECT count(*) FROM code_detail WHERE category_id={pest} AND detail_code IN ('ETC_DISEASE','ETC_PEST')") == 2


@pytest.mark.trace("TC-DB-11-IT")
@pytest.mark.parametrize("tc", ["TC-DB-11-IT"])
def test_idempotency_key_constraints(tc, db, db_schema):
    f = RowFactory(db, db_schema)
    user = f.insert("app_user")
    base = {
        "app_user_id": user["app_user_id"], "key_value": "k-1", "http_method": "POST", "request_path": "/a",
        "request_hash": "h",
    }
    first = f.insert("idempotency_key", **base)
    with violates(db, pgerr.UniqueViolation, "uq_idempotency_key"):
        f.insert("idempotency_key", **base)
    assert f.insert("idempotency_key", **{**base, "request_path": "/b"})  # same key, other path
    with violates(db, pgerr.CheckViolation):
        f.insert("idempotency_key", **{**base, "key_value": "k-2", "http_method": "DELETE"})
    for bad in (199, 600):
        with violates(db, pgerr.CheckViolation, "chk_idempotency_done"):
            f.insert("idempotency_key", **{**base, "key_value": f"k-{bad}", "response_status": bad})
    assert f.insert("idempotency_key", **{**base, "key_value": "k-ok", "response_status": 201})["response_status"] == 201
    cur = db.cursor()
    cur.execute("SELECT expires_at - created_at FROM idempotency_key WHERE idempotency_key_id=%s", (first["idempotency_key_id"],))
    assert str(cur.fetchone()[0]) == "2 days, 0:00:00"
    cur.close()


@pytest.mark.trace("TC-DB-01-IT")
@pytest.mark.parametrize("tc", ["TC-DB-01-IT"])
def test_ddl26_stock_txn_item_key_columns_check_and_index(tc, db, db_schema):
    """DDL 26 (ADR-0077): material_stock_txn gets nullable material_type (4 fixed values) and material_name_key + index."""
    import psycopg2
    from factories.db_rows import RowFactory

    cur = db.cursor()
    cur.execute(
        """SELECT column_name, is_nullable FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = 'material_stock_txn'
              AND column_name IN ('material_type', 'material_name_key') ORDER BY column_name"""
    )
    assert cur.fetchall() == [("material_name_key", "YES"), ("material_type", "YES")]
    cur.execute(
        "SELECT indexdef FROM pg_indexes WHERE schemaname = current_schema() AND indexname = 'idx_material_stock_txn_item'"
    )
    (idx,) = cur.fetchone()
    assert "farm_business_id, material_type, material_name_key, unit" in idx
    fid = RowFactory(db, db_schema).insert("farm_business")["farm_business_id"]
    sql = (
        "INSERT INTO material_stock_txn (farm_business_id, material_name, txn_type, txn_qty, txn_date, material_type) "
        "VALUES (%s, 'x', 'INBOUND', 1, now(), %s)"
    )
    for bad in ("MACHINE", "", "seed"):
        cur.execute("SAVEPOINT sp")
        with pytest.raises(psycopg2.errors.CheckViolation):
            cur.execute(sql, (fid, bad))
        cur.execute("ROLLBACK TO SAVEPOINT sp")
    cur.execute(sql, (fid, "SEED"))
    cur.execute(sql, (fid, None))  # NULL is allowed (usage-deduction rows derive the class from input_usage)
    cur.close()


@pytest.mark.trace("TC-DB-01-IT")
@pytest.mark.parametrize("tc", ["TC-DB-01-IT"])
def test_ddl28_cost_log_source_index_exists_and_serves_the_cascade_lookup(tc, db):
    """DDL 28 (ADR-0176 section 7, QA-D-048): ``cost_log(source_table, source_id)`` is indexed, and the lookup of the usage
    cascade (cancel / correction of a usage) can use it instead of a sequential scan."""
    cur = db.cursor()
    cur.execute(
        "SELECT indexdef FROM pg_indexes WHERE schemaname = current_schema() AND indexname = 'idx_cost_log_source'"
    )
    (idx,) = cur.fetchone()
    assert "ON" in idx and "(source_table, source_id)" in idx
    cur.execute("SET LOCAL enable_seqscan = off")  # the table is tiny here: ask the planner whether the index is usable
    cur.execute(
        """EXPLAIN SELECT cost_log_id FROM cost_log
            WHERE source_table = 'labor_usage' AND source_id = '00000000-0000-0000-0000-000000000001'
              AND cancelled_at IS NULL"""
    )
    plan = " | ".join(r[0] for r in cur.fetchall())
    assert "idx_cost_log_source" in plan, plan
    cur.close()
