"""GET /harvest-logs: several dates per cycle, harvest period = MIN..MAX(harvest_date), totals without cancelled rows,
scope and permissions (FR-HARV-02; ADR-0057, ADR-0168).

@trace FR-HARV-02
"""

from __future__ import annotations

import pytest
from harv_tcmark import NOBODY, tc


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"])
@pytest.mark.parametrize("named_farm", [False, True])
def test_list_by_permitted_roles(tc, role, named_farm, get_h, world, scene, mk_harvest):
    c = scene()
    h = mk_harvest(c)
    params = {"crop_cycle_id": c["crop_cycle_id"]}
    if named_farm:
        params["farm_business_id"] = str(world["fid"])
    r = get_h(params, role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert [i["harvest_log_id"] for i in j["items"]] == [h["harvest_log_id"]]
    assert j["items"][0]["raw_harvest_qty"] == 5000 and j["items"][0]["marketable_qty"] == 3800
    assert j["harvest_period"] == {"start": "2027-05-10", "end": "2027-05-10"}
    assert j["totals"]["raw_harvest_qty"] == 5000 and j["totals"]["marketable_qty"] == 3800 and j["totals"]["count"] == 1


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-02-IT")
@pytest.mark.parametrize("role", ["SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_roles_without_the_permission_are_403(tc, role, get_h, scene):
    c = scene()
    r = get_h({"crop_cycle_id": c["crop_cycle_id"]}, role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-02-IT")
def test_other_farm_unassigned_worker_unknown_cycle_and_foreign_farm_query_are_403(
    tc, get_h, world, scene, mk_harvest
):
    c = scene()
    mk_harvest(c)
    q = {"crop_cycle_id": c["crop_cycle_id"]}
    for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert get_h(q, headers=headers).status_code == 403
    assert get_h({"crop_cycle_id": "2027-GHOST-RICE-V0001-TRANSPLANT_GENERAL-0001"}).status_code == 403
    assert get_h({**q, "farm_business_id": str(world["fid_b"])}).status_code == 403
    assert get_h(headers=world["h_b"], params={"farm_business_id": str(world["fid"])}).status_code == 403


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-01-IT")
def test_query_errors_are_400(tc, get_h, scene):
    c = scene()
    r = get_h({"crop_cycle_id": "not-a-cycle"})
    assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY", r.text
    assert get_h({"crop_cycle_id": c["crop_cycle_id"], "farm_business_id": "x"}).status_code == 400
    r = get_h({})  # neither a cycle nor an account
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-07-IT")
def test_several_dates_of_one_cycle_give_the_period_min_to_max(tc, get_h, scene, mk_harvest):
    c = scene()
    ids = [mk_harvest(c, day, raw_harvest_qty=q, dried_qty=None, processed_qty=None, marketable_qty=m,
                      non_marketable_qty=None)["harvest_log_id"]
           for day, q, m in (("2027-10-25", 70, 60), ("2027-10-15", 5000, 3800), ("2027-10-18", 100, 90))]
    j = get_h({"crop_cycle_id": c["crop_cycle_id"]}).json()
    assert [i["harvest_date"] for i in j["items"]] == ["2027-10-15", "2027-10-18", "2027-10-25"]  # oldest first
    assert {i["harvest_log_id"] for i in j["items"]} == set(ids)
    assert j["harvest_period"] == {"start": "2027-10-15", "end": "2027-10-25"}
    assert j["totals"]["raw_harvest_qty"] == 5170 and j["totals"]["marketable_qty"] == 3950
    # the same day twice is allowed too (two loads on one day)
    mk_harvest(c, "2027-10-25", raw_harvest_qty=10, dried_qty=None, processed_qty=None, marketable_qty=None,
               non_marketable_qty=None)
    assert get_h({"crop_cycle_id": c["crop_cycle_id"]}).json()["totals"]["count"] == 4


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-08-IT")
def test_cancelled_harvest_is_out_of_the_period_and_the_totals(tc, get_h, cancel_h, scene, mk_harvest):
    c = scene()
    a = mk_harvest(c, "2027-10-15")
    mk_harvest(c, "2027-10-18")
    last = mk_harvest(c, "2027-10-25")
    r = cancel_h(last["harvest_log_id"], {"reason": "중복 입력"})
    assert r.status_code == 200, r.text
    j = get_h({"crop_cycle_id": c["crop_cycle_id"]}).json()
    assert j["harvest_period"] == {"start": "2027-10-15", "end": "2027-10-18"}
    assert j["totals"] == {**j["totals"], "count": 2, "raw_harvest_qty": 10000, "marketable_qty": 7600}
    assert last["harvest_log_id"] not in {i["harvest_log_id"] for i in j["items"]}
    assert a["harvest_log_id"] in {i["harvest_log_id"] for i in j["items"]}


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-08-IT")
def test_all_cancelled_cycle_has_no_period_and_zero_totals(tc, get_h, cancel_h, scene, mk_harvest):
    c = scene()
    h = mk_harvest(c)
    assert cancel_h(h["harvest_log_id"], {"reason": "x"}).status_code == 200
    j = get_h({"crop_cycle_id": c["crop_cycle_id"]}).json()
    assert j["items"] == [] and j["harvest_period"] is None
    assert j["totals"]["count"] == 0 and j["totals"]["raw_harvest_qty"] == 0 and j["totals"]["marketable_qty"] == 0


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-02-IT")
def test_account_wide_list_is_limited_to_assigned_cycles_for_a_field_worker(
    tc, get_h, world, scene, mk_cycle, mk_harvest
):
    mine, other = scene(), mk_cycle()
    h_mine, h_other = mk_harvest(mine), mk_harvest(other)
    r = get_h({"farm_business_id": str(world["fid"])}, role="FIELD_WORKER")
    assert r.status_code == 200, r.text
    fw_ids = {i["harvest_log_id"] for i in r.json()["items"]}
    assert h_mine["harvest_log_id"] in fw_ids and h_other["harvest_log_id"] not in fw_ids
    assert get_h({"crop_cycle_id": other["crop_cycle_id"]}, role="FIELD_WORKER").status_code == 403
    r = get_h({"farm_business_id": str(world["fid"])}, role="FARM_OWNER")
    ids = {i["harvest_log_id"] for i in r.json()["items"]}
    assert {h_mine["harvest_log_id"], h_other["harvest_log_id"]} <= ids
    assert r.json()["harvest_period"] is not None  # over the listed rows


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-02-IT")
def test_another_farms_harvest_never_shows_up(tc, get_h, world, mk_cycle, mk_harvest, scene, post_h, good):
    other = mk_cycle(farm="B")
    r = post_h(good(other), headers=world["h_b"])
    assert r.status_code == 201, r.text  # farm B's owner registers on farm B's cycle
    ids = {i["harvest_log_id"] for i in get_h({"farm_business_id": str(world["fid"])}).json()["items"]}
    assert r.json()["harvest_log_id"] not in ids
    assert NOBODY not in ids
