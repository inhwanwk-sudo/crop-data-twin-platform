"""DDL 27 (ADR-0175) constraint tests: client_temp_id on input_usage / labor_usage / equipment_usage and the three
partial unique indexes ``(work_log_id, client_temp_id) WHERE client_temp_id IS NOT NULL``. No TC-ID is claimed
(test_cases.csv has no DDL 27 case; qa owns the catalog). Only the temporary schema built by the fixtures is touched
(PD-21).
"""
from __future__ import annotations

import psycopg2.errors as pgerr
import pytest
from factories.db_rows import RowFactory
from test_db_schema_cases import q1, violates

TS = "2026-01-01T00:00:00+00:00"
TABLES = (
    ("input_usage", "uq_input_usage_sync_key"),
    ("labor_usage", "uq_labor_usage_sync_key"),
    ("equipment_usage", "uq_equipment_usage_sync_key"),
)


def _pk(f: RowFactory, table: str) -> str:
    return next(iter(f.meta(table)["cols"]))


def _log(f: RowFactory) -> str:
    return f.insert("work_log")["work_log_id"]


@pytest.mark.parametrize("table,index", TABLES)
def test_client_temp_id_column_is_nullable_text(db, db_schema, table, index):
    cur = db.cursor()
    cur.execute(
        """SELECT is_nullable, data_type, column_default FROM information_schema.columns
            WHERE table_schema=%s AND table_name=%s AND column_name='client_temp_id'""",
        (db_schema, table),
    )
    row = cur.fetchone()
    cur.close()
    assert row == ("YES", "text", None), row
    f = RowFactory(db, db_schema)
    assert f.insert(table, work_log_id=_log(f))["client_temp_id"] is None  # existing code paths stay valid


@pytest.mark.parametrize("table,index", TABLES)
def test_partial_unique_index_definition(db, db_schema, table, index):
    cur = db.cursor()
    cur.execute("SELECT tablename, indexdef FROM pg_indexes WHERE schemaname=%s AND indexname=%s", (db_schema, index))
    row = cur.fetchone()
    cur.close()
    assert row is not None, f"missing index {index}"
    assert row[0] == table and "UNIQUE" in row[1]
    assert "(work_log_id, client_temp_id)" in row[1] and "client_temp_id IS NOT NULL" in row[1], row[1]


@pytest.mark.parametrize("table,index", TABLES)
def test_same_key_is_refused_other_keys_logs_and_null_are_allowed(db, db_schema, table, index):
    f = RowFactory(db, db_schema)
    log, other = _log(f), _log(f)
    f.insert(table, work_log_id=log, client_temp_id="k1")
    with violates(db, pgerr.UniqueViolation, index):
        f.insert(table, work_log_id=log, client_temp_id="k1")
    assert f.insert(table, work_log_id=log, client_temp_id="k2")  # other temp id, same log
    assert f.insert(table, work_log_id=other, client_temp_id="k1")  # same temp id, other log
    for _ in range(3):  # NULL is outside the index: server-made rows are unlimited
        assert f.insert(table, work_log_id=log, client_temp_id=None)


@pytest.mark.parametrize("table,index", TABLES)
def test_cancelled_row_keeps_occupying_the_key(db, db_schema, table, index):
    f = RowFactory(db, db_schema)
    log = _log(f)
    first = f.insert(table, work_log_id=log, client_temp_id="c1")
    cols = f.meta(table)["cols"]
    cur = db.cursor()
    if "cancelled_at" in cols:  # tables with the ADR-0057 columns
        cur.execute(f"UPDATE {table} SET cancelled_at=%s, cancel_reason='r' WHERE {_pk(f, table)}=%s",
                    (TS, first[_pk(f, table)]))
    cur.close()
    with violates(db, pgerr.UniqueViolation, index):  # a zeroed / cancelled usage keeps its key (ADR-0175)
        f.insert(table, work_log_id=log, client_temp_id="c1")
    assert q1(db, f"SELECT count(*) FROM {table} WHERE work_log_id=%s", (log,)) == 1
