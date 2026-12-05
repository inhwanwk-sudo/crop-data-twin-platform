"""GET /materials/cost-summary?crop_cycle_id=: cash basis (purchase day) and management basis (usage day), price source
split (actual / standard), cancelled rows out, equal to the cost_log of the cycle (FR-MATERIAL-03; ADR-0012, ADR-0097,
ADR-0098, ADR-0110).

@trace FR-MATERIAL-03
"""
from __future__ import annotations

import pytest
from stk_tcmark import COST_SUMMARY, LOGS, USAGES, tc

ALLOWED = ["FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER"]
DENIED = ["FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _get(client, h, cycle, params=None):
    return client.get(COST_SUMMARY, params={"crop_cycle_id": cycle["crop_cycle_id"], **(params or {})}, headers=h)


# @trace FR-MATERIAL-03
@tc("TC-FR-MATERIAL-03-01-IT")
@pytest.mark.parametrize("role", ALLOWED)
@pytest.mark.parametrize("named_farm", [False, True])
def test_cost_summary_with_the_permission(tc, role, named_farm, client, world, mk_cycle):
    cycle = mk_cycle()
    r = _get(client, world["h"][role], cycle, {"farm_business_id": str(world["fid"])} if named_farm else None)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["crop_cycle_id"] == cycle["crop_cycle_id"]
    assert float(j["management_basis"]["total_amount"]) == 0 and float(j["cash_basis"]["total_amount"]) == 0
    assert j["management_basis"]["by_price_source"] == {} and j["cash_basis"]["by_month"] == {}


# @trace FR-MATERIAL-03
@tc("TC-FR-MATERIAL-03-02-IT")
def test_cost_summary_roles_and_other_accounts_get_403(tc, client, world, mk_cycle):
    cycle = mk_cycle()
    for role in DENIED:
        r = _get(client, world["h"][role], cycle)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
        assert _get(client, world["h"][role], cycle, {"farm_business_id": str(world["fid"])}).status_code == 403
    for h in (world["h_b"], world["h_lonely"]):
        assert _get(client, h, cycle).status_code == 403
        assert _get(client, h, cycle, {"farm_business_id": str(world["fid"])}).status_code == 403
    # a farm in the query that is not the cycle's farm; an unknown cycle is the same 403
    assert _get(client, world["h"]["FARM_OWNER"], cycle, {"farm_business_id": str(world["fid_b"])}).status_code == 403
    r = client.get(COST_SUMMARY, params={"crop_cycle_id": "2027-NOPE-RICE-V1-TRANSPLANT_GENERAL-0001"},
                   headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 403
    # missing / malformed cycle id: 400 (after the permission step), no token: 401
    r = client.get(COST_SUMMARY, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert client.get(COST_SUMMARY, params={"crop_cycle_id": "bad/id"}, headers=world["h"]["FARM_OWNER"]).status_code == 400
    assert client.get(COST_SUMMARY, params={"crop_cycle_id": cycle["crop_cycle_id"]}).status_code == 401
    # a farm worker is refused even when assigned to the cycle, and without any money in the answer
    r = client.get(COST_SUMMARY, params={"farm_business_id": str(world["fid"])}, headers=world["h"]["FIELD_WORKER"])
    assert r.status_code == 403


# @trace FR-MATERIAL-03
@tc("TC-FR-MATERIAL-03-08-IT", "TC-FR-MATERIAL-03-07-UT")
def test_summary_splits_cash_and_management_basis_and_price_source(tc, client, farm, post_stock, stock_body,
                                                                   use_material, mk_cycle, rows):
    h, o = farm["h"]["FARM_OWNER"], farm["owner"]
    cycle = mk_cycle(farm["fid"])
    cid = cycle["crop_cycle_id"]
    # cash: purchase on 2027-04-01 100 x 1000
    assert post_stock(h, stock_body(farm["fid"], txn_date="2027-04-01", crop_cycle_id=cid,
                                    material_name="요약비료")).status_code == 201
    # management: usage on 2027-05-10: 10 x 1200 (actual) and 10 x 1000 (standard)
    assert use_material(h, o, cycle, "요약비료", 10, price=1200).status_code == 201
    log = rows("SELECT work_log_id FROM work_log WHERE crop_cycle_id=%s LIMIT 1", (cid,))[0]["work_log_id"]
    r = client.post(f"{LOGS}/{log}/materials", headers=h, json={
        "material_type": "PESTICIDE", "material_name": "표준농약", "quantity": 10, "unit": "L",
        "unit_price_type": "STANDARD", "unit_price_amount": 1000})
    assert r.status_code == 201, r.text
    # a usage without a price is cost 0, reported as UNKNOWN price source
    r = client.post(f"{LOGS}/{log}/materials", headers=h, json={
        "material_type": "SEED", "material_name": "종자", "quantity": 3, "unit": "kg", "unit_price_type": "ACTUAL"})
    assert r.status_code == 201, r.text
    j = _get(client, h, cycle).json()
    m, c = j["management_basis"], j["cash_basis"]
    assert float(m["total_amount"]) == 22000 and m["usage_count"] == 3
    assert {k: float(v["amount"]) for k, v in m["by_price_source"].items()} == {
        "ACTUAL": 12000.0, "STANDARD": 10000.0, "UNKNOWN": 0.0}
    assert {k: v["count"] for k, v in m["by_price_source"].items()} == {"ACTUAL": 1, "STANDARD": 1, "UNKNOWN": 1}
    assert {k: float(v) for k, v in m["by_material_type"].items()} == {"FERTILIZER": 12000.0, "PESTICIDE": 10000.0,
                                                                         "SEED": 0.0}
    assert {k: float(v) for k, v in m["by_month"].items()} == {"2027-05": 22000.0}
    assert float(c["total_amount"]) == 100000 and c["purchase_count"] == 1
    assert {k: float(v) for k, v in c["by_month"].items()} == {"2027-04": 100000.0}
    # the figures are the cycle's cost_log rows, nothing else
    cl = rows("SELECT recognition_basis, sum(amount) AS s FROM cost_log WHERE crop_cycle_id=%s AND cancelled_at IS NULL"
              " GROUP BY 1", (cid,))
    assert {x["recognition_basis"]: float(x["s"]) for x in cl} == {"CASH": 100000.0, "MANAGEMENT": 22000.0}
    chk = m["source_check"]
    assert float(chk["cost_log_total"]) == 22000 and float(chk["input_usage_total"]) == 22000 and chk["matches"] is True


# @trace FR-MATERIAL-03
def test_cancelled_usage_and_other_cycles_are_not_in_the_summary(client, farm, use_material, mk_cycle, rows):
    h, o = farm["h"]["FARM_OWNER"], farm["owner"]
    cycle, other = mk_cycle(farm["fid"]), mk_cycle(farm["fid"])
    keep = use_material(h, o, cycle, "유지", 10, price=100).json()
    gone = use_material(h, o, cycle, "취소", 10, price=900).json()
    use_material(h, o, other, "남의작형", 10, price=5000)
    assert client.patch(f"{USAGES}/{gone['input_usage_id']}", json={"quantity": 0, "reason": "오류"}, headers=h
                        ).status_code == 200
    m = _get(client, h, cycle).json()["management_basis"]
    assert float(m["total_amount"]) == 1000 and m["usage_count"] == 1, m
    assert float(m["source_check"]["input_usage_total"]) == 1000 and m["source_check"]["matches"] is True
    # a quantity correction moves the summary; the month is the usage date
    client.patch(f"{USAGES}/{keep['input_usage_id']}", json={"quantity": 20, "reason": "정정"}, headers=h)
    assert float(_get(client, h, cycle).json()["management_basis"]["total_amount"]) == 2000


# @trace FR-MATERIAL-03
def test_a_cancelled_purchase_cost_is_left_out_of_the_cash_basis(client, farm, post_stock, stock_body, mk_cycle, rows):
    h = farm["h"]["FARM_OWNER"]
    cycle = mk_cycle(farm["fid"])
    r = post_stock(h, stock_body(farm["fid"], crop_cycle_id=cycle["crop_cycle_id"], txn_date="2027-04-01"))
    rows("UPDATE cost_log SET cancelled_at=now(), cancel_reason='t' WHERE cost_log_id=%s", (r.json()["cost_log_id"],))
    c = _get(client, h, cycle).json()["cash_basis"]
    assert float(c["total_amount"]) == 0 and c["purchase_count"] == 0
