"""Pure rules of the subsidies: the three types, the breakdown and the profit effect (no database).

ADR-0037 (three types), ADR-0156 section 6: ``total_cost_amount`` = costs - OPERATING_OFFSET, ``other_income_amount`` =
INCOME_OFFSET, net profit = sales + other income - total cost, ASSET_INVESTMENT outside the profit and shown apart.

@trace FR-COST-04, FR-COST-07
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from app.modules.subsidy import rules

D = Decimal


def _tc(*ids: str):
    import re

    frs = sorted({m.group(1) for t in ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
    return lambda fn: pytest.mark.trace(*ids, *frs)(pytest.mark.parametrize("tc", list(ids))(fn))


# @trace FR-COST-04
@_tc("TC-FR-COST-04-04-UT")
def test_the_three_types_are_exactly_the_adr_0037_codes(tc):
    assert rules.TYPES == ("OPERATING_OFFSET", "INCOME_OFFSET", "ASSET_INVESTMENT")
    assert all(rules.is_type(t) for t in rules.TYPES)
    for bad in ("", "operating_offset", "OTHER", None, 5):
        assert not rules.is_type(bad)


# @trace FR-COST-04
@_tc("TC-FR-COST-04-04-UT")
def test_breakdown_sums_per_type_and_leaves_out_cancelled_rows(tc):
    got = rules.breakdown([
        ("OPERATING_OFFSET", D(300000), False), ("OPERATING_OFFSET", D(50000), False),
        ("OPERATING_OFFSET", D(999), True), ("INCOME_OFFSET", D(500000), False),
        ("ASSET_INVESTMENT", D(2000000), False), ("ASSET_INVESTMENT", D(1), True),
    ])
    assert (got.operating_offset_amount, got.income_offset_amount, got.asset_investment_amount) == (
        D(350000), D(500000), D(2000000))
    zero = rules.breakdown([])
    assert (zero.operating_offset_amount, zero.income_offset_amount, zero.asset_investment_amount) == (D(0), D(0), D(0))
    assert rules.breakdown([("OPERATING_OFFSET", D(5), True)]).operating_offset_amount == D(0)
    with pytest.raises(ValueError):
        rules.breakdown([("MADE_UP", D(1), False)])


# @trace FR-COST-04
@_tc("TC-FR-COST-04-08-UT")
@pytest.mark.parametrize(
    "operating, income, asset, cost, other_income",
    [
        (300000, 0, 0, 700000, 0),        # operating offset: the cost is 700,000 net
        (0, 300000, 0, 1000000, 300000),  # income offset: cost stays 1,000,000, other income 300,000
        (0, 0, 300000, 1000000, 0),       # asset investment: the profit does not move, shown apart
    ],
)
def test_profit_effect_by_type_with_cost_1000000(tc, operating, income, asset, cost, other_income):
    bd = rules.Breakdown(D(operating), D(income), D(asset))
    eff = rules.profit_effect(cost_total=D(1000000), sales_total=D(2000000), breakdown=bd)
    assert eff.total_cost_amount == D(cost) and eff.other_income_amount == D(other_income)
    assert eff.asset_investment_amount == D(asset)
    assert eff.net_profit_amount == D(2000000 + other_income - cost)


# @trace FR-COST-04
@_tc("TC-FR-COST-04-08-UT")
def test_profit_effect_of_all_three_together_and_boundaries(tc):
    eff = rules.profit_effect(D(1000000), D(0), rules.Breakdown(D(300000), D(500000), D(2000000)))
    assert eff.total_cost_amount == D(700000) and eff.other_income_amount == D(500000)
    assert eff.net_profit_amount == D(0) + D(500000) - D(700000)  # sales 0, loss of 200,000
    assert eff.asset_investment_amount == D(2000000)  # in no total
    none = rules.profit_effect(D(0), D(0), rules.Breakdown(D(0), D(0), D(0)))
    assert (none.total_cost_amount, none.other_income_amount, none.net_profit_amount) == (D(0), D(0), D(0))
    # an offset larger than the cost is not clamped: nothing is invented, the figure shows it
    over = rules.profit_effect(D(100), D(0), rules.Breakdown(D(300), D(0), D(0)))
    assert over.total_cost_amount == D(-200)
