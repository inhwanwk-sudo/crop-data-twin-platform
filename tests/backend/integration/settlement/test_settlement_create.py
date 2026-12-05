"""POST /sales-logs/{id}/settlement: second step of the separated approval (FR-SETTLE-01, FR-SETTLE-04; BMD-0017,
ADR-0014, ADR-0054, ADR-0058, ADR-0059, ADR-0073, ADR-0099, ADR-0176; API spec Core v1.26 section 12).

@trace FR-SETTLE-01, FR-SETTLE-04
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from confirm_tcmark import NOBODY, field_errors, tc

MONEY_KEYS = {"unit_price_amount", "sales_amount", "paid_amount", "net_profit_amount", "profit_rate_pct",
              "settlement_amount", "commission_amount", "transport_cost_amount", "other_deduction_amount"}
CONFIRMER = {"FARM_OWNER": "SALES_MANAGER", "SALES_MANAGER": "FARM_OWNER", "ACCOUNT_MANAGER": "FARM_OWNER"}
GOOD = {"commission_amount": 1, "transport_cost_amount": 1, "other_deduction_amount": 1}


def _settlements(rows, sid):
    return rows("SELECT * FROM settlement_log WHERE sales_log_id = %s ORDER BY created_at", (sid,))


def _audit(rows, stid, action="CONFIRM"):
    return rows("SELECT * FROM audit_log WHERE entity_type = 'settlement_log' AND entity_id = %s AND action_type = %s",
                (stid, action))


# ---- happy -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", ["FARM_OWNER", "SALES_MANAGER", "ACCOUNT_MANAGER"])
@pytest.mark.parametrize("with_farm", [False, True])
@tc("TC-FR-SETTLE-01-02-IT", "TC-FR-SETTLE-04-01-IT")
def test_settle_by_permitted_roles(tc, role, with_farm, confirmed_sale, settle, world, rows):
    _, sale = confirmed_sale(confirmer=CONFIRMER[role])
    r = settle(sale["sales_log_id"], role=role, farm_query=str(world["fid"]) if with_farm else None,
               body={"commission_amount": 100000, "transport_cost_amount": 100000, "other_deduction_amount": 100000,
                     "settlement_amount": 100000})
    assert r.status_code == 201, r.text
    body = r.json()
    uid = str(world["users"][role]["app_user_id"])
    assert body["approval_status"] == "CONFIRMED" and body["approved_by"] == uid
    assert body["sales_log_id"] == sale["sales_log_id"]
    rowset = _settlements(rows, sale["sales_log_id"])
    assert len(rowset) == 1 and rowset[0]["approval_status"] == "CONFIRMED" and str(rowset[0]["approved_by"]) == uid
    audit = _audit(rows, rowset[0]["settlement_log_id"])
    assert len(audit) == 1 and str(audit[0]["performed_by"]) == uid and audit[0]["actor_role"] == role
    assert audit[0]["before_value"] is None and audit[0]["after_value"]["approval_status"] == "CONFIRMED"


@tc("TC-FR-SETTLE-01-08-IT")
def test_the_server_computes_the_settlement_amount_and_ignores_the_one_in_the_body(
    tc, confirmed_sale, settle, rows
):
    _, sale = confirmed_sale(confirmer="FARM_OWNER")  # 1000 x 2500 = 2,500,000
    r = settle(sale["sales_log_id"], role="ACCOUNT_MANAGER",
               body={"commission_amount": 400000, "transport_cost_amount": 100000, "other_deduction_amount": 0,
                     "settlement_amount": 999999999})
    assert r.status_code == 201, r.text
    body = r.json()
    assert Decimal(str(body["settlement_amount"])) == Decimal(2000000)
    assert Decimal(str(body["calculation"]["sales_amount"])) == Decimal(2500000)
    assert Decimal(str(body["calculation"]["deduction_total"])) == Decimal(500000)
    row = _settlements(rows, sale["sales_log_id"])[0]
    assert row["settlement_amount"] == Decimal(2000000) and row["commission_amount"] == Decimal(400000)


@tc("TC-FR-SETTLE-01-08-IT")
def test_zero_deductions_settle_the_full_sale_amount(tc, confirmed_sale, settle):
    _, sale = confirmed_sale()
    r = settle(sale["sales_log_id"], body={"commission_amount": 0, "transport_cost_amount": 0,
                                           "other_deduction_amount": 0})
    assert r.status_code == 201 and Decimal(str(r.json()["settlement_amount"])) == Decimal(2500000)


@tc("TC-FR-SETTLE-01-08-IT")
def test_two_decimal_places_are_kept_and_a_third_one_is_400(tc, confirmed_sale, settle, rows):
    _, sale = confirmed_sale(qty=3, price=100)  # 300
    bad = settle(sale["sales_log_id"], body={"commission_amount": "0.005", "transport_cost_amount": 0,
                                             "other_deduction_amount": 0})
    assert bad.status_code == 400 and "commission_amount" in field_errors(bad)
    assert _settlements(rows, sale["sales_log_id"]) == []
    ok = settle(sale["sales_log_id"], body={"commission_amount": "0.25", "transport_cost_amount": 0,
                                            "other_deduction_amount": 0})
    assert ok.status_code == 201 and Decimal(str(ok.json()["settlement_amount"])) == Decimal("299.75")


@tc("TC-FR-SETTLE-01-08-IT")
def test_deductions_above_the_sale_amount_are_422_and_nothing_is_saved(tc, confirmed_sale, settle, rows):
    _, sale = confirmed_sale(qty=10, price=100)  # 1000
    r = settle(sale["sales_log_id"], body={"commission_amount": 600, "transport_cost_amount": 300,
                                           "other_deduction_amount": 200})
    assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE"
    assert field_errors(r) & {"commission_amount", "transport_cost_amount", "other_deduction_amount"}
    assert _settlements(rows, sale["sales_log_id"]) == []
    exact = settle(sale["sales_log_id"], body={"commission_amount": 600, "transport_cost_amount": 300,
                                               "other_deduction_amount": 100})
    assert exact.status_code == 201 and Decimal(str(exact.json()["settlement_amount"])) == 0


# ---- validation --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("missing", ["commission_amount", "transport_cost_amount", "other_deduction_amount"])
@tc("TC-FR-SETTLE-01-03-IT", "TC-FR-SETTLE-04-02-IT")
def test_a_missing_required_amount_is_400(tc, missing, confirmed_sale, settle, rows):
    _, sale = confirmed_sale()
    body = dict(GOOD)
    del body[missing]
    r = settle(sale["sales_log_id"], body=body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert missing in field_errors(r)
    assert _settlements(rows, sale["sales_log_id"]) == []


@pytest.mark.parametrize("field", ["commission_amount", "transport_cost_amount", "other_deduction_amount"])
@pytest.mark.parametrize("bad", [-1, "abc", None, True, [], {}, "1e999", "NaN", 10**40])
@tc("TC-FR-SETTLE-01-03-IT", "TC-FR-SETTLE-04-02-IT")
def test_bad_amounts_are_400_and_change_nothing(tc, field, bad, confirmed_sale, settle, rows):
    _, sale = confirmed_sale()
    r = settle(sale["sales_log_id"], body={**GOOD, field: bad})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in field_errors(r)
    assert _settlements(rows, sale["sales_log_id"]) == []


@tc("TC-FR-SETTLE-01-03-IT", "TC-FR-SETTLE-04-02-IT")
def test_no_body_a_non_object_and_unknown_or_server_owned_fields_are_400(tc, confirmed_sale, settle, rows):
    _, sale = confirmed_sale()
    sid = sale["sales_log_id"]
    assert settle(sid, body=None).status_code == 400
    assert settle(sid, body=[1, 2]).status_code == 400
    for extra in ({"approval_status": "CONFIRMED"}, {"approved_by": str(uuid.uuid4())}, {"sales_log_id": NOBODY},
                  {"evidence": "x"}):
        r = settle(sid, body={**GOOD, **extra})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert _settlements(rows, sid) == []


@tc("TC-FR-SETTLE-01-03-IT", "TC-FR-SETTLE-04-02-IT")
def test_a_non_numeric_settlement_amount_is_400(tc, confirmed_sale, settle):
    _, sale = confirmed_sale()
    r = settle(sale["sales_log_id"], body={**GOOD, "settlement_amount": "abc"})
    assert r.status_code == 400 and "settlement_amount" in field_errors(r)


# ---- state -------------------------------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-01-09-IT")
def test_a_pending_sale_cannot_be_settled_and_is_not_confirmed_by_the_call(tc, stocked, mk_sale, settle, rows):
    c = stocked()
    s = mk_sale(c)
    r = settle(s["sales_log_id"], role="FARM_OWNER")
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _settlements(rows, s["sales_log_id"]) == []
    sale = rows("SELECT approval_status, approved_by FROM sales_log WHERE sales_log_id = %s", (s["sales_log_id"],))[0]
    assert sale["approval_status"] == "PENDING" and sale["approved_by"] is None


@tc("TC-FR-SETTLE-01-09-IT")
def test_a_cancelled_sale_cannot_be_settled(tc, stocked, mk_sale, cancel_sale, settle, rows):
    c = stocked()
    s = mk_sale(c)
    assert cancel_sale(s["sales_log_id"]).status_code == 200
    r = settle(s["sales_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _settlements(rows, s["sales_log_id"]) == []


@pytest.mark.parametrize("status", ["PLANNED", "CLOSED", "CANCELLED", "FAILED"])
@tc("TC-FR-SETTLE-01-09-IT")
def test_a_cycle_that_no_longer_sells_is_409(tc, status, confirmed_sale, settle, rows):
    c, sale = confirmed_sale()
    rows("UPDATE crop_cycle SET status = %s WHERE crop_cycle_id = %s", (status, c["crop_cycle_id"]))
    r = settle(sale["sales_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _settlements(rows, sale["sales_log_id"]) == []


@pytest.mark.parametrize("status", ["IN_PROGRESS", "HARVESTED", "SETTLED"])
@tc("TC-FR-SETTLE-01-02-IT")
def test_a_selling_cycle_settles(tc, status, confirmed_sale, settle, rows):
    c, sale = confirmed_sale()
    rows("UPDATE crop_cycle SET status = %s WHERE crop_cycle_id = %s", (status, c["crop_cycle_id"]))
    assert settle(sale["sales_log_id"]).status_code == 201


@tc("TC-FR-SETTLE-01-09-IT")
def test_one_live_settlement_per_sale(tc, confirmed_sale, settle, rows):
    _, sale = confirmed_sale()
    assert settle(sale["sales_log_id"]).status_code == 201
    again = settle(sale["sales_log_id"], role="ACCOUNT_MANAGER")
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert len(_settlements(rows, sale["sales_log_id"])) == 1


# ---- separated approval (BMD-0017) ---------------------------------------------------------------------------------

@pytest.mark.parametrize("confirmer", ["FARM_OWNER", "SALES_MANAGER"])
@tc("TC-FR-SETTLE-01-10-IT")
def test_the_sale_confirmer_cannot_settle_the_same_sale(tc, confirmer, confirmed_sale, settle, rows):
    _, sale = confirmed_sale(confirmer=confirmer)
    r = settle(sale["sales_log_id"], role=confirmer)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _settlements(rows, sale["sales_log_id"]) == []


@pytest.mark.parametrize("price", [1, 2500, 1_000_000])
@tc("TC-FR-SETTLE-04-08-IT")
def test_no_amount_exempts_the_separation(tc, price, confirmed_sale, settle, rows):
    """1,000 won and large sales alike: the same person on both steps is refused at the settlement step."""
    _, sale = confirmed_sale(confirmer="FARM_OWNER", qty=1000, price=price)
    r = settle(sale["sales_log_id"], role="FARM_OWNER", body={**GOOD, "commission_amount": 0,
                                                              "transport_cost_amount": 0, "other_deduction_amount": 0})
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _settlements(rows, sale["sales_log_id"]) == []
    ok = settle(sale["sales_log_id"], role="ACCOUNT_MANAGER", body={**GOOD, "commission_amount": 0,
                                                                    "transport_cost_amount": 0,
                                                                    "other_deduction_amount": 0})
    assert ok.status_code == 201


@tc("TC-FR-SETTLE-04-08-IT")
def test_one_person_holding_two_roles_cannot_clear_both_sides(
    tc, stocked, mk_sale, client, dual_headers, settle, rows
):
    """The same identity holds SALES_MANAGER and ACCOUNT_MANAGER: confirming as one and settling as the other fails."""
    c = stocked()
    s = mk_sale(c, role="FARM_MANAGER", sold_qty=1000)
    h = dict(dual_headers)
    h["Idempotency-Key"] = "dual-" + uuid.uuid4().hex
    assert client.post(f"/api/v1/sales-logs/{s['sales_log_id']}/confirm", headers=h).status_code == 200
    r = settle(s["sales_log_id"], headers=dual_headers)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _settlements(rows, s["sales_log_id"]) == []
    assert settle(s["sales_log_id"], role="ACCOUNT_MANAGER").status_code == 201


@tc("TC-FR-SETTLE-04-07-IT")
def test_confirmation_and_settlement_are_two_steps_with_their_own_audit_and_approver(
    tc, stocked, mk_sale, confirm, settle, rows
):
    c = stocked()
    s = mk_sale(c, role="FARM_MANAGER", sold_qty=1000)
    sid = s["sales_log_id"]
    assert settle(sid, role="ACCOUNT_MANAGER").status_code == 409  # settling does not confirm the sale
    assert confirm(sid, role="SALES_MANAGER").status_code == 200  # confirming does not settle
    assert _settlements(rows, sid) == []
    r = settle(sid, role="ACCOUNT_MANAGER")
    assert r.status_code == 201
    sale_audit = rows("SELECT * FROM audit_log WHERE entity_type = 'sales_log' AND entity_id = %s "
                      "AND action_type = 'CONFIRM'", (sid,))
    settle_audit = _audit(rows, r.json()["settlement_log_id"])
    assert len(sale_audit) == 1 and len(settle_audit) == 1
    assert sale_audit[0]["performed_by"] != settle_audit[0]["performed_by"]
    sale_row = rows("SELECT approved_by FROM sales_log WHERE sales_log_id = %s", (sid,))[0]
    st_row = _settlements(rows, sid)[0]
    assert sale_row["approved_by"] != st_row["approved_by"]


# ---- permission intersection ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", ["FARM_MANAGER", "FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"])
@tc("TC-FR-SETTLE-04-04-IT")
def test_roles_without_settlement_confirm_get_403_and_nothing_changes(tc, role, confirmed_sale, settle, rows):
    _, sale = confirmed_sale()
    r = settle(sale["sales_log_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _settlements(rows, sale["sales_log_id"]) == []


@pytest.mark.parametrize("who", ["h_b", "h_lonely"])
@tc("TC-FR-SETTLE-04-04-IT")
def test_other_farms_and_users_without_membership_get_403(tc, who, confirmed_sale, settle, world, rows):
    _, sale = confirmed_sale()
    assert settle(sale["sales_log_id"], headers=world[who]).status_code == 403
    assert _settlements(rows, sale["sales_log_id"]) == []


@tc("TC-FR-SETTLE-04-04-IT")
def test_the_farm_query_of_another_account_is_403_and_a_bad_one_is_400(tc, confirmed_sale, settle, world):
    _, sale = confirmed_sale()
    assert settle(sale["sales_log_id"], farm_query=str(world["fid_b"])).status_code == 403
    assert settle(sale["sales_log_id"], farm_query="not-a-uuid").status_code == 400


@tc("TC-FR-SETTLE-04-04-IT")
def test_unknown_id_is_403_a_malformed_id_is_404_and_no_token_is_401(tc, settle, client):
    assert settle(NOBODY).status_code == 403
    assert settle("abc").status_code == 404
    r = client.post(f"/api/v1/sales-logs/{NOBODY}/settlement", headers={"Idempotency-Key": "x-1"})
    assert r.status_code == 401


@tc("TC-FR-SETTLE-04-04-IT")
def test_a_prep_account_cannot_settle(tc, settle, mk_cycle, rf, world, rows):
    c = mk_cycle(farm="PREP")
    s = rf.insert("sales_log", crop_cycle_id=c["crop_cycle_id"], sold_qty=10, unit_price_amount=100,
                  sales_amount=1000, approval_status="CONFIRMED", approved_by=world["users"]["FARM_OWNER"]["app_user_id"])
    r = settle(s["sales_log_id"], headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _settlements(rows, s["sales_log_id"]) == []


# ---- closing lock (ADR-0073) ---------------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-01-02-IT")
def test_a_closed_month_of_the_sale_date_is_409_closed_period_with_guidance(
    tc, confirmed_sale, settle, lock_month, rows
):
    _, sale = confirmed_sale(sold_at="2027-11-02")
    lock_month("2027-11")
    r = settle(sale["sales_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert _settlements(rows, sale["sales_log_id"]) == []


@tc("TC-FR-SETTLE-01-02-IT")
def test_another_closed_month_does_not_lock(tc, confirmed_sale, settle, lock_month):
    _, sale = confirmed_sale(sold_at="2027-11-02")
    lock_month("2027-10")
    assert settle(sale["sales_log_id"]).status_code == 201


@tc("TC-FR-SETTLE-01-02-IT")
def test_a_closed_season_of_the_cycle_is_409_closed_period(tc, confirmed_sale, settle, lock_season):
    c, sale = confirmed_sale()
    lock_season(c)
    r = settle(sale["sales_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"


# ---- FIELD_WORKER: no amounts --------------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-04-04-IT")
def test_field_worker_is_403_without_any_amount_and_403_when_sending_money_fields(
    tc, confirmed_sale, settle, rows
):
    _, sale = confirmed_sale()
    r = settle(sale["sales_log_id"], role="FIELD_WORKER")
    assert r.status_code == 403 and not (MONEY_KEYS & set(r.json()))
    r2 = settle(sale["sales_log_id"], role="FIELD_WORKER", body={**GOOD, "settlement_amount": 9})
    assert r2.status_code == 403 and r2.json()["error_code"] == "PERMISSION_DENIED"
    assert _settlements(rows, sale["sales_log_id"]) == []


# ---- sale cancel interplay (ADR-0054) -------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-05-10-IT")
def test_a_sale_with_a_confirmed_settlement_cannot_be_cancelled_until_the_settlement_is_cancelled(
    tc, settled, cancel_sale, cancel_settlement
):
    _, sale, st = settled()
    assert cancel_sale(sale["sales_log_id"]).status_code == 409
    assert cancel_settlement(st["settlement_log_id"]).status_code == 200
    assert cancel_sale(sale["sales_log_id"]).status_code == 200
