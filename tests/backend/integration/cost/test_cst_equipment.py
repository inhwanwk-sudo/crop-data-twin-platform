"""Equipment-level views (FR-EQUIP-03; ADR-0053): usage history of one machine in a period (GET /equipment-usages) and
the per-machine, per-period cost summary that keeps the five cost items apart and the rental apart from the owned
machine's costs (GET /equipment/cost-summary?equipment_code_id=&period_from=&period_to=).

Each test builds its data in a year of its own (the account is shared in the session), so a whole-year period isolates
it from the other tests.

@trace FR-EQUIP-03
"""
from __future__ import annotations

import itertools
from datetime import date

import pytest
from cost_tcmark import EQ_SUMMARY, EQ_USAGES, NOBODY, field_errors, tc

ALLOWED = ["FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER"]
DENIED = ["FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"]
_years = itertools.count(2040)


def _use(client, world, log, eq_id, **over):
    b = {"equipment_code_id": eq_id, "ownership_type": "RENTED", "usage_hours": 3, "rate_basis": "HOUR",
         "unit_rate_amount": 30000}
    b.update(over)
    r = client.post(f"/api/v1/work-logs/{log['work_log_id']}/equipment", json=b, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture()
def usages(client, world, scene, mk_log, codes):
    """In a year of its own: a tractor used on 05-10 (rented 3 h) and 06-05 (owned 2 h), a drone on 05-12 (rented 1 h),
    and a tractor use on a work log that was cancelled afterwards (must never show)."""
    y = next(_years)
    d = lambda md: date(y, int(md[:2]), int(md[3:]))
    c, log1 = scene(log_date=d("05-10"))
    owner = world["users"]["FARM_OWNER"]
    log2 = mk_log(c, owner, log_date=d("06-05"))
    log3 = mk_log(c, owner, log_date=d("05-12"))
    dead = mk_log(c, owner, log_date=d("05-11"))
    u1 = _use(client, world, log1, codes["TRACTOR"])
    u2 = _use(client, world, log2, codes["TRACTOR"], ownership_type="OWNED", usage_hours=2, unit_rate_amount=5000)
    u3 = _use(client, world, log3, codes["DRONE"], usage_hours=1, unit_rate_amount=20000)
    _use(client, world, dead, codes["TRACTOR"])
    r = client.post(f"/api/v1/work-logs/{dead['work_log_id']}/cancel", json={"reason": "오입력"},
                    headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200, r.text
    return {"cycle": c, "u1": u1, "u2": u2, "u3": u3, "y": y, "year": {"period_from": f"{y}-01-01",
                                                                         "period_to": f"{y}-12-31"}}


# @trace FR-EQUIP-03
@tc("TC-FR-EQUIP-03-01-IT", "TC-FR-EQUIP-03-10-IT")
@pytest.mark.parametrize("role", ALLOWED)
def test_usage_history_of_one_machine_in_a_period(tc, role, client, world, usages, codes):
    h, y = world["h"][role], usages["y"]
    r = client.get(EQ_USAGES, params={"equipment_code_id": codes["TRACTOR"], "period_from": f"{y}-05-10",
                                      "period_to": f"{y}-05-10"}, headers=h)
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert [i["equipment_usage_id"] for i in items] == [usages["u1"]["equipment_usage_id"]]  # only the period's use
    i = items[0]
    assert i["equipment_code_id"] == codes["TRACTOR"] and i["equipment_code"] == "TRACTOR"
    assert i["log_date"] == f"{y}-05-10" and i["crop_cycle_id"] == usages["cycle"]["crop_cycle_id"]
    assert i["ownership_type"] == "RENTED"
    assert float(i["usage_hours"]) == 3 and float(i["total_cost_amount"]) == 90000 and i["is_cancelled"] is False
    whole = client.get(EQ_USAGES, params={"equipment_code_id": codes["TRACTOR"], **usages["year"]}, headers=h).json()
    assert [x["log_date"] for x in whole["items"]] == [f"{y}-06-05", f"{y}-05-10"]  # newest first; cancelled out
    assert {x["equipment_usage_id"] for x in whole["items"]} == {usages["u1"]["equipment_usage_id"],
                                                                usages["u2"]["equipment_usage_id"]}
    june = client.get(EQ_USAGES, params={"equipment_code_id": codes["TRACTOR"], "period_from": f"{y}-06-01",
                                         "period_to": f"{y}-12-31"}, headers=h).json()["items"]
    assert [x["equipment_usage_id"] for x in june] == [usages["u2"]["equipment_usage_id"]]
    every = client.get(EQ_USAGES, params=usages["year"], headers=h).json()  # every machine of the account
    assert {x["equipment_code"] for x in every["items"]} == {"TRACTOR", "DRONE"} and every["total"] == 3
    none = client.get(EQ_USAGES, params={"equipment_code_id": codes["COMBINE"], **usages["year"]}, headers=h).json()
    assert none["items"] == [] and none["total"] == 0
    page = client.get(EQ_USAGES, params={**usages["year"], "limit": 1, "offset": 1}, headers=h).json()
    assert page["total"] == 3 and len(page["items"]) == 1 and page["limit"] == 1 and page["offset"] == 1


# @trace FR-EQUIP-03
@tc("TC-FR-EQUIP-03-10-IT")
def test_another_accounts_usage_never_shows_and_bad_filters_are_400(tc, client, world, usages, codes):
    other = client.get(EQ_USAGES, params={"equipment_code_id": codes["TRACTOR"], **usages["year"]},
                       headers=world["h_b"])
    assert other.status_code == 200 and other.json()["items"] == []  # account B sees only account B
    h = world["h"]["FARM_OWNER"]
    for bad in ({"equipment_code_id": "not-a-uuid"}, {"period_from": "x"}, {"period_to": "2027-13-01"},
                {"period_from": "2027-06-01", "period_to": "2027-05-01"}, {"limit": 0}, {"offset": -1},
                {"farm_business_id": "not-a-uuid"}, {"include_cancelled": "maybe"}):
        r = client.get(EQ_USAGES, params=bad, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (bad, r.text)


# @trace FR-EQUIP-03
@tc("TC-FR-EQUIP-03-05-IT")
def test_usage_history_permissions_and_scope(tc, client, world, usages, codes):
    p = {"equipment_code_id": codes["TRACTOR"]}
    for role in DENIED:
        for fq in (None, str(world["fid"])):
            r = client.get(EQ_USAGES, params={**p, **({"farm_business_id": fq} if fq else {})}, headers=world["h"][role])
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, fq, r.text)
    for hdr in (world["h_b"], world["h_lonely"]):  # naming account A from outside
        assert client.get(EQ_USAGES, params={**p, "farm_business_id": str(world["fid"])}, headers=hdr).status_code == 403
    assert client.get(EQ_USAGES, params={**p, "farm_business_id": str(world["fid_b"])},
                      headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(EQ_USAGES, params=p, headers=world["h_lonely"]).status_code == 403  # no account at all
    assert client.get(EQ_USAGES, params=p).status_code == 401


def _holding(post_cost, good, cycle, codes, code, amount, day, eq="TRACTOR", basis=None):
    extra = {"recognition_basis": basis} if basis else {}
    r = post_cost(good(cycle, cost_category="EQUIPMENT", cost_detail_code_id=codes[code], amount=amount,
                       incurred_date=day, equipment_code_id=codes[eq], **extra))
    assert r.status_code == 201, r.text
    return r.json()


# @trace FR-EQUIP-03
@tc("TC-FR-EQUIP-03-02-IT", "TC-FR-EQUIP-03-09-IT")
@pytest.mark.parametrize("role", ALLOWED)
def test_cost_summary_keeps_five_items_apart_and_the_rental_apart_from_owned(
    tc, role, client, world, usages, post_cost, good, codes, cancel_cost
):
    c, y = usages["cycle"], usages["y"]
    _holding(post_cost, good, c, codes, "DEPRECIATION_COST", 100000, f"{y}-05-15")
    _holding(post_cost, good, c, codes, "FUEL_COST", 40000, f"{y}-05-16", basis="CASH")
    _holding(post_cost, good, c, codes, "REPAIR_COST", 10000, f"{y}-05-17")
    _holding(post_cost, good, c, codes, "INSURANCE_COST", 5000, f"{y}-05-18")
    _holding(post_cost, good, c, codes, "EQUIPMENT_RENTAL_COST", 60000, f"{y}-05-19")
    _holding(post_cost, good, c, codes, "FUEL_COST", 7000, f"{y}-07-01")  # outside the period below
    _holding(post_cost, good, c, codes, "FUEL_COST", 9999, f"{y}-05-20", eq="DRONE")  # another machine
    gone = _holding(post_cost, good, c, codes, "REPAIR_COST", 88888, f"{y}-05-21")
    assert cancel_cost(gone["cost_log_id"], {"reason": "오입력"}).status_code == 200
    period = {"period_from": f"{y}-05-01", "period_to": f"{y}-05-31"}
    r = client.get(EQ_SUMMARY, params={"equipment_code_id": codes["TRACTOR"], **period}, headers=world["h"][role])
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["equipment_code_id"] == codes["TRACTOR"] and j["period_from"] == f"{y}-05-01"
    items = {i["cost_detail_code"]: i for i in j["holding_costs"]}
    assert [i["cost_detail_code"] for i in j["holding_costs"]] == [
        "DEPRECIATION_COST", "FUEL_COST", "REPAIR_COST", "INSURANCE_COST", "EQUIPMENT_RENTAL_COST"]
    assert {k: float(v["amount"]) for k, v in items.items()} == {
        "DEPRECIATION_COST": 100000, "FUEL_COST": 40000, "REPAIR_COST": 10000, "INSURANCE_COST": 5000,
        # rental = the manual 60,000 + the rented use of 05-10 (3 h x 30,000), which the usage cost row carries
        "EQUIPMENT_RENTAL_COST": 60000 + 90000}
    assert items["DEPRECIATION_COST"]["kind"] == "OWNED" and items["EQUIPMENT_RENTAL_COST"]["kind"] == "RENTAL"
    assert float(j["owned_holding_total"]) == 155000 and float(j["rental_total"]) == 150000
    assert float(j["holding_total"]) == 305000
    u = j["usage"]  # the variable cost of the uses in the period (usage rows), separate from the holding costs
    assert u["usage_count"] == 1 and float(u["usage_hours"]) == 3 and float(u["total_cost_amount"]) == 90000
    assert {x["ownership_type"] for x in u["by_ownership"]} == {"RENTED"}
    # all machines of the account when no machine is named
    allm = client.get(EQ_SUMMARY, params=period, headers=world["h"][role])
    assert allm.status_code == 200, allm.text
    fuel = next(i for i in allm.json()["holding_costs"] if i["cost_detail_code"] == "FUEL_COST")
    assert float(fuel["amount"]) == 40000 + 9999
    # no data in the period: five zero rows, never an empty list
    empty = client.get(EQ_SUMMARY, params={"equipment_code_id": codes["COMBINE"], **usages["year"]},
                       headers=world["h"][role]).json()
    assert len(empty["holding_costs"]) == 5 and float(empty["holding_total"]) == 0


# @trace FR-EQUIP-03
@tc("TC-FR-EQUIP-03-09-IT")
def test_cost_summary_filters_and_permissions(tc, client, world, usages, codes):
    h = world["h"]["FARM_OWNER"]
    for bad in ({"equipment_code_id": "not-a-uuid"}, {"equipment_code_id": codes["ETC"]},
                {"period_from": "2027-06-01", "period_to": "2027-05-01", "equipment_code_id": codes["TRACTOR"]},
                {"period_from": "x", "equipment_code_id": codes["TRACTOR"]}):
        r = client.get(EQ_SUMMARY, params=bad, headers=h)
        assert r.status_code in (400, 422), (bad, r.text)
    for role in DENIED:
        r = client.get(EQ_SUMMARY, params={"equipment_code_id": codes["TRACTOR"]}, headers=world["h"][role])
        assert r.status_code == 403, role
    r = client.get(EQ_SUMMARY, params={"equipment_code_id": codes["TRACTOR"], "farm_business_id": str(world["fid"])},
                   headers=world["h_b"])
    assert r.status_code == 403
    assert client.get(EQ_SUMMARY, params={"equipment_code_id": codes["TRACTOR"]}).status_code == 401


# @trace FR-EQUIP-02, FR-EQUIP-03
@tc("TC-FR-EQUIP-03-02-IT")
def test_the_per_cycle_summary_of_fr_equip_02_still_answers_on_the_same_path(tc, client, world, usages):
    """Both modes share the path: ``crop_cycle_id`` keeps the WO-208 answer and its errors."""
    r = client.get(EQ_SUMMARY, params={"crop_cycle_id": usages["cycle"]["crop_cycle_id"]},
                   headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200 and "by_ownership" in r.json() and "totals" in r.json()
    r = client.get(EQ_SUMMARY, headers=world["h"]["FARM_OWNER"])  # neither a cycle nor an equipment filter
    assert r.status_code == 400 and field_errors(r) == {"crop_cycle_id"}
    assert client.get(EQ_SUMMARY, params={"crop_cycle_id": NOBODY}, headers=world["h"]["FARM_OWNER"]).status_code == 403
