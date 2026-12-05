"""WO-005: audit_log recorder. Common mechanism (no FR/TC claim). API spec Core v1.26 section 0, ADR-0054/0057/0058."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import text


def _count(conn, entity_id) -> int:
    return conn.execute(text("SELECT count(*) FROM audit_log WHERE entity_id = :e"), {"e": entity_id}).scalar_one()


def test_audit_record_stores_before_after_jsonb_reason_actor_and_role(sconn, actor):
    from app.core import audit

    eid = uuid.uuid4()
    before = {"area_m2": Decimal("100.5"), "when": datetime(2026, 11, 1, tzinfo=UTC), "ids": [uuid.uuid4()]}
    after = {"area_m2": 120, "note": "정정"}
    audit_id = audit.record(
        sconn, "field", eid, "UPDATE", before, after, "면적 정정", actor["app_user_id"], "FARM_OWNER"
    )
    row = sconn.execute(text("SELECT * FROM audit_log WHERE audit_log_id = :a"), {"a": audit_id}).mappings().one()
    assert row["entity_type"] == "field" and row["entity_id"] == eid and row["action_type"] == "UPDATE"
    assert row["reason"] == "면적 정정" and row["performed_by"] == UUID(str(actor["app_user_id"]))
    assert row["actor_role"] == "FARM_OWNER" and row["performed_at"] is not None
    assert row["before_value"]["area_m2"] == 100.5 and row["before_value"]["when"].startswith("2026-11-01")
    assert row["after_value"] == {"area_m2": 120, "note": "정정"}


def test_audit_record_allows_null_before_and_after_and_reason(sconn, actor):
    from app.core import audit

    eid = uuid.uuid4()
    audit.record(sconn, "sales_log", eid, "CANCEL", None, None, None, actor["app_user_id"])
    row = sconn.execute(text("SELECT * FROM audit_log WHERE entity_id = :e"), {"e": eid}).mappings().one()
    assert row["before_value"] is None and row["after_value"] is None and row["actor_role"] is None


def test_audit_is_rolled_back_with_the_surrounding_transaction(core_engine, actor):
    from app.core import audit

    eid = uuid.uuid4()
    with core_engine.connect() as conn:
        trans = conn.begin()
        audit.record(conn, "field", eid, "UPDATE", {"a": 1}, {"a": 2}, "r", actor["app_user_id"])
        assert _count(conn, eid) == 1
        trans.rollback()
    with core_engine.connect() as other:
        assert _count(other, eid) == 0


def test_audit_is_committed_with_the_surrounding_transaction(core_engine, actor):
    from app.core import audit

    eid = uuid.uuid4()
    with core_engine.begin() as conn:
        audit.record(conn, "field", eid, "UPDATE", None, {"a": 2}, "r", actor["app_user_id"])
    with core_engine.connect() as other:
        assert _count(other, eid) == 1


@pytest.mark.parametrize("bad_type", ["", "field; DROP TABLE x", "Field-1"])
def test_audit_rejects_bad_entity_type(sconn, actor, bad_type):
    from app.core import audit

    with pytest.raises(ValueError):
        audit.record(sconn, bad_type, uuid.uuid4(), "UPDATE", None, None, "r", actor["app_user_id"])


@pytest.mark.parametrize("bad_action", ["", "update", "DO IT NOW'--"])
def test_audit_rejects_bad_action_type(sconn, actor, bad_action):
    from app.core import audit

    with pytest.raises(ValueError):
        audit.record(sconn, "field", uuid.uuid4(), bad_action, None, None, "r", actor["app_user_id"])


CYCLE_ID = "2026-F00001-RICE-V00001-TRANSPLANT_GENERAL-0001"


def test_audit_string_key_goes_to_entity_ref(sconn, actor):
    """ADR-0164: crop_cycle (text PK) is audited through audit_log.entity_ref."""
    from app.core import audit

    audit_id = audit.record(sconn, "crop_cycle", CYCLE_ID, "UPDATE", {"a": 1}, {"a": 2}, "정정", actor["app_user_id"], "FARM_OWNER")
    row = sconn.execute(text("SELECT * FROM audit_log WHERE audit_log_id = :a"), {"a": audit_id}).mappings().one()
    assert row["entity_ref"] == CYCLE_ID and row["entity_id"] is None and row["entity_type"] == "crop_cycle"
    assert row["before_value"] == {"a": 1} and row["after_value"] == {"a": 2} and row["reason"] == "정정"


def test_audit_uuid_key_keeps_entity_id_and_leaves_entity_ref_empty(sconn, actor):
    from app.core import audit

    eid = uuid.uuid4()
    audit_id = audit.record(sconn, "field", eid, "UPDATE", None, {"a": 1}, "r", actor["app_user_id"])
    row = sconn.execute(text("SELECT entity_id, entity_ref FROM audit_log WHERE audit_log_id = :a"), {"a": audit_id}).one()
    assert row.entity_id == eid and row.entity_ref is None


def test_audit_uuid_formatted_string_is_entity_id(sconn, actor):
    from app.core import audit

    eid = uuid.uuid4()
    audit_id = audit.record(sconn, "field", str(eid), "UPDATE", None, None, "r", actor["app_user_id"])
    row = sconn.execute(text("SELECT entity_id, entity_ref FROM audit_log WHERE audit_log_id = :a"), {"a": audit_id}).one()
    assert row.entity_id == eid and row.entity_ref is None


@pytest.mark.parametrize("bad_key", [None, "", "   ", 123, b"abc"])
def test_audit_rejects_missing_or_wrong_type_key(sconn, actor, bad_key):
    from app.core import audit

    with pytest.raises(ValueError):
        audit.record(sconn, "crop_cycle", bad_key, "UPDATE", None, None, "r", actor["app_user_id"])
    assert sconn.execute(text("SELECT count(*) FROM audit_log WHERE entity_type = 'crop_cycle'")).scalar_one() == 0


def test_audit_string_key_rolls_back_with_transaction(core_engine, actor):
    from app.core import audit

    ref = "2026-F00002-RICE-V00001-TRANSPLANT_GENERAL-0001"
    with core_engine.connect() as conn:
        trans = conn.begin()
        audit.record(conn, "crop_cycle", ref, "CANCEL", {"s": 1}, {"s": 2}, "r", actor["app_user_id"])
        trans.rollback()
    with core_engine.connect() as other:
        assert other.execute(text("SELECT count(*) FROM audit_log WHERE entity_ref = :r"), {"r": ref}).scalar_one() == 0


# ---- record_event (WO-104b, FR-AUTH-14): upper-case event types for lookup records -----------------------------------

def test_record_event_writes_an_upper_case_event_row_with_detail_only(sconn, actor):
    from app.core import audit

    eid = uuid.uuid4()
    audit_id = audit.record_event(sconn, "EXTERNAL_ID_VIEW", eid, "VIEW", {"verification_ids": ["a"]},
                                  actor["app_user_id"], "FARM_OWNER")
    row = sconn.execute(text("SELECT * FROM audit_log WHERE audit_log_id = :a"), {"a": audit_id}).mappings().one()
    assert row["entity_type"] == "EXTERNAL_ID_VIEW" and row["entity_id"] == eid and row["entity_ref"] is None
    assert row["action_type"] == "VIEW" and row["before_value"] is None and row["reason"] is None
    assert row["after_value"] == {"verification_ids": ["a"]} and row["actor_role"] == "FARM_OWNER"


def test_record_event_string_key_goes_to_entity_ref_and_bad_names_are_rejected(sconn, actor):
    from app.core import audit

    audit.record_event(sconn, "SOME_EVENT", "2026-F00001-RICE-V00001-TRANSPLANT_GENERAL-0001", "VIEW", None,
                       actor["app_user_id"])
    n = sconn.execute(text("SELECT count(*) FROM audit_log WHERE entity_type = 'SOME_EVENT' AND entity_id IS NULL")
                      ).scalar_one()
    assert n == 1
    for bad in ("external_id_view", "", "X-Y", "A" * 70):
        with pytest.raises(ValueError):
            audit.record_event(sconn, bad, uuid.uuid4(), "VIEW", None, actor["app_user_id"])
    with pytest.raises(ValueError):
        audit.record_event(sconn, "EXTERNAL_ID_VIEW", uuid.uuid4(), "view", None, actor["app_user_id"])
    with pytest.raises(ValueError):
        audit.record_event(sconn, "EXTERNAL_ID_VIEW", "", "VIEW", None, actor["app_user_id"])


def test_record_still_refuses_upper_case_entity_types(sconn, actor):
    from app.core import audit

    with pytest.raises(ValueError):
        audit.record(sconn, "EXTERNAL_ID_VIEW", uuid.uuid4(), "VIEW", None, None, None, actor["app_user_id"])
