"""Pure rules of material usage: no database (FR-MATERIAL-05, FR-MATERIAL-07; ADR-0012, ADR-0054, ADR-0077, ADR-0097).

* Cost = quantity x unit price, exact decimal, rounded half up to 2 places (assumption A-4 of RESULT-WO-205).
* Stock deduction = minus the quantity (``material_stock_txn.txn_qty`` of USAGE_DEDUCTION is negative).
* A usage row is "cancelled" when its quantity is 0 (ADR-0054: a wrong row is corrected to 0 and stays; the table has no
  cancel columns). A zero row is final: it is neither corrected again nor revived.
* ``material_name_key`` is the ADR-0077 item key: NFKC (full width -> half width), lower case, all whitespace removed.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

MATERIAL_TYPES: tuple[str, ...] = ("SEED", "FERTILIZER", "PESTICIDE", "OTHER")  # ADR-0077: fixed, no admin editing
PRICE_TYPES: tuple[str, ...] = ("ACTUAL", "STANDARD")  # ADR-0012: actual deal price vs standard price

MAX_NUMBER = Decimal("1000000000000")  # exclusive upper bound of quantity and unit price
_TWO_PLACES = Decimal("0.01")
_ZERO = Decimal(0)
_SPACES = re.compile(r"\s+")

# ADR-0033/0029: the 14 cost detail codes. OTHER has none (no "other material" code exists), so its cost row carries
# the major class MATERIAL itself (assumption A-3).
_COST_DETAIL = {
    "SEED": "SEED_COST",
    "FERTILIZER": "FERTILIZER_COST",
    "PESTICIDE": "PESTICIDE_COST",
    "OTHER": "MATERIAL",
}


class AlreadyCancelled(Exception):
    """The usage row was already corrected to zero (final state)."""


@dataclass(frozen=True)
class UsageFact:
    quantity: Decimal
    unit_price: Decimal | None
    cancelled: bool = False


@dataclass(frozen=True)
class Totals:
    live_count: int
    cost: Decimal
    stock_qty: Decimal  # negative: what the usages take out of stock


def material_name_key(name: str) -> str:
    """ADR-0077 item key of a free-text material name (idempotent)."""
    return _SPACES.sub("", unicodedata.normalize("NFKC", name)).lower()


def compute_total(quantity: Decimal, unit_price: Decimal | None) -> Decimal | None:
    """``quantity x unit_price`` rounded half up to 2 places; ``None`` while the price is unknown."""
    if unit_price is None:
        return None
    return (quantity * unit_price).quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)


def cost_amount(total: Decimal | None) -> Decimal:
    """The ``cost_log.amount`` of a usage: its total, 0 while the price is unknown."""
    return _ZERO if total is None else total


def stock_deduction_qty(quantity: Decimal) -> Decimal:
    """The signed ``txn_qty`` of the USAGE_DEDUCTION row (0 stays 0, never -0)."""
    return _ZERO if quantity == 0 else -quantity


def is_cancelled(quantity: Decimal) -> bool:
    return quantity == 0


def correction_kind(current_quantity: Decimal, new_quantity: Decimal) -> str:
    """``CANCEL`` when a live row goes to 0, else ``UPDATE``. A row at 0 is final (``AlreadyCancelled``)."""
    if is_cancelled(current_quantity):
        raise AlreadyCancelled
    return "CANCEL" if is_cancelled(new_quantity) else "UPDATE"


def cost_detail_code(material_type: str) -> str:
    """``code_detail.detail_code`` (COST_CATEGORY) of the cost row of a class; ``KeyError`` outside the four."""
    return _COST_DETAIL[material_type]


def is_negative_balance(balance: Decimal) -> bool:
    return balance < 0


def summarize(facts: Iterable[UsageFact]) -> Totals:
    """Cost and stock effect of the live usages; cancelled rows (ADR-0057) are left out of both."""
    count, cost, stock = 0, _ZERO, _ZERO
    for f in facts:
        if f.cancelled or is_cancelled(f.quantity):
            continue
        count += 1
        cost += cost_amount(compute_total(f.quantity, f.unit_price))
        stock += stock_deduction_qty(f.quantity)
    return Totals(count, cost, stock)
