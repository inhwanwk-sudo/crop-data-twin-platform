"""Pure rules of the settlement (WO-306; FR-SETTLE-01, FR-SETTLE-04, FR-SETTLE-05; BMD-0017, ADR-0014, ADR-0054).

No database and no framework here.

* settlement_amount = sales_amount - commission - transport - other deduction (API spec Core v1.26: computed by the
  server, never taken from the client). The sum of the deductions may equal but not exceed the sales amount.
* Money has at most 2 decimal places (the sales amount is rounded half up to 2 places, WO-304).
* Only a CONFIRMED sale is settled (the first step of the separated approval is done); the settlement is created
  CONFIRMED by a SETTLEMENT_CONFIRM holder who is not the sale's confirmer.
* A PENDING settlement is cancelled with SETTLEMENT_CONFIRM, a CONFIRMED one with SETTLEMENT_CANCEL (FARM_OWNER only).
  A cancelled row is out of every aggregate; a sale holds at most one live (PENDING or CONFIRMED) settlement.
"""
from __future__ import annotations

from decimal import Decimal

ZERO = Decimal(0)
MAX_AMOUNT = Decimal("1000000000000")
SETTLEABLE_SALE_STATUS = "CONFIRMED"
# Same cycle states as the confirmation / correction of a sale (WO-304 S-3, WO-305 C-2).
CYCLE_STATUSES: tuple[str, ...] = ("IN_PROGRESS", "HARVESTED", "SETTLED")
LIVE_STATUSES: tuple[str, ...] = ("PENDING", "CONFIRMED")
ALL_STATUSES: tuple[str, ...] = ("PENDING", "CONFIRMED", "CANCELLED")
# Same shape as ``sales.schemas.CYCLE_ID_RE`` (ADR-0006): kept here so the list filter needs no import of ``sales``.
CYCLE_ID_PATTERN = r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$"
DEFAULT_LIMIT = 100
MAX_LIMIT = 500


def has_money_scale(value: Decimal) -> bool:
    """True when ``value`` has at most 2 decimal places."""
    exponent = value.as_tuple().exponent
    return isinstance(exponent, int) and exponent >= -2


def deduction_total(commission: Decimal, transport: Decimal, other: Decimal) -> Decimal:
    return commission + transport + other


def deductions_exceed(sales_amount: Decimal, commission: Decimal, transport: Decimal, other: Decimal) -> bool:
    return deduction_total(commission, transport, other) > sales_amount


def settlement_amount(sales_amount: Decimal, commission: Decimal, transport: Decimal, other: Decimal) -> Decimal:
    return sales_amount - deduction_total(commission, transport, other)


def can_settle_sale(sale_status: str) -> bool:
    return sale_status == SETTLEABLE_SALE_STATUS


def is_live(settlement_status: str) -> bool:
    return settlement_status in LIVE_STATUSES


def cancel_permission(settlement_status: str) -> str | None:
    """The permission code that cancels a settlement in this state; None when it cannot be cancelled."""
    if settlement_status == "PENDING":
        return "SETTLEMENT_CONFIRM"
    if settlement_status == "CONFIRMED":
        return "SETTLEMENT_CANCEL"
    return None
