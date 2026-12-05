"""WO-005: cancel / deactivate common helpers (ADR-0019, ADR-0054 A/B, ADR-0057). No physical delete."""
from __future__ import annotations

import inspect
import uuid
from uuid import UUID

import pytest
from sqlalchemy import text

DDL3_TABLES = [
    "crop_master", "field", "field_lease_contract", "work_log", "cost_log", "harvest_log", "payment_log",
    "growth_observation", "pest_disease_log", "disaster_log", "quality_test", "storage_lot", "market_risk_log",
]


def _audits(conn, entity_id):
    return conn.execute(
        text("SELECT * FROM audit_log WHERE entity_id = :e ORDER BY performed_at"), {"e": entity_id}
    ).mappings().all()


def _field(rf, farm):
    return rf.insert("field", farm_business_id=farm["farm_business_id"])


def test_cancel_columns_sets_markers_audits_before_after_and_keeps_the_row(sconn, rf, farm, actor):
    from app.core import cancel

    f = _field(rf, farm)
    out = cancel.cancel_with_columns(
        sconn, "field", "field_id", f["field_id"], reason="중복 등록", actor_user=actor["app_user_id"],
        actor_role="FARM_OWNER",
    )
    row = sconn.execute(text("SELECT * FROM field WHERE field_id = :i"), {"i": f["field_id"]}).mappings().one()
    assert row["cancelled_at"] is not None and row["cancel_reason"] == "중복 등록"
    assert row["cancelled_by"] == UUID(str(actor["app_user_id"]))
    assert out["cancel_reason"] == "중복 등록"
    (a,) = _audits(sconn, f["field_id"])
    assert a["entity_type"] == "field" and a["action_type"] == "CANCEL" and a["reason"] == "중복 등록"
    assert a["before_value"]["cancelled_at"] is None and a["after_value"]["cancelled_at"] is not None
    assert a["performed_by"] == UUID(str(actor["app_user_id"])) and a["actor_role"] == "FARM_OWNER"


def test_cancel_columns_is_irreversible_second_cancel_is_409_state_error(sconn, rf, farm, actor):
    from app.core import cancel
    from app.core.errors import AppError

    f = _field(rf, farm)
    cancel.cancel_with_columns(sconn, "field", "field_id", f["field_id"], reason="a", actor_user=actor["app_user_id"])
    with pytest.raises(AppError) as e:
        cancel.cancel_with_columns(
            sconn, "field", "field_id", f["field_id"], reason="b", actor_user=actor["app_user_id"]
        )
    assert e.value.status_code == 409 and e.value.error_code == "INVALID_STATE_TRANSITION"
    assert len(_audits(sconn, f["field_id"])) == 1  # failed attempt leaves no audit row


def test_cancel_requires_reason_and_changes_nothing_without_it(sconn, rf, farm, actor):
    from app.core import cancel
    from app.core.errors import AppError

    f = _field(rf, farm)
    for bad in ("", "   ", None):
        with pytest.raises(AppError) as e:
            cancel.cancel_with_columns(
                sconn, "field", "field_id", f["field_id"], reason=bad, actor_user=actor["app_user_id"]
            )
        assert e.value.status_code == 400 and e.value.error_code == "VALIDATION_FAILED"
    assert sconn.execute(
        text("SELECT cancelled_at FROM field WHERE field_id = :i"), {"i": f["field_id"]}
    ).scalar_one() is None


def test_cancel_missing_row_is_404(sconn, actor):
    from app.core import cancel
    from app.core.errors import AppError

    with pytest.raises(AppError) as e:
        cancel.cancel_with_columns(
            sconn, "field", "field_id", uuid.uuid4(), reason="x", actor_user=actor["app_user_id"]
        )
    assert e.value.status_code == 404 and e.value.error_code == "NOT_FOUND"


def test_cancel_columns_rejects_table_without_cancel_columns(sconn, actor):
    from app.core import cancel

    with pytest.raises(ValueError):
        cancel.cancel_with_columns(
            sconn, "audit_log", "audit_log_id", uuid.uuid4(), reason="x", actor_user=actor["app_user_id"]
        )


@pytest.mark.parametrize("bad", ["field; DROP TABLE field", "", "a b", 'f"x'])
def test_cancel_rejects_unsafe_identifiers(sconn, actor, bad):
    from app.core import cancel

    with pytest.raises(ValueError):
        cancel.cancel_with_columns(sconn, bad, "field_id", uuid.uuid4(), reason="x", actor_user=actor["app_user_id"])
    with pytest.raises(ValueError):
        cancel.cancel_with_columns(
            sconn, "field", bad or "x y", uuid.uuid4(), reason="x", actor_user=actor["app_user_id"]
        )


def test_all_thirteen_ddl3_tables_are_supported_by_the_column_pattern(sconn):
    from app.core import cancel

    assert set(DDL3_TABLES) <= cancel.tables_with_cancel_columns(sconn)


def test_deactivate_sets_is_active_false_audits_cancel_and_is_one_way(sconn, rf, actor):
    from app.core import cancel
    from app.core.errors import AppError

    ws = rf.insert("work_code")
    out = cancel.deactivate(
        sconn, "work_code", "work_code_id", ws["work_code_id"], reason="폐지", actor_user=actor["app_user_id"]
    )
    assert out["is_active"] is False
    (a,) = _audits(sconn, ws["work_code_id"])
    assert a["action_type"] == "CANCEL" and a["before_value"]["is_active"] is True
    assert a["after_value"]["is_active"] is False
    with pytest.raises(AppError) as e:
        cancel.deactivate(
            sconn, "work_code", "work_code_id", ws["work_code_id"], reason="again", actor_user=actor["app_user_id"]
        )
    assert e.value.status_code == 409


def test_cancel_with_status_moves_only_from_allowed_states(sconn, rf, farm, actor):
    from app.core import cancel
    from app.core.errors import AppError

    inv = rf.insert("farm_business_invitation", farm_business_id=farm["farm_business_id"], status="PENDING")
    pk = inv["invitation_id"]
    out = cancel.cancel_with_status(
        sconn, "farm_business_invitation", "invitation_id", pk, status_column="status",
        to_status="CANCELLED", allowed_from=("PENDING",), reason="오발송", actor_user=actor["app_user_id"],
    )
    assert out["status"] == "CANCELLED"
    (a,) = _audits(sconn, pk)
    assert a["action_type"] == "CANCEL" and a["before_value"]["status"] == "PENDING"
    assert a["after_value"]["status"] == "CANCELLED"
    with pytest.raises(AppError) as e:
        cancel.cancel_with_status(
            sconn, "farm_business_invitation", "invitation_id", pk, status_column="status",
            to_status="CANCELLED", allowed_from=("PENDING",), reason="again", actor_user=actor["app_user_id"],
        )
    assert e.value.error_code == "INVALID_STATE_TRANSITION" and e.value.status_code == 409


def test_cancel_touches_updated_at_when_the_table_has_it(sconn, rf, farm, actor):
    from app.core import cancel

    f = _field(rf, farm)
    q = text("SELECT updated_at FROM field WHERE field_id = :i")
    before = sconn.execute(q, {"i": f["field_id"]}).scalar_one()
    cancel.cancel_with_columns(sconn, "field", "field_id", f["field_id"], reason="r", actor_user=actor["app_user_id"])
    assert sconn.execute(q, {"i": f["field_id"]}).scalar_one() >= before


def test_cancel_module_has_no_physical_delete():
    from app.core import cancel

    src = inspect.getsource(cancel).upper()
    assert "DELETE FROM" not in src and "TRUNCATE" not in src
    assert not [n for n in dir(cancel) if "delete" in n.lower()]
