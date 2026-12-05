"""Pure rules of the payment record (WO-307; FR-SETTLE-02, FR-SETTLE-03, FR-SETTLE-06; ADR-0014, ADR-0054, ADR-0070).

No database and no framework here.

* receivable = settlement amount - sum of the live (not cancelled) payments, rounded half up to 2 decimals
  (FR-SETTLE-03).
  It is signed: an overpaid settlement shows a negative value and ``over_amount`` carries the excess.
* A total above the settlement amount is allowed (warning + audit, spec v1.3, ADR-0054): ``over_amount``.
* Duplicate guard for a retry with a NEW Idempotency-Key after a lost response: the same settlement, amount, date and
  method recorded within the last ten minutes is the same payment (assumption P-2, RESULT-WO-307).
* Money has at most 2 decimal places.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

ZERO = Decimal(0)
CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("1000000000000")
MIN_YEAR, MAX_YEAR = 2000, 2100
DUPLICATE_WINDOW = timedelta(minutes=10)
OVERPAYMENT_CODE = "PAYMENT_EXCEEDS_SETTLEMENT"


def quantize(value: Decimal) -> Decimal:
    """Round half up (away from zero on ties) to 2 decimals."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def has_money_scale(value: Decimal) -> bool:
    """True when ``value`` has at most 2 decimal places."""
    exponent = value.as_tuple().exponent
    return isinstance(exponent, int) and exponent >= -2


def paid_total(payments: Iterable[tuple[Decimal, bool]]) -> Decimal:
    """Sum of the amounts of the payments that are not cancelled; each item is ``(amount, is_cancelled)``."""
    return quantize(sum((Decimal(a) for a, cancelled in payments if not cancelled), ZERO))


def receivable(settlement_amount: Decimal, payments: Iterable[tuple[Decimal, bool]]) -> Decimal:
    """Settlement amount minus the live payments (signed)."""
    return quantize(Decimal(settlement_amount) - sum((Decimal(a) for a, cancelled in payments if not cancelled), ZERO))


def over_amount(settlement_amount: Decimal, total_paid: Decimal) -> Decimal:
    """How much the paid total exceeds the settlement amount (0 when it does not)."""
    return max(ZERO, quantize(Decimal(total_paid) - Decimal(settlement_amount)))


def is_duplicate(new: Mapping[str, Any], existing: Mapping[str, Any], existing_created_at: datetime,
                 now: datetime) -> bool:
    """The same amount, date and method as a payment recorded within the last ten minutes."""
    if now - existing_created_at >= DUPLICATE_WINDOW:
        return False
    return (Decimal(new["paid_amount"]) == Decimal(existing["paid_amount"])
            and new["paid_at"] == existing["paid_at"]
            and new["payment_method"] == existing["payment_method"])
