"""Pure rules of material stock, safety stock and the cost summary: no database (FR-MATERIAL-03/04/08).

* Stock is an event ledger: balance = sum of ``txn_qty`` (stock in positive, deductions negative), never a stored column
  (ADR-0014 pattern, ``material_stock_txn`` header). Cancelled facts do not count.
* Cost: quantity x unit price, exact decimal, half up to 2 places (same rule as the usage side, RESULT-WO-205 A-4).
  The deal price (ACTUAL) wins; without it the standard price is used (ADR-0012).
* Basis (ADR-0097/0098/0110): a purchase is CASH cost on the purchase day; a usage is MANAGEMENT cost on the usage day;
  a purchase is never management cost and a usage is never cash cost. Cancelled rows and zero amounts are left out.
* Safety stock (ADR-0066): short only when ``balance < min``; a baseline in another unit is not judged (UNIT_CHECK); the
  alert fires once, at the moment the balance falls below the minimum.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

_ZERO = Decimal(0)
_TWO_PLACES = Decimal("0.01")

TXN_TYPES = ("PURCHASE", "INBOUND", "USAGE_DEDUCTION", "ADJUSTMENT", "DISPOSAL")
MANUAL_TXN_TYPES = ("PURCHASE", "INBOUND", "ADJUSTMENT")  # what the API accepts (DISPOSAL: 422, USAGE: server only)
PRICE_SOURCES = ("ACTUAL", "STANDARD", "UNKNOWN")


@dataclass(frozen=True)
class PriceChoice:
    price: Decimal | None
    source: str  # ACTUAL | STANDARD | UNKNOWN


def resolve_unit_price(*, actual: Decimal | None, standard: Decimal | None) -> PriceChoice:
    """Deal price first, standard price second; a price of 0 is a price."""
    if actual is not None:
        return PriceChoice(actual, "ACTUAL")
    if standard is not None:
        return PriceChoice(standard, "STANDARD")
    return PriceChoice(None, "UNKNOWN")


def line_cost(quantity: Decimal, unit_price: Decimal | None) -> Decimal:
    """Cost of a line; 0 while the price is unknown."""
    if unit_price is None:
        return _ZERO
    return (quantity * unit_price).quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)


# ---- cost summary ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class CostEvent:
    kind: str  # PURCHASE | USAGE
    day: date
    amount: Decimal
    cancelled: bool = False


@dataclass
class BasisTotals:
    total: Decimal = _ZERO
    count: int = 0
    by_month: dict[str, Decimal] = field(default_factory=dict)

    def add(self, day: date, amount: Decimal) -> None:
        self.total += amount
        self.count += 1
        ym = f"{day.year:04d}-{day.month:02d}"
        self.by_month[ym] = self.by_month.get(ym, _ZERO) + amount


@dataclass
class CostSummary:
    cash: BasisTotals
    management: BasisTotals


def summarize_cost(events: Iterable[CostEvent]) -> CostSummary:
    out = CostSummary(BasisTotals(), BasisTotals())
    for e in events:
        if e.kind not in ("PURCHASE", "USAGE"):
            raise ValueError(f"unknown cost event kind: {e.kind}")
        if e.cancelled or e.amount == 0:
            continue
        (out.cash if e.kind == "PURCHASE" else out.management).add(e.day, e.amount)
    return out


# ---- stock ledger ---------------------------------------------------------------------------------------------------

def manual_txn_qty(txn_type: str, quantity: Decimal) -> Decimal:
    """The signed ``txn_qty`` stored for a manual entry. Stock in must be > 0, an adjustment is signed and non-zero."""
    if txn_type in ("PURCHASE", "INBOUND"):
        if quantity <= 0:
            raise ValueError("stock-in quantity must be greater than 0")
        return quantity
    if txn_type == "ADJUSTMENT":
        if quantity == 0:
            raise ValueError("an adjustment must not be 0")
        return quantity
    raise ValueError(f"{txn_type} is not a manual entry")


def balance(quantities: Iterable[Decimal]) -> Decimal:
    total = _ZERO
    for q in quantities:
        total += q
    return total


@dataclass(frozen=True)
class StockFact:
    qty: Decimal
    cancelled: bool = False


def balance_of(facts: Iterable[StockFact]) -> Decimal:
    return balance(f.qty for f in facts if not f.cancelled)


# ---- safety stock ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Baseline:
    unit: str
    min_qty: Decimal


def safety_status(bal: Decimal, unit: str | None, baselines: Iterable[Baseline]) -> str:
    """OK | LOW | UNIT_CHECK (baseline only in other units, not judged) | NO_BASELINE."""
    rows = list(baselines)
    if not rows:
        return "NO_BASELINE"
    for b in rows:
        if unit is not None and b.unit == unit:
            return "LOW" if bal < b.min_qty else "OK"
    return "UNIT_CHECK"


def crossed_below(before: Decimal, after: Decimal, min_qty: Decimal) -> bool:
    """True only for the move that takes the balance from at-or-above the minimum to below it."""
    return before >= min_qty and after < min_qty


def is_effective(start: date, end: date | None, today: date) -> bool:
    return start <= today and (end is None or end >= today)


def next_start(today: date, *, old_start: date) -> date:
    """Start of the replacing baseline: today, never the same day as (or before) the row it replaces."""
    return max(today, old_start + timedelta(days=1))


def closing_end(new_start: date) -> date:
    return new_start - timedelta(days=1)
