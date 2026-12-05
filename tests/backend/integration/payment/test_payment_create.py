"""POST /settlements/{id}/payments (FR-SETTLE-02, FR-SETTLE-06; ADR-0014, ADR-0054, ADR-0070, ADR-0176; API spec Core
v1.26 section 12).

The payment is recorded apart from the settlement (the settlement row is unchanged); a total above the settlement amount
is stored with a warning and an OVERPAYMENT_WARNING audit row (spec v1.3, TC-FR-SETTLE-06-18).

@trace FR-SETTLE-02, FR-SETTLE-06
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from confirm_tcmark import NOBODY, field_errors, tc
from pay_fixtures import DENIED, PAY, PAYERS


def _pays(rows, stid):
    return rows("SELECT * FROM payment_log WHERE settlement_log_id = %s ORDER BY created_at", (stid,))


def _audit(rows, pid, action):
    return rows("SELECT * FROM audit_log WHERE entity_type = 'payment_log' AND entity_id = %s AND action_type = %s",
                (pid, action))


# ---- happy ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", PAYERS)
@pytest.mark.parametrize("with_farm", [False, True])
@tc("TC-FR-SETTLE-02-01-IT", "TC-FR-SETTLE-06-10-IT")
def test_owner_and_account_manager_record_a_payment(tc, role, with_farm, st35, pay, rows, world):
    _, _, st = st35()
    r = pay(st["settlement_log_id"], role=role, farm_query=str(world["fid"]) if with_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    assert Decimal(str(j["paid_amount"])) == 100000 and j["paid_at"] == "2027-11-20"
    assert j["payment_method"] == "계좌이체" and j["settlement_log_id"] == st["settlement_log_id"]
    assert j["payment_log_id"] and j["updated_at"] and j["warnings"] == []
    assert Decimal(str(j["receivable_amount"])) == Decimal(3400000)
    assert len(_pays(rows, st["settlement_log_id"])) == 1


@tc("TC-FR-SETTLE-02-08-IT")
def test_the_payment_is_stored_apart_and_the_settlement_row_is_unchanged_and_many_payments_are_allowed(
    tc, st35, pay, rows
):
    _, _, st = st35()
    before = rows("SELECT * FROM settlement_log WHERE settlement_log_id = %s", (st["settlement_log_id"],))[0]
    r1 = pay(st["settlement_log_id"], body={"paid_amount": 1000000, "paid_at": "2027-11-20", "payment_method": "계좌"})
    r2 = pay(st["settlement_log_id"], body={"paid_amount": 1500000, "paid_at": "2027-11-25", "payment_method": "계좌"})
    assert r1.status_code == 201 and r2.status_code == 201
    assert len(_pays(rows, st["settlement_log_id"])) == 2
    after = rows("SELECT * FROM settlement_log WHERE settlement_log_id = %s", (st["settlement_log_id"],))[0]
    assert after == before
    assert Decimal(str(r2.json()["receivable_amount"])) == Decimal(1000000)


@pytest.mark.parametrize("value", ["2027-05-10T09:00:00+09:00", "2027-05-10T23:30:00+00:00", "2027-05-10"])
@tc("TC-FR-SETTLE-02-01-IT")
def test_paid_at_takes_a_date_or_an_iso_datetime_and_keeps_the_kst_date(tc, value, st35, pay, rows):
    _, _, st = st35()
    r = pay(st["settlement_log_id"], body={**PAY, "paid_at": value})
    assert r.status_code == 201, r.text
    expected = "2027-05-11" if value.startswith("2027-05-10T23:30") else "2027-05-10"
    assert r.json()["paid_at"] == expected
    assert str(_pays(rows, st["settlement_log_id"])[0]["paid_at"]) == expected


# ---- validation ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("missing", ["paid_amount", "paid_at", "payment_method"])
@tc("TC-FR-SETTLE-02-02-IT", "TC-FR-SETTLE-06-11-IT")
def test_each_required_field_missing_is_400(tc, missing, st35, pay, rows):
    _, _, st = st35()
    body = {k: v for k, v in PAY.items() if k != missing}
    r = pay(st["settlement_log_id"], body=body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert missing in field_errors(r)
    assert _pays(rows, st["settlement_log_id"]) == []


@pytest.mark.parametrize("patch,field", [
    ({"paid_amount": -1}, "paid_amount"), ({"paid_amount": 0}, "paid_amount"), ({"paid_amount": "abc"}, "paid_amount"),
    ({"paid_amount": None}, "paid_amount"), ({"paid_amount": True}, "paid_amount"),
    ({"paid_amount": [1]}, "paid_amount"), ({"paid_amount": {"a": 1}}, "paid_amount"),
    ({"paid_amount": "NaN"}, "paid_amount"), ({"paid_amount": "Infinity"}, "paid_amount"),
    ({"paid_amount": 1.005}, "paid_amount"), ({"paid_amount": 10**13}, "paid_amount"),
    ({"paid_at": "2027-13-40T99:00"}, "paid_at"), ({"paid_at": "2027-13-40"}, "paid_at"), ({"paid_at": ""}, "paid_at"),
    ({"paid_at": None}, "paid_at"), ({"paid_at": 20271120}, "paid_at"), ({"paid_at": "1999-01-01"}, "paid_at"),
    ({"payment_method": ""}, "payment_method"), ({"payment_method": "   "}, "payment_method"),
    ({"payment_method": None}, "payment_method"), ({"payment_method": 5}, "payment_method"),
    ({"payment_method": "x" * 101}, "payment_method"),
    ({"reason": ""}, "reason"), ({"reason": "x" * 501}, "reason"),
    ({"settlement_log_id": NOBODY}, "settlement_log_id"), ({"cancelled_at": "2027-01-01"}, "cancelled_at"),
])
@tc("TC-FR-SETTLE-02-02-IT", "TC-FR-SETTLE-06-11-IT")
def test_bad_values_and_server_owned_fields_are_400_and_store_nothing(tc, patch, field, st35, pay, rows):
    _, _, st = st35()
    r = pay(st["settlement_log_id"], body={**PAY, **patch})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in field_errors(r)
    assert _pays(rows, st["settlement_log_id"]) == []


@tc("TC-FR-SETTLE-02-02-IT")
def test_no_body_or_a_non_object_body_is_400(tc, st35, pay, rows):
    _, _, st = st35()
    assert pay(st["settlement_log_id"], body=None).status_code == 400
    assert pay(st["settlement_log_id"], body=[1]).status_code == 400
    assert _pays(rows, st["settlement_log_id"]) == []


# ---- audit ---------------------------------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-02-04-IT", "TC-FR-SETTLE-06-13-IT")
def test_the_payment_leaves_one_audit_row_with_actor_role_and_the_after_value(tc, st35, pay, rows, world):
    _, _, st = st35()
    r = pay(st["settlement_log_id"], role="ACCOUNT_MANAGER", body={**PAY, "reason": "계좌 입금 확인"})
    assert r.status_code == 201
    a = _audit(rows, r.json()["payment_log_id"], "CREATE")
    assert len(a) == 1
    assert a[0]["actor_role"] == "ACCOUNT_MANAGER" and a[0]["reason"] == "계좌 입금 확인"
    assert str(a[0]["performed_by"]) == str(world["users"]["ACCOUNT_MANAGER"]["app_user_id"])
    assert a[0]["before_value"] is None and Decimal(str(a[0]["after_value"]["paid_amount"])) == 100000
    assert _audit(rows, r.json()["payment_log_id"], "OVERPAYMENT_WARNING") == []


# ---- permissions ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", DENIED)
@tc("TC-FR-SETTLE-02-05-IT")
def test_roles_without_settlement_create_are_403_and_store_nothing(tc, role, st35, pay, rows):
    _, _, st = st35()
    r = pay(st["settlement_log_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _pays(rows, st["settlement_log_id"]) == []


@tc("TC-FR-SETTLE-02-05-IT")
def test_another_farm_a_stranger_a_wrong_farm_query_and_unknown_ids_are_refused(tc, st35, pay, rows, world):
    _, _, st = st35()
    sid = st["settlement_log_id"]
    assert pay(sid, headers=world["h_b"]).status_code == 403
    assert pay(sid, headers=world["h_lonely"]).status_code == 403
    assert pay(sid, farm_query=str(world["fid_b"])).status_code == 403
    assert pay(sid, farm_query="not-a-uuid").status_code == 400
    assert pay(NOBODY).status_code == 403  # an unknown id looks like another account's id (QA-D-036)
    assert pay("not-a-uuid").status_code == 404
    assert pay(sid, headers={}).status_code == 401
    assert _pays(rows, sid) == []


@tc("TC-FR-SETTLE-02-05-IT")
def test_a_field_worker_sending_money_gets_403_and_nothing_is_stored(tc, st35, pay, rows):
    _, _, st = st35()
    r = pay(st["settlement_log_id"], role="FIELD_WORKER")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert "paid_amount" not in r.text
    assert _pays(rows, st["settlement_log_id"]) == []


@tc("TC-FR-SETTLE-02-05-IT")
def test_a_prep_account_cannot_record_a_payment(tc, pay, mk_cycle, rf, world, mk_settlement, rows):
    c = mk_cycle(farm="PREP")
    s = rf.insert("sales_log", crop_cycle_id=c["crop_cycle_id"], sold_qty=10, unit_price_amount=100,
                  sales_amount=1000, approval_status="CONFIRMED", approved_by=world["users"]["FARM_OWNER"]["app_user_id"])
    st = mk_settlement(s["sales_log_id"], status="CONFIRMED")
    r = pay(st["settlement_log_id"], headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _pays(rows, st["settlement_log_id"]) == []


# ---- state, closing, duplicates, overpayment -----------------------------------------------------------------------

@pytest.mark.parametrize("status", ["PENDING", "CANCELLED"])
@tc("TC-FR-SETTLE-02-01-IT", "TC-FR-SETTLE-02-08-IT")
def test_only_a_confirmed_settlement_takes_payments(tc, status, confirmed_sale, mk_settlement, pay, rows):
    _, sale = confirmed_sale()
    st = mk_settlement(sale["sales_log_id"], status=status, amount=1000)
    r = pay(st["settlement_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _pays(rows, st["settlement_log_id"]) == []


@tc("TC-FR-SETTLE-02-01-IT")
def test_a_closed_month_of_paid_at_is_409_closed_period_with_reopen_guidance(tc, st35, pay, lock_month, rows):
    _, _, st = st35()
    lock_month("2027-12")
    r = pay(st["settlement_log_id"], body={**PAY, "paid_at": "2027-12-03"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert _pays(rows, st["settlement_log_id"]) == []
    assert pay(st["settlement_log_id"]).status_code == 201  # November is open


@tc("TC-FR-SETTLE-02-01-IT")
def test_the_closing_lock_follows_paid_at_not_the_sale_month(tc, st35, pay, lock_month, rows):
    _, _, st = st35()  # the sale is dated 2027-11-02
    lock_month("2027-11")
    assert pay(st["settlement_log_id"], body={**PAY, "paid_at": "2027-12-03"}).status_code == 201
    assert pay(st["settlement_log_id"], body={**PAY, "paid_at": "2027-11-30"}).status_code == 409


@tc("TC-FR-SETTLE-02-01-IT")
def test_a_season_closed_cycle_refuses_payments(tc, st35, pay, lock_season, rows):
    c, _, st = st35()
    lock_season(c)
    r = pay(st["settlement_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert _pays(rows, st["settlement_log_id"]) == []


@tc("TC-FR-SETTLE-02-03-IT", "TC-FR-SETTLE-06-12-IT")
def test_the_same_settlement_amount_date_and_method_within_ten_minutes_is_409_conflict(tc, st35, pay, rows):
    _, _, st = st35()
    assert pay(st["settlement_log_id"]).status_code == 201
    again = pay(st["settlement_log_id"])  # a new Idempotency-Key, the same payment
    assert again.status_code == 409 and again.json()["error_code"] == "CONFLICT"
    assert len(_pays(rows, st["settlement_log_id"])) == 1


@tc("TC-FR-SETTLE-02-03-IT")
def test_a_changed_amount_date_or_method_is_a_different_payment(tc, st35, pay, rows):
    _, _, st = st35()
    sid = st["settlement_log_id"]
    assert pay(sid).status_code == 201
    assert pay(sid, body={**PAY, "paid_amount": 100001}).status_code == 201
    assert pay(sid, body={**PAY, "paid_at": "2027-11-21"}).status_code == 201
    assert pay(sid, body={**PAY, "payment_method": "현금"}).status_code == 201
    assert len(_pays(rows, sid)) == 4


@tc("TC-FR-SETTLE-02-03-IT")
def test_a_cancelled_payment_does_not_block_the_same_payment_again(tc, st35, pay, cancel_pay, rows):
    _, _, st = st35()
    first = pay(st["settlement_log_id"])
    assert cancel_pay(first.json()["payment_log_id"]).status_code == 200
    assert pay(st["settlement_log_id"]).status_code == 201


@tc("TC-FR-SETTLE-02-03-IT")
def test_an_old_identical_payment_is_not_a_duplicate_after_ten_minutes(tc, st35, pay, mk_pay, rows):
    _, _, st = st35()
    old = mk_pay(st["settlement_log_id"], amount=100000, paid_at="2027-11-20", method="계좌이체")
    rows("UPDATE payment_log SET created_at = now() - interval '11 minutes' WHERE payment_log_id = %s",
         (old["payment_log_id"],))
    assert pay(st["settlement_log_id"]).status_code == 201


@tc("TC-FR-SETTLE-06-18-IT")
def test_a_total_above_the_settlement_amount_is_stored_with_a_warning_and_an_audit_row(tc, st35, pay, rows):
    _, _, st = st35()
    sid = st["settlement_log_id"]
    first = pay(sid, body={**PAY, "paid_amount": 3500000})
    assert first.status_code == 201 and first.json()["warnings"] == []
    assert Decimal(str(first.json()["receivable_amount"])) == 0
    second = pay(sid, body={**PAY, "paid_amount": 100000, "paid_at": "2027-11-21"})
    assert second.status_code == 201, second.text
    w = second.json()["warnings"]
    assert len(w) == 1 and w[0]["code"] == "PAYMENT_EXCEEDS_SETTLEMENT"
    assert Decimal(str(w[0]["detail"]["over_amount"])) == 100000
    assert len(_pays(rows, sid)) == 2
    a = _audit(rows, second.json()["payment_log_id"], "OVERPAYMENT_WARNING")
    assert len(a) == 1 and a[0]["actor_role"] == "FARM_OWNER"
    assert Decimal(str(a[0]["after_value"]["over_amount"])) == 100000
    assert _audit(rows, first.json()["payment_log_id"], "OVERPAYMENT_WARNING") == []


@tc("TC-FR-SETTLE-06-18-IT")
def test_a_cancelled_payment_does_not_count_toward_the_overpayment(tc, st35, pay, mk_pay, rows):
    _, _, st = st35()
    sid = st["settlement_log_id"]
    mk_pay(sid, amount=3500000, cancelled=True)
    r = pay(sid, body={**PAY, "paid_amount": 3500000})
    assert r.status_code == 201 and r.json()["warnings"] == []
