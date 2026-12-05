"""Idempotency-Key behaviour of the two settlement money endpoints (API spec 0.5.3; ADR-0157, ADR-0058; WO-306).

Five kinds per endpoint: same key replay (one side effect), same key with another body (409), no key (400), a new key
after a lost response (no double effect), a prep account (403). Confirm and cancel each.

@trace FR-SETTLE-01, FR-SETTLE-04, FR-SETTLE-05
"""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor

from confirm_tcmark import tc

OTHER = {"commission_amount": 7, "transport_cost_amount": 7, "other_deduction_amount": 7}


def _settlements(rows, sid):
    return rows("SELECT * FROM settlement_log WHERE sales_log_id = %s", (sid,))


def _audit(rows, stid, action):
    return rows("SELECT * FROM audit_log WHERE entity_type = 'settlement_log' AND entity_id = %s AND action_type = %s",
                (stid, action))


# ---- POST /sales-logs/{id}/settlement ------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-01-04-IT", "TC-FR-SETTLE-04-03-IT")
def test_same_key_same_body_replays_the_first_response_and_settles_once(tc, confirmed_sale, settle, rows):
    _, sale = confirmed_sale()
    first = settle(sale["sales_log_id"], key="st-same-1")
    second = settle(sale["sales_log_id"], key="st-same-1")
    assert first.status_code == 201 and second.status_code == 201
    assert second.json() == first.json()
    live = _settlements(rows, sale["sales_log_id"])
    assert len(live) == 1 and len(_audit(rows, live[0]["settlement_log_id"], "CONFIRM")) == 1


@tc("TC-FR-SETTLE-01-04-IT", "TC-FR-SETTLE-04-03-IT")
def test_same_key_with_another_body_is_409_idempotency_conflict(tc, confirmed_sale, settle, rows):
    _, sale = confirmed_sale()
    assert settle(sale["sales_log_id"], key="st-diff-1").status_code == 201
    r = settle(sale["sales_log_id"], key="st-diff-1", body=OTHER)
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    assert len(_settlements(rows, sale["sales_log_id"])) == 1


@tc("TC-FR-SETTLE-01-04-IT", "TC-FR-SETTLE-04-03-IT")
def test_missing_key_is_400_and_nothing_changes(tc, confirmed_sale, settle, rows):
    _, sale = confirmed_sale()
    r = settle(sale["sales_log_id"], key=None)
    assert r.status_code == 400
    assert _settlements(rows, sale["sales_log_id"]) == []


@tc("TC-FR-SETTLE-01-04-IT", "TC-FR-SETTLE-04-03-IT")
def test_a_4xx_answer_is_not_stored_so_the_same_key_can_be_resent(tc, confirmed_sale, settle, rows):
    _, sale = confirmed_sale()
    bad = settle(sale["sales_log_id"], key="st-fix-1", body={"commission_amount": "x"})
    assert bad.status_code == 400
    fixed = settle(sale["sales_log_id"], key="st-fix-1")  # the same key, corrected body
    assert fixed.status_code == 201
    assert len(_settlements(rows, sale["sales_log_id"])) == 1


@tc("TC-FR-SETTLE-01-04-IT", "TC-FR-SETTLE-04-03-IT")
def test_two_parallel_calls_with_the_same_key_settle_once(tc, client, world, confirmed_sale, rows):
    _, sale = confirmed_sale()
    h = dict(world["h"]["FARM_OWNER"])
    h["Idempotency-Key"] = "st-par-" + uuid.uuid4().hex
    body = {"commission_amount": 1, "transport_cost_amount": 1, "other_deduction_amount": 1}

    def go(_):
        return client.post(f"/api/v1/sales-logs/{sale['sales_log_id']}/settlement", json=body, headers=h).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(pool.map(go, range(2)))
    assert codes[0] == 201 and codes[1] in (201, 409)
    assert len(_settlements(rows, sale["sales_log_id"])) == 1


@tc("TC-FR-SETTLE-01-04-IT", "TC-FR-SETTLE-04-03-IT")
def test_new_key_retry_after_a_lost_response_does_not_settle_twice(tc, confirmed_sale, settle, rows):
    _, sale = confirmed_sale()
    first = settle(sale["sales_log_id"], key="st-lost-1")
    assert first.status_code == 201
    again = settle(sale["sales_log_id"], key="st-lost-2")  # the client never saw the first answer
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION"
    live = _settlements(rows, sale["sales_log_id"])
    assert len(live) == 1 and len(_audit(rows, live[0]["settlement_log_id"], "CONFIRM")) == 1


@tc("TC-FR-SETTLE-01-04-IT", "TC-FR-SETTLE-04-03-IT")
def test_parallel_calls_with_new_keys_settle_once(tc, client, world, confirmed_sale, rows):
    _, sale = confirmed_sale()
    body = {"commission_amount": 1, "transport_cost_amount": 1, "other_deduction_amount": 1}

    def go(_):
        h = dict(world["h"]["FARM_OWNER"])
        h["Idempotency-Key"] = "st-np-" + uuid.uuid4().hex
        return client.post(f"/api/v1/sales-logs/{sale['sales_log_id']}/settlement", json=body, headers=h).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = sorted(pool.map(go, range(4)))
    assert codes == [201, 409, 409, 409]
    assert len(_settlements(rows, sale["sales_log_id"])) == 1


@tc("TC-FR-SETTLE-04-03-IT")
def test_a_prep_account_is_403_for_settlement_even_with_a_key(tc, settle, mk_cycle, rf, world, rows):
    c = mk_cycle(farm="PREP")
    s = rf.insert("sales_log", crop_cycle_id=c["crop_cycle_id"], sold_qty=10, unit_price_amount=100,
                  sales_amount=1000, approval_status="CONFIRMED", approved_by=world["users"]["FARM_OWNER"]["app_user_id"])
    assert settle(s["sales_log_id"], headers=world["h_prep"], key="prep-1").status_code == 403
    assert _settlements(rows, s["sales_log_id"]) == []


# ---- POST /settlements/{id}/cancel ---------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-05-03-IT")
def test_cancel_same_key_same_body_replays_and_cancels_once(tc, settled, cancel_settlement, rows):
    _, _, st = settled()
    first = cancel_settlement(st["settlement_log_id"], key="sc-same-1")
    second = cancel_settlement(st["settlement_log_id"], key="sc-same-1")
    assert first.status_code == 200 and second.status_code == 200 and second.json() == first.json()
    assert len(_audit(rows, st["settlement_log_id"], "CANCEL")) == 1


@tc("TC-FR-SETTLE-05-03-IT")
def test_cancel_same_key_with_another_body_is_409_idempotency_conflict(tc, settled, cancel_settlement, rows):
    _, _, st = settled()
    assert cancel_settlement(st["settlement_log_id"], key="sc-diff-1", body={"reason": "a"}).status_code == 200
    r = cancel_settlement(st["settlement_log_id"], key="sc-diff-1", body={"reason": "b"})
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    assert len(_audit(rows, st["settlement_log_id"], "CANCEL")) == 1


@tc("TC-FR-SETTLE-05-03-IT")
def test_cancel_without_a_key_is_400_and_the_settlement_stays(tc, settled, cancel_settlement, rows):
    _, _, st = settled()
    assert cancel_settlement(st["settlement_log_id"], key=None).status_code == 400
    row = rows("SELECT approval_status FROM settlement_log WHERE settlement_log_id = %s", (st["settlement_log_id"],))
    assert row[0]["approval_status"] == "CONFIRMED"


@tc("TC-FR-SETTLE-05-03-IT")
def test_cancel_4xx_is_not_stored_so_the_same_key_can_be_resent(tc, settled, cancel_settlement):
    _, _, st = settled()
    denied = cancel_settlement(st["settlement_log_id"], role="ACCOUNT_MANAGER", key="sc-fix-1")
    assert denied.status_code == 403
    ok = cancel_settlement(st["settlement_log_id"], role="FARM_OWNER", key="sc-fix-1")
    assert ok.status_code == 200


@tc("TC-FR-SETTLE-05-03-IT")
def test_cancel_two_parallel_calls_with_the_same_key_cancel_once(tc, client, world, settled, rows):
    _, _, st = settled()
    h = dict(world["h"]["FARM_OWNER"])
    h["Idempotency-Key"] = "sc-par-" + uuid.uuid4().hex

    def go(_):
        return client.post(f"/api/v1/settlements/{st['settlement_log_id']}/cancel", json={"reason": "r"},
                           headers=h).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(pool.map(go, range(2)))
    assert codes[0] == 200 and codes[1] in (200, 409)
    assert len(_audit(rows, st["settlement_log_id"], "CANCEL")) == 1


@tc("TC-FR-SETTLE-05-03-IT", "TC-FR-SETTLE-05-04-IT")
def test_cancel_new_key_retry_after_a_lost_response_does_not_cancel_twice(tc, settled, cancel_settlement, rows):
    _, _, st = settled()
    assert cancel_settlement(st["settlement_log_id"], key="sc-lost-1").status_code == 200
    again = cancel_settlement(st["settlement_log_id"], key="sc-lost-2")
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert len(_audit(rows, st["settlement_log_id"], "CANCEL")) == 1


@tc("TC-FR-SETTLE-05-03-IT")
def test_cancel_parallel_calls_with_new_keys_cancel_once(tc, client, world, settled, rows):
    _, _, st = settled()

    def go(_):
        h = dict(world["h"]["FARM_OWNER"])
        h["Idempotency-Key"] = "sc-np-" + uuid.uuid4().hex
        return client.post(f"/api/v1/settlements/{st['settlement_log_id']}/cancel", json={"reason": "r"},
                           headers=h).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = sorted(pool.map(go, range(4)))
    assert codes == [200, 409, 409, 409]
    assert len(_audit(rows, st["settlement_log_id"], "CANCEL")) == 1


@tc("TC-FR-SETTLE-05-06-IT")
def test_cancel_by_a_prep_account_is_403(tc, cancel_settlement, mk_cycle, rf, world, mk_settlement):
    c = mk_cycle(farm="PREP")
    s = rf.insert("sales_log", crop_cycle_id=c["crop_cycle_id"], sold_qty=10, unit_price_amount=100,
                  sales_amount=1000, approval_status="CONFIRMED", approved_by=world["users"]["FARM_OWNER"]["app_user_id"])
    st = mk_settlement(s["sales_log_id"], status="PENDING")
    r = cancel_settlement(st["settlement_log_id"], headers=world["h_prep"], key="prep-c-1")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


@tc("TC-FR-SETTLE-05-03-IT")
def test_a_cancel_then_a_new_settlement_with_new_keys_works_exactly_once(
    tc, settled, cancel_settlement, settle, rows
):
    _, sale, st = settled()
    assert cancel_settlement(st["settlement_log_id"]).status_code == 200
    assert settle(sale["sales_log_id"], role="ACCOUNT_MANAGER").status_code == 201
    assert settle(sale["sales_log_id"], role="ACCOUNT_MANAGER").status_code == 409
    assert len([r for r in _settlements(rows, sale["sales_log_id"]) if r["approval_status"] == "CONFIRMED"]) == 1
