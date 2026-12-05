"""Idempotency-Key behaviour of the two payment money endpoints (API spec 0.5.3; ADR-0157, ADR-0058; WO-307).

Five kinds per endpoint: same key replay (one side effect), same key with another body (409), no key (400), a new key
after a lost response (no double effect: a duplicate payment is 409 CONFLICT, a repeated correction is 409
CONCURRENT_UPDATE), a prep account (403). POST /settlements/{id}/payments and PATCH /payments/{id}.

@trace FR-SETTLE-02, FR-SETTLE-06
"""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor

from confirm_tcmark import tc
from pay_fixtures import PAY

OTHER = {**PAY, "paid_amount": 7}


def _pays(rows, stid):
    return rows("SELECT * FROM payment_log WHERE settlement_log_id = %s", (stid,))


def _audit(rows, pid, action):
    return rows("SELECT * FROM audit_log WHERE entity_type = 'payment_log' AND entity_id = %s AND action_type = %s",
                (pid, action))


# ---- POST /settlements/{id}/payments -------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-02-03-IT", "TC-FR-SETTLE-06-12-IT")
def test_post_same_key_same_body_replays_the_first_response_and_records_once(tc, st35, pay, rows):
    _, _, st = st35()
    first = pay(st["settlement_log_id"], key="pay-same-1")
    second = pay(st["settlement_log_id"], key="pay-same-1")
    assert first.status_code == 201 and second.status_code == 201
    assert second.json() == first.json()
    live = _pays(rows, st["settlement_log_id"])
    assert len(live) == 1 and len(_audit(rows, live[0]["payment_log_id"], "CREATE")) == 1


@tc("TC-FR-SETTLE-02-03-IT", "TC-FR-SETTLE-06-12-IT")
def test_post_same_key_with_another_body_is_409_idempotency_conflict(tc, st35, pay, rows):
    _, _, st = st35()
    assert pay(st["settlement_log_id"], key="pay-diff-1").status_code == 201
    r = pay(st["settlement_log_id"], key="pay-diff-1", body=OTHER)
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    assert len(_pays(rows, st["settlement_log_id"])) == 1


@tc("TC-FR-SETTLE-02-03-IT", "TC-FR-SETTLE-06-12-IT")
def test_post_without_a_key_is_400_and_stores_nothing(tc, st35, pay, rows):
    _, _, st = st35()
    r = pay(st["settlement_log_id"], key=None)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert "Idempotency-Key" in {fe["field"] for fe in r.json()["field_errors"]}
    assert _pays(rows, st["settlement_log_id"]) == []


@tc("TC-FR-SETTLE-02-03-IT", "TC-FR-SETTLE-06-12-IT")
def test_post_a_4xx_is_not_stored_so_the_same_key_can_resend_the_fixed_request(tc, st35, pay, rows):
    _, _, st = st35()
    bad = pay(st["settlement_log_id"], key="pay-fix-1", body={**PAY, "paid_amount": -1})
    assert bad.status_code == 400
    ok = pay(st["settlement_log_id"], key="pay-fix-1")
    assert ok.status_code == 201
    assert len(_pays(rows, st["settlement_log_id"])) == 1


@tc("TC-FR-SETTLE-02-03-IT", "TC-FR-SETTLE-06-12-IT")
def test_post_a_new_key_after_a_lost_response_does_not_record_the_payment_twice(tc, st35, pay, rows):
    _, _, st = st35()
    assert pay(st["settlement_log_id"], key="pay-lost-1").status_code == 201
    again = pay(st["settlement_log_id"], key="pay-lost-2")
    assert again.status_code == 409 and again.json()["error_code"] == "CONFLICT"
    live = _pays(rows, st["settlement_log_id"])
    assert len(live) == 1 and len(_audit(rows, live[0]["payment_log_id"], "CREATE")) == 1


@tc("TC-FR-SETTLE-02-03-IT")
def test_post_two_parallel_calls_with_the_same_key_record_once(tc, client, world, st35, rows):
    _, _, st = st35()
    h = dict(world["h"]["FARM_OWNER"])
    h["Idempotency-Key"] = "pay-par-" + uuid.uuid4().hex

    def go(_):
        return client.post(f"/api/v1/settlements/{st['settlement_log_id']}/payments", json=PAY, headers=h).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(pool.map(go, range(2)))
    assert codes[0] == 201 and codes[1] in (201, 409)
    assert len(_pays(rows, st["settlement_log_id"])) == 1


@tc("TC-FR-SETTLE-02-03-IT", "TC-FR-SETTLE-06-12-IT")
def test_post_parallel_calls_with_new_keys_record_once(tc, client, world, st35, rows):
    _, _, st = st35()

    def go(_):
        h = dict(world["h"]["FARM_OWNER"])
        h["Idempotency-Key"] = "pay-np-" + uuid.uuid4().hex
        return client.post(f"/api/v1/settlements/{st['settlement_log_id']}/payments", json=PAY, headers=h).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = sorted(pool.map(go, range(4)))
    assert codes == [201, 409, 409, 409]
    assert len(_pays(rows, st["settlement_log_id"])) == 1


@tc("TC-FR-SETTLE-02-05-IT", "TC-FR-SETTLE-02-03-IT")
def test_post_a_denied_first_call_is_not_stored_so_the_owner_can_use_the_same_key(tc, st35, pay, rows):
    _, _, st = st35()
    assert pay(st["settlement_log_id"], role="FARM_MANAGER", key="pay-perm-1").status_code == 403
    assert pay(st["settlement_log_id"], role="FARM_OWNER", key="pay-perm-1").status_code == 201


# ---- PATCH /payments/{id} ------------------------------------------------------------------------------------------

def _made(st35, pay):
    _, _, st = st35()
    r = pay(st["settlement_log_id"])
    assert r.status_code == 201, r.text
    return st, r.json()


def _body(p, **over):
    return {"expected_updated_at": p["updated_at"], "reason": "금액 정정", "paid_amount": 90000, **over}


@tc("TC-FR-SETTLE-06-03-IT")
def test_patch_same_key_same_body_replays_the_first_response_and_corrects_once(tc, st35, pay, patch_pay, rows):
    _st, p = _made(st35, pay)
    first = patch_pay(p["payment_log_id"], _body(p), key="pp-same-1")
    second = patch_pay(p["payment_log_id"], _body(p), key="pp-same-1")
    assert first.status_code == 200 and second.status_code == 200, first.text
    assert second.json() == first.json()
    assert len(_audit(rows, p["payment_log_id"], "UPDATE")) == 1


@tc("TC-FR-SETTLE-06-03-IT")
def test_patch_same_key_with_another_body_is_409_idempotency_conflict(tc, st35, pay, patch_pay, rows):
    _st, p = _made(st35, pay)
    assert patch_pay(p["payment_log_id"], _body(p), key="pp-diff-1").status_code == 200
    r = patch_pay(p["payment_log_id"], _body(p, paid_amount=80000), key="pp-diff-1")
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    assert len(_audit(rows, p["payment_log_id"], "UPDATE")) == 1


@tc("TC-FR-SETTLE-06-03-IT")
def test_patch_without_a_key_is_400_and_changes_nothing(tc, st35, pay, patch_pay, rows):
    _st, p = _made(st35, pay)
    r = patch_pay(p["payment_log_id"], _body(p), key=None)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert _audit(rows, p["payment_log_id"], "UPDATE") == []


@tc("TC-FR-SETTLE-06-03-IT")
def test_patch_a_4xx_is_not_stored_so_the_same_key_can_resend_the_fixed_request(tc, st35, pay, patch_pay, rows):
    _st, p = _made(st35, pay)
    bad = patch_pay(p["payment_log_id"], _body(p, paid_amount=-5), key="pp-fix-1")
    assert bad.status_code == 400
    assert patch_pay(p["payment_log_id"], _body(p), key="pp-fix-1").status_code == 200
    assert len(_audit(rows, p["payment_log_id"], "UPDATE")) == 1


@tc("TC-FR-SETTLE-06-03-IT")
def test_patch_a_new_key_after_a_lost_response_does_not_correct_twice(tc, st35, pay, patch_pay, rows):
    _st, p = _made(st35, pay)
    assert patch_pay(p["payment_log_id"], _body(p), key="pp-lost-1").status_code == 200
    again = patch_pay(p["payment_log_id"], _body(p), key="pp-lost-2")  # the stale updated_at of the lost response
    assert again.status_code == 409 and again.json()["error_code"] == "CONCURRENT_UPDATE"
    assert len(_audit(rows, p["payment_log_id"], "UPDATE")) == 1


@tc("TC-FR-SETTLE-06-03-IT")
def test_patch_parallel_calls_with_new_keys_correct_once(tc, client, world, st35, pay, rows):
    _st, p = _made(st35, pay)

    def go(_):
        h = dict(world["h"]["FARM_OWNER"])
        h["Idempotency-Key"] = "pp-np-" + uuid.uuid4().hex
        return client.patch(f"/api/v1/payments/{p['payment_log_id']}", json=_body(p), headers=h).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = sorted(pool.map(go, range(4)))
    assert codes == [200, 409, 409, 409]
    assert len(_audit(rows, p["payment_log_id"], "UPDATE")) == 1


@tc("TC-FR-SETTLE-06-03-IT", "TC-FR-SETTLE-06-14-IT")
def test_patch_by_a_prep_account_is_403(tc, patch_pay, mk_cycle, rf, world, mk_settlement, mk_pay):
    c = mk_cycle(farm="PREP")
    s = rf.insert("sales_log", crop_cycle_id=c["crop_cycle_id"], sold_qty=10, unit_price_amount=100,
                  sales_amount=1000, approval_status="CONFIRMED", approved_by=world["users"]["FARM_OWNER"]["app_user_id"])
    st = mk_settlement(s["sales_log_id"], status="CONFIRMED")
    p = mk_pay(st["settlement_log_id"], amount=100)
    r = patch_pay(p["payment_log_id"], {"expected_updated_at": "2027-01-01T00:00:00+00:00", "reason": "x",
                                         "paid_amount": 90}, headers=world["h_prep"], key="prep-p-1")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
