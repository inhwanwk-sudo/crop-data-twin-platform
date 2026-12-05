"""Internal cost per kg for the risk entry form (WO-411; FR-RISK-01; ADR-0107, API spec Extended v1.10 sections 8 and 0.0.7 E).

* ``GET /crop-cycles/{id}/unit-cost``: profit_summary.total_cost_amount (net of the operating-offset subsidy, ADR-0156)
  divided by the sum of the live marketable quantity of the cycle (cancelled harvests are out); no quantity -> null.
* ``GET /crops/{id}/unit-cost``: the production-weighted average over the cycles of one crop in one account:
  sum of the cycle costs divided by the sum of the cycle quantities; a cycle without marketable quantity is left out and
  counted in ``excluded_cycle_count``; cancelled cycles are not part of the crop at all.
"""
from __future__ import annotations

import pytest
from mr_tcmark import NOBODY, tc

VIEW = ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER"]
NO_VIEW = ["FIELD_WORKER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN", "OTHER_FO", "LONELY_FO"]


def _uc(api, cycle, role="FARM_OWNER", **kw):
    return api("GET", f"/crop-cycles/{cycle['crop_cycle_id']}/unit-cost", role, **kw)


# ---------------------------------------------------------------- one cycle
@tc("TC-FR-RISK-01-01-IT")
@pytest.mark.parametrize("role", VIEW)
def test_cycle_unit_cost_happy(tc, api, mk_cycle, mk_money, role):
    cycle = mk_cycle()
    mk_money(cycle, 3_000_000, 3_000)
    r = _uc(api, cycle, role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["crop_cycle_id"] == cycle["crop_cycle_id"]
    assert j["internal_cost_per_kg"] == pytest.approx(1000.0)
    assert j["total_cost_amount"] == pytest.approx(3_000_000) and j["marketable_qty"] == pytest.approx(3_000)
    assert j["basis"] == "MANAGEMENT"


@tc("TC-FR-RISK-01-01-IT")
def test_cycle_unit_cost_equals_the_profit_summary_cost_over_the_marketable_total(tc, api, engine, mk_cycle, mk_money):
    from app.modules.harvest import marketable_qty_total
    from app.modules.profit import get_profit_summary

    cycle = mk_cycle()
    mk_money(cycle, 1_234_567, 777)
    cid = cycle["crop_cycle_id"]
    with engine.connect() as conn:
        cost = get_profit_summary(conn, cid)["total_cost_amount"]
        qty = marketable_qty_total(conn, cid)
        conn.rollback()
    j = _uc(api, cycle).json()
    assert j["total_cost_amount"] == pytest.approx(float(cost)) and j["marketable_qty"] == pytest.approx(float(qty))
    assert j["internal_cost_per_kg"] == pytest.approx(round(float(cost) / float(qty), 2), abs=0.005)


@tc("TC-FR-RISK-01-01-IT", "TC-FR-RISK-01-10-UT")
def test_cycle_unit_cost_without_quantity_is_null_and_not_an_error(tc, api, mk_cycle, mk_money):
    cycle = mk_cycle()
    mk_money(cycle, 500_000, None)  # cost, no harvest
    j = _uc(api, cycle).json()
    assert j["internal_cost_per_kg"] is None and j["marketable_qty"] == 0 and j["total_cost_amount"] == pytest.approx(500_000)
    empty = mk_cycle()  # nothing at all
    j = _uc(api, empty).json()
    assert j["internal_cost_per_kg"] is None and j["total_cost_amount"] == 0 and j["marketable_qty"] == 0


@tc("TC-FR-RISK-01-10-UT", "TC-FR-RISK-01-01-IT")
def test_cycle_unit_cost_leaves_cancelled_rows_out(tc, api, rf, rows, mk_cycle, mk_money):
    cycle = mk_cycle()
    mk_money(cycle, 3_000_000, 3_000)
    extra_cost, extra_harvest = mk_money(cycle, 7_000_000, 1_000)
    rows("UPDATE cost_log SET cancelled_at = now(), cancel_reason = '테스트' WHERE cost_log_id = %s",
         (str(extra_cost["cost_log_id"]),))
    rows("UPDATE harvest_log SET cancelled_at = now(), cancel_reason = '테스트' WHERE harvest_log_id = %s",
         (str(extra_harvest["harvest_log_id"]),))
    j = _uc(api, cycle).json()
    assert j["total_cost_amount"] == pytest.approx(3_000_000) and j["marketable_qty"] == pytest.approx(3_000)
    assert j["internal_cost_per_kg"] == pytest.approx(1000.0)


@tc("TC-FR-RISK-01-01-IT")
def test_cycle_unit_cost_is_net_of_operating_offset_subsidy(tc, api, rf, mk_cycle, mk_money):
    """total_cost is the profit module's figure: an operating-offset subsidy lowers it (ADR-0156 section 5)."""
    cycle = mk_cycle()
    mk_money(cycle, 3_000_000, 3_000)
    plain = _uc(api, cycle).json()
    assert plain["total_cost_amount"] == pytest.approx(3_000_000)
    from app.modules.profit import get_profit_summary  # noqa: F401  (the module is the source of the figure)

    rf.insert("cost_log", crop_cycle_id=cycle["crop_cycle_id"], cost_category="ETC", cost_origin="DIRECT",
              amount=300_000, subsidy_type_code="OPERATING_OFFSET", subsidy_name="경영 보조금",
              recognition_basis="MANAGEMENT", incurred_date="2027-05-10")
    after = _uc(api, cycle).json()
    assert after["total_cost_amount"] == pytest.approx(2_700_000)
    assert after["internal_cost_per_kg"] == pytest.approx(900.0)


@tc("TC-FR-RISK-01-09-IT")
@pytest.mark.parametrize("role", NO_VIEW)
def test_cycle_unit_cost_denied(tc, api, mk_cycle, role):
    r = _uc(api, mk_cycle(), role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text


@tc("TC-FR-RISK-01-09-IT")
def test_cycle_unit_cost_other_account_unknown_and_malformed(tc, api, mk_cycle):
    foreign = mk_cycle("B")
    assert _uc(api, foreign, "FARM_OWNER").status_code == 403
    assert _uc(api, mk_cycle(), "OTHER_FO").status_code == 403
    ghost = {"crop_cycle_id": "2027-NOSUCH-RICE-V1-TRANSPLANT_GENERAL-0001"}
    assert _uc(api, ghost).status_code in (403, 404)
    assert _uc(api, {"crop_cycle_id": "bad id"}).status_code in (400, 403, 404)


# ---------------------------------------------------------------- one crop (ADR-0107)
@tc("TC-FR-RISK-01-15-UT", "TC-FR-RISK-01-01-IT")
def test_crop_unit_cost_is_the_production_weighted_average(tc, api, mk_crop, mk_cycle, mk_money):
    crop = mk_crop()
    a, b = mk_cycle(crop=crop), mk_cycle(crop=crop)
    mk_money(a, 3_000_000, 3_000)  # 1,000 won/kg
    mk_money(b, 1_300_000, 1_000)  # 1,300 won/kg
    r = api("GET", f"/crops/{crop['crop_id']}/unit-cost")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["crop_id"] == str(crop["crop_id"])
    assert j["internal_cost_per_kg"] == pytest.approx(1075.0)  # not the plain average, 1,150
    assert j["total_cost_amount"] == pytest.approx(4_300_000) and j["total_marketable_qty"] == pytest.approx(4_000)
    assert j["included_cycle_count"] == 2 and j["excluded_cycle_count"] == 0
    by_cycle = {c["crop_cycle_id"]: c for c in j["cycles"]}
    assert by_cycle[a["crop_cycle_id"]]["internal_cost_per_kg"] == pytest.approx(1000.0)
    assert by_cycle[b["crop_cycle_id"]]["internal_cost_per_kg"] == pytest.approx(1300.0)


@tc("TC-FR-RISK-01-15-UT")
def test_crop_unit_cost_excludes_zero_quantity_cycles_and_says_so(tc, api, mk_crop, mk_cycle, mk_money):
    crop = mk_crop()
    a, b, c = mk_cycle(crop=crop), mk_cycle(crop=crop), mk_cycle(crop=crop)
    mk_money(a, 3_000_000, 3_000)
    mk_money(b, 1_300_000, 1_000)
    mk_money(c, 900_000, None)  # money spent, nothing marketable (yet)
    j = api("GET", f"/crops/{crop['crop_id']}/unit-cost").json()
    assert j["internal_cost_per_kg"] == pytest.approx(1075.0)
    assert j["included_cycle_count"] == 2 and j["excluded_cycle_count"] == 1
    assert {x["crop_cycle_id"] for x in j["cycles"]} == {a["crop_cycle_id"], b["crop_cycle_id"]}


@tc("TC-FR-RISK-01-15-UT")
def test_crop_unit_cost_counts_only_this_account_and_live_cycles(tc, api, mk_crop, mk_cycle, mk_money):
    crop = mk_crop()
    mine = mk_cycle(crop=crop)
    mk_money(mine, 3_000_000, 3_000)
    foreign = mk_cycle("B", crop=crop)  # same crop, another account: never part of this account's average
    mk_money(foreign, 90_000_000, 1_000)
    cancelled = mk_cycle(crop=crop, status="CANCELLED")
    mk_money(cancelled, 50_000_000, 500)
    j = api("GET", f"/crops/{crop['crop_id']}/unit-cost").json()
    assert j["internal_cost_per_kg"] == pytest.approx(1000.0)
    assert j["included_cycle_count"] == 1 and j["excluded_cycle_count"] == 0
    theirs = api("GET", f"/crops/{crop['crop_id']}/unit-cost", "OTHER_FO").json()
    assert theirs["internal_cost_per_kg"] == pytest.approx(90_000.0)


@tc("TC-FR-RISK-01-15-UT")
def test_crop_without_any_quantity_is_null_and_unknown_crop_is_404(tc, api, mk_crop, mk_cycle, mk_money):
    crop = mk_crop()
    mk_money(mk_cycle(crop=crop), 100, None)
    j = api("GET", f"/crops/{crop['crop_id']}/unit-cost").json()
    assert j["internal_cost_per_kg"] is None and j["included_cycle_count"] == 0 and j["excluded_cycle_count"] == 1
    assert api("GET", f"/crops/{NOBODY}/unit-cost").status_code == 404
    assert api("GET", "/crops/not-a-uuid/unit-cost").status_code == 404


@tc("TC-FR-RISK-01-09-IT")
@pytest.mark.parametrize("role", [r for r in NO_VIEW if r != "OTHER_FO"])  # a foreign owner has its own account
def test_crop_unit_cost_denied(tc, api, mk_crop, role):
    r = api("GET", f"/crops/{mk_crop()['crop_id']}/unit-cost", role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text


@tc("TC-FR-RISK-01-09-IT")
def test_crop_unit_cost_of_a_two_account_member_needs_the_account(tc, api, mk_crop, mk_cycle, mk_money, world):
    crop = mk_crop()
    mk_money(mk_cycle(crop=crop), 3_000_000, 3_000)
    r = api("GET", f"/crops/{crop['crop_id']}/unit-cost", "BOTH_FO")
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    r = api("GET", f"/crops/{crop['crop_id']}/unit-cost", "BOTH_FO", params={"farm_business_id": str(world["fid"])})
    assert r.status_code == 200 and r.json()["internal_cost_per_kg"] == pytest.approx(1000.0)
    r = api("GET", f"/crops/{crop['crop_id']}/unit-cost", "FARM_OWNER", params={"farm_business_id": str(world["fid_b"])})
    assert r.status_code == 403
