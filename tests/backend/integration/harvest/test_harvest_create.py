"""POST /harvest-logs: registration, validation, quantity bounds, stage chain, permissions, cycle state and closing
locks (FR-HARV-01, FR-HARV-03, FR-HARV-04; ADR-0054, ADR-0060, ADR-0168).

@trace FR-HARV-01, FR-HARV-03, FR-HARV-04
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from harv_tcmark import NOBODY, field_errors, tc


def _count(rows, cycle):
    return rows("SELECT count(*) AS n FROM harvest_log WHERE crop_cycle_id=%s", (cycle["crop_cycle_id"],))[0]["n"]


# @trace FR-HARV-01, FR-HARV-03
@tc("TC-FR-HARV-01-01-IT", "TC-FR-HARV-03-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"])
@pytest.mark.parametrize("named_farm", [False, True])
def test_create_by_permitted_roles(tc, role, named_farm, post_h, world, scene, good, rows):
    c = scene()
    r = post_h(good(c), role=role, farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["crop_cycle_id"] == c["crop_cycle_id"] and j["harvest_date"] == "2027-05-10"
    assert j["raw_harvest_qty"] == 100.0 and j["moisture_percent"] == 20.5 and j["cancelled_at"] is None
    assert j["dried_qty"] is None and j["marketable_qty"] is None
    (row,) = rows("SELECT * FROM harvest_log WHERE harvest_log_id=%s", (j["harvest_log_id"],))
    uid = world["users"][role]["app_user_id"]
    assert row["raw_harvest_qty"] == Decimal(100) and row["sync_status"] == "SYNCED"
    assert str(row["created_by"]) == str(uid) and str(row["user_id"]) == str(uid)
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='harvest_log' AND entity_id=%s AND action_type='CREATE'",
                (j["harvest_log_id"],))
    assert str(a["performed_by"]) == str(uid) and a["after_value"]["raw_harvest_qty"] == 100
    assert c["status"] == "IN_PROGRESS"
    assert rows("SELECT status FROM crop_cycle WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["status"] == (
        "IN_PROGRESS"), "registering a harvest never moves the cycle (assumption A-1 of RESULT-WO-303)"


# @trace FR-HARV-01, FR-HARV-03
@tc("TC-FR-HARV-01-02-IT", "TC-FR-HARV-03-02-IT")
@pytest.mark.parametrize("missing", ["crop_cycle_id", "harvest_date", "raw_harvest_qty", "moisture_percent"])
def test_missing_required_field_is_400(tc, missing, post_h, scene, good, rows):
    c = scene()
    r = post_h(good(c, **{missing: "__omit__"}))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert missing in field_errors(r)
    assert _count(rows, c) == 0


# @trace FR-HARV-01, FR-HARV-03
@tc("TC-FR-HARV-01-02-IT", "TC-FR-HARV-03-02-IT")
@pytest.mark.parametrize(
    ("over", "bad"),
    [
        ({"crop_cycle_id": "not-a-uuid"}, "crop_cycle_id"),
        ({"crop_cycle_id": 5}, "crop_cycle_id"),
        ({"harvest_date": "2027-13-40"}, "harvest_date"),
        ({"harvest_date": "20270510"}, "harvest_date"),
        ({"harvest_date": 20270510}, "harvest_date"),
        ({"harvest_date": "1999-12-31"}, "harvest_date"),
        ({"raw_harvest_qty": "abc"}, "raw_harvest_qty"),
        ({"raw_harvest_qty": True}, "raw_harvest_qty"),
        ({"raw_harvest_qty": None}, "raw_harvest_qty"),
        ({"raw_harvest_qty": 1e13}, "raw_harvest_qty"),
        ({"moisture_percent": 100.01}, "moisture_percent"),
        ({"moisture_percent": -0.1}, "moisture_percent"),
        ({"moisture_percent": "wet"}, "moisture_percent"),
        ({"moisture_percent": None}, "moisture_percent"),
        ({"dried_qty": -1}, "dried_qty"),
        ({"processed_qty": "x"}, "processed_qty"),
        ({"marketable_qty": -0.5}, "marketable_qty"),
        ({"non_marketable_qty": -1}, "non_marketable_qty"),
        ({"weighing_slip_photo_url": "javascript:alert(1)"}, "weighing_slip_photo_url"),
        ({"weighing_slip_photo_url": ""}, "weighing_slip_photo_url"),
        ({"unit_price_amount": 100}, "unit_price_amount"),  # money / server-owned fields are not accepted
        ({"cancelled_at": "2027-01-01T00:00:00Z"}, "cancelled_at"),
        ({"harvest_log_id": NOBODY}, "harvest_log_id"),
    ],
)
def test_format_and_range_violations_are_400_and_change_nothing(tc, over, bad, post_h, scene, good, rows):
    c = scene()
    r = post_h(good(c, **over))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert bad in field_errors(r)
    assert _count(rows, c) == 0


# @trace FR-HARV-01
@tc("TC-FR-HARV-01-02-IT")
def test_non_object_and_unreadable_bodies_are_400(tc, client, world, scene):
    for payload in ("[]", "null", "5", '"x"'):
        r = client.post("/api/v1/harvest-logs", content=payload,
                        headers={**world["h"]["FARM_OWNER"], "Content-Type": "application/json"})
        assert r.status_code == 400, (payload, r.text)
    r = client.post("/api/v1/harvest-logs", content="{not json",
                    headers={**world["h"]["FARM_OWNER"], "Content-Type": "application/json"})
    assert r.status_code == 400


# @trace FR-HARV-01, FR-HARV-03
@tc("TC-FR-HARV-01-03-IT", "TC-FR-HARV-03-03-IT")
@pytest.mark.parametrize("role", ["SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_roles_without_the_permission_are_403(tc, role, post_h, scene, good, rows):
    c = scene()
    r = post_h(good(c), role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _count(rows, c) == 0


# @trace FR-HARV-01, FR-HARV-03
@tc("TC-FR-HARV-01-03-IT", "TC-FR-HARV-03-03-IT")
def test_other_farm_unassigned_worker_unknown_cycle_and_wrong_farm_query_are_403(
    tc, post_h, world, scene, good, rows
):
    c = scene()
    # another farm's owner, a member of no farm, a field worker without an assignment on this cycle
    for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        r = post_h(good(c), headers=headers)
        assert r.status_code == 403, r.text
    # a well-formed id of a cycle that does not exist: the same 403 as a foreign cycle (no existence hint)
    ghost = "2027-GHOST-RICE-V0001-TRANSPLANT_GENERAL-0001"
    assert post_h(good(c, crop_cycle_id=ghost)).status_code == 403
    # a farm query naming another account while the cycle belongs to farm A
    r = post_h(good(c), farm_query=str(world["fid_b"]))
    assert r.status_code == 403
    assert _count(rows, c) == 0


# @trace FR-HARV-01
@tc("TC-FR-HARV-01-03-IT")
def test_field_worker_with_a_revoked_assignment_is_403(tc, post_h, world, mk_cycle, assign, good):
    c = mk_cycle()
    assign(c, world["users"]["FIELD_WORKER"], revoked=True)
    assert post_h(good(c), role="FIELD_WORKER").status_code == 403


# @trace FR-HARV-01
@tc("TC-FR-HARV-01-07-IT")
def test_each_harvest_date_keeps_raw_quantity_and_moisture(tc, post_h, scene, good, rows):
    c = scene()
    r = post_h(good(c, harvest_date="2027-10-15", raw_harvest_qty=5000, moisture_percent=21.5))
    assert r.status_code == 201, r.text
    assert r.json()["raw_harvest_qty"] == 5000 and r.json()["moisture_percent"] == 21.5
    for ok in (0, 100, 0.01, 99.99):  # the closed range 0..100
        assert post_h(good(c, harvest_date="2027-10-16", moisture_percent=ok)).status_code == 201
    for bad in (100.01, -0.01, 101, -1):
        r = post_h(good(c, moisture_percent=bad))
        assert r.status_code == 400 and "moisture_percent" in field_errors(r)
    assert _count(rows, c) == 5


# @trace FR-HARV-03
@tc("TC-FR-HARV-03-07-IT")
def test_stage_chain_raw_dried_processed_marketable_non_marketable(tc, post_h, scene, good):
    c = scene()
    r = post_h(good(c, raw_harvest_qty=5000, dried_qty=4200, processed_qty=4000, marketable_qty=3800,
                    non_marketable_qty=200))
    assert r.status_code == 201, r.text
    j = r.json()
    assert (j["raw_harvest_qty"], j["dried_qty"], j["processed_qty"], j["marketable_qty"],
            j["non_marketable_qty"]) == (5000, 4200, 4000, 3800, 200)
    assert j["marketable_qty"] == 3800  # the sellable quantity the sales rule (FR-SALE-06) reads
    # a stage above the one before it is 400 and names the stage
    for over, bad in (
        ({"dried_qty": 5001}, "dried_qty"),
        ({"dried_qty": 4200, "processed_qty": 4201}, "processed_qty"),
        ({"processed_qty": 4000, "marketable_qty": 3801, "non_marketable_qty": 200}, "marketable_qty"),
        ({"processed_qty": 4000, "marketable_qty": 3800, "non_marketable_qty": 201}, "non_marketable_qty"),
        ({"marketable_qty": 5001}, "marketable_qty"),
    ):
        r = post_h(good(c, raw_harvest_qty=5000, **over))
        assert r.status_code == 400, (over, r.text)
        assert bad in field_errors(r)


# @trace FR-HARV-04
@tc("TC-FR-HARV-04-01-IT", "TC-FR-HARV-04-05-IT")
@pytest.mark.parametrize("qty", [0, -1, -0.5, 0.0, "0", "-1"])
def test_raw_quantity_zero_or_below_is_400_on_post(tc, qty, post_h, scene, good, rows):
    c = scene()
    r = post_h(good(c, raw_harvest_qty=qty))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert "raw_harvest_qty" in field_errors(r)
    assert _count(rows, c) == 0


# @trace FR-HARV-04
@tc("TC-FR-HARV-04-01-IT")
@pytest.mark.parametrize("qty", [0.001, 0.5, 1, 123456.789])
def test_raw_quantity_above_zero_including_decimals_is_accepted(tc, qty, post_h, scene, good):
    c = scene()
    r = post_h(good(c, raw_harvest_qty=qty))
    assert r.status_code == 201, r.text
    assert r.json()["raw_harvest_qty"] == pytest.approx(qty)


# @trace FR-HARV-01
@tc("TC-FR-HARV-01-01-IT")
def test_optional_weighing_slip_photo_reference_is_kept(tc, post_h, scene, good):
    c = scene()
    r = post_h(good(c, weighing_slip_photo_url="https://files.example.org/slips/2027/0510.jpg"))
    assert r.status_code == 201, r.text
    assert r.json()["weighing_slip_photo_url"] == "https://files.example.org/slips/2027/0510.jpg"
    r = post_h(good(c, weighing_slip_photo_url="harvest/2027/0510.jpg"))
    assert r.status_code == 201 and r.json()["weighing_slip_photo_url"] == "harvest/2027/0510.jpg"


# @trace FR-HARV-01
@tc("TC-FR-HARV-01-01-IT")
@pytest.mark.parametrize("status", ["PLANNED", "IN_PROGRESS", "HARVESTED"])
def test_open_cycle_statuses_take_a_harvest_and_stay_as_they_are(tc, status, post_h, mk_cycle, good, rows):
    c = mk_cycle(status=status)
    assert post_h(good(c)).status_code == 201
    assert rows("SELECT status FROM crop_cycle WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["status"] == status


# @trace FR-HARV-01
@tc("TC-FR-HARV-01-01-IT")
@pytest.mark.parametrize("status", ["SETTLED", "CLOSED", "CANCELLED", "FAILED"])
def test_final_cycle_statuses_refuse_a_new_harvest_with_409(tc, status, post_h, mk_cycle, good, rows):
    c = mk_cycle(status=status)
    r = post_h(good(c))
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _count(rows, c) == 0


# @trace FR-HARV-01, FR-HARV-05
@tc("TC-FR-HARV-05-12-IT")
def test_closed_month_and_closed_season_are_409_with_reopen_guidance(tc, post_h, scene, good, lock_month, lock_season,
                                                                      rows):
    c = scene()
    lock_month("2027-05")
    r = post_h(good(c, harvest_date="2027-05-31"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert "재오픈" in r.json()["message"]
    assert post_h(good(c, harvest_date="2027-06-01")).status_code == 201  # the next month is open
    c2 = scene()
    lock_season(c2)
    r = post_h(good(c2, harvest_date="2027-07-10"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _count(rows, c2) == 0


# @trace FR-HARV-01
@tc("TC-FR-HARV-01-01-IT")
def test_a_reopened_month_does_not_lock(tc, post_h, scene, good, lock_month, rows):
    c = scene()
    row = lock_month("2027-05")
    rows("UPDATE close_period SET is_active=FALSE WHERE close_period_id=%s", (row["close_period_id"],))
    assert post_h(good(c)).status_code == 201


# @trace FR-HARV-01
@tc("TC-FR-HARV-01-01-IT")
def test_unauthenticated_call_is_401(tc, client, scene, good):
    c = scene()
    r = client.post("/api/v1/harvest-logs", json=good(c))
    assert r.status_code == 401


# @trace FR-HARV-01
@tc("TC-FR-HARV-01-01-IT")
def test_response_carries_no_money_field_for_a_field_worker(tc, post_h, scene, good):
    c = scene()
    j = post_h(good(c), role="FIELD_WORKER").json()
    assert not [k for k in j if any(m in k for m in ("price", "amount", "cost", "profit"))], j
