"""WO-005: optimistic lock (ADR-0058/0059) and the central close_period guard (ADR-0043, FR-WORK-09 guidance)."""
from __future__ import annotations

import uuid
from datetime import date

import pytest
from sqlalchemy import text


# ---- optimistic lock ---------------------------------------------------------------------------------------
def test_matching_updated_at_passes_and_returns_current_value(sconn, rf, farm):
    from app.core import concurrency

    f = rf.insert("field", farm_business_id=farm["farm_business_id"])
    cur = sconn.execute(text("SELECT updated_at FROM field WHERE field_id = :i"), {"i": f["field_id"]}).scalar_one()
    assert concurrency.assert_unmodified(sconn, "field", "field_id", f["field_id"], cur) == cur


def test_stale_updated_at_is_409_concurrent_update(sconn, rf, farm):
    from app.core import concurrency
    from app.core.errors import AppError

    f = rf.insert("field", farm_business_id=farm["farm_business_id"])
    old = sconn.execute(text("SELECT updated_at FROM field WHERE field_id = :i"), {"i": f["field_id"]}).scalar_one()
    sconn.execute(text("UPDATE field SET updated_at = now() + interval '1 second' WHERE field_id = :i"), {"i": f["field_id"]})
    with pytest.raises(AppError) as e:
        concurrency.assert_unmodified(sconn, "field", "field_id", f["field_id"], old)
    assert e.value.status_code == 409 and e.value.error_code == "CONCURRENT_UPDATE"


def test_missing_expected_value_is_400_and_missing_row_is_404(sconn, rf, farm):
    from app.core import concurrency
    from app.core.errors import AppError

    f = rf.insert("field", farm_business_id=farm["farm_business_id"])
    with pytest.raises(AppError) as e:
        concurrency.assert_unmodified(sconn, "field", "field_id", f["field_id"], None)
    assert e.value.status_code == 400 and e.value.field_errors[0].field == "expected_updated_at"
    now = sconn.execute(text("SELECT now()")).scalar_one()
    with pytest.raises(AppError) as e2:
        concurrency.assert_unmodified(sconn, "field", "field_id", uuid.uuid4(), now)
    assert e2.value.status_code == 404


def test_lock_serialises_two_writers_second_one_gets_409(core_engine, rf, farm):
    """Both read the same updated_at; the first commits a change, the second (waiting on the row lock) must 409."""
    import threading

    from app.core import concurrency
    from app.core.errors import AppError

    f = rf.insert("field", farm_business_id=farm["farm_business_id"])
    with core_engine.connect() as c:
        seen = c.execute(text("SELECT updated_at FROM field WHERE field_id = :i"), {"i": f["field_id"]}).scalar_one()
        c.rollback()
    first = core_engine.connect()
    t1 = first.begin()
    concurrency.assert_unmodified(first, "field", "field_id", f["field_id"], seen)  # holds FOR UPDATE
    result: dict = {}

    def second_writer() -> None:
        with core_engine.connect() as c2, c2.begin():
            try:
                concurrency.assert_unmodified(c2, "field", "field_id", f["field_id"], seen)
                result["ok"] = True
            except AppError as e:
                result["code"] = e.error_code

    th = threading.Thread(target=second_writer)
    th.start()
    first.execute(text("UPDATE field SET updated_at = now() + interval '1 second' WHERE field_id = :i"), {"i": f["field_id"]})
    t1.commit()
    first.close()
    th.join(timeout=20)
    assert result == {"code": "CONCURRENT_UPDATE"}


@pytest.mark.parametrize("bad", ["field; x", "", "a b"])
def test_concurrency_rejects_unsafe_identifiers(sconn, bad):
    from app.core import concurrency

    now = sconn.execute(text("SELECT now()")).scalar_one()
    with pytest.raises(ValueError):
        concurrency.assert_unmodified(sconn, bad, "field_id", uuid.uuid4(), now)


# ---- close guard -------------------------------------------------------------------------------------------
def _close(conn, farm_id, *, kind, ym=None, cycle=None, active=True):
    conn.execute(
        text(
            """INSERT INTO close_period (farm_business_id, crop_cycle_id, close_type, period_year_month, is_active)
               VALUES (:f, :c, :k, :ym, :a)"""
        ),
        {"f": farm_id, "c": cycle, "k": kind, "ym": ym, "a": active},
    )


def test_open_month_passes(sconn, farm):
    from app.core import close_guard

    close_guard.assert_open(sconn, farm["farm_business_id"], year_month="2026-10")


def test_closed_month_is_409_closed_period_with_reopen_guidance_not_a_permission_error(sconn, farm):
    from app.core import close_guard
    from app.core.errors import AppError

    fid = farm["farm_business_id"]
    _close(sconn, fid, kind="MONTHLY_CLOSE", ym="2026-10")
    with pytest.raises(AppError) as e:
        close_guard.assert_open(sconn, fid, year_month="2026-10")
    err = e.value
    assert err.status_code == 409 and err.error_code == "CLOSED_PERIOD"
    assert "재오픈" in err.message and "요청" in err.message and "대표자" in err.message and "승인" in err.message
    assert "2026-10" in err.message
    assert err.error_code != "PERMISSION_DENIED" and "권한" not in err.message


def test_other_month_and_other_farm_are_not_locked(sconn, farm, rf):
    from app.core import close_guard

    fid = farm["farm_business_id"]
    other = rf.insert("farm_business")["farm_business_id"]
    _close(sconn, fid, kind="MONTHLY_CLOSE", ym="2026-10")
    close_guard.assert_open(sconn, fid, year_month="2026-11")
    close_guard.assert_open(sconn, other, year_month="2026-10")


def test_reopened_period_passes(sconn, farm):
    from app.core import close_guard

    fid = farm["farm_business_id"]
    _close(sconn, fid, kind="MONTHLY_CLOSE", ym="2026-09", active=False)
    close_guard.assert_open(sconn, fid, year_month="2026-09")


def test_date_argument_is_reduced_to_year_month_only(sconn, farm):
    from app.core import close_guard
    from app.core.errors import AppError

    fid = farm["farm_business_id"]
    _close(sconn, fid, kind="MONTHLY_CLOSE", ym="2026-10")
    with pytest.raises(AppError):
        close_guard.assert_open(sconn, fid, year_month=date(2026, 10, 31))
    close_guard.assert_open(sconn, fid, year_month=date(2026, 11, 1))


def test_season_close_locks_only_that_crop_cycle(sconn, rf, farm):
    from app.core import close_guard
    from app.core.errors import AppError
    from factories.memberships import create_field_with_cycle

    fid = farm["farm_business_id"]
    _, c1 = create_field_with_cycle(rf, fid)
    _, c2 = create_field_with_cycle(rf, fid)
    _close(sconn, fid, kind="SEASON_CLOSE", cycle=c1["crop_cycle_id"])
    with pytest.raises(AppError) as e:
        close_guard.assert_open(sconn, fid, crop_cycle_id=c1["crop_cycle_id"])
    assert e.value.status_code == 409 and e.value.error_code == "CLOSED_PERIOD" and "재오픈" in e.value.message
    close_guard.assert_open(sconn, fid, crop_cycle_id=c2["crop_cycle_id"])
    # a closed season does not lock a month check, and vice versa
    close_guard.assert_open(sconn, fid, year_month="2026-10")


def test_month_and_cycle_checked_together_either_locks(sconn, rf, farm):
    from app.core import close_guard
    from app.core.errors import AppError
    from factories.memberships import create_field_with_cycle

    fid = farm["farm_business_id"]
    _, c1 = create_field_with_cycle(rf, fid)
    _close(sconn, fid, kind="MONTHLY_CLOSE", ym="2026-10")
    with pytest.raises(AppError):
        close_guard.assert_open(sconn, fid, year_month="2026-10", crop_cycle_id=c1["crop_cycle_id"])
    close_guard.assert_open(sconn, fid, year_month="2026-11", crop_cycle_id=c1["crop_cycle_id"])
    _close(sconn, fid, kind="SEASON_CLOSE", cycle=c1["crop_cycle_id"])
    with pytest.raises(AppError):
        close_guard.assert_open(sconn, fid, year_month="2026-11", crop_cycle_id=c1["crop_cycle_id"])


def test_assert_open_needs_at_least_one_period_argument(sconn, farm):
    from app.core import close_guard

    with pytest.raises(ValueError):
        close_guard.assert_open(sconn, farm["farm_business_id"])


@pytest.mark.parametrize("bad", ["2026-13", "2026-1", "202610", "abcd-ef", ""])
def test_malformed_year_month_is_rejected(sconn, farm, bad):
    from app.core import close_guard

    with pytest.raises(ValueError):
        close_guard.assert_open(sconn, farm["farm_business_id"], year_month=bad)
