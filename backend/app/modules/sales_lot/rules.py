"""Pure rules of the lot-allocated sale (WO-409): FIFO suggestion, allocation checks, per-lot differences.

No database and no framework here. FR-SALE-03, FR-SALE-08; ADR-0055, ADR-0068, ADR-0054.

* FIFO (ADR-0068): the lot stored earliest is recommended first; the same stored date goes by ``created_at``, then
  ``lot_code``, then the id (conservative tie-break, WO-409 assumption); a lot without a stored date goes last. Lots
  without stock are skipped (a cancelled lot has none). The suggestion only reads: nothing is booked by it.
* A sale's allocations must name every lot once and add up exactly to the sold quantity; each allocation must fit the
  stock of its lot (the stock of a lot is the sum of its events, ADR-0003).
* A correction moves only the difference per lot: more from a lot is an OUTBOUND of the increase, less is an
  ADJUSTMENT + of the decrease; a lot left out of the new allocations goes to zero and its row stays (ADR-0054).
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

ZERO = Decimal(0)
MAX_QTY = Decimal("1000000000000")
CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")
DEFAULT_LIMIT = 100
MAX_LIMIT = 500
_LATEST = datetime.max.replace(tzinfo=UTC)


@dataclass(frozen=True)
class LotStock:
    """A lot as the suggestion sees it: where it sorts and how much of it can still be sold."""

    storage_lot_id: str
    lot_code: str | None
    stored_at: date | None
    created_at: datetime | None
    balance: Decimal


@dataclass(frozen=True)
class SuggestedLot:
    rank: int
    storage_lot_id: str
    lot_code: str | None
    stored_at: date | None
    balance: Decimal
    suggested_qty: Decimal


@dataclass(frozen=True)
class Suggestion:
    items: list[SuggestedLot]
    requested_qty: Decimal
    suggested_total: Decimal
    shortage_qty: Decimal

    def suggested_qty_of(self, storage_lot_id: str) -> Decimal:
        return next((i.suggested_qty for i in self.items if i.storage_lot_id == storage_lot_id), ZERO)


@dataclass(frozen=True)
class Delta:
    """The change of one lot's allocation: ``delta`` > 0 takes more stock out (OUTBOUND), < 0 puts stock back."""

    storage_lot_id: str
    delta: Decimal

    @property
    def is_outbound(self) -> bool:
        return self.delta > 0


def _sort_key(lot: LotStock) -> tuple[Any, ...]:
    return (lot.stored_at is None, lot.stored_at or date.min, lot.created_at or _LATEST, lot.lot_code or "",
            lot.storage_lot_id)


def fifo_order(lots: Iterable[LotStock]) -> list[LotStock]:
    return sorted(lots, key=_sort_key)


def suggest_fifo(lots: Iterable[LotStock], sold_qty: Decimal) -> Suggestion:
    """Walk the lots oldest first and take what each can give until ``sold_qty`` is covered (ADR-0068)."""
    if sold_qty <= 0:
        raise ValueError("sold_qty must be positive")
    left = sold_qty
    items: list[SuggestedLot] = []
    for lot in fifo_order(lots):
        if left <= 0:
            break
        if lot.balance <= 0:
            continue
        take = min(lot.balance, left)
        items.append(SuggestedLot(len(items) + 1, lot.storage_lot_id, lot.lot_code, lot.stored_at, lot.balance, take))
        left -= take
    total = sum((i.suggested_qty for i in items), ZERO)
    return Suggestion(items, sold_qty, total, sold_qty - total)


def total_allocated(quantities: Iterable[Decimal]) -> Decimal:
    return sum(quantities, ZERO)


def duplicate_lots(lot_ids: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    dup: list[str] = []
    for i in lot_ids:
        if i in seen and i not in dup:
            dup.append(i)
        seen.add(i)
    return dup


def sum_matches(quantities: Iterable[Decimal], sold_qty: Decimal) -> bool:
    """Exact: the allocations add up to the sold quantity, no rounding."""
    return total_allocated(quantities) == sold_qty


def live_allocated_total(allocations: Iterable[tuple[Decimal, str]]) -> Decimal:
    """Σ allocated quantity of the allocations of sales that are not cancelled."""
    return sum((q for q, status in allocations if status != "CANCELLED"), ZERO)


def diff_allocations(current: Mapping[str, Decimal], target: Mapping[str, Decimal]) -> list[Delta]:
    """Per-lot differences between the stored allocations and the target, in lot id order; a lot that is not in the
    target counts as 0; unchanged lots are left out."""
    out: list[Delta] = []
    for lot_id in sorted(set(current) | set(target)):
        d = target.get(lot_id, ZERO) - current.get(lot_id, ZERO)
        if d != 0:
            out.append(Delta(lot_id, d))
    return out


def fmt_qty(value: Decimal) -> str:
    """600.000 -> '600', 0.5 -> '0.5' (messages)."""
    text = format(value.normalize(), "f")
    return text
