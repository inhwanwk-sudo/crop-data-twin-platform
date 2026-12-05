"""GET /cost-logs and GET /cost-logs/summary: listing with filters and pagination, cancelled rows out, per-cycle totals
by item and by basis (cash / management, ADR-0098), labor cash taken from labor_usage, no double counting
(FR-COST-01; ADR-0012, ADR-0054, ADR-0057, ADR-0097, ADR-0098, ADR-0110, BMD-0013).

@trace FR-COST-01
"""
from __future__ import annotations

from datetime import date

import pytest
from cost_tcmark import COSTS, NOBODY, tc

ALLOWED = ["FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER"]
DENIED = ["FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _mat(client, world, log, **over):
    b = {"material_type": "FERTILIZER", "material_name": "요소비료", "quantity": 20, "unit": "kg",
         "unit_price_type": "ACTUAL", "unit_price_amount": 1500}
    b.update(over)
    r = client.post(f"/api/v1/work-logs/{log['work_log_id']}/materials", json=b, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 201, r.text
    return r.json()


def _lab(client, world, log, **over):
    b = {"labor_type": "HIRED", "paid_yn": True, "work_days": 1, "unit_rate_amount": 150000, "pay_basis": "DAY"}
    b.update(over)
    r = client.post(f"/api/v1/work-logs/{log['work_log_id']}/labor", json=b, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 201, r.text
    return r.json()


def _eq(client, world, log, eq_id, **over):
    b = {"equipment_code_id": eq_id, "ownership_type": "RENTED", "usage_hours": 3, "rate_basis": "HOUR",
         "unit_rate_amount": 30000}
    b.update(over)
    r = client.post(f"/api/v1/work-logs/{log['work_log_id']}/equipment", json=b, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 201, r.text
    return r.json()


def _std_self(rf, world):
    """The farm's standard SELF day rate (100,000 from 2020-01-01), registered once per session."""
    if not getattr(_std_self, "done", False):
        rf.insert("labor_rate_standard", farm_business_id=world["fid"], labor_type="SELF",
                  standard_daily_rate=100000, effective_start_date=date(2020, 1, 1))
        _std_self.done = True


# @trace FR-COST-01
@tc("TC-FR-COST-01-01-IT")
@pytest.mark.parametrize("role", ALLOWED)
@pytest.mark.parametrize("named_farm", [False, True])
def test_list_by_permitted_roles(tc, role, named_farm, get_costs, world, mk_cycle, manual):
    c = mk_cycle()
    row = manual(c)
    params = {"crop_cycle_id": c["crop_cycle_id"]}
    if named_farm:
        params["farm_business_id"] = str(world["fid"])
    r = get_costs(params, role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["total"] == 1 and j["limit"] >= 1 and j["offset"] == 0
    item = j["items"][0]
    assert item["cost_log_id"] == row["cost_log_id"] and item["crop_cycle_id"] == c["crop_cycle_id"]
    assert item["amount"] in (100000, "100000", 100000.0) or float(item["amount"]) == 100000
    assert item["cost_origin"] == "DIRECT" and item["recognition_basis"] == "MANAGEMENT"
    assert item["is_cancelled"] is False and item["incurred_date"] == "2027-05-10"
    assert item["cost_detail_code"] == "OTHER_COST" and item["cost_category"] == "ETC"


# @trace FR-COST-01
@tc("TC-FR-COST-01-02-IT")
def test_list_permissions_and_scope(tc, client, world, get_costs, mk_cycle, manual):
    c = mk_cycle()
    manual(c)
    cid = c["crop_cycle_id"]
    for role in DENIED:
        for fq in (None, str(world["fid"])):
            params = {"crop_cycle_id": cid, **({"farm_business_id": fq} if fq else {})}
            r = get_costs(params, role=role)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, fq, r.text)
    for hdr in (world["h_b"], world["h_lonely"]):  # another account's owner / a user with no account
        assert get_costs({"crop_cycle_id": cid}, headers=hdr).status_code == 403
        assert get_costs({"crop_cycle_id": cid, "farm_business_id": str(world["fid"])}, headers=hdr).status_code == 403
    assert get_costs({"crop_cycle_id": cid, "farm_business_id": str(world["fid_b"])}).status_code == 403
    assert get_costs({"crop_cycle_id": "2027-NOSUCH-RICE-V1-TRANSPLANT_GENERAL-0001"}).status_code == 403  # no hint
    assert get_costs({"crop_cycle_id": NOBODY}).status_code == 403
    r = get_costs({})
    assert r.status_code == 400 and {fe["field"] for fe in r.json()["field_errors"]} == {"crop_cycle_id"}
    assert get_costs({"crop_cycle_id": cid, "farm_business_id": "not-a-uuid"}).status_code == 400
    assert client.get(COSTS, params={"crop_cycle_id": cid}).status_code == 401


# @trace FR-COST-01
@tc("TC-FR-COST-01-06-IT")
def test_three_usages_are_split_by_origin_and_equal_the_cycle_total(tc, client, world, scene, get_costs, get_sum, rf,
                                                                  codes, manual, rows):
    _std_self(rf, world)
    c, log = scene()
    _mat(client, world, log)  # 30,000 (management)
    _lab(client, world, log)  # hired 150,000
    _lab(client, world, log, labor_type="SELF", paid_yn=False, work_days=2, unit_rate_amount=None, pay_basis=None)
    _eq(client, world, log, codes["TRACTOR"])  # rented 90,000
    manual(c, amount=100000)
    r = get_costs({"crop_cycle_id": c["crop_cycle_id"]})
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    by_cat: dict[str, float] = {}
    for i in items:
        by_cat[i["cost_category"]] = by_cat.get(i["cost_category"], 0) + float(i["amount"])
    assert by_cat == {"MATERIAL": 30000, "LABOR": 350000, "EQUIPMENT": 90000, "ETC": 100000}
    sources = {i["source_table"] for i in items}
    assert sources == {"input_usage", "labor_usage", "equipment_usage", None}
    assert all(i["cost_origin"] == "DIRECT" for i in items) and len(items) == 5
    # the list filter by item category and origin
    only = get_costs({"crop_cycle_id": c["crop_cycle_id"], "cost_category": "LABOR"}).json()
    assert only["total"] == 2 and {i["cost_category"] for i in only["items"]} == {"LABOR"}
    direct = get_costs({"crop_cycle_id": c["crop_cycle_id"], "cost_origin": "DIRECT"}).json()
    assert direct["total"] == 5 and get_costs({"crop_cycle_id": c["crop_cycle_id"], "cost_origin": "ALLOCATED"}
                                              ).json()["total"] == 0
    s = get_sum({"crop_cycle_id": c["crop_cycle_id"], "basis": "MANAGEMENT"}).json()
    assert float(s["total_amount"]) == 570000 == sum(float(i["amount"]) for i in items)
    assert {x["cost_category"]: float(x["amount"]) for x in s["by_category"]} == by_cat


# @trace FR-COST-01
@tc("TC-FR-COST-01-07-IT")
@pytest.mark.parametrize("role", ALLOWED)
def test_cash_and_management_totals_follow_the_inclusion_table(tc, role, client, world, scene, get_sum, rf, codes,
                                                               manual, post_cost, good, rows):
    _std_self(rf, world)
    c, log = scene()
    cid = c["crop_cycle_id"]
    _mat(client, world, log)  # usage 30,000: management only
    hired = _lab(client, world, log)  # hired 150,000: cash 150,000 (labor_usage) and management 150,000
    own = _lab(client, world, log, labor_type="SELF", paid_yn=False, work_days=2, unit_rate_amount=None, pay_basis=None)
    _eq(client, world, log, codes["TRACTOR"])  # rented 90,000: both
    manual(c, amount=100000)  # other cost: both
    # purchase of material (CASH row, 30,000: cash only) and depreciation (management only)
    assert post_cost({"crop_cycle_id": cid, "cost_category": "MATERIAL", "cost_detail_code_id": codes["FERTILIZER_COST"],
                      "amount": 30000, "incurred_date": "2027-05-01", "recognition_basis": "CASH"}).status_code == 201
    assert post_cost({"crop_cycle_id": cid, "cost_category": "EQUIPMENT", "cost_detail_code_id": codes[
        "DEPRECIATION_COST"], "amount": 50000, "incurred_date": "2027-05-02"}).status_code == 201
    assert float(hired["cash_cost_amount"]) == 150000 and float(own["cash_cost_amount"]) == 0
    assert float(own["management_cost_amount"]) == 200000
    cash = get_sum({"crop_cycle_id": cid, "basis": "CASH"}, role=role)
    mgmt = get_sum({"crop_cycle_id": cid, "basis": "MANAGEMENT"}, role=role)
    assert cash.status_code == 200 and mgmt.status_code == 200, (cash.text, mgmt.text)
    # cash: other 100,000 + purchase 30,000 + hired labor 150,000 + rental 90,000 (no self labor, depreciation, usage)
    assert float(cash.json()["total_amount"]) == 370000 and cash.json()["basis"] == "CASH"
    # management: 100,000 + usage 30,000 + labor 350,000 + rental 90,000 + depreciation 50,000
    assert float(mgmt.json()["total_amount"]) == 620000 and mgmt.json()["basis"] == "MANAGEMENT"
    labor_cash = next(x for x in cash.json()["by_category"] if x["cost_category"] == "LABOR")
    labor_mgmt = next(x for x in mgmt.json()["by_category"] if x["cost_category"] == "LABOR")
    assert float(labor_cash["amount"]) == 150000 and float(labor_mgmt["amount"]) == 350000
    # the adjustment formula of ADR-0098: management - cash = self labor + depreciation + (usage - purchase)
    assert 620000 - 370000 == 200000 + 50000 + (30000 - 30000)
    assert float(mgmt.json()["cash_total_amount"]) == 370000 and float(cash.json()["management_total_amount"]) == 620000
    assert float(cash.json()["difference_amount"]) == 250000
    # default basis is MANAGEMENT; bad basis is 400
    d = get_sum({"crop_cycle_id": cid}, role=role)
    assert d.status_code == 200 and d.json()["basis"] == "MANAGEMENT"
    bad = get_sum({"crop_cycle_id": cid, "basis": "BOTH"}, role=role)
    assert bad.status_code == 400 and bad.json()["error_code"] == "VALIDATION_FAILED"
    # the list filter by recognition basis shows the stored rows (purchase = CASH; the rest MANAGEMENT)
    from cost_tcmark import COSTS

    lst = client.get(COSTS, params={"crop_cycle_id": cid, "recognition_basis": "CASH"}, headers=world["h"][role]).json()
    assert lst["total"] == 1 and float(lst["items"][0]["amount"]) == 30000


# @trace FR-COST-01
@tc("TC-FR-COST-01-07-IT")
def test_labor_is_never_counted_twice_and_cash_comes_from_labor_usage(tc, client, world, scene, get_sum, rows):
    """One paid labor usage: one cost_log row (MANAGEMENT) and cash_cost_amount on labor_usage. The cash total equals
    labor_usage.cash_cost_amount, never cost_log + labor_usage."""
    c, log = scene()
    lab = _lab(client, world, log, work_days=2, unit_rate_amount=120000)
    n = rows("SELECT count(*) AS n FROM cost_log WHERE source_table='labor_usage' AND source_id=%s",
             (lab["labor_usage_id"],))[0]["n"]
    assert n == 1 and lab["cost_cash_amount"] is None  # one row; the response keeps cost_cash_amount null (memo 51)
    cash = get_sum({"crop_cycle_id": c["crop_cycle_id"], "basis": "CASH"}).json()
    assert float(cash["total_amount"]) == 240000
    # change the usage: the labor_usage figure moves, the total follows exactly once
    r = client.patch(f"/api/v1/labor-usages/{lab['labor_usage_id']}", json={"work_days": 1, "reason": "정정"},
                     headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200, r.text
    assert float(get_sum({"crop_cycle_id": c["crop_cycle_id"], "basis": "CASH"}).json()["total_amount"]) == 120000
    # a cancelled labor usage (work log cancelled) leaves both totals
    rows("UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s", (log["work_log_id"],))
    assert float(get_sum({"crop_cycle_id": c["crop_cycle_id"], "basis": "CASH"}).json()["total_amount"]) == 0


# @trace FR-COST-01
@tc("TC-FR-COST-01-08-IT")
def test_cancelled_costs_are_left_out_of_list_and_totals(tc, get_costs, get_sum, cancel_cost, mk_cycle, manual):
    c = mk_cycle()
    keep = manual(c, amount=40000)
    gone = manual(c, amount=60000)
    assert float(get_sum({"crop_cycle_id": c["crop_cycle_id"], "basis": "MANAGEMENT"}).json()["total_amount"]) == 100000
    assert cancel_cost(gone["cost_log_id"], {"reason": "중복 입력"}).status_code == 200
    for basis in ("CASH", "MANAGEMENT"):
        s = get_sum({"crop_cycle_id": c["crop_cycle_id"], "basis": basis}).json()
        assert float(s["total_amount"]) == 40000, basis
    lst = get_costs({"crop_cycle_id": c["crop_cycle_id"]}).json()
    assert [i["cost_log_id"] for i in lst["items"]] == [keep["cost_log_id"]] and lst["total"] == 1
    inc = get_costs({"crop_cycle_id": c["crop_cycle_id"], "include_cancelled": "true"}).json()
    assert inc["total"] == 2
    cancelled = next(i for i in inc["items"] if i["cost_log_id"] == gone["cost_log_id"])
    assert cancelled["is_cancelled"] is True and cancelled["cancel_reason"] == "중복 입력"
    assert get_costs({"crop_cycle_id": c["crop_cycle_id"], "include_cancelled": "maybe"}).status_code == 400


# @trace FR-COST-01
@tc("TC-FR-COST-01-01-IT")
def test_list_filters_dates_pagination_and_cycle_isolation(tc, get_costs, mk_cycle, manual):
    c = mk_cycle()
    other = mk_cycle()
    manual(other, amount=1)
    for day, amount in (("2027-05-01", 10), ("2027-05-10", 20), ("2027-06-02", 30)):
        manual(c, incurred_date=day, amount=amount)
    allrows = get_costs({"crop_cycle_id": c["crop_cycle_id"]}).json()
    assert allrows["total"] == 3 and [i["incurred_date"] for i in allrows["items"]] == [
        "2027-06-02", "2027-05-10", "2027-05-01"]  # newest first
    may = get_costs({"crop_cycle_id": c["crop_cycle_id"], "date_from": "2027-05-01", "date_to": "2027-05-31"}).json()
    assert may["total"] == 2
    page = get_costs({"crop_cycle_id": c["crop_cycle_id"], "limit": 2, "offset": 1}).json()
    assert page["total"] == 3 and len(page["items"]) == 2 and page["limit"] == 2 and page["offset"] == 1
    assert [i["incurred_date"] for i in page["items"]] == ["2027-05-10", "2027-05-01"]
    for bad in ({"limit": 0}, {"limit": 100000}, {"offset": -1}, {"date_from": "x"},
                {"date_from": "2027-06-01", "date_to": "2027-05-01"}, {"cost_origin": "WHATEVER"},
                {"recognition_basis": "WHATEVER"}):
        r = get_costs({"crop_cycle_id": c["crop_cycle_id"], **bad})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (bad, r.text)
