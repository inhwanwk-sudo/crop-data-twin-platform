"""PATCH /harvest-logs/{id} and POST /harvest-logs/{id}/cancel: partial correction with reason and audit, the same
quantity rules as the registration, the sold-quantity floor, closing locks, cancellation (ADR-0054 patterns A/B,
ADR-0057, FR-SALE-06 floor) (FR-HARV-04, FR-HARV-05).

@trace FR-HARV-04, FR-HARV-05
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from harv_tcmark import NOBODY, field_errors, tc

WHY = "계근표 재확인"


def _row(rows, hid):
    (r,) = rows("SELECT * FROM harvest_log WHERE harvest_log_id=%s", (hid,))
    return r


def _audits(rows, hid, action):
    return rows("SELECT * FROM audit_log WHERE entity_type='harvest_log' AND entity_id=%s AND action_type=%s "
                "ORDER BY performed_at", (hid, action))


# ---- PATCH ------------------------------------------------------------------------------------------------------

# @trace FR-HARV-05
@tc("TC-FR-HARV-05-01-IT", "TC-FR-HARV-05-12-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"])
@pytest.mark.parametrize("named_farm", [False, True])
def test_correction_by_permitted_roles(tc, role, named_farm, patch_h, world, scene, mk_harvest, rows):
    c = scene()
    h = mk_harvest(c, role="FIELD_WORKER" if role == "FIELD_WORKER" else "FARM_OWNER")  # a worker edits his own record
    r = patch_h(h["harvest_log_id"], {"raw_harvest_qty": 4800, "dried_qty": 4100, "processed_qty": 3900,
                                      "marketable_qty": 3700, "non_marketable_qty": 200, "moisture_percent": 19.5,
                                      "harvest_date": "2027-05-11", "reason": WHY},
                role=role, farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 200, r.text
    j = r.json()
    assert (j["raw_harvest_qty"], j["dried_qty"], j["processed_qty"], j["marketable_qty"], j["non_marketable_qty"],
            j["moisture_percent"], j["harvest_date"]) == (4800, 4100, 3900, 3700, 200, 19.5, "2027-05-11")
    row = _row(rows, h["harvest_log_id"])
    assert row["raw_harvest_qty"] == Decimal(4800) and row["cancelled_at"] is None
    assert str(row["updated_by"]) == str(world["users"][role]["app_user_id"])
    assert row["updated_at"] > row["created_at"]


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-12-IT")
def test_patch_is_partial_an_omitted_field_stays(tc, patch_h, scene, mk_harvest, rows):
    c = scene()
    h = mk_harvest(c)
    r = patch_h(h["harvest_log_id"], {"moisture_percent": 18, "reason": WHY})
    assert r.status_code == 200, r.text
    row = _row(rows, h["harvest_log_id"])
    assert row["moisture_percent"] == Decimal(18) and row["raw_harvest_qty"] == Decimal(5000)
    assert (row["dried_qty"], row["marketable_qty"]) == (Decimal(4200), Decimal(3800))
    # an explicit null clears an OPTIONAL stage
    r = patch_h(h["harvest_log_id"], {"dried_qty": None, "reason": WHY})
    assert r.status_code == 200, r.text
    assert _row(rows, h["harvest_log_id"])["dried_qty"] is None


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-02-IT")
@pytest.mark.parametrize(
    ("body", "bad"),
    [
        ({"reason": WHY}, "raw_harvest_qty"),  # nothing to change
        ({"raw_harvest_qty": 4000}, "reason"),  # no reason
        ({"raw_harvest_qty": 4000, "reason": ""}, "reason"),
        ({"raw_harvest_qty": 4000, "reason": "   "}, "reason"),
        ({"raw_harvest_qty": 4000, "reason": 5}, "reason"),
        ({"raw_harvest_qty": 4000, "reason": None}, "reason"),
        ({"harvest_date": "2027-13-40", "reason": WHY}, "harvest_date"),
        ({"harvest_date": None, "reason": WHY}, "harvest_date"),  # null on a required field
        ({"raw_harvest_qty": None, "reason": WHY}, "raw_harvest_qty"),
        ({"moisture_percent": None, "reason": WHY}, "moisture_percent"),
        ({"raw_harvest_qty": "abc", "reason": WHY}, "raw_harvest_qty"),
        ({"moisture_percent": 100.5, "reason": WHY}, "moisture_percent"),
        ({"dried_qty": -1, "reason": WHY}, "dried_qty"),
        ({"processed_qty": "x", "reason": WHY}, "processed_qty"),
        ({"marketable_qty": -0.5, "reason": WHY}, "marketable_qty"),
        ({"non_marketable_qty": -1, "reason": WHY}, "non_marketable_qty"),
        ({"dried_qty": 5001, "reason": WHY}, "dried_qty"),  # above raw (merged with the stored values)
        ({"raw_harvest_qty": 3000, "reason": WHY}, "dried_qty"),  # stored dried 4200 would exceed the new raw
        ({"marketable_qty": 3900, "reason": WHY}, "marketable_qty"),  # 3900 + stored 200 > processed 4000
        ({"crop_cycle_id": "2027-A-B-C-D-0001", "reason": WHY}, "crop_cycle_id"),  # not movable
        ({"cancelled_at": "2027-01-01T00:00:00Z", "reason": WHY}, "cancelled_at"),
        ({"harvest_log_id": NOBODY, "reason": WHY}, "harvest_log_id"),
    ],
)
def test_patch_violations_are_400_and_change_nothing(tc, body, bad, patch_h, scene, mk_harvest, rows):
    c = scene()
    h = mk_harvest(c)
    before = _row(rows, h["harvest_log_id"])
    r = patch_h(h["harvest_log_id"], body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert bad in field_errors(r), r.text
    assert _row(rows, h["harvest_log_id"]) == before
    assert _audits(rows, h["harvest_log_id"], "UPDATE") == []


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-02-IT")
def test_a_value_equal_to_the_stored_one_is_a_no_change_400(tc, patch_h, scene, mk_harvest):
    c = scene()
    h = mk_harvest(c)
    r = patch_h(h["harvest_log_id"], {"raw_harvest_qty": 5000, "reason": WHY})
    assert r.status_code == 400, r.text


# @trace FR-HARV-04
@tc("TC-FR-HARV-04-01-IT", "TC-FR-HARV-04-05-IT")
@pytest.mark.parametrize("qty", [0, -1, -0.5])
def test_raw_quantity_zero_or_below_is_400_on_patch(tc, qty, patch_h, scene, mk_harvest, rows):
    c = scene()
    h = mk_harvest(c)
    r = patch_h(h["harvest_log_id"], {"raw_harvest_qty": qty, "reason": WHY})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert "raw_harvest_qty" in field_errors(r)
    assert _row(rows, h["harvest_log_id"])["raw_harvest_qty"] == Decimal(5000)


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-03-IT")
def test_correction_needs_a_reason_and_leaves_before_and_after_in_the_audit_log(tc, patch_h, world, scene, mk_harvest,
                                                                              rows):
    c = scene()
    h = mk_harvest(c)
    hid = h["harvest_log_id"]
    assert patch_h(hid, {"raw_harvest_qty": 4800}).status_code == 400
    assert _audits(rows, hid, "UPDATE") == []
    assert patch_h(hid, {"raw_harvest_qty": 4800, "reason": WHY}, role="FARM_MANAGER").status_code == 200
    (a,) = _audits(rows, hid, "UPDATE")
    assert a["reason"] == WHY and a["actor_role"] == "FARM_MANAGER"
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a["before_value"]["raw_harvest_qty"] == 5000 and a["after_value"]["raw_harvest_qty"] == 4800
    assert a["before_value"]["marketable_qty"] == 3800 == a["after_value"]["marketable_qty"]


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-08-IT")
@pytest.mark.parametrize("role", ["SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_patch_by_roles_without_the_permission_is_403(tc, role, patch_h, scene, mk_harvest, rows):
    c = scene()
    h = mk_harvest(c)
    r = patch_h(h["harvest_log_id"], {"raw_harvest_qty": 4800, "reason": WHY}, role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _row(rows, h["harvest_log_id"])["raw_harvest_qty"] == Decimal(5000)


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-08-IT")
def test_patch_other_farm_unassigned_worker_unknown_and_malformed_ids(tc, patch_h, world, scene, mk_harvest, rows):
    c = scene()
    hid = mk_harvest(c)["harvest_log_id"]
    body = {"raw_harvest_qty": 4800, "reason": WHY}
    for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert patch_h(hid, body, headers=headers).status_code == 403
    assert patch_h(hid, body, farm_query=str(world["fid_b"])).status_code == 403
    assert patch_h(NOBODY, body).status_code == 403  # unknown = the same 403 as a foreign row
    assert patch_h("not-a-uuid", body).status_code == 404
    assert _row(rows, hid)["raw_harvest_qty"] == Decimal(5000)


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-12-IT")
def test_correction_is_409_in_a_closed_month_or_season_and_works_after_reopening(
    tc, patch_h, scene, mk_harvest, lock_month, lock_season, rows
):
    c = scene()
    hid = mk_harvest(c, "2027-05-10")["harvest_log_id"]
    body = {"raw_harvest_qty": 4800, "reason": WHY}
    row = lock_month("2027-05")
    r = patch_h(hid, body)
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"], r.text
    assert _row(rows, hid)["raw_harvest_qty"] == Decimal(5000)
    rows("UPDATE close_period SET is_active=FALSE WHERE close_period_id=%s", (row["close_period_id"],))
    assert patch_h(hid, body).status_code == 200
    # moving the date INTO a closed month is refused as well
    lock_month("2027-06")
    r = patch_h(hid, {"harvest_date": "2027-06-02", "reason": WHY})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _row(rows, hid)["harvest_date"].isoformat() == "2027-05-10"
    lock_season(c)
    assert patch_h(hid, {"moisture_percent": 12, "reason": WHY}).status_code == 409


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-12-IT")
@pytest.mark.parametrize("status", ["SETTLED", "CLOSED", "CANCELLED", "FAILED"])
def test_correction_and_cancel_are_409_once_the_cycle_is_final(tc, status, patch_h, cancel_h, scene, mk_harvest, rows):
    c = scene()
    hid = mk_harvest(c)["harvest_log_id"]
    rows("UPDATE crop_cycle SET status=%s WHERE crop_cycle_id=%s", (status, c["crop_cycle_id"]))
    r = patch_h(hid, {"raw_harvest_qty": 4800, "reason": WHY})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    r = cancel_h(hid, {"reason": WHY})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _row(rows, hid)["cancelled_at"] is None and _row(rows, hid)["raw_harvest_qty"] == Decimal(5000)


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-12-IT")
def test_patch_of_a_cancelled_harvest_is_409(tc, patch_h, cancel_h, scene, mk_harvest):
    c = scene()
    hid = mk_harvest(c)["harvest_log_id"]
    assert cancel_h(hid, {"reason": WHY}).status_code == 200
    r = patch_h(hid, {"raw_harvest_qty": 4800, "reason": WHY})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text


# ---- the sold-quantity floor ---------------------------------------------------------------------------------------

# @trace FR-HARV-05
@tc("TC-FR-HARV-05-13-IT")
def test_marketable_total_below_the_sold_quantity_is_refused_and_nothing_changes(
    tc, patch_h, scene, mk_harvest, mk_sale, rows
):
    c = scene()
    hid = mk_harvest(c)["harvest_log_id"]  # sellable 3,800
    mk_sale(c, 3000)
    before = _row(rows, hid)
    r = patch_h(hid, {"marketable_qty": 2500, "reason": WHY})  # the TC: 3,800 -> 2,500 with 3,000 sold
    assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", r.text
    assert "marketable_qty" in field_errors(r)
    assert _row(rows, hid) == before and _audits(rows, hid, "UPDATE") == []
    assert patch_h(hid, {"marketable_qty": 2999.5, "reason": WHY}).status_code == 409
    assert patch_h(hid, {"marketable_qty": None, "reason": WHY}).status_code == 409  # clearing counts as 0
    assert patch_h(hid, {"marketable_qty": 3000, "reason": WHY}).status_code == 200  # equal to the sold quantity
    assert patch_h(hid, {"marketable_qty": 2999, "reason": WHY}).status_code == 409
    # a correction that does not touch the sellable quantity is never blocked by sales
    assert patch_h(hid, {"moisture_percent": 15, "reason": WHY}).status_code == 200


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-13-IT")
def test_cancelled_sales_do_not_count_and_pending_sales_do(tc, patch_h, scene, mk_harvest, mk_sale):
    c = scene()
    hid = mk_harvest(c)["harvest_log_id"]
    mk_sale(c, 3000, status="CANCELLED")
    assert patch_h(hid, {"marketable_qty": 100, "reason": WHY}).status_code == 200
    mk_sale(c, 90, status="PENDING")
    assert patch_h(hid, {"marketable_qty": 89, "reason": WHY}).status_code == 409
    assert patch_h(hid, {"marketable_qty": 90, "reason": WHY}).status_code == 200


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-13-IT")
def test_floor_over_two_harvests(tc, patch_h, scene, mk_harvest, mk_sale, rows):
    c = scene()
    a = mk_harvest(c, "2027-05-10")["harvest_log_id"]  # 3800
    mk_harvest(c, "2027-05-12")  # 3800 -> total 7600
    mk_sale(c, 5000)
    assert patch_h(a, {"marketable_qty": 1000, "reason": WHY}).status_code == 409  # 1000 + 3800 = 4800 < 5000
    assert _row(rows, a)["marketable_qty"] == Decimal(3800)
    assert patch_h(a, {"marketable_qty": 1200, "reason": WHY}).status_code == 200  # 1200 + 3800 = 5000 = sold


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-13-IT")
def test_stored_lots_count_as_committed_once_and_lot_sales_are_not_counted_twice(
    tc, patch_h, scene, mk_harvest, mk_sale, rf, rows
):
    c = scene()
    hid = mk_harvest(c)["harvest_log_id"]  # 3800
    rf.insert("storage_lot", crop_cycle_id=c["crop_cycle_id"], initial_qty=3500)
    assert patch_h(hid, {"marketable_qty": 3400, "reason": WHY}).status_code == 409  # 3400 < 3500 stored
    assert patch_h(hid, {"marketable_qty": 3500, "reason": WHY}).status_code == 200
    # a sale of 1000 taken from that lot is already inside the 3500 (allocation), so the floor stays 3500
    sale = mk_sale(c, 1000)
    lot = rows("SELECT storage_lot_id FROM storage_lot WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]
    rf.insert("sales_lot_allocation", sales_log_id=sale["sales_log_id"], storage_lot_id=lot["storage_lot_id"],
              allocated_qty=1000)
    assert patch_h(hid, {"marketable_qty": 3500, "moisture_percent": 14, "reason": WHY}).status_code == 200
    assert patch_h(hid, {"marketable_qty": 3499, "reason": WHY}).status_code == 409
    # a cancelled lot is not committed any more
    rows("UPDATE storage_lot SET cancelled_at=now(), cancel_reason='x' WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))
    rows("UPDATE sales_log SET approval_status='CANCELLED' WHERE sales_log_id=%s", (sale["sales_log_id"],))
    assert patch_h(hid, {"marketable_qty": 100, "reason": WHY}).status_code == 200


# ---- cancel --------------------------------------------------------------------------------------------------------

# @trace FR-HARV-05
@tc("TC-FR-HARV-05-04-IT", "TC-FR-HARV-05-14-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"])
@pytest.mark.parametrize("named_farm", [False, True])
def test_cancel_by_permitted_roles(tc, role, named_farm, cancel_h, world, scene, mk_harvest, rows):
    c = scene()
    hid = mk_harvest(c, role="FIELD_WORKER" if role == "FIELD_WORKER" else "FARM_OWNER")["harvest_log_id"]  # own record
    r = cancel_h(hid, {"reason": "테스트 사유"}, role=role, farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["cancelled_at"] is not None and j["cancel_reason"] == "테스트 사유"
    assert j["cancelled_by"] == str(world["users"][role]["app_user_id"])
    row = _row(rows, hid)
    assert row["cancelled_at"] is not None and row["raw_harvest_qty"] == Decimal(5000)  # the row is kept (ADR-0019)


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-05-IT")
@pytest.mark.parametrize(
    "body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5}, {"reason": ["x"]},
             {"reason": "x" * 501}, {"reason": "ok", "cancelled_by": NOBODY}]
)
def test_cancel_reason_is_required_and_validated(tc, body, cancel_h, scene, mk_harvest, rows):
    c = scene()
    hid = mk_harvest(c)["harvest_log_id"]
    r = cancel_h(hid, body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert _row(rows, hid)["cancelled_at"] is None and _audits(rows, hid, "CANCEL") == []


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-06-IT")
def test_a_second_cancel_is_409_invalid_state_transition_and_changes_nothing(tc, cancel_h, scene, mk_harvest, rows):
    c = scene()
    hid = mk_harvest(c)["harvest_log_id"]
    assert cancel_h(hid, {"reason": "처음"}).status_code == 200
    first = _row(rows, hid)
    r = cancel_h(hid, {"reason": "다시"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _row(rows, hid) == first and len(_audits(rows, hid, "CANCEL")) == 1


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-07-IT")
def test_cancel_leaves_before_and_after_in_the_audit_log(tc, cancel_h, world, scene, mk_harvest, rows):
    c = scene()
    hid = mk_harvest(c)["harvest_log_id"]
    assert cancel_h(hid, {"reason": "중복 입력"}, role="FARM_MANAGER").status_code == 200
    (a,) = _audits(rows, hid, "CANCEL")
    assert a["reason"] == "중복 입력" and a["actor_role"] == "FARM_MANAGER"
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a["before_value"]["cancelled_at"] is None and a["after_value"]["cancelled_at"] is not None
    assert a["after_value"]["raw_harvest_qty"] == 5000


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-04-IT")
@pytest.mark.parametrize("role", ["SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_cancel_by_roles_without_the_permission_is_403(tc, role, cancel_h, scene, mk_harvest, rows):
    c = scene()
    hid = mk_harvest(c)["harvest_log_id"]
    r = cancel_h(hid, {"reason": WHY}, role=role)
    assert r.status_code == 403, r.text
    assert _row(rows, hid)["cancelled_at"] is None


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-04-IT")
def test_cancel_other_farm_unassigned_worker_unknown_and_malformed_ids(tc, cancel_h, world, scene, mk_harvest, rows):
    c = scene()
    hid = mk_harvest(c)["harvest_log_id"]
    for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert cancel_h(hid, {"reason": WHY}, headers=headers).status_code == 403
    assert cancel_h(hid, {"reason": WHY}, farm_query=str(world["fid_b"])).status_code == 403
    assert cancel_h(NOBODY, {"reason": WHY}).status_code == 403
    assert cancel_h("not-a-uuid", {"reason": WHY}).status_code == 404
    assert _row(rows, hid)["cancelled_at"] is None


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-14-IT")
def test_cancel_is_refused_when_it_would_drop_the_sellable_total_below_the_sold_quantity(
    tc, cancel_h, scene, mk_harvest, mk_sale, rows
):
    c = scene()
    a = mk_harvest(c, "2027-05-10")["harvest_log_id"]  # 3800
    b = mk_harvest(c, "2027-05-12")["harvest_log_id"]  # 3800
    mk_sale(c, 5000)
    r = cancel_h(a, {"reason": WHY})  # leaves 3800 < 5000
    assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", r.text
    assert _row(rows, a)["cancelled_at"] is None and _audits(rows, a, "CANCEL") == []
    mk_sale(c, 100, status="CANCELLED")  # does not matter
    rows("UPDATE sales_log SET sold_qty=3800 WHERE crop_cycle_id=%s AND approval_status='CONFIRMED'",
         (c["crop_cycle_id"],))
    assert cancel_h(a, {"reason": WHY}).status_code == 200  # 3800 left = 3800 sold
    r = cancel_h(b, {"reason": WHY})  # the last one would leave 0 < 3800
    assert r.status_code == 409, r.text


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-14-IT")
def test_cancel_in_a_closed_month_is_409(tc, cancel_h, scene, mk_harvest, lock_month, rows):
    c = scene()
    hid = mk_harvest(c, "2027-05-10")["harvest_log_id"]
    lock_month("2027-05")
    r = cancel_h(hid, {"reason": WHY})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _row(rows, hid)["cancelled_at"] is None
