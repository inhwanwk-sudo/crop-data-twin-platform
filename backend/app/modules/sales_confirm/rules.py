"""Pure rules of the sale confirmation and the channel comparison (WO-305; FR-SALE-04, FR-SALE-05).

No database and no framework here. BMD-0017, ADR-0014, ADR-0054, ADR-0099.

* Only a PENDING sale is confirmed (first step of the separated approval); a confirmed or cancelled one is
  ``INVALID_STATE_TRANSITION``. The registrar may confirm his own sale (ADR-0099); the settlement step must be done by
  another identity (BMD-0017), which is why the confirmer is stored in ``sales_log.approved_by``.
* Channel net amount = sales amount - settlement deductions (commission + transport + other); cancelled sales and
  cancelled settlements are out. Channels are listed highest net amount first (ties by channel code).
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal(0)
CONFIRMABLE_STATUS = "PENDING"
# Same cycle states as a correction/cancel of a sale (WO-304 S-3): a cycle that is not selling any more is not changed.
CYCLE_STATUSES_CONFIRM: tuple[str, ...] = ("IN_PROGRESS", "HARVESTED", "SETTLED")
UNSPECIFIED_CHANNEL = "UNSPECIFIED"


def can_confirm(approval_status: str) -> bool:
    return approval_status == CONFIRMABLE_STATUS


@dataclass(frozen=True)
class ChannelRow:
    """One group of live sales of a channel as read from the database."""

    channel: str
    sold_qty: Decimal
    sales_amount: Decimal
    deduction_amount: Decimal
    sales_count: int = 1


@dataclass(frozen=True)
class ChannelSummary:
    channel: str
    sales_count: int
    sold_qty: Decimal
    sales_amount: Decimal
    avg_unit_price: Decimal
    deduction_amount: Decimal
    net_amount: Decimal


def _avg(amount: Decimal, qty: Decimal) -> Decimal:
    if qty <= ZERO:
        return ZERO
    return (amount / qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def summarize_channels(rows: Iterable[ChannelRow]) -> list[ChannelSummary]:
    """Sum the rows per channel, weighted average price = amount / quantity, sort by net amount (highest first)."""
    acc: dict[str, list[Decimal | int]] = {}
    for r in rows:
        a = acc.setdefault(r.channel, [ZERO, ZERO, ZERO, 0])
        a[0] += r.sold_qty
        a[1] += r.sales_amount
        a[2] += r.deduction_amount
        a[3] += r.sales_count
    out = [
        ChannelSummary(
            channel=ch, sales_count=int(v[3]), sold_qty=Decimal(v[0]), sales_amount=Decimal(v[1]),
            avg_unit_price=_avg(Decimal(v[1]), Decimal(v[0])), deduction_amount=Decimal(v[2]),
            net_amount=Decimal(v[1]) - Decimal(v[2]),
        )
        for ch, v in acc.items()
    ]
    return sorted(out, key=lambda s: (-s.net_amount, s.channel))
