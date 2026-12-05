"""Pure rules of the cost module: no database (FR-COST-01, FR-COST-08, FR-EQUIP-03; ADR-0012, ADR-0053, ADR-0054,
ADR-0097, ADR-0098, ADR-0110, BMD-0013).

* A ``cost_log`` row is ONE row per recognition basis (ADR-0110 section 3). Which total a row belongs to is decided by
  the inclusion table of ADR-0098 (``is_included``), not by writing the same source twice:
  - material purchase (stored CASH): cash only; material usage (stored MANAGEMENT): management only (ADR-0097);
  - the cost row of a labor usage is the management figure; the CASH figure of labor is
    ``labor_usage.cash_cost_amount`` (self/family work is 0 there), added once as ``extra_labor_cash``;
  - depreciation (``DEPRECIATION_COST``) is non-cash: management only;
  - every other row (hired/contracted labor entered by hand, fuel, repair, insurance, rental, land rent, post-harvest,
    logistics, other, allocated shares) counts in both;
  - subsidy rows are shown apart and are in neither total (ADR-0098 section 3; the subsidy policy of ADR-0156 is
    applied by the profit WO);
  - a cancelled row is in no total.
* Amounts are exact decimals; nothing is rounded here (no rounding rule beyond the 2-place limit of the input).
* Equipment holding costs (ADR-0053): the five items of ``EQUIPMENT_COST`` in a fixed order, rental kept apart from the
  four owned-machine items.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

CASH = "CASH"
MANAGEMENT = "MANAGEMENT"
BASES: tuple[str, ...] = (CASH, MANAGEMENT)
DEFAULT_BASIS = MANAGEMENT  # API spec Core v1.26 section 0.0.14: recognition_basis defaults to MANAGEMENT

COST_ORIGINS: tuple[str, ...] = ("DIRECT", "ALLOCATED")
CATEGORIES: tuple[str, ...] = ("MATERIAL", "LABOR", "EQUIPMENT", "POST_HARVEST", "LOGISTICS", "ETC")

MAX_AMOUNT = Decimal("1000000000000")  # exclusive upper bound of one amount (same bound as the usage modules)
EQUIPMENT_LINK_SOURCE = "equipment_code"  # source_table of a manual row naming a machine (source_id = the code id)
LAND_RENT_CODE = "LAND_RENT_COST"
DEPRECIATION_CODE = "DEPRECIATION_COST"
OWNED_HOLDING_CODES: tuple[str, ...] = ("DEPRECIATION_COST", "FUEL_COST", "REPAIR_COST", "INSURANCE_COST")
RENTAL_CODE = "EQUIPMENT_RENTAL_COST"
HOLDING_CODES: tuple[str, ...] = OWNED_HOLDING_CODES + (RENTAL_CODE,)
EQUIPMENT_CODES: frozenset[str] = frozenset(HOLDING_CODES) | {"EQUIPMENT_COST"}

_ZERO = Decimal(0)
_AUTOMATIC_SOURCES = ("input_usage", "labor_usage", "equipment_usage", "material_stock_txn")


@dataclass(frozen=True)
class CostFact:
    amount: Decimal
    cost_category: str
    detail_code: str | None
    recognition_basis: str
    source_table: str | None
    cost_origin: str
    subsidy_type_code: str | None
    cancelled: bool
    equipment_code_id: str | None = None
    incurred_date: date | None = None


@dataclass
class BasisTotals:
    basis: str
    total: Decimal = _ZERO
    row_count: int = 0
    by_category: dict[str, Decimal] = field(default_factory=dict)


def is_manual(source_table: str | None, cost_origin: str) -> bool:
    """A hand-entered row: direct, no usage/stock source (a machine link is not a source). Only these may be corrected
    or cancelled through ``/cost-logs/{id}`` (API spec section 9, ADR-0054)."""
    return cost_origin == "DIRECT" and (source_table is None or source_table == EQUIPMENT_LINK_SOURCE)


def edit_block_reason(source_table: str | None, cost_origin: str) -> str | None:
    """Why a row can not be edited here (the guidance of the 409), ``None`` when it can."""
    if cost_origin == "ALLOCATED":
        return (
            "배분된 비용은 직접 정정·취소할 수 없습니다. "
            "배분(PUT /cost-logs/allocations/{allocation_group_id})을 정정하세요."
        )
    if not is_manual(source_table, cost_origin):
        return "자재·인력·장비 사용에서 자동 생성된 비용은 직접 정정·취소할 수 없습니다. 원천 사용 기록을 정정하세요."
    return None


def is_included(fact: CostFact, basis: str) -> bool:
    """The inclusion table of ADR-0098 for one row and one basis."""
    if basis not in BASES:
        raise ValueError(f"unknown basis: {basis}")
    if fact.cancelled or fact.subsidy_type_code is not None:
        return False
    if fact.source_table == "labor_usage":  # the management figure; cash comes from labor_usage.cash_cost_amount
        return basis == MANAGEMENT
    if fact.cost_category == "MATERIAL":  # purchase = CASH row, usage = MANAGEMENT row (ADR-0097)
        return fact.recognition_basis == basis
    if fact.detail_code == DEPRECIATION_CODE:  # non-cash
        return basis == MANAGEMENT
    return True


def summarize(facts: Iterable[CostFact], basis: str, *, extra_labor_cash: Decimal = _ZERO) -> BasisTotals:
    """Total and per-category sums of the rows included in ``basis``. ``extra_labor_cash`` is
    ``labor_usage.cash_cost_amount`` of the cycle: added to LABOR on the cash basis only, ignored on management."""
    if basis not in BASES:
        raise ValueError(f"unknown basis: {basis}")
    t = BasisTotals(basis)
    for f in facts:
        if not is_included(f, basis):
            continue
        t.total += f.amount
        t.row_count += 1
        t.by_category[f.cost_category] = t.by_category.get(f.cost_category, _ZERO) + f.amount
    if basis == CASH and extra_labor_cash != 0:
        t.total += extra_labor_cash
        t.by_category["LABOR"] = t.by_category.get("LABOR", _ZERO) + extra_labor_cash
    return t


# ---- equipment holding costs (FR-EQUIP-03, ADR-0053) ----------------------------------------------------------------


@dataclass(frozen=True)
class HoldingItem:
    detail_code: str
    kind: str  # OWNED (own machine) | RENTAL
    amount: Decimal
    row_count: int


@dataclass(frozen=True)
class HoldingSummary:
    items: list[HoldingItem]
    owned_total: Decimal
    rental_total: Decimal

    @property
    def total(self) -> Decimal:
        return self.owned_total + self.rental_total


def in_period(day: date | None, date_from: date | None, date_to: date | None) -> bool:
    """Both ends inclusive; open ends allowed. A row without a date is outside any bounded period."""
    if day is None:
        return date_from is None and date_to is None
    return (date_from is None or day >= date_from) and (date_to is None or day <= date_to)


def summarize_holding(
    facts: Iterable[CostFact], *, date_from: date | None = None, date_to: date | None = None
) -> HoldingSummary:
    """Always the five items of ADR-0053 in a fixed order (zero when nothing was booked); cancelled rows and rows
    outside the period are left out; the parent code ``EQUIPMENT_COST`` is not one of the five."""
    sums = {c: _ZERO for c in HOLDING_CODES}
    counts = dict.fromkeys(HOLDING_CODES, 0)
    for f in facts:
        if f.cancelled or f.detail_code not in sums or not in_period(f.incurred_date, date_from, date_to):
            continue
        sums[f.detail_code] += f.amount
        counts[f.detail_code] += 1
    items = [
        HoldingItem(c, "RENTAL" if c == RENTAL_CODE else "OWNED", sums[c], counts[c]) for c in HOLDING_CODES
    ]
    owned = sum((sums[c] for c in OWNED_HOLDING_CODES), _ZERO)
    return HoldingSummary(items, owned, sums[RENTAL_CODE])
