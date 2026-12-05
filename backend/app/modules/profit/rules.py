"""Pure rules of the profit summary: no database (FR-PROFIT-01, 02, 04, 06, 07, 08, 09; WO-308).

Sources of every rule:

* figures and the three subsidy types: ADR-0156 sections 5 and 6 (``total_cost = costs - operating offset``,
  ``net profit = sales + income offset - total cost``, investment support apart), through ``subsidy.profit_effect``;
* the rate ``net profit / total sales x 100`` to one decimal, half up; no sales gives ``null`` with ``NO_SALES``;
* two bases (cash / management cost) are computed side by side and never derived from each other (BMD-0013, ADR-0098);
* confirmation state follows the settlement confirmations of the cycle's sales (FR-PROFIT-07, ``PARTIALLY_CONFIRMED``
  is "예상손익(부분확정)");
* breakeven (ADR-0101): only CONFIRMED sales; the realized unit price is the weighted average of the sale amounts net of
  the settlement deductions; ``qty = total cost / realized price``, ``price = total cost / sold quantity``;
* the gap to a target is ``actual - target`` (ADR-0101 section 7).

Amounts keep exact ``Decimal`` arithmetic and are rounded to two decimals (half up) when a figure is produced.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.modules.subsidy import Breakdown, profit_effect

CASH = "CASH"
MANAGEMENT = "MANAGEMENT"
BASES: tuple[str, ...] = (CASH, MANAGEMENT)
DEFAULT_BASIS = MANAGEMENT  # the cost module's default (API spec Core v1.26 section 0.0.14)

PROVISIONAL = "PROVISIONAL"
PARTIALLY_CONFIRMED = "PARTIALLY_CONFIRMED"
CONFIRMED = "CONFIRMED"
LABELS = {PROVISIONAL: "예상손익", PARTIALLY_CONFIRMED: "예상손익(부분확정)", CONFIRMED: "확정"}

SALE_CONFIRMED = "CONFIRMED"
SALE_CANCELLED = "CANCELLED"

NO_SALES = "NO_SALES"
NO_CONFIRMED_SALES = "NO_CONFIRMED_SALES"
ZERO_QTY = "ZERO_QTY"
NO_COST = "NO_COST"
NON_POSITIVE_PRICE = "NON_POSITIVE_PRICE"
REASON_MESSAGES = {
    NO_SALES: "판매 데이터가 없어 수익률을 계산할 수 없습니다",
    NO_CONFIRMED_SALES: "확정된 판매가 없어 손익분기를 계산할 수 없습니다",
    ZERO_QTY: "확정 판매수량이 0이라 손익분기를 계산할 수 없습니다",
    NO_COST: "총비용이 0 이하라 손익분기를 계산할 수 없습니다",
    NON_POSITIVE_PRICE: "실현 단가가 0 이하라 손익분기 수량을 계산할 수 없습니다",
}

_ZERO = Decimal(0)
_HUNDRED = Decimal(100)
_CENT = Decimal("0.01")
_TENTH = Decimal("0.1")


def q2(value: Decimal) -> Decimal:
    """Two decimals, half up (money, kg)."""
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def q1(value: Decimal) -> Decimal:
    """One decimal, half up (percent)."""
    return value.quantize(_TENTH, rounding=ROUND_HALF_UP)


def profit_rate_pct(net_profit: Decimal, total_sales: Decimal) -> tuple[Decimal | None, str | None]:
    """``(rate, reason)``: net profit / total sales x 100 to one decimal; ``(None, "NO_SALES")`` when sales are 0."""
    if total_sales == 0:
        return None, NO_SALES
    return q1(net_profit / total_sales * _HUNDRED), None


@dataclass(frozen=True)
class Figures:
    total_cost_amount: Decimal  # costs of the basis minus the operating-offset subsidy
    total_sales_amount: Decimal
    other_income_amount: Decimal  # income-offset subsidy
    asset_investment_amount: Decimal  # outside the profit, shown apart
    net_profit_amount: Decimal
    profit_rate_pct: Decimal | None
    profit_rate_reason: str | None


def figures(cost_total: Decimal, sales_total: Decimal, breakdown: Breakdown) -> Figures:
    """The profit figures of one basis. ``cost_total`` is the cost module's total (subsidies are not in it)."""
    effect = profit_effect(cost_total, sales_total, breakdown)
    total_cost = q2(effect.total_cost_amount)
    sales = q2(sales_total)
    other = q2(effect.other_income_amount)
    net = sales + other - total_cost
    rate, reason = profit_rate_pct(net, sales)
    return Figures(total_cost, sales, other, q2(effect.asset_investment_amount), net, rate, reason)


def compare_bases(cash: Figures, management: Figures) -> dict[str, Decimal]:
    """Cash vs management cost (FR-PROFIT-02): the cost the management basis adds and the profit it takes away."""
    return {
        "cost_difference_amount": management.total_cost_amount - cash.total_cost_amount,
        "net_profit_difference_amount": cash.net_profit_amount - management.net_profit_amount,
    }


# ---- confirmation (FR-PROFIT-07) -------------------------------------------------------------------------------

def confirmation_status(live_sales: int, settled_sales: int) -> str:
    """CONFIRMED when every live sale has a confirmed settlement, PARTIALLY_CONFIRMED when some have, else PROVISIONAL.
    A cycle with no sale is PROVISIONAL."""
    if live_sales <= 0 or settled_sales <= 0:
        return PROVISIONAL
    return CONFIRMED if settled_sales >= live_sales else PARTIALLY_CONFIRMED


def confirmation_label(status: str) -> str:
    return LABELS[status]


# ---- breakeven (FR-PROFIT-04, FR-PROFIT-09; ADR-0101) -----------------------------------------------------------

@dataclass(frozen=True)
class SaleFact:
    """One sale of the cycle: ``status`` is the sale's approval status, ``settled`` when a settlement is CONFIRMED."""

    status: str
    qty: Decimal
    amount: Decimal
    settled: bool


@dataclass(frozen=True)
class Realized:
    """CONFIRMED sales only: sold quantity, the amount net of settlement deductions and the number of sales."""

    qty_kg: Decimal
    net_amount: Decimal
    count: int


def realized_sales(sales: Iterable[SaleFact], settled_total: Decimal) -> Realized:
    """Confirmed sales only (pending and cancelled are out). A sale with a CONFIRMED settlement counts with its
    settlement amount (sale - commission - freight - other deductions); ``settled_total`` is the sum of those
    settlement amounts of the cycle, the other confirmed sales count with their sale amount."""
    qty = _ZERO
    net = _ZERO
    count = 0
    for s in sales:
        if s.status != SALE_CONFIRMED:
            continue
        count += 1
        qty += s.qty
        if not s.settled:
            net += s.amount
    return Realized(qty, net + settled_total, count)


@dataclass(frozen=True)
class Breakeven:
    qty_kg: Decimal | None
    price_per_kg: Decimal | None
    realized_unit_price: Decimal | None
    reason: str | None


def breakeven(total_cost: Decimal, realized: Realized) -> Breakeven:
    """``qty = cost / realized price`` and ``price = cost / sold quantity`` (both kg based, two decimals).

    A value that cannot be computed is ``None`` with a reason: no confirmed sale, zero quantity, a cost of 0 or less
    (nothing to recover) and, for the quantity only, a realized price of 0 or less."""
    if realized.count == 0:
        return Breakeven(None, None, None, NO_CONFIRMED_SALES)
    if realized.qty_kg <= 0:
        return Breakeven(None, None, None, ZERO_QTY)
    unit = realized.net_amount / realized.qty_kg
    unit_q = q2(unit)
    if total_cost <= 0:
        return Breakeven(None, None, unit_q, NO_COST)
    price = q2(total_cost / realized.qty_kg)
    if realized.net_amount <= 0:
        return Breakeven(None, price, unit_q, NON_POSITIVE_PRICE)
    return Breakeven(q2(total_cost * realized.qty_kg / realized.net_amount), price, unit_q, None)


# ---- targets (FR-PROFIT-08) -------------------------------------------------------------------------------------

def _gap(target: Decimal | None, actual: Decimal, *, qty: bool) -> dict[str, Any]:
    suffix = "qty_kg" if qty else "amount"
    out: dict[str, Any] = {f"target_{suffix}": target, f"actual_{suffix}": actual, f"gap_{suffix}": None,
                           "gap_pct": None}
    if target is not None:
        diff = actual - target  # actual minus target, the sign says over or under
        out[f"gap_{suffix}"] = diff
        out["gap_pct"] = None if target == 0 else q1(diff / target * _HUNDRED)
    return out


def target_gap(
    target_qty: Decimal | None, actual_qty: Decimal, target_profit: Decimal | None, actual_profit: Decimal
) -> dict[str, Any]:
    """Gap of the harvest quantity (kg) and of the net profit (won) to the targets of the cycle. Without both targets
    the status is ``TARGET_NOT_SET`` ("목표 미설정") and every gap is ``None``; the actual values stay visible."""
    harvest = _gap(target_qty, actual_qty, qty=True)
    profit = _gap(target_profit, actual_profit, qty=False)
    not_set = target_qty is None and target_profit is None
    out: dict[str, Any] = {"status": "TARGET_NOT_SET" if not_set else "SET", "harvest": harvest, "profit": profit}
    if not_set:
        out["message"] = "목표 미설정"
    return out


# ---- notice (FR-PROFIT-06) --------------------------------------------------------------------------------------

def data_notice(*, has_cost: bool, has_sales: bool) -> dict[str, str] | None:
    """The explanation for a cycle without cost or sales (200 with a message, never an empty result)."""
    if not has_cost and not has_sales:
        return {"code": "NO_DATA", "message": "비용과 판매 데이터가 없습니다"}
    if not has_sales:
        return {"code": "NO_SALES", "message": "판매 데이터가 없습니다. 판매가 등록되면 손익이 계산됩니다"}
    if not has_cost:
        return {"code": "NO_COST", "message": "비용 데이터가 없습니다. 비용을 등록하면 손익이 정확해집니다"}
    return None
