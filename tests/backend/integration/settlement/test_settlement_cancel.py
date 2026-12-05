"""POST /settlements/{id}/cancel (FR-SETTLE-05; ADR-0054, ADR-0057, ADR-0073, ADR-0176; API spec Core v1.26 section 12).

A PENDING settlement is cancelled by a SETTLEMENT_CONFIRM holder; a CONFIRMED one only by SETTLEMENT_CANCEL
(FARM_OWNER) and only while no live payment exists. PENDING rows are inserted with the row factory (the settlement API
confirms at once, see RESULT-WO-306).

@trace FR-SETTLE-05
"""

from __future__ import annotations

import pytest
from confirm_tcmark import NOBODY, field_errors, tc

MONEY_KEYS = {"settlement_amount", "commission_amount", "transport_cost_amount", "other_deduction_amount",
              "sales_amount", "paid_amount"}


def _row(rows, stid):
    return rows("SELECT * FROM settlement_log WHERE settlement_log_id = %s", (stid,))[0]


def _audit(rows, stid):
    return rows("SELECT * FROM audit_log WHERE entity_type = 'settlement_log' AND entity_id = %s "
                "AND action_type = 'CANCEL'", (stid,))


@pytest.fixture()
def pending_settlement(confirmed_sale, mk_settlement):
    def _p(**kw):
        c, sale = confirmed_sale(**kw)
        st = mk_settlement(sale["sales_log_id"], status="PENDING", commission=10, transport=20, other=30, amount=2499940)
        return c, sale, st

    return _p


# ---- happy -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", ["FARM_OWNER", "SALES_MANAGER", "ACCOUNT_MANAGER"])
@pytest.mark.parametrize("with_farm", [False, True])
@tc("TC-FR-SETTLE-05-01-IT", "TC-FR-SETTLE-05-09-IT")
def test_a_pending_settlement_is_cancelled_with_a_reason_by_every_confirmer_role(
    tc, role, with_farm, pending_settlement, cancel_settlement, world, rows
):
    _, _, st = pending_settlement()
    r = cancel_settlement(st["settlement_log_id"], role=role, body={"reason": "금액 오류"},
                          farm_query=str(world["fid"]) if with_farm else None)
    assert r.status_code == 200, r.text
    assert r.json()["approval_status"] == "CANCELLED"
    assert _row(rows, st["settlement_log_id"])["approval_status"] == "CANCELLED"


@tc("TC-FR-SETTLE-05-01-IT")
def test_the_owner_cancels_a_confirmed_settlement_without_payments(tc, settled, cancel_settlement, rows):
    _, _, st = settled()
    r = cancel_settlement(st["settlement_log_id"], role="FARM_OWNER", body={"reason": "입금 전 오류"})
    assert r.status_code == 200 and r.json()["approval_status"] == "CANCELLED"
    assert _row(rows, st["settlement_log_id"])["approval_status"] == "CANCELLED"


@tc("TC-FR-SETTLE-05-09-IT")
def test_after_the_cancel_the_same_sale_takes_a_new_settlement(tc, settled, cancel_settlement, settle, rows):
    _, sale, st = settled()
    assert cancel_settlement(st["settlement_log_id"]).status_code == 200
    r = settle(sale["sales_log_id"], role="ACCOUNT_MANAGER")
    assert r.status_code == 201 and r.json()["settlement_log_id"] != st["settlement_log_id"]
    states = sorted(x["approval_status"] for x in rows(
        "SELECT approval_status FROM settlement_log WHERE sales_log_id = %s", (sale["sales_log_id"],)))
    assert states == ["CANCELLED", "CONFIRMED"]


# ---- validation / audit --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5},
                                  {"reason": "x" * 501}, {"reason": "ok", "approval_status": "PENDING"}])
@tc("TC-FR-SETTLE-05-02-IT", "TC-FR-SETTLE-05-05-IT")
def test_missing_or_bad_reason_is_400_and_nothing_changes(tc, body, settled, cancel_settlement, rows):
    _, _, st = settled()
    r = cancel_settlement(st["settlement_log_id"], body=body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert _row(rows, st["settlement_log_id"])["approval_status"] == "CONFIRMED"
    assert _audit(rows, st["settlement_log_id"]) == []


@tc("TC-FR-SETTLE-05-02-IT")
def test_no_body_is_400(tc, settled, cancel_settlement, rows):
    _, _, st = settled()
    assert cancel_settlement(st["settlement_log_id"], body=None).status_code == 400
    assert _row(rows, st["settlement_log_id"])["approval_status"] == "CONFIRMED"


@tc("TC-FR-SETTLE-05-05-IT")
def test_the_audit_row_has_actor_role_reason_and_before_after(tc, settled, cancel_settlement, world, rows):
    _, _, st = settled()
    r = cancel_settlement(st["settlement_log_id"], body={"reason": "이중 입력"})
    assert r.status_code == 200
    audit = _audit(rows, st["settlement_log_id"])
    assert len(audit) == 1
    a = audit[0]
    assert str(a["performed_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    assert a["actor_role"] == "FARM_OWNER" and a["reason"] == "이중 입력"
    assert a["before_value"]["approval_status"] == "CONFIRMED" and a["after_value"]["approval_status"] == "CANCELLED"
    assert a["before_value"]["settlement_amount"] == a["after_value"]["settlement_amount"]


# ---- state ---------------------------------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-05-04-IT")
def test_cancelling_a_cancelled_settlement_is_409_invalid_state_transition(tc, settled, cancel_settlement, rows):
    _, _, st = settled()
    assert cancel_settlement(st["settlement_log_id"]).status_code == 200
    before = _row(rows, st["settlement_log_id"])
    r = cancel_settlement(st["settlement_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _row(rows, st["settlement_log_id"])["updated_at"] == before["updated_at"]
    assert len(_audit(rows, st["settlement_log_id"])) == 1


# ---- confirmed cancel: owner only, no payments ----------------------------------------------------------------------

@pytest.mark.parametrize("role", ["ACCOUNT_MANAGER", "SALES_MANAGER"])
@tc("TC-FR-SETTLE-05-10-IT")
def test_only_the_owner_may_cancel_a_confirmed_settlement(tc, role, settled, cancel_settlement, rows):
    _, _, st = settled()
    r = cancel_settlement(st["settlement_log_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _row(rows, st["settlement_log_id"])["approval_status"] == "CONFIRMED"
    assert _audit(rows, st["settlement_log_id"]) == []


@tc("TC-FR-SETTLE-05-10-IT")
def test_a_payment_blocks_the_cancel_with_409_but_a_cancelled_payment_does_not(
    tc, settled, cancel_settlement, mk_payment, rows
):
    _, _, st = settled()
    mk_payment(st["settlement_log_id"], amount=1000)
    r = cancel_settlement(st["settlement_log_id"], role="FARM_OWNER")
    assert r.status_code == 409
    assert _row(rows, st["settlement_log_id"])["approval_status"] == "CONFIRMED"
    _, _, st2 = settled()
    mk_payment(st2["settlement_log_id"], amount=1000, cancelled=True)
    assert cancel_settlement(st2["settlement_log_id"], role="FARM_OWNER").status_code == 200


@tc("TC-FR-SETTLE-05-10-IT")
def test_a_payment_also_blocks_the_cancel_of_a_pending_settlement(tc, pending_settlement, cancel_settlement, mk_payment):
    _, _, st = pending_settlement()
    mk_payment(st["settlement_log_id"], amount=5)
    assert cancel_settlement(st["settlement_log_id"], role="ACCOUNT_MANAGER").status_code == 409


# ---- permission intersection ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", ["FARM_MANAGER", "FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"])
@tc("TC-FR-SETTLE-05-06-IT")
def test_roles_without_settlement_confirm_get_403(tc, role, settled, cancel_settlement, rows):
    _, _, st = settled()
    r = cancel_settlement(st["settlement_log_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _row(rows, st["settlement_log_id"])["approval_status"] == "CONFIRMED"


@pytest.mark.parametrize("who", ["h_b", "h_lonely"])
@tc("TC-FR-SETTLE-05-06-IT")
def test_other_farms_and_users_without_membership_get_403(tc, who, settled, cancel_settlement, world, rows):
    _, _, st = settled()
    assert cancel_settlement(st["settlement_log_id"], headers=world[who]).status_code == 403
    assert _row(rows, st["settlement_log_id"])["approval_status"] == "CONFIRMED"


@tc("TC-FR-SETTLE-05-06-IT")
def test_unknown_id_is_403_a_malformed_id_is_404_a_foreign_farm_query_is_403_no_token_is_401(
    tc, settled, cancel_settlement, client, world
):
    assert cancel_settlement(NOBODY).status_code == 403
    assert cancel_settlement("abc").status_code == 404
    _, _, st = settled()
    assert cancel_settlement(st["settlement_log_id"], farm_query=str(world["fid_b"])).status_code == 403
    assert cancel_settlement(st["settlement_log_id"], farm_query="nope").status_code == 400
    r = client.post(f"/api/v1/settlements/{NOBODY}/cancel", headers={"Idempotency-Key": "x-2"}, json={"reason": "r"})
    assert r.status_code == 401


@tc("TC-FR-SETTLE-05-06-IT")
def test_field_worker_is_403_with_no_money_in_the_body_and_403_when_sending_money(
    tc, settled, cancel_settlement, rows
):
    _, _, st = settled()
    r = cancel_settlement(st["settlement_log_id"], role="FIELD_WORKER")
    assert r.status_code == 403 and not (MONEY_KEYS & set(r.json()))
    r2 = cancel_settlement(st["settlement_log_id"], role="FIELD_WORKER",
                           body={"reason": "x", "settlement_amount": 1})
    assert r2.status_code == 403 and r2.json()["error_code"] == "PERMISSION_DENIED"
    assert _row(rows, st["settlement_log_id"])["approval_status"] == "CONFIRMED"


@tc("TC-FR-SETTLE-05-06-IT")
def test_money_fields_sent_by_a_permitted_role_are_rejected_not_applied(tc, settled, cancel_settlement, rows):
    _, _, st = settled()
    before = _row(rows, st["settlement_log_id"])["settlement_amount"]
    r = cancel_settlement(st["settlement_log_id"], body={"reason": "x", "settlement_amount": 1})
    assert r.status_code == 400 and "settlement_amount" in field_errors(r)
    assert _row(rows, st["settlement_log_id"])["settlement_amount"] == before


# ---- closing lock (ADR-0073) ---------------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-05-04-IT")
def test_a_closed_month_of_the_sale_date_is_409_closed_period(tc, settled, cancel_settlement, lock_month, rows):
    _, _, st = settled(sold_at="2027-11-02")
    lock_month("2027-11")
    r = cancel_settlement(st["settlement_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert _row(rows, st["settlement_log_id"])["approval_status"] == "CONFIRMED"
    assert _audit(rows, st["settlement_log_id"]) == []


@tc("TC-FR-SETTLE-05-04-IT")
def test_a_closed_season_is_409_closed_period(tc, settled, cancel_settlement, lock_season):
    c, _, st = settled()
    lock_season(c)
    r = cancel_settlement(st["settlement_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
