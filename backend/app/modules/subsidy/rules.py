"""Pure rules of the subsidies: no database (FR-COST-04, FR-COST-07; ADR-0037, ADR-0156 section 6, ADR-0098 section 3).

Three types (``SUBSIDY_TYPE_CODE``, ADR-0037) and what each does to the profit of a crop cycle (ADR-0156 section 6, the
same rule on the cash and the management-cost basis):

* ``OPERATING_OFFSET`` (operating-cost offset): taken out of the cost, ``total_cost_amount = costs - operating offset``;
* ``INCOME_OFFSET`` (income offset): other income, ``net profit = sales + other income - total cost``;
* ``ASSET_INVESTMENT`` (investment support): outside the profit, shown apart (``asset_investment_amount``).

A subsidy row is in neither cost total of the cost module; the profit WO applies this policy. Nothing is clamped: an
operating offset larger than the costs gives a negative ``total_cost_amount`` and the figure shows it.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

OPERATING_OFFSET = "OPERATING_OFFSET"
INCOME_OFFSET = "INCOME_OFFSET"
ASSET_INVESTMENT = "ASSET_INVESTMENT"
TYPES: tuple[str, ...] = (OPERATING_OFFSET, INCOME_OFFSET, ASSET_INVESTMENT)

NAME_MAX = 200
_ZERO = Decimal(0)


def is_type(value: Any) -> bool:
    return isinstance(value, str) and value in TYPES


@dataclass(frozen=True)
class Breakdown:
    """Live subsidy amounts of one cycle per type (the three values of ``subsidy_breakdown``)."""

    operating_offset_amount: Decimal
    income_offset_amount: Decimal
    asset_investment_amount: Decimal


def breakdown(rows: Iterable[tuple[str, Decimal, bool]]) -> Breakdown:
    """Sum ``(subsidy_type_code, amount, cancelled)`` rows per type, cancelled rows left out. ``ValueError`` on a type
    that is not one of the three."""
    sums = dict.fromkeys(TYPES, _ZERO)
    for code, amount, cancelled in rows:
        if not is_type(code):
            raise ValueError(f"unknown subsidy type: {code!r}")
        if not cancelled:
            sums[code] += amount
    return Breakdown(sums[OPERATING_OFFSET], sums[INCOME_OFFSET], sums[ASSET_INVESTMENT])


@dataclass(frozen=True)
class ProfitEffect:
    total_cost_amount: Decimal  # costs minus the operating offset
    other_income_amount: Decimal  # the income offset
    asset_investment_amount: Decimal  # outside the profit, shown apart
    net_profit_amount: Decimal  # sales + other income - total cost


def profit_effect(cost_total: Decimal, sales_total: Decimal, breakdown: Breakdown) -> ProfitEffect:
    """The ADR-0156 section 6 figures from the cost total (subsidies not in it), the sales total and the breakdown."""
    total_cost = cost_total - breakdown.operating_offset_amount
    other_income = breakdown.income_offset_amount
    return ProfitEffect(
        total_cost, other_income, breakdown.asset_investment_amount, sales_total + other_income - total_cost
    )
