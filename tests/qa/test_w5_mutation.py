"""W5 mutation check (WO-503, qa): switch ONE core rule off with ``monkeypatch`` (source files untouched, WO-316 / WO-416 precedent) and require the
shared probe of ``w5_probes.py`` to FAIL with an ``AssertionError``. A probe that still passes means the tests do not really guard the rule (a hole).
Each case first proves the probe is green with the rule intact (``test_w5_risk_regression.py`` runs them all plain; here the plain run is repeated per
case so a red plain probe can never masquerade as a detection), then mutates and expects the failure.
"""
from __future__ import annotations

import sys
import uuid

import pytest
import w5_probes as P
from fastapi.testclient import TestClient
from sqlalchemy import text

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


@pytest.fixture(scope="module")
def w5(db_settings, db_engine, admin_conn, qa_schema):
    from app.main import create_app

    app = create_app(settings=db_settings, engine=db_engine)
    w = P.W5(app, TestClient(app, raise_server_exceptions=False), admin_conn, qa_schema)
    w.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (w.farm,))
    return w


@pytest.fixture(autouse=True)
def _open(w5):
    w5.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (w5.farm,))
    yield
    w5.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (w5.farm,))


def patch_everywhere(mp: pytest.MonkeyPatch, module, name: str, replacement) -> None:
    """Replace ``module.name`` and every ``from module import name`` copy held by an ``app.*`` module."""
    original = getattr(module, name)
    for mod in list(sys.modules.values()):
        if mod is not None and getattr(mod, "__name__", "").startswith("app.") and getattr(mod, name, None) is original:
            mp.setattr(mod, name, replacement)
    mp.setattr(module, name, replacement)


# ---- the twelve+ switched-off rules --------------------------------------------------------------------------------------
def m01_close_guard_removed(mp):
    from app.core import close_guard

    patch_everywhere(mp, close_guard, "assert_open", lambda *a, **k: None)


def m02_season_lock_ignored(mp):
    from app.core import close_guard

    orig = close_guard.assert_open

    def month_only(conn, farm, *, year_month=None, crop_cycle_id=None):
        if year_month is not None:
            orig(conn, farm, year_month=year_month)

    patch_everywhere(mp, close_guard, "assert_open", month_only)


def m03_reopen_does_not_unlock(mp):
    from app.core import close_guard
    from app.core.errors import CLOSED_PERIOD, AppError

    def always_locked(conn, farm, *, year_month=None, crop_cycle_id=None):  # is_active no longer looked at
        if year_month is not None:
            ym = close_guard.year_month_of(year_month)
            if conn.execute(text("SELECT 1 FROM close_period WHERE farm_business_id=:f AND close_type='MONTHLY_CLOSE' AND period_year_month=:y"),
                            {"f": farm, "y": ym}).first():
                raise AppError(CLOSED_PERIOD, f"{ym} 월은 마감되어 변경할 수 없습니다. {close_guard.REOPEN_GUIDANCE}")

    patch_everywhere(mp, close_guard, "assert_open", always_locked)


def m04_requester_may_approve_own_request(mp):
    from app.core import permissions

    patch_everywhere(mp, permissions, "require_distinct_actors", lambda first, second: None)


def m05_idempotent_replay_removed(mp):
    from app.core import idempotency as idem

    orig = idem.IdempotencyStore.begin

    def always_new(self, user_id, k, method, path, req_hash, now):
        return orig(self, user_id, k + uuid.uuid4().hex, method, path, req_hash, now)

    mp.setattr(idem.IdempotencyStore, "begin", always_new)


def m06_other_body_no_longer_conflicts(mp):
    from app.core import idempotency as idem

    patch_everywhere(mp, idem, "request_hash", lambda raw, query="": "same-for-every-body")


def m07_refused_request_stays_stored(mp):
    from app.core import idempotency as idem

    mp.setattr(idem.IdempotencyStore, "abandon", lambda self, record_id: None)


def m08_field_worker_money_filter_removed(mp):
    from app.core import sensitive

    mp.setattr(sensitive, "strip_fields", lambda data, fields: data)
    patch_everywhere(mp, sensitive, "must_hide_sensitive", lambda roles: False)


def m09_other_farm_scope_check_removed(mp):
    from app.core import permissions

    orig = permissions.evaluate

    def no_farm_scope(grants, *, user_id, permission_code, action_code, farm_business_id, state_check=None):
        return orig(grants, user_id=user_id, permission_code=permission_code, action_code=action_code, farm_business_id=None,
                    state_check=state_check)

    mp.setattr(permissions, "evaluate", no_farm_scope)


def m10_offline_duplicate_key_ignored(mp):
    from app.modules.work_log_sync import service

    mp.setattr(service, "_existing", lambda conn, user, item: None)


def m11_offline_conflict_not_kept(mp):
    from app.modules.work_log_sync import service

    mp.setattr(service, "_mark_conflict", lambda *a, **k: None)


def m12_partial_settlement_shown_as_confirmed(mp):
    from app.modules.profit import rules

    mp.setattr(rules, "confirmation_status", lambda live, settled: rules.CONFIRMED)


def m13_cancelled_sales_counted_again(mp):
    from app.modules.sales import service

    mp.setattr(service, "_LIVE", "TRUE")


def m14_retention_sweep_deletes_unexpired_keys(mp):
    from datetime import timedelta

    from app.core import idempotency as idem

    orig = idem.sweep
    mp.setattr(idem, "sweep", lambda conn, now: orig(conn, now + timedelta(days=30)))


def m15_sysadmin_reopen_event_not_audited(mp):
    from app.core import audit

    mp.setattr(audit, "record_event", lambda *a, **k: None)


CASES = [
    ("M01", "close guard removed (ADR-0043)", m01_close_guard_removed, P.probe_closed_month_refuses_the_six_money_writes_and_leaves_other_months_alone),
    ("M01b", "close guard removed, Extended records (ADR-0178 #1)", m01_close_guard_removed, P.probe_closed_month_refuses_every_extended_record_and_spares_other_months),
    ("M01c", "close guard removed, offline item (ADR-0065)", m01_close_guard_removed, P.probe_an_offline_item_dated_in_a_month_closed_meanwhile_is_reported_and_not_created),
    ("M02", "season lock ignored (ADR-0069)", m02_season_lock_ignored, P.probe_a_closed_season_locks_that_cycle_only),
    ("M03", "a reopened month stays locked (FR-AUTH-22)", m03_reopen_does_not_unlock, P.probe_a_reopened_month_accepts_writes_again_and_a_request_is_not_enough),
    ("M04", "requester may approve own request, all approvals (ADR-0102, BMD-0017)", m04_requester_may_approve_own_request, P.probe_nobody_confirms_and_settles_the_same_sale_even_for_one_won),
    ("M04b", "same rule off, disposal and grade change (ADR-0056)", m04_requester_may_approve_own_request, P.probe_a_requester_cannot_approve_his_own_disposal_or_grade_change),
    ("M04c", "same rule off, reopen (ADR-0102)", m04_requester_may_approve_own_request, P.probe_a_reopen_needs_a_second_identity_and_a_sysadmin_approval_needs_a_reason),
    ("M05", "idempotent replay removed (ADR-0058/0157)", m05_idempotent_replay_removed, P.probe_a_replayed_key_returns_the_first_answer_and_creates_nothing_more),
    ("M06", "same key with another body no longer conflicts (ADR-0157)", m06_other_body_no_longer_conflicts, P.probe_the_same_key_with_another_body_is_a_conflict),
    ("M07", "a refused request keeps its key (ADR-0157 4xx not stored)", m07_refused_request_stays_stored, P.probe_a_refused_request_is_not_stored_so_the_corrected_one_reuses_the_key),
    ("M08", "FIELD_WORKER money-key filter removed (FR-AUTH-04, ADR-0041)", m08_field_worker_money_filter_removed, P.probe_a_field_worker_response_body_carries_no_money_key),
    ("M09", "other-farm scope check removed (ADR-0031 account scope)", m09_other_farm_scope_check_removed, P.probe_another_farm_and_no_token_are_refused_on_the_smoke_routes),
    ("M10", "offline duplicate key ignored (ADR-0018)", m10_offline_duplicate_key_ignored, P.probe_an_offline_batch_sent_twice_creates_one_set_of_rows),
    ("M11", "offline conflict not kept (ADR-0148)", m11_offline_conflict_not_kept, P.probe_an_offline_item_that_contradicts_the_server_is_kept_for_review_not_overwritten),
    ("M12", "partial settlement shown as confirmed (FR-PROFIT-07)", m12_partial_settlement_shown_as_confirmed, P.probe_a_partly_settled_cycle_is_never_shown_as_fully_confirmed),
    ("M13", "cancelled sales counted in aggregates (ADR-0057)", m13_cancelled_sales_counted_again, P.probe_a_cancelled_sale_leaves_every_profit_figure),
    ("M14", "retention sweep deletes young keys (ADR-0157 48 h)", m14_retention_sweep_deletes_unexpired_keys, P.probe_the_retention_sweep_removes_only_expired_keys),
    ("M15", "SYS_ADMIN reopen extra audit event dropped (ADR-0109)", m15_sysadmin_reopen_event_not_audited, P.probe_a_reopen_needs_a_second_identity_and_a_sysadmin_approval_needs_a_reason),
]


@pytest.mark.parametrize("mid,label,mutate,probe", CASES, ids=[c[0] for c in CASES])
def test_the_probe_detects_the_switched_off_rule(w5, mid, label, mutate, probe):
    probe(w5)  # green with the rule intact (a red plain probe is a defect of its own, not a detection)
    w5.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (w5.farm,))
    with pytest.MonkeyPatch.context() as mp:
        mutate(mp)
        with pytest.raises(AssertionError) as caught:
            probe(w5)
        tb = caught.traceback[-1]
        print(f"{mid} DETECTED {label} | at {tb.path.name}:{tb.lineno + 1} {str(caught.value).splitlines()[0][:110] if str(caught.value) else ''}")
