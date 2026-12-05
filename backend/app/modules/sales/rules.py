"""Pure rules of the sales module (WO-304): amount, remaining sellable quantity, channel codes, edit/cancel states.

No database and no framework here. FR-SALE-01, FR-SALE-06, FR-SALE-07; ADR-0014, ADR-0054, ADR-0100.

* sales_amount = sold_qty x unit_price_amount, rounded half up to 2 decimals (assumption, as the other money rules).
* remaining = Σ live harvest marketable_qty - Σ live sold_qty; cancelled sales are out (FR-SALE-06, FR-SALE-07).
* Only a PENDING sale is corrected; a PENDING sale is cancelled with SALES_CREATE, a CONFIRMED one with SALES_CANCEL.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

ZERO = Decimal(0)
MAX_QTY = Decimal("1000000000000")
MIN_YEAR, MAX_YEAR = 2000, 2100
CHANNELS: frozenset[str] = frozenset({"DIRECT", "AUCTION_MARKET", "WHOLESALE_MARKET", "ONLINE", "OTHER"})
CYCLE_STATUSES_NEW_SALE: tuple[str, ...] = ("IN_PROGRESS", "HARVESTED")
CYCLE_STATUSES_CHANGE: tuple[str, ...] = ("IN_PROGRESS", "HARVESTED", "SETTLED")
CYCLE_STATUSES_ORDER: tuple[str, ...] = ("PLANNED", "IN_PROGRESS", "HARVESTED")
DUPLICATE_WINDOW_MINUTES = 10


@dataclass(frozen=True)
class SaleFact:
    sold_qty: Decimal
    sales_amount: Decimal
    status: str


def sales_amount(qty: Decimal, price: Decimal) -> Decimal:
    return (qty * price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def live_sold_total(sales: Iterable[SaleFact]) -> Decimal:
    return sum((s.sold_qty for s in sales if s.status != "CANCELLED"), ZERO)


def remaining_qty(marketable_total: Decimal, sold_total: Decimal) -> Decimal:
    return marketable_total - sold_total


def exceeds_remaining(qty: Decimal, remaining: Decimal) -> bool:
    return qty > remaining


def net_sales(sales: Iterable[SaleFact]) -> Decimal:
    return sum((s.sales_amount for s in sales if s.status != "CANCELLED"), ZERO)


def channel_issue(code: str, name: str | None) -> str | None:
    """None when fine, else ``unknown_channel`` / ``name_required`` / ``name_not_allowed``."""
    if code not in CHANNELS:
        return "unknown_channel"
    if code == "OTHER":
        return None if name is not None and name.strip() else "name_required"
    if name is not None:
        return "name_not_allowed"
    return None


def is_editable(status: str) -> bool:
    return status == "PENDING"


def cancel_permission(status: str) -> str | None:
    return {"PENDING": "SALES_CREATE", "CONFIRMED": "SALES_CANCEL"}.get(status)


_KEYS = ("buyer_name", "sold_qty", "unit_price_amount", "sold_at", "sales_channel", "sales_order_id")


def same_content(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    """Duplicate guard for a retry with a new key: the same business content (numbers compared as numbers)."""
    for k in _KEYS:
        x, y = a.get(k), b.get(k)
        if isinstance(x, Decimal) or isinstance(y, Decimal):
            if x is None or y is None or Decimal(str(x)) != Decimal(str(y)):
                return False
        elif x != y:
            return False
    return True
