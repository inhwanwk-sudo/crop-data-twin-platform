"""DDL 25 (ADR-0173) constraint tests: notification_log retry columns and overdue-once index, work_log sync key,
lookup indexes. No TC-ID is claimed (test_cases.csv has no DDL 25 case; qa owns the catalog). Only the temporary
schema built by the fixtures is touched (PD-21).
"""
from __future__ import annotations

import psycopg2.errors as pgerr
from factories.db_rows import RowFactory
from test_db_schema_cases import q1, violates

TS = "2026-01-01T00:00:00+00:00"
ZERO_UUID = "00000000-0000-0000-0000-000000000000"


def _user(f: RowFactory) -> str:
    row = f.insert("app_user")
    return row[next(iter(f.meta("app_user")["cols"]))]


def _overdue(f: RowFactory, recipient: str, plan_id: str, **over):
    return f.insert("notification_log", recipient_user_id=recipient, related_entity_type="work_plan",
                    related_entity_id=plan_id, notification_type="WORK_PLAN_OVERDUE", **over)


def test_notification_log_retry_columns(db, db_schema):
    cur = db.cursor()
    cur.execute(
        """SELECT column_name, is_nullable, data_type, column_default FROM information_schema.columns
            WHERE table_schema=%s AND table_name='notification_log'
              AND column_name IN ('attempt_count','next_attempt_at','last_error')""",
        (db_schema,),
    )
    cols = {r[0]: r for r in cur.fetchall()}
    cur.close()
    assert set(cols) == {"attempt_count", "next_attempt_at", "last_error"}
    assert cols["attempt_count"][1] == "NO" and cols["attempt_count"][2] == "integer"
    assert cols["attempt_count"][3] == "0"
    assert cols["next_attempt_at"][1] == "YES" and cols["next_attempt_at"][2] == "timestamp with time zone"
    assert cols["last_error"][1] == "YES" and cols["last_error"][2] == "text"
    f = RowFactory(db, db_schema)
    row = f.insert("notification_log")
    assert row["attempt_count"] == 0 and row["next_attempt_at"] is None and row["last_error"] is None
    with violates(db, pgerr.CheckViolation):  # attempt_count >= 0
        f.insert("notification_log", attempt_count=-1)
    assert f.insert("notification_log", attempt_count=3)["attempt_count"] == 3


def test_overdue_notification_is_unique_per_plan_and_recipient(db, db_schema):
    f = RowFactory(db, db_schema)
    u1, u2 = _user(f), _user(f)
    plan = "11111111-1111-1111-1111-111111111111"
    _overdue(f, u1, plan)
    with violates(db, pgerr.UniqueViolation, "uq_notification_overdue_once"):
        _overdue(f, u1, plan)
    assert _overdue(f, u2, plan)  # reassigned assignee: a different recipient gets its own row
    assert _overdue(f, u1, "22222222-2222-2222-2222-222222222222")  # same recipient, another plan
    # the index is partial: other types are not constrained
    for _ in range(2):
        assert f.insert("notification_log", recipient_user_id=u1, related_entity_type="work_plan",
                        related_entity_id=plan, notification_type="MARKET_RISK_ALERT")
    # a status change on an existing row keeps the key occupied (no duplicate by retry state)
    with violates(db, pgerr.UniqueViolation, "uq_notification_overdue_once"):
        _overdue(f, u1, plan, delivery_status="FAILED", attempt_count=3)


def _work_log(f: RowFactory, cycle: str, user: str, **over):
    base = {"crop_cycle_id": cycle, "user_id": user, "log_date": "2026-05-01", "client_temp_id": "tmp-1"}
    base.update(over)
    return f.insert("work_log", **base)


def test_work_log_sync_key_unique(db, db_schema):
    f = RowFactory(db, db_schema)
    cycle = f.insert("crop_cycle")["crop_cycle_id"]
    cycle2 = f.insert("crop_cycle")["crop_cycle_id"]
    user, user2 = _user(f), _user(f)
    wc = f.insert("work_code")
    wc_id = wc[next(iter(f.meta("work_code")["cols"]))]
    wc2_id = f.insert("work_code")[next(iter(f.meta("work_code")["cols"]))]

    first = _work_log(f, cycle, user, work_code_id=wc_id)
    with violates(db, pgerr.UniqueViolation, "uq_work_log_sync_key"):
        _work_log(f, cycle, user, work_code_id=wc_id)
    # each key part distinguishes
    assert _work_log(f, cycle, user, work_code_id=wc_id, client_temp_id="tmp-2")
    assert _work_log(f, cycle, user, work_code_id=wc2_id)
    assert _work_log(f, cycle, user, work_code_id=wc_id, log_date="2026-05-02")
    assert _work_log(f, cycle, user2, work_code_id=wc_id)
    assert _work_log(f, cycle2, user, work_code_id=wc_id)
    # a cancelled row keeps occupying the key
    pk = next(iter(f.meta("work_log")["cols"]))
    cur = db.cursor()
    cur.execute("UPDATE work_log SET cancelled_at=%s, cancel_reason='r' WHERE " + pk + "=%s", (TS, first[pk]))
    cur.close()
    with violates(db, pgerr.UniqueViolation, "uq_work_log_sync_key"):
        _work_log(f, cycle, user, work_code_id=wc_id)
    # a cancelled row inserted directly also takes the key
    _work_log(f, cycle, user, work_code_id=wc_id, client_temp_id="tmp-9", cancelled_at=TS, cancel_reason="r")
    with violates(db, pgerr.UniqueViolation, "uq_work_log_sync_key"):
        _work_log(f, cycle, user, work_code_id=wc_id, client_temp_id="tmp-9")


def test_work_log_sync_key_null_work_code_and_null_temp_id(db, db_schema):
    f = RowFactory(db, db_schema)
    cycle = f.insert("crop_cycle")["crop_cycle_id"]
    user = _user(f)
    # work_code_id NULL is coalesced to a zero uuid, so two NULL work types collide
    _work_log(f, cycle, user, work_code_id=None)
    with violates(db, pgerr.UniqueViolation, "uq_work_log_sync_key"):
        _work_log(f, cycle, user, work_code_id=None)
    # client_temp_id NULL (server-side rows) is outside the index: any number allowed
    for _ in range(3):
        assert _work_log(f, cycle, user, work_code_id=None, client_temp_id=None)
    assert ZERO_UUID  # documents the sentinel used by DDL 25


def test_ddl25_indexes_exist(db, db_schema):
    expected = {
        "uq_notification_overdue_once": ("notification_log", "UNIQUE", "WORK_PLAN_OVERDUE"),
        "uq_work_log_sync_key": ("work_log", "UNIQUE", "client_temp_id IS NOT NULL"),
        "idx_audit_log_entity_ref": ("audit_log", "(entity_type, entity_ref)", "entity_ref IS NOT NULL"),
        "idx_work_log_cycle_date": ("work_log", "(crop_cycle_id, log_date)", None),
        "idx_work_plan_assignee_date": ("work_plan", "(assignee_id, planned_date)", None),
        "idx_notification_dispatch": ("notification_log", "(delivery_status, next_attempt_at)", None),
    }
    cur = db.cursor()
    cur.execute("SELECT indexname, tablename, indexdef FROM pg_indexes WHERE schemaname=%s", (db_schema,))
    found = {r[0]: r for r in cur.fetchall()}
    cur.close()
    for name, (table, frag, where) in expected.items():
        assert name in found, f"missing index {name}"
        assert found[name][1] == table
        assert frag in found[name][2], found[name][2]
        if where:
            assert where in found[name][2], found[name][2]
    assert q1(db, "SELECT 1")  # connection still usable
