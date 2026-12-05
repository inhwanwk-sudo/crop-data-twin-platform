"""Pure rules of the profit summary: figures, rate, two bases, confirmed sales only, breakeven, confirmation status and
the gap to the targets (no database). WO-308.

@trace FR-PROFIT-01, FR-PROFIT-02, FR-PROFIT-04, FR-PROFIT-06, FR-PROFIT-07, FR-PROFIT-08, FR-PROFIT-09
"""
from __future__ import annotations

import re
from decimal import Decimal

import pytest
from app.modules.profit import rules
from app.modules.subsidy import Breakdown

D = Decimal
NO_SUBSIDY = Breakdown(D(0), D(0), D(0))


def _tc(*ids: str):
    frs = sorted({m.group(1) for t in ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
    return lambda fn: pytest.mark.trace(*ids, *frs)(pytest.mark.parametrize("tc", list(ids))(fn))


def _sale(status="CONFIRMED", qty=1000, amount=2500000, settled=False):
    return rules.SaleFact(status, D(qty), D(amount), settled)


# ---- FR-PROFIT-01: total cost, total sales, net profit, rate --------------------------------------------------------

@_tc("TC-FR-PROFIT-01-07-UT")
def test_net_profit_is_sales_minus_cost(tc):
    f = rules.figures(D(4100000), D(8240000), NO_SUBSIDY)
    assert (f.total_cost_amount, f.total_sales_amount, f.net_profit_amount) == (D(4100000), D(8240000), D(4140000))
    assert f.profit_rate_pct == D("50.2") and f.profit_rate_reason is None


@_tc("TC-FR-PROFIT-01-09-UT")
def test_rate_is_net_over_sales_in_percent_one_decimal_half_up(tc):
    assert rules.profit_rate_pct(D(4140000), D(8240000)) == (D("50.2"), None)  # 50.2427
    assert rules.profit_rate_pct(D(1), D(8)) == (D("12.5"), None)
    assert rules.profit_rate_pct(D(1), D(16)) == (D("6.3"), None)  # 6.25 -> half up
    assert rules.profit_rate_pct(D(-1), D(16)) == (D("-6.3"), None)  # a loss keeps its sign; half rounds away from 0
    assert rules.profit_rate_pct(D(0), D(100)) == (D("0.0"), None)


@_tc("TC-FR-PROFIT-01-09-UT")
def test_rate_without_sales_is_null_with_the_reason_no_sales_and_no_division_error(tc):
    assert rules.profit_rate_pct(D(-300), D(0)) == (None, "NO_SALES")
    f = rules.figures(D(300), D(0), NO_SUBSIDY)
    assert f.net_profit_amount == D(-300) and f.profit_rate_pct is None and f.profit_rate_reason == "NO_SALES"


@_tc("TC-FR-PROFIT-01-04-UT", "TC-FR-PROFIT-02-03-UT")
def test_figures_boundaries_zero_decimals_and_huge_values(tc):
    z = rules.figures(D(0), D(0), NO_SUBSIDY)
    assert z.net_profit_amount == 0 and z.profit_rate_pct is None
    f = rules.figures(D("100.005"), D("200.004"), NO_SUBSIDY)  # amounts are rounded to 2 decimals, half up
    assert f.total_cost_amount == D("100.01") and f.total_sales_amount == D("200.00")
    assert f.net_profit_amount == D("99.99")
    big = rules.figures(D("9" * 11), D("9" * 12), NO_SUBSIDY)
    assert big.net_profit_amount == D("9" * 12) - D("9" * 11)


@_tc("TC-FR-PROFIT-01-04-UT")
def test_the_three_subsidy_types_are_kept_apart(tc):
    b = Breakdown(D(100000), D(50000), D(700000))
    f = rules.figures(D(1000000), D(2000000), b)
    assert f.total_cost_amount == D(900000)  # costs - operating offset
    assert f.other_income_amount == D(50000)  # income offset
    assert f.asset_investment_amount == D(700000)  # apart, outside the profit
    assert f.net_profit_amount == D(2000000) + D(50000) - D(900000) == D(1150000)
    assert f.profit_rate_pct == D("57.5")


# ---- FR-PROFIT-02: cash basis and management-cost basis -------------------------------------------------------------

@_tc("TC-FR-PROFIT-02-06-UT")
def test_cash_profit_is_larger_than_management_profit_by_the_self_labor(tc):
    cash = rules.figures(D(4100000), D(8240000), NO_SUBSIDY)
    mgmt = rules.figures(D(4100000) + D(120000), D(8240000), NO_SUBSIDY)  # one day of self labor: 120,000 (no cash)
    cmp = rules.compare_bases(cash, mgmt)
    assert cash.net_profit_amount - mgmt.net_profit_amount == D(120000)
    assert cmp["net_profit_difference_amount"] == D(120000) and cmp["cost_difference_amount"] == D(120000)


# ---- FR-PROFIT-07: confirmation status ------------------------------------------------------------------------------

@_tc("TC-FR-PROFIT-07-05-UT")
def test_status_follows_the_settlement_confirmations(tc):
    assert rules.confirmation_status(0, 0) == "PROVISIONAL"  # nothing sold
    assert rules.confirmation_status(3, 0) == "PROVISIONAL"
    assert rules.confirmation_status(3, 1) == "PARTIALLY_CONFIRMED"
    assert rules.confirmation_status(3, 2) == "PARTIALLY_CONFIRMED"
    assert rules.confirmation_status(3, 3) == "CONFIRMED"
    assert rules.confirmation_label("PARTIALLY_CONFIRMED") == "예상손익(부분확정)"
    assert rules.confirmation_label("CONFIRMED") == "확정"
    assert rules.confirmation_label("PROVISIONAL") == "예상손익"


# ---- FR-PROFIT-04 / 09: breakeven ------------------------------------------------------------------------------------

@_tc("TC-FR-PROFIT-04-06-UT", "TC-FR-PROFIT-09-06-UT")
def test_breakeven_quantity_and_price(tc):
    real = rules.realized_sales([_sale(qty=3000, amount=7500000)], D(0))
    assert (real.qty_kg, real.net_amount, real.count) == (D(3000), D(7500000), 1)
    b = rules.breakeven(D(4100000), real)
    assert b.realized_unit_price == D(2500)
    assert b.qty_kg == D("1640.00") and b.price_per_kg == D("1366.67") and b.reason is None


@_tc("TC-FR-PROFIT-09-06-UT")
def test_each_basis_gets_its_own_breakeven(tc):
    real = rules.realized_sales([_sale(qty=3000, amount=7500000)], D(0))
    cash, mgmt = rules.breakeven(D(4100000), real), rules.breakeven(D(4220000), real)
    assert cash.qty_kg == D("1640.00") and mgmt.qty_kg == D("1688.00")
    assert cash.price_per_kg == D("1366.67") and mgmt.price_per_kg == D("1406.67")


@_tc("TC-FR-PROFIT-09-07-UT")
def test_only_confirmed_sales_are_used(tc):
    sales = [_sale(qty=2000, amount=5000000), _sale(status="PENDING", qty=1000, amount=2500000)]
    real = rules.realized_sales(sales, D(0))
    assert real.qty_kg == D(2000) and real.net_amount == D(5000000) and real.count == 1
    b = rules.breakeven(D(4100000), real)
    assert b.price_per_kg == D("2050.00")  # 4,100,000 / 2,000 kg, not / 3,000 kg


@_tc("TC-FR-PROFIT-09-03-UT", "TC-FR-PROFIT-04-03-UT")
def test_cancelled_sales_are_left_out_and_a_settlement_replaces_the_sale_amount(tc):
    sales = [
        _sale(qty=1000, amount=2500000, settled=True),  # settled: the settlement amount counts, not 2,500,000
        _sale(qty=500, amount=1250000),  # confirmed, not settled yet: the sale amount counts
        _sale(status="CANCELLED", qty=9999, amount=9999999),
    ]
    real = rules.realized_sales(sales, settled_total=D(2000000))  # 2,500,000 - commission and freight
    assert real.qty_kg == D(1500) and real.net_amount == D(3250000) and real.count == 2
    assert rules.breakeven(D(3250000), real).qty_kg == D("1500.00")  # realized price 2,166.67 -> qty is cost / price


@_tc("TC-FR-PROFIT-04-07-UT", "TC-FR-PROFIT-09-08-UT")
def test_no_confirmed_sale_gives_null_and_a_reason(tc):
    real = rules.realized_sales([_sale(status="PENDING"), _sale(status="CANCELLED")], D(0))
    assert real.count == 0
    b = rules.breakeven(D(4100000), real)
    assert (b.qty_kg, b.price_per_kg, b.realized_unit_price) == (None, None, None)
    assert b.reason == "NO_CONFIRMED_SALES"


@_tc("TC-FR-PROFIT-09-08-UT")
def test_zero_quantity_and_other_unavailable_cases_have_their_reason(tc):
    zero = rules.breakeven(D(4100000), rules.realized_sales([_sale(qty=0, amount=0)], D(0)))
    assert (zero.qty_kg, zero.price_per_kg, zero.reason) == (None, None, "ZERO_QTY")
    nocost = rules.breakeven(D(0), rules.realized_sales([_sale()], D(0)))
    assert (nocost.qty_kg, nocost.price_per_kg, nocost.reason) == (None, None, "NO_COST")
    negative = rules.breakeven(D(-5), rules.realized_sales([_sale()], D(0)))  # an offset larger than the costs
    assert (negative.qty_kg, negative.price_per_kg, negative.reason) == (None, None, "NO_COST")
    free = rules.breakeven(D(100), rules.realized_sales([_sale(qty=10, amount=0)], D(0)))
    assert free.qty_kg is None and free.price_per_kg == D("10.00") and free.reason == "NON_POSITIVE_PRICE"


# ---- FR-PROFIT-08: gap to the targets --------------------------------------------------------------------------------

@_tc("TC-FR-PROFIT-08-06-UT")
def test_gap_is_actual_minus_target_with_its_sign(tc):
    g = rules.target_gap(D(5000), D(4600), D(5000000), D(4140000))
    assert g["status"] == "SET"
    assert g["harvest"] == {"target_qty_kg": D(5000), "actual_qty_kg": D(4600), "gap_qty_kg": D(-400),
                            "gap_pct": D("-8.0")}
    assert g["profit"] == {"target_amount": D(5000000), "actual_amount": D(4140000), "gap_amount": D(-860000),
                           "gap_pct": D("-17.2")}
    over = rules.target_gap(D(5000), D(5500), None, D(1))
    assert over["harvest"]["gap_qty_kg"] == D(500) and over["harvest"]["gap_pct"] == D("10.0")


@_tc("TC-FR-PROFIT-08-03-UT")
def test_gap_boundaries_target_zero_and_missing_parts(tc):
    zero = rules.target_gap(D(0), D(10), None, D(0))
    assert zero["harvest"]["gap_qty_kg"] == D(10) and zero["harvest"]["gap_pct"] is None  # no division by zero
    part = rules.target_gap(D(5000), D(4600), None, D(100))
    assert part["status"] == "SET" and part["profit"]["gap_amount"] is None and part["profit"]["gap_pct"] is None
    assert part["harvest"]["gap_qty_kg"] == D(-400)


@_tc("TC-FR-PROFIT-08-07-UT")
def test_without_targets_the_status_is_not_set(tc):
    g = rules.target_gap(None, D(4600), None, D(100))
    assert g["status"] == "TARGET_NOT_SET" and g["message"] == "목표 미설정"
    assert g["harvest"]["gap_qty_kg"] is None and g["profit"]["gap_amount"] is None
    assert g["harvest"]["actual_qty_kg"] == D(4600)  # the actual stays visible


# ---- data notice (FR-PROFIT-06) --------------------------------------------------------------------------------------

@_tc("TC-FR-PROFIT-06-05-UT")
def test_notice_for_missing_cost_or_sales(tc):
    assert rules.data_notice(has_cost=False, has_sales=False)["code"] == "NO_DATA"
    assert rules.data_notice(has_cost=True, has_sales=False)["code"] == "NO_SALES"
    assert rules.data_notice(has_cost=False, has_sales=True)["code"] == "NO_COST"
    assert rules.data_notice(has_cost=True, has_sales=True) is None
