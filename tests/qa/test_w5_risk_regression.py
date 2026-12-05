"""W5 risk-based regression, five axes (WO-503, qa): close, separated approval, idempotency, offline, permission, over the whole code (Core + Extended).
Real app + throwaway ``test_<hex>`` schema (PD-21; farm_db ``public`` is never read or written). No TC-ID is claimed (supporting evidence, like the
gate files); the probes live in ``w5_probes.py`` so ``test_w5_mutation.py`` can prove each one detects its rule being switched off.
The cross combinations W1~W4 did not have: Extended x close (6 records), lot-allocated sale x idempotency, disposal x separated approval, offline x closed month.
"""
from __future__ import annotations

import pytest
import w5_probes as P
from fastapi.testclient import TestClient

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


# ---- close ---------------------------------------------------------------------------------------------------------------
def test_close_six_money_writes_are_409_and_another_month_is_untouched(w5):
    P.probe_closed_month_refuses_the_six_money_writes_and_leaves_other_months_alone(w5)


def test_close_every_extended_record_is_409_and_another_month_is_untouched(w5):
    P.probe_closed_month_refuses_every_extended_record_and_spares_other_months(w5)


def test_close_a_closed_season_locks_that_cycle_only(w5):
    P.probe_a_closed_season_locks_that_cycle_only(w5)


def test_close_a_reopened_month_accepts_writes_again_but_a_request_alone_does_not(w5):
    P.probe_a_reopened_month_accepts_writes_again_and_a_request_is_not_enough(w5)


def test_close_the_closed_answer_is_stored_and_a_new_key_passes_after_the_reopen(w5):
    P.probe_the_closed_answer_is_stored_and_a_new_key_passes_after_the_reopen(w5)


# ---- separated approval --------------------------------------------------------------------------------------------------
def test_sod_nobody_confirms_and_settles_the_same_sale(w5):
    P.probe_nobody_confirms_and_settles_the_same_sale_even_for_one_won(w5)


def test_sod_requester_cannot_approve_own_disposal_or_grade_change(w5):
    P.probe_a_requester_cannot_approve_his_own_disposal_or_grade_change(w5)


def test_sod_reopen_needs_a_second_identity_and_sysadmin_needs_a_reason(w5):
    P.probe_a_reopen_needs_a_second_identity_and_a_sysadmin_approval_needs_a_reason(w5)


def test_sod_cancelling_a_confirmed_sale_is_the_owners_alone(w5):
    P.probe_cancelling_a_confirmed_sale_is_the_owners_alone(w5)


# ---- idempotency ---------------------------------------------------------------------------------------------------------
def test_idem_replayed_key_returns_the_first_answer_and_creates_nothing_more(w5):
    P.probe_a_replayed_key_returns_the_first_answer_and_creates_nothing_more(w5)


def test_idem_same_key_other_body_is_a_conflict(w5):
    P.probe_the_same_key_with_another_body_is_a_conflict(w5)


def test_idem_a_refused_request_is_not_stored(w5):
    P.probe_a_refused_request_is_not_stored_so_the_corrected_one_reuses_the_key(w5)


def test_idem_new_key_retry_on_a_lot_sale_never_double_processes(w5):
    P.probe_a_new_key_retry_never_double_processes_a_lot_sale_confirmation_or_settlement(w5)


def test_idem_retention_sweep_removes_only_expired_keys(w5):
    P.probe_the_retention_sweep_removes_only_expired_keys(w5)


# ---- offline -------------------------------------------------------------------------------------------------------------
def test_offline_batch_sent_twice_creates_one_set_of_rows(w5):
    P.probe_an_offline_batch_sent_twice_creates_one_set_of_rows(w5)


def test_offline_contradiction_is_kept_for_review_not_overwritten(w5):
    P.probe_an_offline_item_that_contradicts_the_server_is_kept_for_review_not_overwritten(w5)


def test_offline_item_in_a_month_closed_meanwhile_is_reported_not_created(w5):
    P.probe_an_offline_item_dated_in_a_month_closed_meanwhile_is_reported_and_not_created(w5)


# ---- permission ----------------------------------------------------------------------------------------------------------
def test_perm_other_farm_403_and_no_token_401_on_the_smoke_routes(w5):
    P.probe_another_farm_and_no_token_are_refused_on_the_smoke_routes(w5)


def test_perm_field_worker_body_has_no_money_key(w5):
    P.probe_a_field_worker_response_body_carries_no_money_key(w5)


# ---- profit state --------------------------------------------------------------------------------------------------------
def test_profit_partly_settled_is_never_fully_confirmed(w5):
    P.probe_a_partly_settled_cycle_is_never_shown_as_fully_confirmed(w5)


def test_profit_cancelled_sale_leaves_every_figure(w5):
    P.probe_a_cancelled_sale_leaves_every_profit_figure(w5)
