"""Pure rules of equipment usage: no database (FR-EQUIP-01, FR-EQUIP-02, FR-EQUIP-07; ADR-0012, ADR-0053, ADR-0054).

* Cost = the quantity of the chosen basis x the rate, exact decimal, rounded half up to 2 places (the PD-30 rounding
  extended to money, as for material usage). ``HOUR``: hours x rate; ``AREA``: area (m2) x rate; ``FLAT``: the rate as
  given (a rental price per use). The quantity of a basis that was not chosen has no effect.
* A usage is "cancelled" when hours and area are both 0 (or absent): ADR-0054 corrects a wrong row to 0 and keeps it
  (``equipment_usage`` has no cancel columns). A zero row is final.
* The direct cost row of a usage carries a cost detail code by ownership: ``EQUIPMENT_RENTAL_COST`` for rented machines
  (ADR-0053 child code); owned machines use the parent ``EQUIPMENT_COST``: no child code fits a per-use cost of an own
  machine (depreciation, fuel, repair and insurance are booked by hand through ``POST /cost-logs``, ADR-0053).
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

OWNERSHIP_TYPES: tuple[str, ...] = ("OWNED", "RENTED")
RATE_BASES: tuple[str, ...] = ("HOUR", "AREA", "FLAT")

MAX_NUMBER = Decimal("1000000000000")  # exclusive upper bound of hours, area and rate
_TWO_PLACES = Decimal("0.01")
_ZERO = Decimal(0)

_COST_DETAIL = {"RENTED": "EQUIPMENT_RENTAL_COST", "OWNED": "EQUIPMENT_COST"}


class AlreadyCancelled(Exception):
    """The usage row was already corrected to zero (final state)."""


@dataclass(frozen=True)
class UsageFact:
    ownership_type: str
    rate_basis: str | None
    usage_hours: Decimal | None
    usage_area_m2: Decimal | None
    total_cost: Decimal | None
    equipment_code: str | None = None
    equipment_name: str | None = None
    cancelled: bool = False


@dataclass
class Totals:
    live_count: int = 0
    usage_hours: Decimal = _ZERO
    usage_area_m2: Decimal = _ZERO
    cost: Decimal = _ZERO
    by_ownership: dict[str, Decimal] = field(default_factory=dict)
    by_basis: dict[str | None, Decimal] = field(default_factory=dict)


def is_cancelled(hours: Decimal | None, area: Decimal | None) -> bool:
    return (hours is None or hours == 0) and (area is None or area == 0)


def compute_total(
    basis: str | None, hours: Decimal | None, area: Decimal | None, rate: Decimal | None
) -> Decimal | None:
    """The usage total rounded half up to 2 places. 0 for a cancelled row; ``None`` while the rate or the basis is
    unknown (not the same as a known zero)."""
    if is_cancelled(hours, area):
        return _ZERO
    if rate is None or basis is None:
        return None
    base = {"HOUR": hours, "AREA": area, "FLAT": Decimal(1)}[basis]
    return ((base or _ZERO) * rate).quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)


def cost_amount(total: Decimal | None) -> Decimal:
    """The ``cost_log.amount`` of a usage: its total, 0 while the rate is unknown."""
    return _ZERO if total is None else total


def check_state(
    hours: Decimal | None, area: Decimal | None, basis: str | None, rate: Decimal | None
) -> list[tuple[str, str, str]]:
    """Cross-field rules of a live (not cancelled) usage as ``(field, code, message)`` triples; empty when valid."""
    if (hours is None or hours <= 0) and (area is None or area <= 0):
        return [("usage_hours", "required", "사용시간 또는 작업면적 중 하나는 0보다 커야 합니다")]
    out: list[tuple[str, str, str]] = []
    if rate is not None and basis is None:
        out.append(("rate_basis", "required", "단가를 입력하면 계산 기준(rate_basis)이 필요합니다"))
    if basis == "HOUR" and (hours is None or hours <= 0):
        out.append(("usage_hours", "required", "사용시간 기준 계산에는 사용시간이 필요합니다"))
    if basis == "AREA" and (area is None or area <= 0):
        out.append(("usage_area_m2", "required", "작업면적 기준 계산에는 작업면적이 필요합니다"))
    return out


def correction_kind(
    current: tuple[Decimal | None, Decimal | None], new: tuple[Decimal | None, Decimal | None]
) -> str:
    """``CANCEL`` when a live row goes to zero quantities, else ``UPDATE``; a row at 0 is final."""
    if is_cancelled(*current):
        raise AlreadyCancelled
    return "CANCEL" if is_cancelled(*new) else "UPDATE"


def cost_detail_code(ownership_type: str) -> str:
    """``code_detail.detail_code`` (COST_CATEGORY) of the cost row; ``KeyError`` outside the two ownership types."""
    return _COST_DETAIL[ownership_type]


def summarize(facts: Iterable[UsageFact]) -> Totals:
    """Hours, area and cost of the live usages in total and by ownership and basis; cancelled rows are left out."""
    t = Totals()
    for f in facts:
        if f.cancelled or is_cancelled(f.usage_hours, f.usage_area_m2):
            continue
        amount = cost_amount(f.total_cost)
        t.live_count += 1
        t.usage_hours += f.usage_hours or _ZERO
        t.usage_area_m2 += f.usage_area_m2 or _ZERO
        t.cost += amount
        t.by_ownership[f.ownership_type] = t.by_ownership.get(f.ownership_type, _ZERO) + amount
        t.by_basis[f.rate_basis] = t.by_basis.get(f.rate_basis, _ZERO) + amount
    return t
