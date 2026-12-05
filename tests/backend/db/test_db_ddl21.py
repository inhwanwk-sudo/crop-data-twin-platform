"""DDL 21 (ADR-0164) constraint tests: phone_otp, audit_log.entity_ref, observation_photo cancel columns (WO-020).

No TC-ID is claimed here: test_cases.csv has no DDL 21 case yet (qa owns the catalog). Only the temporary schema
built by the fixtures is touched (PD-21).
"""
from __future__ import annotations

import uuid

import psycopg2.errors as pgerr
from factories.db_rows import RowFactory
from test_db_schema_cases import q1, violates

TS = "2026-01-01T00:00:00+00:00"


def test_phone_otp_columns_defaults_and_index(db, db_schema):
    cols = {}
    cur = db.cursor()
    cur.execute(
        """SELECT column_name, is_nullable FROM information_schema.columns
            WHERE table_schema=%s AND table_name='phone_otp'""",
        (db_schema,),
    )
    cols = dict(cur.fetchall())
    assert set(cols) == {"otp_id", "phone_number", "code_hash", "issued_at", "expires_at", "attempt_count",
                         "invalidated_at", "verified_at", "consumed_at", "created_at", "token_hash", "token_purpose"}  # last two: DDL 24
    assert cols["phone_number"] == "NO" and cols["code_hash"] == "NO"
    assert cols["verified_at"] == "YES" and cols["consumed_at"] == "YES" and cols["invalidated_at"] == "YES"
    assert "plain_code" not in cols and "code" not in cols  # plaintext code is never stored
    cur.execute("SELECT indexdef FROM pg_indexes WHERE schemaname=%s AND indexname='idx_phone_otp_phone_issued'",
                (db_schema,))
    idx = cur.fetchone()
    cur.close()
    assert idx is not None and "(phone_number, issued_at)" in idx[0]
    f = RowFactory(db, db_schema)
    row = f.insert("phone_otp")
    assert row["attempt_count"] == 0 and row["verified_at"] is None and row["consumed_at"] is None
    assert str(row["expires_at"] - row["issued_at"]) == "0:03:00"  # 3-minute validity (ADR-0093)


def test_phone_otp_constraints(db, db_schema):
    f = RowFactory(db, db_schema)
    with violates(db, pgerr.CheckViolation):  # attempt_count >= 0
        f.insert("phone_otp", attempt_count=-1)
    assert f.insert("phone_otp", attempt_count=0)["attempt_count"] == 0
    assert f.insert("phone_otp", attempt_count=5)["attempt_count"] == 5
    with violates(db, pgerr.CheckViolation, "chk_phone_otp_expiry"):  # expires_at > issued_at
        f.insert("phone_otp", issued_at="2026-01-01T00:03:00+00:00", expires_at="2026-01-01T00:03:00+00:00")
    with violates(db, pgerr.CheckViolation, "chk_phone_otp_expiry"):
        f.insert("phone_otp", issued_at="2026-01-01T00:03:00+00:00", expires_at="2026-01-01T00:00:00+00:00")
    assert f.insert("phone_otp", issued_at=TS, expires_at="2026-01-01T00:03:00+00:00")
    # consumed_at requires verified_at
    with violates(db, pgerr.CheckViolation, "chk_phone_otp_consumed_after_verified"):
        f.insert("phone_otp", consumed_at=TS)
    ok = f.insert("phone_otp", verified_at=TS, consumed_at=TS)
    assert ok["consumed_at"] is not None
    # UPDATE path: consuming an unverified row is rejected too
    row = f.insert("phone_otp")
    cur = db.cursor()
    with violates(db, pgerr.CheckViolation, "chk_phone_otp_consumed_after_verified"):
        cur.execute("UPDATE phone_otp SET consumed_at = now() WHERE otp_id = %s", (row["otp_id"],))
    cur.execute("UPDATE phone_otp SET verified_at = now() WHERE otp_id = %s", (row["otp_id"],))
    cur.execute("UPDATE phone_otp SET consumed_at = now() WHERE otp_id = %s", (row["otp_id"],))
    cur.close()


def _audit(f, **over):
    base = {"entity_type": "crop_cycle", "action_type": "UPDATE"}
    return f.insert("audit_log", **{**base, **over})


def test_audit_log_entity_key_exactly_one(db, db_schema):
    f = RowFactory(db, db_schema)
    uid = str(uuid.uuid4())
    with violates(db, pgerr.CheckViolation, "chk_audit_log_entity_key"):  # both
        _audit(f, entity_id=uid, entity_ref="2026-F00001-RICE-V00001-TRANSPLANT_GENERAL-0001")
    with violates(db, pgerr.CheckViolation, "chk_audit_log_entity_key"):  # neither
        _audit(f)
    by_id = _audit(f, entity_id=uid)
    assert by_id["entity_id"] is not None and by_id["entity_ref"] is None
    ref = "2026-F00001-RICE-V00001-TRANSPLANT_GENERAL-0001"
    by_ref = _audit(f, entity_ref=ref)
    assert by_ref["entity_id"] is None and by_ref["entity_ref"] == ref


def test_audit_log_existing_rows_stay_compatible(db, db_schema):
    """Every pre-DDL-21 row carries entity_id only, so it satisfies the new CHECK (ADR-0164 section 2)."""
    f = RowFactory(db, db_schema)
    _audit(f, entity_id=str(uuid.uuid4()))
    assert q1(db, "SELECT count(*) FROM audit_log WHERE num_nonnulls(entity_id, entity_ref) <> 1") == 0
    assert q1(db, """SELECT is_nullable FROM information_schema.columns
                      WHERE table_name='audit_log' AND column_name='entity_id' AND table_schema=%s""", (db_schema,)) == "YES"
    assert q1(db, """SELECT data_type FROM information_schema.columns
                      WHERE table_name='audit_log' AND column_name='entity_ref' AND table_schema=%s""", (db_schema,)) == "text"


def test_observation_photo_cancel_columns_and_constraint(db, db_schema):
    cur = db.cursor()
    cur.execute(
        """SELECT column_name, data_type FROM information_schema.columns
            WHERE table_schema=%s AND table_name='observation_photo'
              AND column_name IN ('cancelled_at','cancelled_by','cancel_reason')""",
        (db_schema,),
    )
    assert dict(cur.fetchall()) == {"cancelled_at": "timestamp with time zone", "cancelled_by": "uuid",
                                    "cancel_reason": "text"}
    cur.close()
    f = RowFactory(db, db_schema)
    obs = f.insert("growth_observation")["observation_id"]  # chk_observation_photo_one_target needs one parent
    with violates(db, pgerr.CheckViolation, "chk_observation_photo_cancel_reason"):
        f.insert("observation_photo", growth_observation_id=obs, cancelled_at=TS, cancel_reason=None)
    ok = f.insert("observation_photo", growth_observation_id=obs, cancelled_at=TS, cancel_reason="사유")
    assert ok["cancel_reason"] == "사유"
    plain = f.insert("observation_photo", growth_observation_id=obs)
    assert plain["cancelled_at"] is None and plain["cancel_reason"] is None
    cur = db.cursor()
    with violates(db, pgerr.CheckViolation, "chk_observation_photo_cancel_reason"):
        cur.execute("UPDATE observation_photo SET cancelled_at = now() WHERE photo_id = %s", (plain["photo_id"],))
    cur.close()
