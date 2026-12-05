"""GET /crop-cycles/{id}/profit-summary and POST .../recalculate: permissions, shapes, the two bases, rate, subsidies,
confirmation state, breakeven, targets, notices (FR-PROFIT-01, 02, 04, 06, 07, 08, 09; ADR-0015, 0055, 0098, 0101,
0110, 0156, 0176; WO-308).

@trace FR-PROFIT-01, FR-PROFIT-02, FR-PROFIT-04, FR-PROFIT-06, FR-PROFIT-07, FR-PROFIT-08, FR-PROFIT-09
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from confirm_tcmark import NOBODY, tc
from profit_fixtures import DENIED, NOBODY_CYCLE, VIEWERS

ALL_FR = ("01", "02", "04", "06", "07", "08", "09")
HAPPY = tuple(f"TC-FR-PROFIT-{n}-01-IT" for n in ALL_FR)
PERM = tuple(f"TC-FR-PROFIT-{n}-02-IT" for n in ("02", "04", "06", "07", "08", "09")) + ("TC-FR-PROFIT-01-03-IT",)
MONEY = {"total_cost_amount", "total_sales_amount", "net_profit_amount", "profit_rate_pct", "other_income_amount",
         "subsidy_breakdown", "breakeven_qty_kg", "breakeven_price_per_kg", "settled_amount", "received_amount",
         "by_basis", "target_gap"}


def D(v) -> Decimal:
    return Decimal(str(v))


@pytest.fixture()
def scene(mk_cost, settled, confirmed_sale, settle):
    """scene() -> (cycle, sale, settlement): cost 4,100,000, one confirmed and settled sale of 3,296 kg x 2,500."""

    def _s():
        c, sale, st = settled(qty=3296, price=2500)
        mk_cost(c, 4100000)
        return c, sale, st

    return _s


# ---- happy path -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", VIEWERS)
@pytest.mark.parametrize("with_farm", [False, True])
@tc(*HAPPY)
def test_roles_with_profit_view_read_the_summary(tc, role, with_farm, scene, get_profit, world):
    c, _, _ = scene()
    r = get_profit(c["crop_cycle_id"], role=role, farm_query=str(world["fid"]) if with_farm else None)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["crop_cycle_id"] == c["crop_cycle_id"] and j["basis"] == "MANAGEMENT" and j["profit_basis"] == "MANAGEMENT"
    assert D(j["total_cost_amount"]) == 4100000 and D(j["total_sales_amount"]) == 8240000
    assert D(j["net_profit_amount"]) == 4140000 and D(j["profit_rate_pct"]) == D("50.2")
    assert j["profit_rate_reason"] is None and j["data_notice"] is None
    assert set(j["subsidy_breakdown"]) == {"operating_offset_amount", "income_offset_amount", "asset_investment_amount"}
    assert {"breakeven_qty_kg", "breakeven_price_per_kg", "breakeven_unavailable_reason", "target_gap",
            "confirmation_status", "confirmation_label", "calculated_at", "by_basis"} <= set(j)
    assert j["loss_factors"] == []  # Extended is not built: empty, never an error (ADR-0055)
    assert set(j["by_basis"]) == {"CASH", "MANAGEMENT"}


@pytest.mark.parametrize("role", VIEWERS)
@tc("TC-FR-PROFIT-01-02-IT")
def test_recalculate_upserts_both_bases_and_returns_the_summary(tc, role, scene, recalc, stored, world):
    c, _, _ = scene()
    r = recalc(c["crop_cycle_id"], role=role)
    assert r.status_code == 200, r.text
    assert D(r.json()["net_profit_amount"]) == 4140000
    rows_ = stored(c["crop_cycle_id"])
    assert set(rows_) == {"CASH", "MANAGEMENT"}
    for basis in ("CASH", "MANAGEMENT"):
        row = rows_[basis]
        assert row["total_cost_amount"] == 4100000 and row["total_sales_amount"] == 8240000
        assert row["net_profit_amount"] == 4140000 and row["profit_rate_pct"] == Decimal("50.2")
        assert row["confirmation_status"] == "CONFIRMED"
    # a second call changes nothing but the time stamp: still one row per basis
    assert recalc(c["crop_cycle_id"], role=role, farm_query=str(world["fid"])).status_code == 200
    assert len(stored(c["crop_cycle_id"])) == 2


# ---- permissions -----------------------------------------------------------------------------------------------

@tc(*PERM)
def test_roles_without_profit_view_and_other_accounts_are_refused(tc, scene, get_profit, recalc, world):
    c, _, _ = scene()
    cid = c["crop_cycle_id"]
    for role in DENIED:
        for fq in (None, str(world["fid"])):
            r = get_profit(cid, role=role, farm_query=fq)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, fq, r.text)
            assert not (MONEY & set(r.json())), "a refused call must not carry amounts"
        assert recalc(cid, role=role).status_code == 403
    for hdr in (world["h_b"], world["h_lonely"]):  # another account's owner / a user with no account
        assert get_profit(cid, headers=hdr).status_code == 403
        assert get_profit(cid, headers=hdr, farm_query=str(world["fid"])).status_code == 403
        assert recalc(cid, headers=hdr).status_code == 403
    assert get_profit(cid, farm_query=str(world["fid_b"])).status_code == 403  # the cycle is not that account's
    assert get_profit(NOBODY_CYCLE).status_code == 403  # no hint whether the cycle exists
    assert get_profit(NOBODY).status_code == 403
    assert get_profit(cid, farm_query="not-a-uuid").status_code == 400
    assert get_profit(cid, headers={}).status_code == 401


@tc("TC-FR-PROFIT-01-03-IT", "TC-FR-PROFIT-09-02-IT")
def test_a_field_worker_gets_403_with_or_without_money_in_the_request(tc, scene, get_profit, recalc, mk_cycle, rows):
    c, _, _ = scene()
    cid = c["crop_cycle_id"]
    before = rows("SELECT count(*) AS n FROM profit_summary")[0]["n"]
    r = recalc(cid, role="FIELD_WORKER", body={"net_profit_amount": 1, "total_sales_amount": 2})
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert get_profit(cid, role="FIELD_WORKER", params={"net_profit_amount": 1}).status_code == 403
    assert rows("SELECT count(*) AS n FROM profit_summary")[0]["n"] == before  # nothing was written


@tc("TC-FR-PROFIT-01-03-IT")
def test_the_summary_is_never_writable_through_the_api(tc, scene, client, world):
    c, _, _ = scene()
    base = f"/api/v1/crop-cycles/{c['crop_cycle_id']}/profit-summary"
    for method in ("PUT", "PATCH", "DELETE", "POST"):
        r = client.request(method, base, headers=world["h"]["FARM_OWNER"])
        assert r.status_code in (404, 405), (method, r.status_code)


# ---- FR-PROFIT-01 / 02: figures and the two bases --------------------------------------------------------------------

@tc("TC-FR-PROFIT-01-08-IT")
def test_get_and_recalculate_agree_and_follow_every_write_at_once(tc, mk_cost, mk_sale, confirm, settle, pay,
                                                                    cancel_pay, get_profit, recalc, stored, stocked):
    """Read-through: the figures follow cost, sale, settlement and payment writes with no extra call (the manual
    recalculation gives the same values and stores them)."""
    c = stocked()
    cid = c["crop_cycle_id"]

    def now(role="FARM_OWNER"):
        j = get_profit(cid, role=role).json()
        again = recalc(cid, role=role).json()
        for key in ("total_cost_amount", "total_sales_amount", "net_profit_amount", "profit_rate_pct",
                    "confirmation_status", "settled_amount", "received_amount", "breakeven_qty_kg"):
            assert j[key] == again[key], key
        return j

    j = now()
    assert D(j["total_sales_amount"]) == 0 and D(j["total_cost_amount"]) == 0
    mk_cost(c, 1000000)
    assert D(now()["total_cost_amount"]) == 1000000
    sale = mk_sale(c, role="FARM_MANAGER", sold_qty=1000, unit_price_amount=2500)
    j = now()
    assert D(j["total_sales_amount"]) == 2500000 and j["confirmation_status"] == "PROVISIONAL"
    assert j["breakeven_qty_kg"] is None and j["breakeven_unavailable_reason"] == "NO_CONFIRMED_SALES"  # not confirmed
    assert confirm(sale["sales_log_id"], role="SALES_MANAGER").status_code == 200
    j = now()
    assert D(j["breakeven_qty_kg"]) == 400 and D(j["breakeven_price_per_kg"]) == 1000  # 1,000,000 / 2,500 ; / 1,000 kg
    r = settle(sale["sales_log_id"], role="FARM_OWNER")
    assert r.status_code == 201, r.text
    st = r.json()
    j = now()
    assert j["confirmation_status"] == "CONFIRMED" and D(j["settled_amount"]) == 2000000
    # realized price is net of the settlement deductions: 2,000,000 / 1,000 kg = 2,000 -> 1,000,000 / 2,000 = 500 kg
    assert D(j["breakeven_qty_kg"]) == 500 and D(j["breakeven_price_per_kg"]) == 1000
    p = pay(st["settlement_log_id"], body={"paid_amount": 1200000, "paid_at": "2027-11-20", "payment_method": "계좌"})
    assert p.status_code == 201, p.text
    j = now()
    assert D(j["received_amount"]) == 1200000 and D(j["outstanding_amount"]) == 800000
    assert cancel_pay(p.json()["payment_log_id"]).status_code == 200
    assert D(now()["received_amount"]) == 0
    row = stored(cid)["MANAGEMENT"]
    assert row["total_sales_amount"] == 2500000 and row["confirmation_status"] == "CONFIRMED"


@tc("TC-FR-PROFIT-02-07-IT")
@pytest.mark.parametrize("param", ["basis", "profit_basis"])
def test_basis_query_picks_the_basis_and_a_wrong_value_is_400(tc, param, scene, get_profit, mk_cost, mk_labor):
    c, _, _ = scene()
    mk_labor(c, cash=0, management=120000, labor_type="SELF")  # self labor: management only
    cid = c["crop_cycle_id"]
    cash = get_profit(cid, params={param: "CASH"})
    mgmt = get_profit(cid, params={param: "MANAGEMENT"})
    assert cash.status_code == 200 and mgmt.status_code == 200
    assert cash.json()["basis"] == "CASH" and mgmt.json()["basis"] == "MANAGEMENT"
    assert D(cash.json()["total_cost_amount"]) == 4100000
    assert D(mgmt.json()["total_cost_amount"]) == 4220000
    assert D(cash.json()["net_profit_amount"]) - D(mgmt.json()["net_profit_amount"]) == 120000
    both = cash.json()["by_basis"]
    assert D(both["CASH"]["net_profit_amount"]) - D(both["MANAGEMENT"]["net_profit_amount"]) == 120000
    assert D(cash.json()["basis_comparison"]["net_profit_difference_amount"]) == 120000
    for bad in ("BOTH", "cash", "", "MANAGEMENT;DROP"):
        r = get_profit(cid, params={param: bad})
        assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY", (bad, r.text)
    r = get_profit(cid, params={"basis": "CASH", "profit_basis": "MANAGEMENT"})
    assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY"
    assert get_profit(cid, params={"basis": "CASH", "profit_basis": "CASH"}).status_code == 200


@tc("TC-FR-PROFIT-02-01-IT", "TC-FR-PROFIT-01-07-IT")
def test_cash_and_management_costs_follow_the_inclusion_table_and_labor_is_counted_once(
    tc, stocked, mk_cost, mk_labor, get_profit, mk_sale, confirm
):
    c = stocked()
    cid = c["crop_cycle_id"]
    mk_cost(c, 100000)  # other cost: both bases
    mk_cost(c, 30000, basis="CASH", category="MATERIAL")  # material purchase: cash only
    mk_cost(c, 20000, basis="MANAGEMENT", category="MATERIAL")  # material usage: management only
    mk_labor(c, cash=150000, management=150000)  # hired: one cost_log row + labor_usage.cash_cost_amount
    mk_labor(c, cash=0, management=200000, labor_type="SELF")
    mk_labor(c, cash=999999, management=999999, cancelled_log=True)  # the work log is cancelled: out of both
    mk_cost(c, 77777, cancelled=True)  # cancelled cost row
    j = get_profit(cid, params={"basis": "CASH"}).json()
    assert D(j["total_cost_amount"]) == 100000 + 30000 + 150000  # labor cash once, from labor_usage
    j = get_profit(cid, params={"basis": "MANAGEMENT"}).json()
    assert D(j["total_cost_amount"]) == 100000 + 20000 + 150000 + 200000  # labor once, from the cost_log rows
    cmp = j["basis_comparison"]
    # ADR-0098 section 2: management - cash = self labor + (usage - purchase) = 200,000 + (20,000 - 30,000)
    assert D(cmp["cost_difference_amount"]) == 190000
    assert D(j["by_basis"]["MANAGEMENT"]["total_cost_amount"]) - D(j["by_basis"]["CASH"]["total_cost_amount"]) == 190000


@tc("TC-FR-PROFIT-01-04-IT")
def test_cancelled_sales_and_costs_are_left_out_and_a_sale_cancel_moves_the_figures(
    tc, mk_cost, cancel_sale, get_profit, mk_sale, stocked
):
    c = stocked()
    mk_cost(c, 500000)
    s1 = mk_sale(c, role="FARM_MANAGER", sold_qty=100, unit_price_amount=2000)
    s2 = mk_sale(c, role="FARM_MANAGER", sold_qty=200, unit_price_amount=2000)
    assert D(get_profit(c["crop_cycle_id"]).json()["total_sales_amount"]) == 600000
    assert cancel_sale(s2["sales_log_id"]).status_code == 200
    j = get_profit(c["crop_cycle_id"]).json()
    assert D(j["total_sales_amount"]) == 200000 and D(j["net_profit_amount"]) == -300000
    assert D(j["profit_rate_pct"]) == D("-150.0")
    assert s1  # the live sale stays


# ---- FR-PROFIT-01 rate, FR-COST-04 subsidies -------------------------------------------------------------------------

@tc("TC-FR-PROFIT-01-09-IT")
def test_rate_is_null_with_no_sales_reason_and_no_server_error(tc, stocked, mk_cost, get_profit):
    c = stocked()
    mk_cost(c, 300)
    j = get_profit(c["crop_cycle_id"]).json()
    assert j["profit_rate_pct"] is None and j["profit_rate_reason"] == "NO_SALES"
    assert D(j["net_profit_amount"]) == -300


@tc("TC-FR-PROFIT-01-07-IT")
def test_the_three_subsidy_types_are_shown_apart_and_follow_the_adr_0156_rule(tc, stocked, mk_cost, mk_subsidy,
                                                                               mk_sale, confirm, get_profit):
    c = stocked()
    mk_cost(c, 1000000)
    mk_subsidy(c, "OPERATING_OFFSET", 100000)
    mk_subsidy(c, "INCOME_OFFSET", 50000)
    mk_subsidy(c, "ASSET_INVESTMENT", 700000)
    mk_subsidy(c, "ASSET_INVESTMENT", 111, cancelled=True)
    sale = mk_sale(c, role="FARM_MANAGER", sold_qty=800, unit_price_amount=2500)  # 2,000,000
    assert confirm(sale["sales_log_id"], role="SALES_MANAGER").status_code == 200
    for basis in ("CASH", "MANAGEMENT"):  # the same policy on both bases
        j = get_profit(c["crop_cycle_id"], params={"basis": basis}).json()
        assert j["subsidy_breakdown"] == {"operating_offset_amount": 100000, "income_offset_amount": 50000,
                                          "asset_investment_amount": 700000}
        assert D(j["total_cost_amount"]) == 900000  # 1,000,000 - operating offset
        assert D(j["other_income_amount"]) == 50000 and D(j["asset_investment_amount"]) == 700000
        assert D(j["net_profit_amount"]) == 2000000 + 50000 - 900000  # asset investment is outside the profit
        assert D(j["profit_rate_pct"]) == D("57.5")
        # breakeven uses the cost net of the operating offset
        assert D(j["breakeven_price_per_kg"]) == D("1125.00")


# ---- FR-PROFIT-06: data notices ------------------------------------------------------------------------------------

@tc("TC-FR-PROFIT-06-05-IT")
def test_missing_cost_or_sales_gives_200_with_a_notice(tc, stocked, mk_cost, mk_sale, get_profit):
    empty = stocked()
    j = get_profit(empty["crop_cycle_id"]).json()
    assert j["data_notice"]["code"] == "NO_DATA" and j["data_notice"]["message"]
    assert D(j["net_profit_amount"]) == 0 and j["profit_rate_pct"] is None
    only_cost = stocked()
    mk_cost(only_cost, 1000)
    r = get_profit(only_cost["crop_cycle_id"])
    assert r.status_code == 200 and r.json()["data_notice"]["code"] == "NO_SALES"
    assert r.json()["breakeven_qty_kg"] is None
    only_sales = stocked()
    mk_sale(only_sales, role="FARM_MANAGER", sold_qty=10, unit_price_amount=100)
    assert get_profit(only_sales["crop_cycle_id"]).json()["data_notice"]["code"] == "NO_COST"


# ---- FR-PROFIT-07: confirmation from settlement events -------------------------------------------------------------

@tc("TC-FR-PROFIT-07-05-IT", "TC-FR-PROFIT-07-06-IT")
def test_confirmation_follows_settlement_confirmations_and_goes_back_on_cancel(
    tc, stocked, confirmed_sale, settle, cancel_settlement, get_profit, mk_cost
):
    c = stocked()
    cid = c["crop_cycle_id"]
    mk_cost(c, 1000)
    sales = [confirmed_sale(cycle=c, qty=q, price=100)[1] for q in (10, 11, 12)]
    j = get_profit(cid).json()
    assert j["confirmation_status"] == "PROVISIONAL" and j["confirmation_label"] == "예상손익"
    sts = []
    for s in sales:
        r = settle(s["sales_log_id"], body={"commission_amount": 1, "transport_cost_amount": 0,
                                            "other_deduction_amount": 0})
        assert r.status_code == 201, r.text
        sts.append(r.json())
        j = get_profit(cid).json()
        want = "CONFIRMED" if len(sts) == 3 else "PARTIALLY_CONFIRMED"
        assert j["confirmation_status"] == want, (len(sts), j["confirmation_status"])
    assert j["confirmation_label"] == "확정"
    assert j["settled_sales_count"] == 3 and j["sales_count"] == 3
    assert cancel_settlement(sts[2]["settlement_log_id"]).status_code == 200  # back to partial
    j = get_profit(cid).json()
    assert j["confirmation_status"] == "PARTIALLY_CONFIRMED" and j["confirmation_label"] == "예상손익(부분확정)"
    for st in sts[:2]:
        assert cancel_settlement(st["settlement_log_id"]).status_code == 200
    assert get_profit(cid).json()["confirmation_status"] == "PROVISIONAL"


@tc("TC-FR-PROFIT-07-05-IT")
def test_a_sale_that_is_not_settled_keeps_the_result_partial(tc, stocked, confirmed_sale, settle, mk_sale, get_profit):
    c = stocked()
    _, sale = confirmed_sale(cycle=c, qty=10, price=100)
    r = settle(sale["sales_log_id"], body={"commission_amount": 1, "transport_cost_amount": 0,
                                           "other_deduction_amount": 0})
    assert r.status_code == 201, r.text
    assert get_profit(c["crop_cycle_id"]).json()["confirmation_status"] == "CONFIRMED"
    mk_sale(c, role="FARM_MANAGER", sold_qty=5, unit_price_amount=100)  # registered, never confirmed or settled
    j = get_profit(c["crop_cycle_id"]).json()
    assert j["confirmation_status"] == "PARTIALLY_CONFIRMED" and j["sales_count"] == 2 and j["settled_sales_count"] == 1


# ---- FR-PROFIT-08: targets ---------------------------------------------------------------------------------------

@tc("TC-FR-PROFIT-08-07-IT")
def test_without_targets_the_gap_is_null_and_says_target_not_set(tc, stocked, get_profit):
    c = stocked()
    g = get_profit(c["crop_cycle_id"]).json()["target_gap"]
    assert g["status"] == "TARGET_NOT_SET" and g["message"] == "목표 미설정"
    assert g["harvest"]["gap_qty_kg"] is None and g["profit"]["gap_amount"] is None
    assert D(g["harvest"]["actual_qty_kg"]) == 100200  # the stocked() cycle harvested 100,200 kg raw


@tc("TC-FR-PROFIT-08-06-IT")
def test_gap_to_the_targets_is_actual_minus_target(tc, stocked, set_targets, mk_cost, mk_sale, confirm, get_profit):
    c = stocked(marketable=4600)
    set_targets(c, harvest_qty=5000, revenue=5000000)
    sale = mk_sale(c, role="FARM_MANAGER", sold_qty=4600, unit_price_amount=2500)  # 11,500,000
    assert confirm(sale["sales_log_id"], role="SALES_MANAGER").status_code == 200
    mk_cost(c, 7360000)  # net profit 4,140,000
    j = get_profit(c["crop_cycle_id"]).json()
    g = j["target_gap"]
    assert g["status"] == "SET"
    assert D(g["profit"]["actual_amount"]) == 4140000 and D(g["profit"]["gap_amount"]) == -860000
    assert D(g["profit"]["gap_pct"]) == D("-17.2")
    assert D(g["harvest"]["target_qty_kg"]) == 5000 and D(g["harvest"]["gap_qty_kg"]) == D(4800) - 5000  # raw 4,800
    assert D(g["harvest"]["gap_pct"]) == D("-4.0")


# ---- FR-PROFIT-04 / 09: breakeven ----------------------------------------------------------------------------------

@tc("TC-FR-PROFIT-04-06-IT", "TC-FR-PROFIT-09-06-IT")
def test_breakeven_quantity_and_price_per_basis(tc, mk_cost, mk_labor, confirmed_sale, get_profit):
    c, _ = confirmed_sale(qty=3000, price=2500)  # confirmed, no settlement deductions: realized price 2,500
    mk_cost(c, 4100000)
    mk_labor(c, cash=0, management=120000, labor_type="FAMILY")
    cash = get_profit(c["crop_cycle_id"], params={"basis": "CASH"}).json()
    mgmt = get_profit(c["crop_cycle_id"], params={"basis": "MANAGEMENT"}).json()
    assert D(cash["breakeven_qty_kg"]) < D(mgmt["breakeven_qty_kg"])
    assert D(cash["breakeven_price_per_kg"]) == D("1366.67")  # 4,100,000 / 3,000 kg
    assert D(mgmt["breakeven_price_per_kg"]) == D("1406.67")  # 4,220,000 / 3,000 kg
    assert D(cash["breakeven_qty_kg"]) == D("1640.00")  # 4,100,000 / 2,500 (realized price, no deductions)


@tc("TC-FR-PROFIT-09-08-IT")
def test_no_confirmed_sale_or_zero_quantity_gives_null_and_a_reason(tc, stocked, mk_cost, mk_sale, get_profit):
    c = stocked()
    mk_cost(c, 1000)
    j = get_profit(c["crop_cycle_id"]).json()
    assert j["breakeven_qty_kg"] is None and j["breakeven_price_per_kg"] is None
    assert j["breakeven_unavailable_reason"] == "NO_CONFIRMED_SALES" and j["breakeven_unavailable_message"]
    mk_sale(c, role="FARM_MANAGER", sold_qty=10, unit_price_amount=100)  # pending: still no confirmed sale
    j = get_profit(c["crop_cycle_id"]).json()
    assert j["breakeven_qty_kg"] is None and j["breakeven_unavailable_reason"] == "NO_CONFIRMED_SALES"
    for basis in ("CASH", "MANAGEMENT"):
        b = j["by_basis"][basis]
        assert b["breakeven_qty_kg"] is None and b["breakeven_unavailable_reason"] == "NO_CONFIRMED_SALES"


# ---- accounts, NULL safety, storage ---------------------------------------------------------------------------------

@tc("TC-FR-PROFIT-06-01-IT")
def test_a_prep_account_reads_its_own_empty_summary(tc, mk_cycle, get_profit, world):
    c = mk_cycle(farm="PREP")
    r = get_profit(c["crop_cycle_id"], headers=world["h_prep"])
    assert r.status_code == 200 and r.json()["data_notice"]["code"] == "NO_DATA"


@tc("TC-FR-PROFIT-01-08-IT")
def test_it_works_without_any_extended_row_and_does_not_subtract_losses_again(tc, scene, get_profit, rows, rf):
    """ADR-0055: storage and disaster losses are shown, never subtracted from the net profit again. With no Extended
    row (and no Extended table read) the loss list is empty and the figures are those of the Core flow."""
    c, _, _ = scene()
    for table in ("storage_lot", "disaster_log"):
        assert rows(f"SELECT count(*) AS n FROM {table} WHERE crop_cycle_id = %s", (c["crop_cycle_id"],))[0]["n"] == 0
    base = get_profit(c["crop_cycle_id"]).json()
    assert base["loss_factors"] == [] and D(base["net_profit_amount"]) == 4140000
    rf.insert("disaster_log", crop_cycle_id=c["crop_cycle_id"], estimated_loss_amount=900000)
    after = get_profit(c["crop_cycle_id"]).json()
    assert D(after["net_profit_amount"]) == 4140000  # the estimated loss is not subtracted a second time
    assert after["total_cost_amount"] == base["total_cost_amount"]
