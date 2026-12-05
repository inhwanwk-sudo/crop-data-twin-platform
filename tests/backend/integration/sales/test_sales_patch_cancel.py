"""PATCH /sales-logs/{id} and POST /sales-logs/{id}/cancel: correction before confirmation, cancel of pending and
confirmed sales, owner-only cancel of a confirmed sale, optimistic lock, audit, idempotency, closing locks, quantity
and amount rules (FR-SALE-07, FR-SALE-06; ADR-0019, ADR-0054, ADR-0057, ADR-0069, ADR-0099, ADR-0176).

@trace FR-SALE-06, FR-SALE-07
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from sale_tcmark import NOBODY, field_errors, tc


def _row(rows, sid):
    return rows("SELECT * FROM sales_log WHERE sales_log_id=%s", (sid,))[0]


def _audits(rows, sid, action):
    return rows("SELECT * FROM audit_log WHERE entity_type='sales_log' AND entity_id=%s AND action_type=%s "
                "ORDER BY performed_at", (sid, action))


def _upd(sale: dict, **over) -> dict:
    b = {"expected_updated_at": sale["updated_at"], "reason": "단가 정정"}
    b.update(over)
    return b


# ---- PATCH -------------------------------------------------------------------------------------------------------

# @trace FR-SALE-07
@tc("TC-FR-SALE-07-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER"])
def test_patch_by_permitted_roles_recomputes_the_amount(tc, role, patch_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c, role=role)  # the registrar corrects his own sale (FM holds no SALES_CONFIRM)
    r = patch_sale(s["sales_log_id"], _upd(s, unit_price_amount=3000, sold_qty=500, buyer_name="새 구매자",
                                           sales_channel="DIRECT", sold_at="2027-11-05"), role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["unit_price_amount"] == 3000 and j["sold_qty"] == 500 and j["sales_amount"] == 1500000
    assert j["buyer_name"] == "새 구매자" and j["sales_channel"] == "DIRECT" and j["sold_at"] == "2027-11-05"
    assert j["approval_status"] == "PENDING" and j["updated_at"] != s["updated_at"]
    assert _row(rows, s["sales_log_id"])["sales_amount"] == Decimal(1500000)


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-01-IT")
def test_patch_is_partial_an_omitted_field_is_unchanged(tc, patch_sale, mk_sale, stocked):
    c = stocked()
    s = mk_sale(c)
    r = patch_sale(s["sales_log_id"], _upd(s, unit_price_amount=2600))
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["sold_qty"] == 1000 and j["buyer_name"] == s["buyer_name"] and j["sales_amount"] == 2600000


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-01-IT")
def test_a_sales_manager_may_correct_a_sale_registered_by_somebody_else(tc, patch_sale, mk_sale, stocked):
    c = stocked()
    s = mk_sale(c, role="FARM_MANAGER")
    assert patch_sale(s["sales_log_id"], _upd(s, buyer_name="정정"), role="SALES_MANAGER").status_code == 200


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-11-IT")
def test_a_farm_manager_may_not_correct_a_sale_of_somebody_else(tc, patch_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c, role="SALES_MANAGER")
    r = patch_sale(s["sales_log_id"], _upd(s, buyer_name="x"), role="FARM_MANAGER")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _row(rows, s["sales_log_id"])["buyer_name"] == s["buyer_name"]


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-02-IT")
@pytest.mark.parametrize(
    ("over", "bad"),
    [
        ({"sold_qty": -1}, "sold_qty"), ({"sold_qty": 0}, "sold_qty"), ({"sold_qty": "abc"}, "sold_qty"),
        ({"sold_qty": None}, "sold_qty"),
        ({"unit_price_amount": -1}, "unit_price_amount"), ({"unit_price_amount": None}, "unit_price_amount"),
        ({"buyer_name": ""}, "buyer_name"), ({"buyer_name": None}, "buyer_name"),
        ({"sales_channel": None}, "sales_channel"),
        ({"sold_at": "2027-99-99"}, "sold_at"), ({"sold_at": None}, "sold_at"),
        ({"reason": "__omit__"}, "reason"), ({"reason": ""}, "reason"), ({"reason": "   "}, "reason"),
        ({"reason": None}, "reason"), ({"expected_updated_at": "__omit__"}, "expected_updated_at"),
        ({"expected_updated_at": "yesterday"}, "expected_updated_at"),
        ({"crop_cycle_id": "2027-A-B-C-D-0001"}, "crop_cycle_id"),  # the cycle of a sale never changes
        ({"approval_status": "CONFIRMED"}, "approval_status"), ({"sales_amount": 1}, "sales_amount"),
    ],
)
def test_patch_violations_are_400_and_change_nothing(tc, over, bad, patch_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    body = _upd(s, unit_price_amount=2600)
    body.update(over)
    body = {k: v for k, v in body.items() if not (isinstance(v, str) and v == "__omit__")}
    r = patch_sale(s["sales_log_id"], body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert bad in field_errors(r)
    now = _row(rows, s["sales_log_id"])
    assert now["unit_price_amount"] == Decimal(2500) and not _audits(rows, s["sales_log_id"], "UPDATE")


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-02-IT")
def test_patch_that_changes_nothing_is_400(tc, patch_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    r = patch_sale(s["sales_log_id"], _upd(s))
    assert r.status_code == 400, r.text
    r = patch_sale(s["sales_log_id"], _upd(s, unit_price_amount=2500, sold_qty=1000))  # same values
    assert r.status_code == 400, r.text
    assert not _audits(rows, s["sales_log_id"], "UPDATE")


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-02-IT")
def test_patch_unknown_id_is_403_and_a_malformed_id_is_404(tc, patch_sale):
    r = patch_sale(NOBODY, {"reason": "x", "expected_updated_at": "2027-01-01T00:00:00+00:00", "buyer_name": "x"})
    assert r.status_code == 403, r.text
    r = patch_sale("not-a-uuid", {"reason": "x", "expected_updated_at": "2027-01-01T00:00:00+00:00",
                                  "buyer_name": "x"})
    assert r.status_code == 404, r.text


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-04-IT")
def test_stale_updated_at_is_409_concurrent_update(tc, patch_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    first = patch_sale(s["sales_log_id"], _upd(s, unit_price_amount=2600))
    assert first.status_code == 200
    r = patch_sale(s["sales_log_id"], _upd(s, unit_price_amount=2700))  # still holds the time before the first edit
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE", r.text
    assert _row(rows, s["sales_log_id"])["unit_price_amount"] == Decimal(2600)
    # reading again gives the new time and the edit goes through
    assert patch_sale(s["sales_log_id"], _upd(first.json(), unit_price_amount=2700)).status_code == 200


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-05-IT")
def test_patch_needs_a_reason_and_audits_before_and_after(tc, patch_sale, mk_sale, stocked, rows, world):
    c = stocked()
    s = mk_sale(c)
    sid = s["sales_log_id"]
    r = patch_sale(sid, {"expected_updated_at": s["updated_at"], "unit_price_amount": 2600})
    assert r.status_code == 400 and "reason" in field_errors(r)
    assert not _audits(rows, sid, "UPDATE")
    r = patch_sale(sid, _upd(s, unit_price_amount=2600, reason="시세 반영"))
    assert r.status_code == 200
    (a,) = _audits(rows, sid, "UPDATE")
    assert a["reason"] == "시세 반영" and a["actor_role"] == "FARM_OWNER"
    assert str(a["performed_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    assert a["before_value"]["unit_price_amount"] == 2500 and a["after_value"]["unit_price_amount"] == 2600
    assert a["before_value"]["sales_amount"] == 2500000 and a["after_value"]["sales_amount"] == 2600000


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-11-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_patch_roles_without_the_permission_are_403(tc, role, patch_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    r = patch_sale(s["sales_log_id"], _upd(s, buyer_name="x"), role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _row(rows, s["sales_log_id"])["buyer_name"] == s["buyer_name"]


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-11-IT")
def test_patch_other_farm_and_prep_and_wrong_farm_query_are_403(tc, patch_sale, mk_sale, stocked, world):
    c = stocked()
    s = mk_sale(c)
    body = _upd(s, buyer_name="x")
    assert patch_sale(s["sales_log_id"], body, headers=world["h_b"]).status_code == 403
    assert patch_sale(s["sales_log_id"], body, headers=world["h_lonely"]).status_code == 403
    assert patch_sale(s["sales_log_id"], body, farm_query=str(world["fid_b"])).status_code == 403
    assert patch_sale(s["sales_log_id"], body, headers=world["h_prep"]).status_code == 403


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-11-IT")
def test_patch_on_a_prep_account_row_is_403(tc, patch_sale, mk_cycle, mk_harvest, rf, world):
    c = mk_cycle(farm="PREP")
    mk_harvest(c)
    s = rf.insert("sales_log", crop_cycle_id=c["crop_cycle_id"], sold_qty=10, unit_price_amount=1, sales_amount=10,
                  sold_at="2027-06-01", approval_status="PENDING")
    r = patch_sale(s["sales_log_id"], {"reason": "x", "expected_updated_at": "2027-01-01T00:00:00+00:00",
                                       "buyer_name": "x"}, headers=world["h_prep"])
    assert r.status_code == 403, r.text


# @trace FR-SALE-07, FR-SALE-06
@tc("TC-FR-SALE-07-01-IT", "TC-FR-SALE-06-09-IT")
def test_patch_quantity_may_use_the_remaining_stock_without_the_row_itself(tc, patch_sale, mk_sale, stocked, rows):
    c = stocked(3800)
    s = mk_sale(c, sold_qty=1000)
    mk_sale(c, sold_qty=800, buyer_name="두번째")
    r = patch_sale(s["sales_log_id"], _upd(s, sold_qty=3000))  # 3,800 - 800 = 3,000 available to this row
    assert r.status_code == 200, r.text
    s2 = r.json()
    r = patch_sale(s["sales_log_id"], _upd(s2, sold_qty=3000.001))
    assert r.status_code == 422 and "sold_qty" in field_errors(r), r.text
    assert _row(rows, s["sales_log_id"])["sold_qty"] == Decimal(3000)


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-15-IT")
def test_pending_sale_is_corrected_with_a_reason_and_a_confirmed_one_is_409(
    tc, patch_sale, cancel_sale, mk_sale, confirm_row, stocked, rows
):
    c = stocked()
    s = mk_sale(c, role="SALES_MANAGER")
    r = patch_sale(s["sales_log_id"], _upd(s, unit_price_amount=2600), role="SALES_MANAGER")
    assert r.status_code == 200, r.text
    r2 = mk_sale(c, role="SALES_MANAGER", sold_qty=10)
    confirm_row(r2["sales_log_id"])
    cur = _row(rows, r2["sales_log_id"])
    r = patch_sale(r2["sales_log_id"], {"expected_updated_at": cur["updated_at"].isoformat(), "reason": "x",
                                        "unit_price_amount": 1}, role="SALES_MANAGER")
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _row(rows, r2["sales_log_id"])["unit_price_amount"] == Decimal(2500)
    # a cancelled sale is closed for correction too
    r3 = mk_sale(c, role="SALES_MANAGER", sold_qty=5)
    assert cancel_sale(r3["sales_log_id"], {"reason": "x"}, role="SALES_MANAGER").status_code == 200
    cur = _row(rows, r3["sales_log_id"])
    r = patch_sale(r3["sales_log_id"], {"expected_updated_at": cur["updated_at"].isoformat(), "reason": "x",
                                        "unit_price_amount": 1}, role="SALES_MANAGER")
    assert r.status_code == 409, r.text


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-03-IT")
def test_patch_idempotency_replay_conflict_missing_key(tc, patch_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    sid = s["sales_log_id"]
    body = _upd(s, unit_price_amount=2600)
    r1 = patch_sale(sid, body, key="pk-1")
    r2 = patch_sale(sid, body, key="pk-1")
    assert r1.status_code == 200 and r2.status_code == 200 and r1.json() == r2.json()
    assert len(_audits(rows, sid, "UPDATE")) == 1  # one side effect
    r = patch_sale(sid, _upd(s, unit_price_amount=2700), key="pk-1")
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT", r.text
    r = patch_sale(sid, body, key=None)
    assert r.status_code == 400 and "Idempotency-Key" in field_errors(r), r.text
    assert _row(rows, sid)["unit_price_amount"] == Decimal(2600)


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-03-IT")
def test_patch_with_a_new_key_after_a_lost_response_is_not_applied_twice(tc, patch_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    sid = s["sales_log_id"]
    body = _upd(s, unit_price_amount=2600)
    assert patch_sale(sid, body, key="lost-a").status_code == 200
    r = patch_sale(sid, body, key="lost-b")  # same body, the time it holds is stale now
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE", r.text
    assert len(_audits(rows, sid, "UPDATE")) == 1


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-03-IT")
def test_patch_4xx_is_not_stored_so_the_fixed_request_reuses_the_key(tc, patch_sale, mk_sale, stocked):
    c = stocked()
    s = mk_sale(c)
    assert patch_sale(s["sales_log_id"], _upd(s, sold_qty=-1), key="pk-fix").status_code == 400
    assert patch_sale(s["sales_log_id"], _upd(s, sold_qty=900), key="pk-fix").status_code == 200


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-15-IT")
def test_patch_in_a_closed_month_is_409_for_the_old_and_for_the_new_date(
    tc, patch_sale, mk_sale, stocked, lock_month, rows
):
    c = stocked()
    s = mk_sale(c, sold_at="2027-11-02")
    lock_month("2027-12")
    r = patch_sale(s["sales_log_id"], _upd(s, sold_at="2027-12-03"))  # moving INTO a closed month
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    lock_month("2027-11")
    r = patch_sale(s["sales_log_id"], _upd(s, unit_price_amount=1))  # the sale itself sits in a closed month
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _row(rows, s["sales_log_id"])["unit_price_amount"] == Decimal(2500)


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-15-IT")
def test_patch_in_a_season_closed_cycle_is_409(tc, patch_sale, mk_sale, stocked, lock_season):
    c = stocked()
    s = mk_sale(c)
    lock_season(c)
    r = patch_sale(s["sales_log_id"], _upd(s, unit_price_amount=1))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text


# ---- cancel ------------------------------------------------------------------------------------------------------

# @trace FR-SALE-07
@tc("TC-FR-SALE-07-06-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER"])
def test_cancel_a_pending_sale_by_permitted_roles(tc, role, cancel_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c, role=role)
    r = cancel_sale(s["sales_log_id"], {"reason": "테스트 사유"}, role=role)
    assert r.status_code == 200, r.text
    assert r.json()["approval_status"] == "CANCELLED"
    assert _row(rows, s["sales_log_id"])["approval_status"] == "CANCELLED"


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-07-IT")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5},
                                  {"reason": "x", "approval_status": "CONFIRMED"}, []])
def test_cancel_needs_a_reason(tc, body, cancel_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    r = cancel_sale(s["sales_log_id"], body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert _row(rows, s["sales_log_id"])["approval_status"] == "PENDING"
    assert not _audits(rows, s["sales_log_id"], "CANCEL")


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-08-IT")
def test_cancel_idempotency_replay_conflict_missing_key_and_new_key_retry(tc, cancel_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    sid = s["sales_log_id"]
    r1 = cancel_sale(sid, {"reason": "취소"}, key="ck-1")
    r2 = cancel_sale(sid, {"reason": "취소"}, key="ck-1")
    assert r1.status_code == 200 and r2.status_code == 200 and r1.json() == r2.json()
    assert len(_audits(rows, sid, "CANCEL")) == 1
    r = cancel_sale(sid, {"reason": "다른 사유"}, key="ck-1")
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT", r.text
    r = cancel_sale(sid, {"reason": "취소"}, key=None)
    assert r.status_code == 400 and "Idempotency-Key" in field_errors(r), r.text
    # lost response, new key: a transition endpoint answers 409 INVALID_STATE_TRANSITION and does nothing twice
    r = cancel_sale(sid, {"reason": "취소"}, key="ck-new")
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert len(_audits(rows, sid, "CANCEL")) == 1


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-08-IT")
def test_cancel_4xx_is_not_stored_so_the_fixed_request_reuses_the_key(tc, cancel_sale, mk_sale, stocked):
    c = stocked()
    s = mk_sale(c)
    assert cancel_sale(s["sales_log_id"], {}, key="ck-fix").status_code == 400
    assert cancel_sale(s["sales_log_id"], {"reason": "ok"}, key="ck-fix").status_code == 200


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-09-IT")
def test_cancel_of_a_cancelled_sale_is_409_invalid_state_transition(tc, cancel_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    assert cancel_sale(s["sales_log_id"], {"reason": "x"}).status_code == 200
    for role in ("FARM_OWNER", "SALES_MANAGER"):
        r = cancel_sale(s["sales_log_id"], {"reason": "again"}, role=role)
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert len(_audits(rows, s["sales_log_id"], "CANCEL")) == 1
    assert _row(rows, s["sales_log_id"])["approval_status"] == "CANCELLED"


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-10-IT")
def test_cancel_audits_before_and_after_with_the_reason(tc, cancel_sale, mk_sale, stocked, rows, world):
    c = stocked()
    s = mk_sale(c, role="SALES_MANAGER")
    assert cancel_sale(s["sales_log_id"], {"reason": "거래 무산"}, role="SALES_MANAGER").status_code == 200
    (a,) = _audits(rows, s["sales_log_id"], "CANCEL")
    assert a["reason"] == "거래 무산" and a["actor_role"] == "SALES_MANAGER"
    assert str(a["performed_by"]) == str(world["users"]["SALES_MANAGER"]["app_user_id"])
    assert a["before_value"]["approval_status"] == "PENDING" and a["after_value"]["approval_status"] == "CANCELLED"


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-06-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_cancel_roles_without_the_permission_are_403(tc, role, cancel_sale, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    r = cancel_sale(s["sales_log_id"], {"reason": "x"}, role=role)
    assert r.status_code == 403, r.text
    assert _row(rows, s["sales_log_id"])["approval_status"] == "PENDING"


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-06-IT")
def test_a_farm_manager_may_not_cancel_a_pending_sale_of_somebody_else(tc, cancel_sale, mk_sale, stocked):
    c = stocked()
    s = mk_sale(c, role="SALES_MANAGER")
    assert cancel_sale(s["sales_log_id"], {"reason": "x"}, role="FARM_MANAGER").status_code == 403
    assert cancel_sale(s["sales_log_id"], {"reason": "x"}, role="FARM_OWNER").status_code == 200  # holds SALES_CONFIRM


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-06-IT")
def test_cancel_other_farm_prep_unknown_and_malformed_id(tc, cancel_sale, mk_sale, stocked, world):
    c = stocked()
    s = mk_sale(c)
    sid = s["sales_log_id"]
    assert cancel_sale(sid, {"reason": "x"}, headers=world["h_b"]).status_code == 403
    assert cancel_sale(sid, {"reason": "x"}, headers=world["h_lonely"]).status_code == 403
    assert cancel_sale(sid, {"reason": "x"}, headers=world["h_prep"]).status_code == 403
    assert cancel_sale(sid, {"reason": "x"}, farm_query=str(world["fid_b"])).status_code == 403
    assert cancel_sale(NOBODY, {"reason": "x"}).status_code == 403
    assert cancel_sale("not-a-uuid", {"reason": "x"}).status_code == 404


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-16-IT")
def test_cancel_of_a_confirmed_sale_is_for_the_farm_owner_only(
    tc, cancel_sale, mk_sale, confirm_row, stocked, rows
):
    c = stocked()
    s = mk_sale(c, role="SALES_MANAGER")
    confirm_row(s["sales_log_id"])
    for role in ("SALES_MANAGER", "FARM_MANAGER"):
        r = cancel_sale(s["sales_log_id"], {"reason": "x"}, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _row(rows, s["sales_log_id"])["approval_status"] == "CONFIRMED"
    r = cancel_sale(s["sales_log_id"], {"reason": "대금 미지급"}, role="FARM_OWNER")
    assert r.status_code == 200 and r.json()["approval_status"] == "CANCELLED", r.text
    (a,) = _audits(rows, s["sales_log_id"], "CANCEL")
    assert a["before_value"]["approval_status"] == "CONFIRMED" and a["actor_role"] == "FARM_OWNER"


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-16-IT")
def test_confirmed_sale_with_a_confirmed_settlement_is_409_until_the_settlement_is_cancelled(
    tc, cancel_sale, mk_sale, confirm_row, mk_settlement, stocked, rows
):
    c = stocked()
    s = mk_sale(c)
    sid = s["sales_log_id"]
    confirm_row(sid)
    st = mk_settlement(sid, "CONFIRMED")
    r = cancel_sale(sid, {"reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert "정산" in r.json()["message"]
    assert _row(rows, sid)["approval_status"] == "CONFIRMED" and not _audits(rows, sid, "CANCEL")
    rows("UPDATE settlement_log SET approval_status='CANCELLED' WHERE settlement_log_id=%s", (st["settlement_log_id"],))
    assert cancel_sale(sid, {"reason": "x"}).status_code == 200


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-16-IT")
def test_a_pending_settlement_does_not_block_the_cancel_of_a_confirmed_sale(
    tc, cancel_sale, mk_sale, confirm_row, mk_settlement, stocked
):
    c = stocked()
    s = mk_sale(c)
    confirm_row(s["sales_log_id"])
    mk_settlement(s["sales_log_id"], "PENDING")
    assert cancel_sale(s["sales_log_id"], {"reason": "x"}).status_code == 200


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-15-IT")
def test_cancel_in_a_closed_month_is_409_closed_period(tc, cancel_sale, mk_sale, stocked, lock_month, rows):
    c = stocked()
    s = mk_sale(c, sold_at="2027-11-02")
    lock_month("2027-11")
    r = cancel_sale(s["sales_log_id"], {"reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    assert _row(rows, s["sales_log_id"])["approval_status"] == "PENDING"


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-17-IT")
def test_a_cancelled_sale_gives_its_quantity_back_and_leaves_net_sales(
    tc, cancel_sale, mk_sale, get_sales, stocked
):
    c = stocked(3800)
    s = mk_sale(c, sold_qty=1000)
    mk_sale(c, sold_qty=500, buyer_name="두번째")
    assert get_sales({"crop_cycle_id": c["crop_cycle_id"]}).json()["remaining_sellable_qty"] == 2300
    assert cancel_sale(s["sales_log_id"], {"reason": "x"}).status_code == 200
    j = get_sales({"crop_cycle_id": c["crop_cycle_id"]}).json()
    assert j["remaining_sellable_qty"] == 3300
    assert s["sales_log_id"] not in {i["sales_log_id"] for i in j["items"]}
    allr = get_sales({"crop_cycle_id": c["crop_cycle_id"], "include_cancelled": "true"}).json()
    assert [i["approval_status"] for i in allr["items"] if i["sales_log_id"] == s["sales_log_id"]] == ["CANCELLED"]


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-17-IT")
def test_net_sales_excludes_cancelled_sales(tc, cancel_sale, mk_sale, stocked, engine):
    from app.modules.sales import net_sales_amount

    c = stocked(3800)
    s = mk_sale(c, sold_qty=1000)  # 2,500,000
    mk_sale(c, sold_qty=100, unit_price_amount=1000, buyer_name="두번째")  # 100,000
    with engine.connect() as conn:
        assert net_sales_amount(conn, c["crop_cycle_id"]) == Decimal(2600000)
    assert cancel_sale(s["sales_log_id"], {"reason": "x"}).status_code == 200
    with engine.connect() as conn:
        assert net_sales_amount(conn, c["crop_cycle_id"]) == Decimal(100000)
