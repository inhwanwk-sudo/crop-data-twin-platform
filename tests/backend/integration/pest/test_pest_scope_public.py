"""``pest.pest_scope``: the public scope lookup of ``pest_disease_log`` for the AI module (WO-413; PD-33, RESULT-WO-403
shared-file request). ``pest_ai`` no longer reads ``pest_disease_log`` for the scope itself.

@trace FR-PEST-01
@trace FR-PEST-02
"""
from __future__ import annotations

import re
import uuid
from pathlib import Path

import psycopg2.errors
import pytest

AI_SERVICE = Path(__file__).resolve().parents[4] / "backend" / "app" / "modules" / "pest_ai" / "service.py"


def test_pest_scope_is_exported():
    from app.modules import pest

    assert "pest_scope" in pest.__all__ and callable(pest.pest_scope)


def test_pest_scope_returns_the_four_columns_the_farm_and_the_cancel_flag(scene, mk_log, engine, world):
    from app.modules.pest import pest_scope

    cycle = scene()
    log = mk_log(cycle, occurred_date="2027-06-03")
    with engine.connect() as conn:
        s = pest_scope(conn, uuid.UUID(log["pest_log_id"]))
    assert str(s.pest_log_id) == log["pest_log_id"] and s.crop_cycle_id == cycle["crop_cycle_id"]
    assert str(s.occurred_date) == "2027-06-03" and s.is_cancelled is False
    assert s.farm_business_id is not None and s.created_by is not None


def test_pest_scope_flags_a_cancelled_log_and_accepts_a_string_id(scene, mk_log, cancel_p, engine):
    from app.modules.pest import pest_scope

    log = mk_log(scene())
    assert cancel_p(log["pest_log_id"], {"reason": "오기록"}).status_code == 200
    with engine.connect() as conn:
        assert pest_scope(conn, log["pest_log_id"]).is_cancelled is True


def test_pest_scope_unknown_or_malformed_id_is_404(engine):
    from app.core.errors import AppError
    from app.modules.pest import pest_scope

    with engine.connect() as conn:
        for key in (uuid.uuid4(), str(uuid.uuid4()), "not-a-uuid"):
            with pytest.raises(AppError) as exc:
                pest_scope(conn, key)
            assert exc.value.error_code == "NOT_FOUND"


def test_pest_scope_lock_holds_a_row_lock_until_the_transaction_ends(scene, mk_log, engine, admin):
    from app.modules.pest import pest_scope

    log = mk_log(scene())
    with engine.begin() as conn:
        pest_scope(conn, log["pest_log_id"], lock=True)
        cur = admin.cursor()
        with pytest.raises(psycopg2.errors.LockNotAvailable):
            cur.execute(
                "SELECT 1 FROM pest_disease_log WHERE pest_log_id = %s FOR UPDATE NOWAIT", (log["pest_log_id"],)
            )
    with engine.begin() as conn:  # lock released after the transaction
        pest_scope(conn, log["pest_log_id"], lock=True)


def test_pest_ai_has_no_direct_scope_query_and_uses_the_public_function():
    src = AI_SERVICE.read_text(encoding="utf-8")
    assert not re.search(r"SELECT\s+l\.pest_log_id", src), "the scope read must come from pest.pest_scope"
    assert not re.search(r"FROM\s+pest_disease_log\s+l\s+WHERE", src)
    assert "pest_scope" in src and "from app.modules.pest import" in src


def test_pest_ai_scope_behaviour_is_unchanged(scene, mk_log, engine):
    from app.modules.pest_ai import service

    cycle = scene()
    log = mk_log(cycle)
    with engine.connect() as conn:
        s = service.pest_log_scope(conn, uuid.UUID(log["pest_log_id"]))
        assert s.crop_cycle_id == cycle["crop_cycle_id"] and s.farm_business_id is not None
        with pytest.raises(Exception) as exc:
            service.pest_log_scope(conn, uuid.uuid4())
        assert getattr(exc.value, "error_code", None) == "NOT_FOUND"
