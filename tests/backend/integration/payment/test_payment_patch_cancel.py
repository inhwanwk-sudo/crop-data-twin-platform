"""PATCH /payments/{id} and POST /payments/{id}/cancel (FR-SETTLE-06; ADR-0054, ADR-0057, ADR-0059, ADR-0070, ADR-0176;
API spec Core v1.26 section 12).

A payment is corrected before the close with a reason, an audit row with before/after and the ``updated_at`` optimistic
lock; it is cancelled (pattern A/B, reason required) and then drops out of the receivable. The closing month is the
month of ``paid_at`` (old and new value for a correction).

@trace FR-SETTLE-06
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from confirm_tcmark import NOBODY, field_errors, tc
from pay_fixtures import PAY, PAYERS

DENY = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _row(rows, pid):
    return rows("SELECT * FROM payment_log WHERE payment_log_id = %s", (pid,))[0]


def _audit(rows, pid, action):
    return rows("SELECT * FROM audit_log WHERE entity_type = 'payment_log' AND entity_id = %s AND action_type = %s",
                (pid, action))


@pytest.fixture()
def made(st35, pay):
    def _m(**over):
        _, _, st = st35()
        r = pay(st["settlement_log_id"], body={**PAY, **over})
        assert r.status_code == 201, r.text
        return st, r.json()

    return _m


def body(p, **over):
    return {"expected_updated_at": p["updated_at"], "reason": "금액 정정", **over}


# ---- PATCH: happy / partial ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", PAYERS)
@tc("TC-FR-SETTLE-06-01-IT", "TC-FR-SETTLE-06-17-IT")
def test_a_payment_is_corrected_with_a_reason_and_the_audit_keeps_before_and_after(tc, role, made, patch_pay, rows):
    _st, p = made()
    r = patch_pay(p["payment_log_id"], body(p, paid_amount=90000, paid_at="2027-11-22", payment_method="현금"),
                  role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert Decimal(str(j["paid_amount"])) == 90000 and j["paid_at"] == "2027-11-22" and j["payment_method"] == "현금"
    assert j["updated_at"] != p["updated_at"]
    assert Decimal(str(j["receivable_amount"])) == Decimal(3410000)
    row = _row(rows, p["payment_log_id"])
    assert Decimal(row["paid_amount"]) == 90000 and str(row["paid_at"]) == "2027-11-22"
    a = _audit(rows, p["payment_log_id"], "UPDATE")
    assert len(a) == 1 and a[0]["reason"] == "금액 정정" and a[0]["actor_role"] == role
    assert Decimal(str(a[0]["before_value"]["paid_amount"])) == 100000
    assert Decimal(str(a[0]["after_value"]["paid_amount"])) == 90000


@tc("TC-FR-SETTLE-06-01-IT")
def test_a_partial_patch_changes_only_the_given_fields(tc, made, patch_pay, rows):
    _st, p = made()
    r = patch_pay(p["payment_log_id"], body(p, payment_method="현금"))
    assert r.status_code == 200
    row = _row(rows, p["payment_log_id"])
    assert row["payment_method"] == "현금" and Decimal(row["paid_amount"]) == 100000 and str(row["paid_at"]) == "2027-11-20"


@tc("TC-FR-SETTLE-06-01-IT")
def test_the_updated_at_alias_of_the_case_text_is_accepted(tc, made, patch_pay):
    _st, p = made()
    r = patch_pay(p["payment_log_id"], {"updated_at": p["updated_at"], "reason": "정정", "paid_amount": 99000})
    assert r.status_code == 200, r.text


@tc("TC-FR-SETTLE-06-01-IT")
def test_a_correction_that_changes_nothing_is_400(tc, made, patch_pay, rows):
    _st, p = made()
    r = patch_pay(p["payment_log_id"], body(p, paid_amount=100000))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert _audit(rows, p["payment_log_id"], "UPDATE") == []


# ---- PATCH: validation / audit / stale -----------------------------------------------------------------------------

@pytest.mark.parametrize("patch,field", [
    ({"paid_amount": -1}, "paid_amount"), ({"paid_amount": 0}, "paid_amount"), ({"paid_amount": "x"}, "paid_amount"),
    ({"paid_amount": None}, "paid_amount"), ({"paid_amount": True}, "paid_amount"), ({"paid_amount": 1.005}, "paid_amount"),
    ({"paid_at": "2027-13-40T99:00"}, "paid_at"), ({"paid_at": None}, "paid_at"), ({"paid_at": ""}, "paid_at"),
    ({"payment_method": ""}, "payment_method"), ({"payment_method": None}, "payment_method"),
    ({"settlement_log_id": NOBODY}, "settlement_log_id"), ({"cancelled_at": "2027-01-01"}, "cancelled_at"),
])
@tc("TC-FR-SETTLE-06-02-IT")
def test_bad_values_null_and_server_owned_fields_are_400_and_change_nothing(tc, patch, field, made, patch_pay, rows):
    _st, p = made()
    r = patch_pay(p["payment_log_id"], body(p, paid_amount=90000) | patch)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in field_errors(r)
    assert Decimal(_row(rows, p["payment_log_id"])["paid_amount"]) == 100000
    assert _audit(rows, p["payment_log_id"], "UPDATE") == []


@tc("TC-FR-SETTLE-06-02-IT", "TC-FR-SETTLE-06-05-IT", "TC-FR-SETTLE-06-17-IT")
@pytest.mark.parametrize("bad", [{"reason": "__omit__"}, {"reason": ""}, {"reason": "   "}, {"reason": None},
                                 {"reason": "x" * 501}, {"expected_updated_at": "__omit__"},
                                 {"expected_updated_at": "yesterday"}, {"expected_updated_at": None}])
def test_reason_and_the_lock_value_are_required(tc, bad, made, patch_pay, rows):
    _st, p = made()
    b = body(p, paid_amount=90000)
    for k, v in bad.items():
        if v == "__omit__":
            b.pop(k)
        else:
            b[k] = v
    r = patch_pay(p["payment_log_id"], b)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field_errors(r) & set(bad)
    assert Decimal(_row(rows, p["payment_log_id"])["paid_amount"]) == 100000
    assert _audit(rows, p["payment_log_id"], "UPDATE") == []


@tc("TC-FR-SETTLE-06-02-IT")
def test_no_body_and_no_changed_field_are_400(tc, made, patch_pay):
    _st, p = made()
    assert patch_pay(p["payment_log_id"], None).status_code == 400
    assert patch_pay(p["payment_log_id"], body(p)).status_code == 400


@tc("TC-FR-SETTLE-06-04-IT", "TC-FR-SETTLE-06-17-IT")
def test_a_stale_updated_at_is_409_concurrent_update_and_changes_nothing(tc, made, patch_pay, rows):
    _st, p = made()
    assert patch_pay(p["payment_log_id"], body(p, paid_amount=90000)).status_code == 200  # someone else was first
    r = patch_pay(p["payment_log_id"], body(p, paid_amount=80000))  # still holds the old updated_at
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE"
    assert Decimal(_row(rows, p["payment_log_id"])["paid_amount"]) == 90000
    assert len(_audit(rows, p["payment_log_id"], "UPDATE")) == 1


@tc("TC-FR-SETTLE-06-04-IT")
def test_the_updated_at_moves_after_a_cancel_too(tc, made, patch_pay, cancel_pay):
    _st, p = made()
    assert cancel_pay(p["payment_log_id"]).status_code == 200
    r = patch_pay(p["payment_log_id"], body(p, paid_amount=90000))
    assert r.status_code in (409,)  # stale lock or a cancelled payment: never a change


@tc("TC-FR-SETTLE-06-17-IT")
def test_a_cancelled_payment_cannot_be_corrected(tc, made, patch_pay, cancel_pay, get_st, rows):
    _st, p = made()
    c = cancel_pay(p["payment_log_id"])
    assert c.status_code == 200
    r = patch_pay(p["payment_log_id"], {"expected_updated_at": c.json()["updated_at"], "reason": "정정",
                                         "paid_amount": 90000})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert Decimal(_row(rows, p["payment_log_id"])["paid_amount"]) == 100000


# ---- PATCH: closing, overpayment, permissions ----------------------------------------------------------------------

@tc("TC-FR-SETTLE-06-17-IT")
def test_a_closed_month_of_the_old_or_the_new_paid_at_is_409_closed_period(tc, made, patch_pay, lock_month, rows):
    _st, p = made()
    lock_month("2027-12")
    r = patch_pay(p["payment_log_id"], body(p, paid_at="2027-12-05"))  # moving into a closed month
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert str(_row(rows, p["payment_log_id"])["paid_at"]) == "2027-11-20"
    lock_month("2027-11")
    r2 = patch_pay(p["payment_log_id"], body(p, paid_amount=90000))  # the payment itself sits in a closed month
    assert r2.status_code == 409 and r2.json()["error_code"] == "CLOSED_PERIOD"
    assert Decimal(_row(rows, p["payment_log_id"])["paid_amount"]) == 100000


@tc("TC-FR-SETTLE-06-17-IT")
def test_a_season_closed_cycle_refuses_the_correction_and_the_cancel(tc, st35, pay, patch_pay, cancel_pay, lock_season):
    c, _, st = st35()
    p = pay(st["settlement_log_id"]).json()
    lock_season(c)
    assert patch_pay(p["payment_log_id"], body(p, paid_amount=90000)).status_code == 409
    r = cancel_pay(p["payment_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"


@tc("TC-FR-SETTLE-06-01-IT", "TC-FR-SETTLE-06-18-IT")
def test_a_correction_that_pushes_the_total_over_the_settlement_amount_warns_and_audits(tc, made, patch_pay, rows):
    _st, p = made(paid_amount=3500000)
    r = patch_pay(p["payment_log_id"], body(p, paid_amount=3600000))
    assert r.status_code == 200, r.text
    w = r.json()["warnings"]
    assert len(w) == 1 and w[0]["code"] == "PAYMENT_EXCEEDS_SETTLEMENT"
    assert Decimal(str(w[0]["detail"]["over_amount"])) == 100000
    assert len(_audit(rows, p["payment_log_id"], "OVERPAYMENT_WARNING")) == 1


@pytest.mark.parametrize("role", DENY)
@tc("TC-FR-SETTLE-06-14-IT")
def test_patch_by_roles_without_settlement_create_is_403(tc, role, made, patch_pay, rows):
    _st, p = made()
    r = patch_pay(p["payment_log_id"], body(p, paid_amount=90000), role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert "paid_amount" not in r.text
    assert Decimal(_row(rows, p["payment_log_id"])["paid_amount"]) == 100000


@tc("TC-FR-SETTLE-06-14-IT")
def test_patch_by_another_farm_unknown_and_malformed_ids(tc, made, patch_pay, world):
    _st, p = made()
    b = body(p, paid_amount=90000)
    assert patch_pay(p["payment_log_id"], b, headers=world["h_b"]).status_code == 403
    assert patch_pay(p["payment_log_id"], b, headers=world["h_lonely"]).status_code == 403
    assert patch_pay(p["payment_log_id"], b, farm_query=str(world["fid_b"])).status_code == 403
    assert patch_pay(NOBODY, b).status_code == 403
    assert patch_pay("not-a-uuid", b).status_code == 404
    assert patch_pay(p["payment_log_id"], b, headers={}).status_code == 401


# ---- cancel --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", PAYERS)
@tc("TC-FR-SETTLE-06-06-IT", "TC-FR-SETTLE-06-19-IT")
def test_a_payment_is_cancelled_with_a_reason_and_the_receivable_is_recomputed(tc, role, st35, pay, cancel_pay,
                                                                                get_st, rows):
    _, _, st = st35()
    sid = st["settlement_log_id"]
    p1 = pay(sid, body={**PAY, "paid_amount": 1000000}).json()
    p2 = pay(sid, body={**PAY, "paid_amount": 1500000, "paid_at": "2027-11-21"}).json()
    r = cancel_pay(p2["payment_log_id"], role=role, body={"reason": "오입금"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["cancelled_at"] and j["cancel_reason"] == "오입금" and Decimal(str(j["receivable_amount"])) == Decimal(2500000)
    row = _row(rows, p2["payment_log_id"])
    assert row["cancelled_at"] is not None and row["cancel_reason"] == "오입금"
    assert str(row["cancelled_by"]) and _row(rows, p1["payment_log_id"])["cancelled_at"] is None
    g = get_st(sid).json()
    assert Decimal(str(g["receivable_amount"])) == Decimal(2500000) and Decimal(str(g["paid_total"])) == 1000000


@pytest.mark.parametrize("bad", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5},
                                 {"reason": "x" * 501}, {"reason": "ok", "cancelled_at": "2027-01-01"}])
@tc("TC-FR-SETTLE-06-07-IT", "TC-FR-SETTLE-06-09-IT")
def test_cancel_with_a_missing_or_bad_reason_is_400_and_nothing_changes(tc, bad, made, cancel_pay, rows):
    _st, p = made()
    r = cancel_pay(p["payment_log_id"], body=bad)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert _row(rows, p["payment_log_id"])["cancelled_at"] is None
    assert _audit(rows, p["payment_log_id"], "CANCEL") == []


@tc("TC-FR-SETTLE-06-07-IT")
def test_cancel_without_a_body_is_400(tc, made, cancel_pay):
    _st, p = made()
    assert cancel_pay(p["payment_log_id"], body=None).status_code == 400


@tc("TC-FR-SETTLE-06-08-IT")
def test_cancelling_twice_is_409_invalid_state_transition_and_the_aggregate_is_unchanged(tc, made, cancel_pay, rows):
    _st, p = made()
    assert cancel_pay(p["payment_log_id"]).status_code == 200
    first = _row(rows, p["payment_log_id"])
    again = cancel_pay(p["payment_log_id"], body={"reason": "또"})
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _row(rows, p["payment_log_id"]) == first
    assert len(_audit(rows, p["payment_log_id"], "CANCEL")) == 1


@tc("TC-FR-SETTLE-06-09-IT")
def test_cancel_leaves_one_audit_row_with_reason_role_and_before_after(tc, made, cancel_pay, rows, world):
    _st, p = made()
    assert cancel_pay(p["payment_log_id"], role="ACCOUNT_MANAGER", body={"reason": "중복 입금"}).status_code == 200
    a = _audit(rows, p["payment_log_id"], "CANCEL")
    assert len(a) == 1 and a[0]["reason"] == "중복 입금" and a[0]["actor_role"] == "ACCOUNT_MANAGER"
    assert str(a[0]["performed_by"]) == str(world["users"]["ACCOUNT_MANAGER"]["app_user_id"])
    assert a[0]["before_value"]["cancelled_at"] is None and a[0]["after_value"]["cancelled_at"] is not None


@tc("TC-FR-SETTLE-06-06-IT", "TC-FR-SETTLE-06-19-IT")
def test_after_every_payment_is_cancelled_the_settlement_can_be_cancelled(tc, made, cancel_pay, cancel_settlement):
    st, p = made()
    assert cancel_settlement(st["settlement_log_id"]).status_code == 409  # a live payment blocks it
    assert cancel_pay(p["payment_log_id"]).status_code == 200
    assert cancel_settlement(st["settlement_log_id"]).status_code == 200


@tc("TC-FR-SETTLE-06-19-IT")
def test_a_cancelled_payment_leaves_the_receivable_and_the_totals(tc, made, cancel_pay, engine):
    from app.modules import payment

    st, p = made()
    with engine.connect() as conn:
        assert payment.receivable_amount(conn, st["settlement_log_id"]) == Decimal(3400000)
    assert cancel_pay(p["payment_log_id"]).status_code == 200
    with engine.connect() as conn:
        assert payment.receivable_amount(conn, st["settlement_log_id"]) == Decimal(3500000)
        assert payment.list_payments_of_settlement(conn, st["settlement_log_id"]) == []


@tc("TC-FR-SETTLE-06-06-IT")
def test_cancel_in_a_closed_month_of_paid_at_is_409_closed_period(tc, made, cancel_pay, lock_month, rows):
    _st, p = made()
    lock_month("2027-11")
    r = cancel_pay(p["payment_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert _row(rows, p["payment_log_id"])["cancelled_at"] is None


@pytest.mark.parametrize("role", DENY)
@tc("TC-FR-SETTLE-06-06-IT", "TC-FR-SETTLE-06-14-IT")
def test_cancel_by_roles_without_settlement_create_is_403(tc, role, made, cancel_pay, rows):
    _st, p = made()
    r = cancel_pay(p["payment_log_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _row(rows, p["payment_log_id"])["cancelled_at"] is None


@tc("TC-FR-SETTLE-06-06-IT")
def test_cancel_by_another_farm_unknown_ids_prep_accounts_and_no_token(tc, made, cancel_pay, world, rf, mk_cycle,
                                                                       mk_settlement, mk_pay):
    _st, p = made()
    assert cancel_pay(p["payment_log_id"], headers=world["h_b"]).status_code == 403
    assert cancel_pay(p["payment_log_id"], headers=world["h_lonely"]).status_code == 403
    assert cancel_pay(p["payment_log_id"], farm_query=str(world["fid_b"])).status_code == 403
    assert cancel_pay(NOBODY).status_code == 403
    assert cancel_pay("not-a-uuid").status_code == 404
    assert cancel_pay(p["payment_log_id"], headers={}).status_code == 401
    c = mk_cycle(farm="PREP")
    s = rf.insert("sales_log", crop_cycle_id=c["crop_cycle_id"], sold_qty=10, unit_price_amount=100,
                  sales_amount=1000, approval_status="CONFIRMED", approved_by=world["users"]["FARM_OWNER"]["app_user_id"])
    pst = mk_settlement(s["sales_log_id"], status="CONFIRMED")
    pp = mk_pay(pst["settlement_log_id"], amount=100)
    r = cancel_pay(pp["payment_log_id"], headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
