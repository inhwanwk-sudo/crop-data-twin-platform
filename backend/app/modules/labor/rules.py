"""Pure rules of labor usage and standard daily rate versions: no database.

FR-LABOR-02 cost = days x rate; FR-LABOR-03 cash vs management basis; FR-LABOR-05 zero correction = cancel;
FR-LABOR-06 effective-date versions; FR-LABOR-07 DAY / JOB and hours -> days (ADR-0012, ADR-0054, ADR-0067, ADR-0098,
BMD-0013).

* Money is exact decimal, rounded half up to 2 places. Days are kept unrounded (a non-terminating hours / hours-per-day
  division stays a long NUMERIC; only the money is rounded). Assumption of RESULT-WO-207.
* DAY basis: ``amount = days x rate``. Paid: cash = management = amount. Unpaid: cash 0, management = amount at the
  standard (or given) rate. JOB basis (contract): the contract amount as is on both bases, days and the paid flag
  play no
  part, no standard rate is looked up.
* A missing rate or missing days give 0 (the service adds a warning), never an error.
* A usage row is "cancelled" when its days are 0 (ADR-0054: a wrong row is corrected to 0 and stays; the table has no
  cancel columns). A zeroed row is final.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

LABOR_TYPES: tuple[str, ...] = ("SELF", "FAMILY", "HIRED", "CONTRACTED")
STANDARD_RATE_TYPES: tuple[str, ...] = (
    "SELF",
    "FAMILY",
    "HIRED",
)  # ADR-0067 section 2: no standard rate for CONTRACTED
PAY_BASES: tuple[str, ...] = ("DAY", "JOB")
DEFAULT_HOURS_PER_DAY = Decimal(8)  # ADR-0067 section 4
MAX_NUMBER = Decimal("1000000000000")  # exclusive upper bound of hours, days and rates

_TWO_PLACES = Decimal("0.01")
_ZERO = Decimal(0)


class LaborRuleError(ValueError):
    """A combination the rules do not allow (the service turns it into a 400 on ``field``)."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


class DuplicateStart(Exception):
    """A rate version with this start date already exists for the account and type."""


@dataclass(frozen=True)
class Amounts:
    cash: Decimal
    management: Decimal


@dataclass(frozen=True)
class UsageFact:
    labor_type: str
    work_days: Decimal | None
    cash: Decimal
    management: Decimal
    cancelled: bool = False


@dataclass(frozen=True)
class TypeTotals:
    labor_type: str
    usage_count: int
    work_days: Decimal
    cash: Decimal
    management: Decimal


@dataclass(frozen=True)
class Summary:
    usage_count: int
    cash: Decimal
    management: Decimal
    by_type: tuple[TypeTotals, ...]

    @property
    def difference(self) -> Decimal:
        """ADR-0098: management - cash = own labor (and the other non-cash parts)."""
        return self.management - self.cash


@dataclass(frozen=True)
class RateSpan:
    rate_id: Any
    start: date
    end: date | None


@dataclass(frozen=True)
class RatePlan:
    close_id: Any | None  # the previous version to end ...
    close_to: date | None  # ... on this day
    new_end: date | None  # end of the new version when a later one already exists


# ---- days and money ------------------------------------------------------------------------------


def money(value: Decimal) -> Decimal:
    return value.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)


def hours_to_days(hours: Decimal, hours_per_day: Decimal) -> Decimal:
    """Hours divided by the farm's hours per day (ADR-0067 section 4), not rounded."""
    return hours / hours_per_day


def resolve_days(
    work_hours: Decimal | None, work_days: Decimal | None, hours_per_day: Decimal | None
) -> Decimal | None:
    """The days of a row: the confirmed days win, otherwise hours converted with the farm setting (default 8)."""
    if work_days is not None:
        return work_days
    if work_hours is None:
        return None
    return hours_to_days(work_hours, hours_per_day if hours_per_day else DEFAULT_HOURS_PER_DAY)


def normalize_pay_basis(labor_type: str, pay_basis: str | None) -> str:
    """DAY unless the type is a contract. CONTRACTED is always JOB, SELF / FAMILY are always DAY (ADR-0067)."""
    if labor_type not in LABOR_TYPES:
        raise LaborRuleError("labor_type", "SELF·FAMILY·HIRED·CONTRACTED 중 하나여야 합니다")
    if pay_basis is not None and pay_basis not in PAY_BASES:
        raise LaborRuleError("pay_basis", "DAY·JOB 중 하나여야 합니다")
    if labor_type == "CONTRACTED":
        if pay_basis == "DAY":
            raise LaborRuleError("pay_basis", "외주·도급(CONTRACTED)은 도급(JOB) 금액으로만 입력할 수 있습니다")
        return "JOB"
    if labor_type in ("SELF", "FAMILY") and pay_basis == "JOB":
        raise LaborRuleError("pay_basis", "자가·가족 노동은 도급(JOB)으로 입력할 수 없습니다")
    return pay_basis or "DAY"


def uses_standard_rate(labor_type: str, pay_basis: str) -> bool:
    """The standard daily rate applies to day-based rows only; a contract is never a standard-rate target."""
    return pay_basis == "DAY" and labor_type in STANDARD_RATE_TYPES


def compute_amounts(pay_basis: str, paid: bool, days: Decimal | None, rate: Decimal | None) -> Amounts:
    """The two stored figures of a usage (BMD-0013): cash and management cost."""
    if pay_basis == "JOB":
        amount = _ZERO if rate is None else money(rate)
        return Amounts(amount, amount)
    if days is None or rate is None:
        return Amounts(_ZERO, _ZERO)
    amount = money(days * rate)
    return Amounts(amount if paid else _ZERO, amount)


def is_cancelled(work_days: Decimal | None) -> bool:
    return work_days is not None and work_days == 0


def is_cancel_request(work_hours: Decimal | None, work_days: Decimal | None) -> bool:
    """Zero days, or zero hours with no days given, is the cancel correction (API spec: "work_hours/work_days=0")."""
    if work_days is not None:
        return work_days == 0
    return work_hours is not None and work_hours == 0


def summarize(facts: Iterable[UsageFact]) -> Summary:
    """Totals of the live rows, overall and per labor type; cancelled rows (ADR-0057) are left out of everything."""
    count, cash, mgmt = 0, _ZERO, _ZERO
    per: dict[str, list[Any]] = {}
    for f in facts:
        if f.cancelled:
            continue
        count += 1
        cash += f.cash
        mgmt += f.management
        t = per.setdefault(f.labor_type, [0, _ZERO, _ZERO, _ZERO])
        t[0] += 1
        t[1] += f.work_days or _ZERO
        t[2] += f.cash
        t[3] += f.management
    order = {t: i for i, t in enumerate(LABOR_TYPES)}
    by = tuple(
        TypeTotals(k, v[0], v[1], v[2], v[3]) for k, v in sorted(per.items(), key=lambda kv: order.get(kv[0], 99))
    )
    return Summary(count, cash, mgmt, by)


# ---- standard rate versions (ADR-0054 pattern C) -------------------------------------------------


def plan_rate_insert(spans: Iterable[RateSpan], new_start: date) -> RatePlan:
    """How a new version fits: the previous one ends the day before when it would overlap, and a later version bounds
    the
    new one. The same start date is a conflict (UNIQUE farm + type + start)."""
    items = list(spans)
    if any(s.start == new_start for s in items):
        raise DuplicateStart
    before = [s for s in items if s.start < new_start]
    after = [s for s in items if s.start > new_start]
    prev = max(before, key=lambda s: s.start) if before else None
    nxt = min(after, key=lambda s: s.start) if after else None
    close = prev is not None and (prev.end is None or prev.end >= new_start)
    return RatePlan(
        prev.rate_id if close and prev else None,
        new_start - timedelta(days=1) if close else None,
        nxt.start - timedelta(days=1) if nxt else None,
    )


def rate_on(spans: Iterable[RateSpan], day: date) -> RateSpan | None:
    """The version in force on ``day`` (the latest start among those covering it), or ``None``."""
    covering = [s for s in spans if s.start <= day and (s.end is None or s.end >= day)]
    return max(covering, key=lambda s: s.start) if covering else None


def check_end_date(start: date, end: date) -> bool:
    """An end date may not be before the start date (one day long is fine)."""
    return end >= start
