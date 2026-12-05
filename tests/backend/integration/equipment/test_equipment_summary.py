"""GET /equipment/cost-summary?crop_cycle_id=: totals per cycle split by owned/rented, basis and equipment, cancelled rows
left out, permissions (FR-EQUIP-02; ADR-0053, ADR-0054, ADR-0057).

@trace FR-EQUIP-02
"""
from __future__ import annotations

from eq_tcmark import NOBODY, tc

URL = "/api/v1/equipment/cost-summary"


def _fill(post_eq, patch_eq, log, eq_ids):
    """Rented tractor 3 h x 30,000 = 90,000 (HOUR), rented drone 5,000 m2 x 12 = 60,000 (AREA), owned combine 2 h
    without a rate, rented truck flat 150,000, plus one tractor row corrected to zero (cancelled)."""
    mk = lambda **b: post_eq(log, b)
    assert mk(equipment_code_id=eq_ids["TRACTOR"], ownership_type="RENTED", usage_hours=3, rate_basis="HOUR",
              unit_rate_amount=30000).status_code == 201
    assert mk(equipment_code_id=eq_ids["DRONE"], ownership_type="RENTED", usage_area_m2=5000, rate_basis="AREA",
              unit_rate_amount=12).status_code == 201
    assert mk(equipment_code_id=eq_ids["COMBINE"], ownership_type="OWNED", usage_hours=2).status_code == 201
    assert mk(equipment_code_id=eq_ids["TRUCK"], ownership_type="RENTED", usage_hours=1, rate_basis="FLAT",
              unit_rate_amount=150000).status_code == 201
    wrong = mk(equipment_code_id=eq_ids["TRACTOR"], ownership_type="RENTED", usage_hours=9, rate_basis="HOUR",
               unit_rate_amount=1000000).json()["equipment_usage_id"]
    assert patch_eq(wrong, {"usage_hours": 0, "usage_area_m2": 0, "reason": "잘못 추가"}).status_code == 200


# @trace FR-EQUIP-02
@tc("TC-FR-EQUIP-02-01-IT", "TC-FR-EQUIP-02-07-IT")
def test_summary_per_cycle_by_ownership_basis_and_equipment(tc, get_summary, post_eq, patch_eq, world, scene, mk_log,
                                                             rows, eq_ids):
    c, log = scene()
    _fill(post_eq, patch_eq, log, eq_ids)
    second = mk_log(c, world["users"]["FARM_OWNER"])  # a second log of the same cycle counts too
    assert post_eq(second, {"equipment_code_id": eq_ids["TRACTOR"], "ownership_type": "RENTED", "usage_hours": 1,
                            "rate_basis": "HOUR", "unit_rate_amount": 30000}).status_code == 201
    cancelled_log = mk_log(c, world["users"]["FARM_OWNER"])  # usage of a cancelled work log drops out
    assert post_eq(cancelled_log, {"equipment_code_id": eq_ids["DRONE"], "ownership_type": "RENTED", "usage_hours": 5,
                                   "rate_basis": "HOUR", "unit_rate_amount": 99999}).status_code == 201
    rows("UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s",
         (cancelled_log["work_log_id"],))
    _c2, log2 = scene()  # another cycle never mixes in
    assert post_eq(log2, {"equipment_code_id": eq_ids["TRACTOR"], "ownership_type": "OWNED", "usage_hours": 100}
                   ).status_code == 201
    for role in ("FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER"):
        r = get_summary({"crop_cycle_id": c["crop_cycle_id"]}, role=role)
        assert r.status_code == 200, (role, r.text)
        j = r.json()
        assert j["crop_cycle_id"] == c["crop_cycle_id"]
        t = j["totals"]
        assert t["usage_count"] == 5 and float(t["usage_hours"]) == 7 and float(t["usage_area_m2"]) == 5000
        assert float(t["total_cost_amount"]) == 330000  # 90,000 + 60,000 + 0 + 150,000 + 30,000
        own = {i["ownership_type"]: i for i in j["by_ownership"]}
        assert set(own) == {"OWNED", "RENTED"}  # rented machines never mix into owned ones
        assert own["OWNED"]["usage_count"] == 1 and float(own["OWNED"]["total_cost_amount"]) == 0
        assert own["RENTED"]["usage_count"] == 4 and float(own["RENTED"]["total_cost_amount"]) == 330000
        assert float(own["RENTED"]["usage_hours"]) == 5 and float(own["RENTED"]["usage_area_m2"]) == 5000
        basis = {i["rate_basis"]: i for i in j["by_rate_basis"]}
        assert float(basis["HOUR"]["total_cost_amount"]) == 120000 and basis["HOUR"]["usage_count"] == 2
        assert float(basis["AREA"]["total_cost_amount"]) == 60000
        assert float(basis["FLAT"]["total_cost_amount"]) == 150000
        assert basis[None]["usage_count"] == 1 and float(basis[None]["total_cost_amount"]) == 0
        eqs = {i["equipment_code"]: i for i in j["by_equipment"]}
        assert set(eqs) == {"TRACTOR", "DRONE", "COMBINE", "TRUCK"}
        assert eqs["TRACTOR"]["equipment_code_id"] == eq_ids["TRACTOR"] and eqs["TRACTOR"]["equipment_name"] == "트랙터"
        assert eqs["TRACTOR"]["usage_count"] == 2 and float(eqs["TRACTOR"]["total_cost_amount"]) == 120000
    # the figures agree with the live direct cost rows of the cycle (cancelled rows are not summed)
    live = rows("""SELECT sum(amount) AS s FROM cost_log WHERE crop_cycle_id=%s AND source_table='equipment_usage'
                      AND cancelled_at IS NULL""", (c["crop_cycle_id"],))[0]["s"]
    assert float(live) == 330000 + 499995  # the cancelled work log's cost row is still live until WO-209 cascades
    empty = get_summary({"crop_cycle_id": scene()[0]["crop_cycle_id"]})
    assert empty.status_code == 200 and empty.json()["totals"]["usage_count"] == 0
    assert empty.json()["by_ownership"] == [] and float(empty.json()["totals"]["total_cost_amount"]) == 0


# @trace FR-EQUIP-02
@tc("TC-FR-EQUIP-02-02-IT")
def test_summary_permissions_and_scope(tc, client, world, get_summary, scene, mk_cycle):
    c, _log = scene()
    cid = c["crop_cycle_id"]
    for role in ("FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        for q in (None, str(world["fid"])):
            params = {"crop_cycle_id": cid, **({"farm_business_id": q} if q else {})}
            r = get_summary(params, role=role)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, q, r.text)
    for hdr in (world["h_b"], world["h_lonely"]):
        assert client.get(URL, params={"crop_cycle_id": cid}, headers=hdr).status_code == 403
        assert client.get(URL, params={"crop_cycle_id": cid, "farm_business_id": str(world["fid"])},
                          headers=hdr).status_code == 403
    assert get_summary({"crop_cycle_id": cid, "farm_business_id": str(world["fid_b"])}).status_code == 403
    assert get_summary({"crop_cycle_id": cid, "farm_business_id": str(world["fid"])}).status_code == 200
    assert get_summary({"crop_cycle_id": "2027-NOSUCH-RICE-V1-TRANSPLANT_GENERAL-0001"}).status_code == 403
    assert get_summary({"crop_cycle_id": NOBODY}).status_code == 403
    r = get_summary({})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert {fe["field"] for fe in r.json()["field_errors"]} == {"crop_cycle_id"}
    assert get_summary({"crop_cycle_id": ""}).status_code == 400
    assert get_summary({"crop_cycle_id": cid, "farm_business_id": "not-a-uuid"}).status_code == 400
    assert client.get(URL, params={"crop_cycle_id": cid}).status_code == 401
