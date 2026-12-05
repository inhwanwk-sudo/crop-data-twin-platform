"""Approval and rejection of a disposal: ``POST /inventory-txns/{id}/approve`` / ``reject`` (FR-STORE-04; ADR-0014,
ADR-0054, ADR-0056, ADR-0059, ADR-0178 section 1, BMD-0017; API spec Extended 0.5 + 5).

Money/approval endpoints of API spec 0.5.3: ``Idempotency-Key`` required, prep accounts blocked (FR-AUTH-06), requester
!= approver, a new-key retry never decides twice. ``inventory_txn`` has no ``updated_at``; the optional
``expected_updated_at`` is the one of the lot (RESULT-WO-408 assumption).

@trace FR-STORE-04
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from sd_tcmark import (
    APPROVE_ROLES,
    NO_APPROVE_ROLES,
    NOBODY,
    TXNS,
    field_codes,
    field_errors,
    tc,
)


def _n(rows, table: str) -> int:
    return rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]


def _status(txn_row, tid) -> str:
    return txn_row(tid)["approval_status"]


# ---- TC-FR-STORE-04-02 approve: happy path -------------------------------------------------------------------------

@tc("TC-FR-STORE-04-02-IT")
@pytest.mark.parametrize("approver,requester", [("FARM_OWNER", "FIELD_WORKER"), ("FARM_MANAGER", "FIELD_WORKER"),
                                                ("FARM_OWNER", "FARM_MANAGER"), ("FARM_MANAGER", "FARM_OWNER")])
def test_approve_deducts_the_stock_and_records_the_approver(
    tc, approver, requester, scene, mk_lot, mk_disposal, decide, txn_row, balance, audits, world
):
    lot = mk_lot(scene(), 1000)
    d = mk_disposal(lot, 100, role=requester)
    assert balance(lot["storage_lot_id"]) == 1000
    r = decide(d["inventory_txn_id"], "approve", role=approver)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["approval_status"] == "APPROVED" and body["approved_by"] == str(world["users"][approver]["app_user_id"])
    assert body["balance_qty"] == 900 and body["pending_disposal_qty"] == 0
    row = txn_row(d["inventory_txn_id"])
    assert row["approval_status"] == "APPROVED" and str(row["approved_by"]) == str(world["users"][approver]["app_user_id"])
    assert float(row["txn_qty"]) == 100 and row["txn_type"] == "DISPOSAL"  # the quantity stays positive
    assert balance(lot["storage_lot_id"]) == 900
    (a,) = audits("inventory_txn", d["inventory_txn_id"], "APPROVE")
    assert a["actor_role"] == approver and a["before_value"]["approval_status"] == "PENDING"
    assert a["after_value"]["approval_status"] == "APPROVED"


@tc("TC-FR-STORE-04-02-IT")
def test_the_lot_view_shows_the_deduction_after_the_approval(tc, scene, mk_lot, mk_disposal, decide, get_lots):
    cycle = scene()
    lot = mk_lot(cycle, 1000)
    a = mk_disposal(lot, 100)
    mk_disposal(lot, 50)
    decide(a["inventory_txn_id"], "approve")
    shown = next(i for i in get_lots({"crop_cycle_id": cycle["crop_cycle_id"]}).json()["items"]
                 if i["storage_lot_id"] == lot["storage_lot_id"])
    assert shown["balance_qty"] == 900 and shown["pending_disposal_qty"] == 50


@tc("TC-FR-STORE-04-02-IT")
def test_approval_with_a_negative_balance_is_409_with_the_shortage_and_changes_nothing(
    tc, scene, mk_lot, mk_disposal, decide, txn_row, balance, audits, rows
):
    lot = mk_lot(scene(), 1000)
    first = mk_disposal(lot, 800)
    second = mk_disposal(lot, 800)  # each is fine against the balance of its own day
    assert decide(first["inventory_txn_id"], "approve").status_code == 200
    n_audit = _n(rows, "audit_log")
    r = decide(second["inventory_txn_id"], "approve")
    assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", r.text
    assert "insufficient_stock" in field_codes(r)
    assert "600" in r.json()["message"] and "부족 수량" in r.json()["message"]  # 800 asked, 200 left: 600 short
    assert _status(txn_row, second["inventory_txn_id"]) == "PENDING"
    assert balance(lot["storage_lot_id"]) == 200 and _n(rows, "audit_log") == n_audit
    assert audits("inventory_txn", second["inventory_txn_id"], "APPROVE") == []
    # the request can still be rejected, or approved after the stock is corrected
    assert decide(second["inventory_txn_id"], "reject", body={"reason": "재고 부족"}).status_code == 200


@tc("TC-FR-STORE-04-02-IT")
def test_a_balance_that_reaches_exactly_zero_is_allowed(tc, scene, mk_lot, mk_disposal, decide, balance):
    lot = mk_lot(scene(), 100)
    d = mk_disposal(lot, 100)
    assert decide(d["inventory_txn_id"], "approve").status_code == 200
    assert balance(lot["storage_lot_id"]) == 0


@tc("TC-FR-STORE-04-02-IT")
def test_a_later_loss_makes_the_approval_a_shortage(tc, scene, mk_lot, mk_disposal, decide, client, world):
    lot = mk_lot(scene(), 100)
    d = mk_disposal(lot, 60)
    loss = client.post(f"/api/v1/storage-lots/{lot['storage_lot_id']}/transactions", headers=world["h"]["FARM_OWNER"],
                       json={"txn_type": "LOSS", "txn_qty": 70, "txn_date": "2027-05-12", "reason": "감모"})
    assert loss.status_code == 201
    r = decide(d["inventory_txn_id"], "approve")
    assert r.status_code == 409 and "30" in r.json()["message"]  # 60 asked, 30 left


# ---- permissions, scope, state of the account ----------------------------------------------------------------------

@tc("TC-FR-STORE-04-02-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
@pytest.mark.parametrize("role", NO_APPROVE_ROLES)
def test_roles_without_storage_approve_are_403(tc, action, body, role, pending_case, decide, txn_row):
    _, _, d = pending_case
    r = decide(d["inventory_txn_id"], action, role=role, body=body)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _status(txn_row, d["inventory_txn_id"]) == "PENDING"


@tc("TC-FR-STORE-04-02-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_other_farm_unknown_malformed_and_no_token(tc, action, body, pending_case, decide, client, world, txn_row):
    _, _, d = pending_case
    tid = d["inventory_txn_id"]
    assert decide(tid, action, headers=world["h_b"], body=body).status_code == 403
    assert decide(tid, action, headers=world["h_lonely"], body=body).status_code == 403
    assert decide(tid, action, body=body, query=f"?farm_business_id={world['fid_b']}").status_code == 403
    assert decide(NOBODY, action, body=body).status_code == 403  # an unknown id looks like another account's id
    assert decide("not-a-uuid", action, body=body).status_code == 404
    assert client.post(f"{TXNS}/{tid}/{action}", headers={"Idempotency-Key": "x"}, json=body or {}).status_code == 401
    assert _status(txn_row, tid) == "PENDING"


@tc("TC-FR-STORE-04-02-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_a_prep_account_cannot_decide(tc, action, body, world, mk_cycle, rf, decide, txn_row):
    cycle = mk_cycle("PREP")
    lot = rf.insert("storage_lot", crop_cycle_id=cycle["crop_cycle_id"], initial_qty=100, unit="kg",
                    stored_at="2027-05-10")
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="INBOUND", txn_qty=100,
              txn_date="2027-05-10")
    d = rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="DISPOSAL", txn_qty=10,
                  txn_date="2027-05-11", reason="t", approval_status="PENDING")
    r = decide(d["inventory_txn_id"], action, headers=world["h_prep"], body=body)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _status(txn_row, d["inventory_txn_id"]) == "PENDING"


# ---- TC-FR-STORE-04-03 state ---------------------------------------------------------------------------------------

@tc("TC-FR-STORE-04-03-IT")
def test_approve_again_or_after_reject_is_409_and_nothing_changes(
    tc, scene, mk_lot, mk_disposal, decide, txn_row, balance, rows
):
    lot = mk_lot(scene(), 1000)
    done = mk_disposal(lot, 100)
    rejected = mk_disposal(lot, 100)
    assert decide(done["inventory_txn_id"], "approve").status_code == 200
    assert decide(rejected["inventory_txn_id"], "reject", body={"reason": "아님"}).status_code == 200
    n_audit = _n(rows, "audit_log")
    for tid, expected in ((done["inventory_txn_id"], "APPROVED"), (rejected["inventory_txn_id"], "REJECTED")):
        r = decide(tid, "approve", role="FARM_MANAGER")
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
        assert _status(txn_row, tid) == expected
    assert balance(lot["storage_lot_id"]) == 900 and _n(rows, "audit_log") == n_audit


@tc("TC-FR-STORE-04-03-IT")
def test_only_a_disposal_can_be_decided(tc, scene, mk_lot, txn_rows, decide):
    lot = mk_lot(scene(), 100)
    (inbound,) = txn_rows(lot["storage_lot_id"])
    for action, body in (("approve", None), ("reject", {"reason": "x"})):
        r = decide(inbound["inventory_txn_id"], action, body=body)
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"


@tc("TC-FR-STORE-04-03-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_a_cancelled_lot_cannot_have_its_disposal_decided(tc, action, body, pending_case, decide, rows, txn_row):
    _, lot, d = pending_case  # the API refuses to cancel a lot with a disposal, so the state is set directly
    rows("UPDATE storage_lot SET cancelled_at = now(), cancel_reason = 't' WHERE storage_lot_id = %s",
         (lot["storage_lot_id"],))
    r = decide(d["inventory_txn_id"], action, body=body)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _status(txn_row, d["inventory_txn_id"]) == "PENDING"


@tc("TC-FR-STORE-04-03-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_a_closed_month_is_409_closed_period_before_the_identity_and_state_checks(
    tc, action, body, scene, mk_lot, mk_disposal, decide, lock_month, txn_row
):
    lot = mk_lot(scene(), 1000)
    own = mk_disposal(lot, 10, role="FARM_OWNER")
    decided = mk_disposal(lot, 10)
    assert decide(decided["inventory_txn_id"], "reject", body={"reason": "x"}).status_code == 200
    lock_month("2027-05")
    r = decide(own["inventory_txn_id"], action, role="FARM_OWNER", body=body)  # own request: still the closing first
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert decide(decided["inventory_txn_id"], action, body=body).json()["error_code"] == "CLOSED_PERIOD"
    assert _status(txn_row, own["inventory_txn_id"]) == "PENDING"


@tc("TC-FR-STORE-04-03-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_a_closed_season_is_409_closed_period_and_changes_nothing(
    tc, action, body, pending_case, decide, lock_season, txn_row
):
    cycle, _, d = pending_case
    lock_season(cycle)
    r = decide(d["inventory_txn_id"], action, body=body)
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert _status(txn_row, d["inventory_txn_id"]) == "PENDING"


@tc("TC-FR-STORE-04-02-IT")
def test_optimistic_lock_on_the_lot(tc, pending_case, decide, get_lots, txn_row):
    cycle, lot, d = pending_case
    shown = next(i for i in get_lots({"crop_cycle_id": cycle["crop_cycle_id"]}).json()["items"]
                 if i["storage_lot_id"] == lot["storage_lot_id"])
    stale = decide(d["inventory_txn_id"], "approve", body={"expected_updated_at": "2020-01-01T00:00:00+00:00"})
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE", stale.text
    assert _status(txn_row, d["inventory_txn_id"]) == "PENDING"
    ok = decide(d["inventory_txn_id"], "approve", body={"expected_updated_at": shown["updated_at"]})
    assert ok.status_code == 200, ok.text


@tc("TC-FR-STORE-04-02-IT")
def test_unknown_and_malformed_body_fields_are_400(tc, pending_case, decide, txn_row):
    _, _, d = pending_case
    tid = d["inventory_txn_id"]
    for body in ({"approval_status": "APPROVED"}, {"approved_by": NOBODY}, {"comment": ""}, {"comment": 5},
                 {"expected_updated_at": "yesterday"}, {"expected_updated_at": "2027-05-11T10:00:00"}):
        assert decide(tid, "approve", body=body).status_code == 400, body
    assert _status(txn_row, tid) == "PENDING"


# ---- TC-FR-STORE-04-07 reject: happy path --------------------------------------------------------------------------

@tc("TC-FR-STORE-04-07-IT")
@pytest.mark.parametrize("approver,requester", [("FARM_OWNER", "FIELD_WORKER"), ("FARM_MANAGER", "FIELD_WORKER"),
                                                ("FARM_OWNER", "FARM_MANAGER"), ("FARM_MANAGER", "FARM_OWNER")])
def test_reject_keeps_the_stock_and_records_the_decider(
    tc, approver, requester, scene, mk_lot, mk_disposal, decide, txn_row, balance, world, photo_rows
):
    lot = mk_lot(scene(), 1000)
    d = mk_disposal(lot, 100, role=requester)
    r = decide(d["inventory_txn_id"], "reject", role=approver, body={"reason": "사진으로는 폐기 사유 불명"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["approval_status"] == "REJECTED" and body["approved_by"] == str(world["users"][approver]["app_user_id"])
    assert body["balance_qty"] == 1000 and body["pending_disposal_qty"] == 0
    row = txn_row(d["inventory_txn_id"])
    assert row["approval_status"] == "REJECTED" and row["reason"] == "변질로 폐기"  # the request reason is kept
    assert balance(lot["storage_lot_id"]) == 1000
    assert len(photo_rows(d["inventory_txn_id"])) == 1  # the evidence stays (ADR-0019)


# ---- TC-FR-STORE-04-08 reject: validation --------------------------------------------------------------------------

@tc("TC-FR-STORE-04-08-IT")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5},
                                  {"reason": "x" * 501}, {"reason": "ok", "approval_status": "APPROVED"}])
def test_reject_reason_violations_are_400(tc, body, pending_case, decide, txn_row, rows):
    _, _, d = pending_case
    n_audit = _n(rows, "audit_log")
    r = decide(d["inventory_txn_id"], "reject", body=body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field_errors(r) & {"reason", "approval_status"}
    assert _status(txn_row, d["inventory_txn_id"]) == "PENDING" and _n(rows, "audit_log") == n_audit


@tc("TC-FR-STORE-04-08-IT")
def test_reject_without_any_body_is_400(tc, pending_case, decide, txn_row):
    _, _, d = pending_case
    r = decide(d["inventory_txn_id"], "reject")
    assert r.status_code == 400 and "reason" in field_errors(r)
    assert _status(txn_row, d["inventory_txn_id"]) == "PENDING"


# ---- TC-FR-STORE-04-09 reject: state -------------------------------------------------------------------------------

@tc("TC-FR-STORE-04-09-IT")
def test_reject_again_or_after_approve_is_409_and_nothing_changes(
    tc, scene, mk_lot, mk_disposal, decide, txn_row, balance, rows
):
    lot = mk_lot(scene(), 1000)
    approved = mk_disposal(lot, 100)
    rejected = mk_disposal(lot, 100)
    assert decide(approved["inventory_txn_id"], "approve").status_code == 200
    assert decide(rejected["inventory_txn_id"], "reject", body={"reason": "아님"}).status_code == 200
    n_audit = _n(rows, "audit_log")
    for tid, expected in ((approved["inventory_txn_id"], "APPROVED"), (rejected["inventory_txn_id"], "REJECTED")):
        r = decide(tid, "reject", role="FARM_MANAGER", body={"reason": "다시"})
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
        assert _status(txn_row, tid) == expected
    assert balance(lot["storage_lot_id"]) == 900 and _n(rows, "audit_log") == n_audit


# ---- TC-FR-STORE-04-10 reject: audit -------------------------------------------------------------------------------

@tc("TC-FR-STORE-04-10-IT")
def test_reject_audit_row_has_actor_role_reason_and_before_after(tc, pending_case, decide, audits, world):
    _, _, d = pending_case
    assert decide(d["inventory_txn_id"], "reject", role="FARM_MANAGER", body={"reason": "증빙 부족"}).status_code == 200
    (a,) = audits("inventory_txn", d["inventory_txn_id"], "REJECT")
    assert a["actor_role"] == "FARM_MANAGER" and a["reason"] == "증빙 부족"
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a["before_value"]["approval_status"] == "PENDING" and a["after_value"]["approval_status"] == "REJECTED"


@tc("TC-FR-STORE-04-10-IT")
def test_a_rejection_without_reason_writes_no_audit_row(tc, pending_case, decide, audits):
    _, _, d = pending_case
    assert decide(d["inventory_txn_id"], "reject", body={}).status_code == 400
    assert audits("inventory_txn", d["inventory_txn_id"], "REJECT") == []


# ---- TC-FR-STORE-04-19 acceptance: requester != approver -----------------------------------------------------------

@tc("TC-FR-STORE-04-19-IT")
@pytest.mark.parametrize("who", ["FARM_MANAGER", "FARM_OWNER"])
def test_the_requester_cannot_approve_or_reject_his_own_disposal(
    tc, who, scene, mk_lot, mk_disposal, decide, txn_row, balance, rows
):
    lot = mk_lot(scene(), 1000)
    d = mk_disposal(lot, 100, role=who)  # holds STORAGE_APPROVE himself
    n_audit = _n(rows, "audit_log")
    for action, body in (("approve", None), ("reject", {"reason": "내가 반려"})):
        r = decide(d["inventory_txn_id"], action, role=who, body=body)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (action, r.text)
    assert _status(txn_row, d["inventory_txn_id"]) == "PENDING" and balance(lot["storage_lot_id"]) == 1000
    assert _n(rows, "audit_log") == n_audit
    other = "FARM_OWNER" if who == "FARM_MANAGER" else "FARM_MANAGER"
    assert decide(d["inventory_txn_id"], "approve", role=other).status_code == 200


@tc("TC-FR-STORE-04-19-IT")
def test_a_user_holding_two_roles_still_cannot_close_both_sides(tc, scene, mk_lot, mk_disposal, decide, txn_row, world):
    """BMD-0017: the check is on identities, not on 'holds both permissions'."""
    lot = mk_lot(scene(), 100)
    d = mk_disposal(lot, 10, role="FARM_OWNER")
    again = decide(d["inventory_txn_id"], "approve", role="FARM_OWNER")
    assert again.status_code == 403
    assert _status(txn_row, d["inventory_txn_id"]) == "PENDING"


@tc("TC-FR-STORE-04-19-IT")
def test_manager_approves_the_workers_disposal_and_the_stock_is_deducted_reject_leaves_it(
    tc, scene, mk_lot, mk_disposal, decide, balance
):
    lot = mk_lot(scene(), 1000)
    a = mk_disposal(lot, 100, role="FIELD_WORKER")
    b = mk_disposal(lot, 40, role="FIELD_WORKER")
    assert decide(a["inventory_txn_id"], "approve", role="FARM_MANAGER").status_code == 200
    assert balance(lot["storage_lot_id"]) == 900
    assert decide(b["inventory_txn_id"], "reject", role="FARM_MANAGER", body={"reason": "근거 없음"}).status_code == 200
    assert balance(lot["storage_lot_id"]) == 900


# ---- loss factors cross-check (FR-STORE-03 / ADR-0055) -------------------------------------------------------------

@tc("TC-FR-STORE-04-19-IT")
def test_an_approved_disposal_counts_as_a_storage_loss_and_a_pending_one_does_not(
    tc, scene, mk_lot, mk_disposal, decide, client, world
):
    cycle = scene()
    lot = mk_lot(cycle, 1000)
    d = mk_disposal(lot, 30)
    url = f"/api/v1/crop-cycles/{cycle['crop_cycle_id']}/storage-loss"
    before = client.get(url, headers=world["h"]["FARM_OWNER"]).json()
    assert float(before["storage_loss_qty"]) == 0 and float(before["pending_disposal_qty"]) == 30
    assert decide(d["inventory_txn_id"], "approve").status_code == 200
    after = client.get(url, headers=world["h"]["FARM_OWNER"]).json()
    assert float(after["storage_loss_qty"]) == 30 and float(after["loss_qty_by_type"]["DISPOSAL"]) == 30
    assert float(after["pending_disposal_qty"]) == 0
    d2 = mk_disposal(lot, 20)
    assert decide(d2["inventory_txn_id"], "reject", body={"reason": "아님"}).status_code == 200
    assert float(client.get(url, headers=world["h"]["FARM_OWNER"]).json()["storage_loss_qty"]) == 30  # a rejection is no loss


# ---- idempotency (5 kinds, API spec 0.5.3 / Extended 0.5), both endpoints ------------------------------------------

_ACTIONS = [("approve", None, {"comment": "a"}, {"comment": "b"}),
            ("reject", {"reason": "첫째"}, {"reason": "첫째"}, {"reason": "둘째"})]


def _audit_n(audits, tid, action) -> int:
    return len(audits("inventory_txn", tid, action.upper()))


@tc("TC-FR-STORE-04-02-IT")
@pytest.mark.parametrize("action,_b,body,other", _ACTIONS)
def test_same_key_same_body_replays_the_first_response_and_decides_once(
    tc, action, _b, body, other, pending_case, decide, audits, balance
):
    _, lot, d = pending_case
    first = decide(d["inventory_txn_id"], action, key="same-" + action, body=body)
    second = decide(d["inventory_txn_id"], action, key="same-" + action, body=body)
    assert first.status_code == 200 and second.status_code == 200
    assert second.json() == first.json()
    assert _audit_n(audits, d["inventory_txn_id"], action) == 1
    assert balance(lot["storage_lot_id"]) == (900 if action == "approve" else 1000)  # the side effect happened once


@tc("TC-FR-STORE-04-02-IT")
@pytest.mark.parametrize("action,_b,body,other", _ACTIONS)
def test_same_key_with_another_body_is_409_idempotency_conflict(
    tc, action, _b, body, other, pending_case, decide, audits
):
    _, _, d = pending_case
    assert decide(d["inventory_txn_id"], action, key="diff-" + action, body=body).status_code == 200
    r = decide(d["inventory_txn_id"], action, key="diff-" + action, body=other)
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT", r.text
    assert _audit_n(audits, d["inventory_txn_id"], action) == 1


@tc("TC-FR-STORE-04-02-IT")
@pytest.mark.parametrize("action,_b,body,other", _ACTIONS)
def test_missing_key_is_400_and_nothing_changes(tc, action, _b, body, other, pending_case, decide, txn_row, audits):
    _, _, d = pending_case
    r = decide(d["inventory_txn_id"], action, key=None, body=body)
    assert r.status_code == 400, r.text
    assert _status(txn_row, d["inventory_txn_id"]) == "PENDING"
    assert _audit_n(audits, d["inventory_txn_id"], action) == 0


@tc("TC-FR-STORE-04-02-IT")
@pytest.mark.parametrize("action,_b,body,other", _ACTIONS)
def test_new_key_retry_after_a_lost_response_does_not_decide_twice(
    tc, action, _b, body, other, pending_case, decide, audits, balance
):
    _, lot, d = pending_case
    assert decide(d["inventory_txn_id"], action, key="lost-1-" + action, body=body).status_code == 200
    again = decide(d["inventory_txn_id"], action, key="lost-2-" + action, body=body)  # the client never saw the answer
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION", again.text
    assert _audit_n(audits, d["inventory_txn_id"], action) == 1
    assert balance(lot["storage_lot_id"]) == (900 if action == "approve" else 1000)  # deducted once, never twice


@tc("TC-FR-STORE-04-02-IT")
@pytest.mark.parametrize("action,_b,body,other", _ACTIONS)
def test_parallel_calls_with_new_keys_decide_once(tc, action, _b, body, other, pending_case, client, world, audits, balance):
    _, lot, d = pending_case
    tid = d["inventory_txn_id"]

    def go(i):
        hdr = dict(world["h"]["FARM_OWNER"])
        hdr["Idempotency-Key"] = f"par-{action}-{i}-{tid}"
        return client.post(f"{TXNS}/{tid}/{action}", headers=hdr, **({"json": body} if body else {})).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = sorted(pool.map(go, range(4)))
    assert codes == [200, 409, 409, 409]
    assert _audit_n(audits, tid, action) == 1
    assert balance(lot["storage_lot_id"]) == (900 if action == "approve" else 1000)


@tc("TC-FR-STORE-04-02-IT")
def test_parallel_approvals_of_two_disposals_never_overdraw_the_lot(
    tc, scene, mk_lot, mk_disposal, client, world, balance
):
    lot = mk_lot(scene(), 100)
    a, b = mk_disposal(lot, 80), mk_disposal(lot, 80)

    def go(t):
        hdr = dict(world["h"]["FARM_OWNER"])
        hdr["Idempotency-Key"] = f"over-{t}"
        return client.post(f"{TXNS}/{t}/approve", headers=hdr).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(pool.map(go, [a["inventory_txn_id"], b["inventory_txn_id"]]))
    assert codes == [200, 409]
    assert balance(lot["storage_lot_id"]) == 20  # never negative


@tc("TC-FR-STORE-04-02-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_a_4xx_answer_is_not_stored_so_the_same_key_can_be_resent(tc, action, body, pending_case, decide):
    _, _, d = pending_case
    denied = decide(d["inventory_txn_id"], action, role="SALES_MANAGER", key="retry-4xx-" + action, body=body)
    assert denied.status_code == 403
    fixed = decide(d["inventory_txn_id"], action, role="FARM_OWNER", key="retry-4xx-" + action, body=body)
    assert fixed.status_code == 200, fixed.text


@tc("TC-FR-STORE-04-02-IT")
def test_a_shortage_409_is_not_stored_either(tc, scene, mk_lot, mk_disposal, decide, client, world):
    lot = mk_lot(scene(), 100)
    d = mk_disposal(lot, 60)
    client.post(f"/api/v1/storage-lots/{lot['storage_lot_id']}/transactions", headers=world["h"]["FARM_OWNER"],
                json={"txn_type": "LOSS", "txn_qty": 70, "txn_date": "2027-05-12", "reason": "감모"})
    first = decide(d["inventory_txn_id"], "approve", key="short-1")
    assert first.status_code == 409
    client.post(f"/api/v1/storage-lots/{lot['storage_lot_id']}/transactions", headers=world["h"]["FARM_OWNER"],
                json={"txn_type": "ADJUSTMENT", "txn_qty": 100, "txn_date": "2027-05-13", "reason": "재고 정정"})
    assert decide(d["inventory_txn_id"], "approve", key="short-1").status_code == 200  # the same key, the stock is back


@tc("TC-FR-STORE-04-02-IT")
@pytest.mark.parametrize("role", APPROVE_ROLES)
def test_the_approver_roles_are_exactly_owner_and_manager(tc, role, pending_case, decide):
    _, _, d = pending_case
    assert decide(d["inventory_txn_id"], "approve", role=role).status_code == 200
