"""WO-201: the cancel helpers accept a string primary key (``crop_cycle_id``) next to a UUID (ADR-0164, DDL 21).

Pure unit test: the SQL helpers are stubbed, so nothing here touches a database. The real-database proof (audit row in
``entity_ref``) is in ``tests/backend/integration/crop_cycle/test_cycle_core_cancel_str_key.py``.
"""
from __future__ import annotations

import typing
import uuid

import pytest
from app.core import cancel

CYCLE_ID = "2027-A01-RICE-SDJ-TRANSPLANT_GENERAL-0001"


class _Spy:
    def __init__(self) -> None:
        self.audits: list[tuple] = []
        self.executed: list[dict] = []


@pytest.fixture()
def spy(monkeypatch: pytest.MonkeyPatch) -> _Spy:
    s = _Spy()
    state = {"status": "PLANNED"}

    def snapshot(conn, table, pk_column, pk_value, *, lock):
        return {"crop_cycle_id": pk_value, "status": state["status"], "cancelled_at": None, "is_active": True}

    class _Conn:
        def execute(self, stmt, params=None):
            s.executed.append(dict(params or {}))
            state["status"] = (params or {}).get("to_status", state["status"])

    monkeypatch.setattr(cancel, "_snapshot", snapshot)
    monkeypatch.setattr(cancel, "_columns", lambda conn, table: {"status", "updated_at", "is_active"})
    monkeypatch.setattr(cancel.audit, "record", lambda *a, **k: s.audits.append(a))
    s.conn = _Conn()  # type: ignore[attr-defined]
    return s


# @trace FR-CYCLE-03
def test_pk_type_is_uuid_or_str():
    assert cancel.PkValue == uuid.UUID | str
    hints = typing.get_type_hints(cancel.cancel_with_status)
    assert hints["pk_value"] == uuid.UUID | str


# @trace FR-CYCLE-03
def test_string_key_is_bound_and_passed_to_audit_unchanged(spy):
    out = cancel.cancel_with_status(
        spy.conn, "crop_cycle", "crop_cycle_id", CYCLE_ID, status_column="status", to_status="CANCELLED",
        allowed_from=("PLANNED",), reason="계획 취소", actor_user=uuid.uuid4(), actor_role="FARM_OWNER",
    )
    assert spy.executed[0]["pk"] == CYCLE_ID and spy.executed[0]["to_status"] == "CANCELLED"
    (call,) = spy.audits
    assert call[1] == "crop_cycle" and call[2] == CYCLE_ID and call[3] == "CANCEL"  # (conn, type, key, action, ...)
    assert out["status"] == "CANCELLED"


# @trace FR-CYCLE-03
def test_uuid_key_keeps_working(spy):
    pk = uuid.uuid4()
    cancel.cancel_with_status(
        spy.conn, "field", "field_id", pk, status_column="status", to_status="CANCELLED", allowed_from=("PLANNED",),
        reason="x", actor_user=uuid.uuid4(),
    )
    assert spy.executed[0]["pk"] == pk and spy.audits[0][2] == pk
