"""Pure rules of the work-log module (FR-WORK-01/02/05, FR-PLAN-03/04; ADR-0004, ADR-0064, ADR-0147).

No database access here.

Plan KPI (``GET /work-plans/kpi``, FR-PLAN-04). The approved texts give the three names and a worked example
(10 plans: 7 completed of which 5 on time and 2 late, 3 open -> 70 % / 20 % / 50 %) but no formula, so the conservative
reading below is recorded as an assumption in RESULT-WO-203:

* denominator = plans that are not ``CANCELLED`` (cancelled plans are reported separately, never counted);
* completed = status ``COMPLETED`` (ADR-0064: the KPI is status based);
* late = completed after the planned date (the completion date is the latest live work-log date of the plan);
* delayed = late completed plans + open plans whose status is ``DELAYED`` (set by the overdue batch, ADR-0052/0064)
  + open ``PLANNED`` plans whose planned date is already past (WO-209, auto-approved: the same judgement as the overdue
  scan of WO-211, so the KPI does not wait for the batch; needs ``today``, without it only the status counts);
* on time = completed and not late (a completed plan with no known completion date is not late);
* every rate = count / denominator * 100, one decimal, half up; no plan at all -> ``None`` (not applicable).
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

PLAN_STATUSES = ("PLANNED", "IN_PROGRESS", "COMPLETED", "DELAYED", "CANCELLED")
SYNC_STATUSES = ("LOCAL_SAVED", "SYNC_PENDING", "SYNCED", "SYNC_FAILED")

# Cycle statuses that take no new work log: closed, cancelled or failed cycles (season-closed ones are the guard's 409).
CYCLE_STATUSES_WITHOUT_NEW_LOGS = ("CLOSED", "CANCELLED", "FAILED")

MIN_YEAR, MAX_YEAR = 2000, 2100
MAX_EXTRA_DATA_CHARS = 10_000

_ONE = Decimal("0.1")
_HUNDRED = Decimal(100)


def pct(numerator: int | Decimal, denominator: int | Decimal) -> Decimal | None:
    """``numerator / denominator * 100`` with one decimal (half up); ``None`` when the denominator is 0."""
    d = Decimal(denominator)
    if d == 0:
        return None
    return (Decimal(numerator) * _HUNDRED / d).quantize(_ONE, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class PlanFact:
    status: str
    planned_date: date
    completed_on: date | None = None  # latest live work-log date of a COMPLETED plan


@dataclass(frozen=True)
class Kpi:
    total_plans: int
    completed_count: int
    delayed_count: int
    on_time_count: int
    cancelled_excluded: int
    completion_rate_pct: Decimal | None
    delay_rate_pct: Decimal | None
    on_time_rate_pct: Decimal | None


def compute_kpi(plans: Iterable[PlanFact], today: date | None = None) -> Kpi:
    """``today`` (the Korean calendar day) lets an open ``PLANNED`` plan whose planned date is before it count as
    delayed; ``None`` keeps the status-only reading."""
    total = completed = late = open_delayed = cancelled = 0
    for p in plans:
        if p.status not in PLAN_STATUSES:
            raise ValueError(f"unknown plan status: {p.status}")
        if p.status == "CANCELLED":
            cancelled += 1
            continue
        total += 1
        if p.status == "COMPLETED":
            completed += 1
            if p.completed_on is not None and p.completed_on > p.planned_date:
                late += 1
        elif p.status == "DELAYED" or (p.status == "PLANNED" and today is not None and p.planned_date < today):
            open_delayed += 1
    delayed = late + open_delayed
    on_time = completed - late
    return Kpi(
        total_plans=total, completed_count=completed, delayed_count=delayed, on_time_count=on_time,
        cancelled_excluded=cancelled, completion_rate_pct=pct(completed, total), delay_rate_pct=pct(delayed, total),
        on_time_rate_pct=pct(on_time, total),
    )


@dataclass(frozen=True)
class PlanProgress:
    """Plan versus actual of one plan (FR-WORK-05, ADR-0147): one plan, N live logs."""

    actual_log_count: int  # live logs linked to the plan
    comparable_log_count: int  # of those: with a quantity in the plan's unit
    actual_total_qty: Decimal | None  # None when the plan has no target or no unit to compare with
    diff_qty: Decimal | None  # actual - target
    achievement_pct: Decimal | None  # actual / target * 100; None when the target is 0 or missing


def plan_progress(
    target_quantity: Decimal | None, target_unit: str | None, logs: Iterable[tuple[Decimal | None, str | None]]
) -> PlanProgress:
    items = list(logs)
    if target_quantity is None or target_unit is None:
        return PlanProgress(len(items), 0, None, None, None)
    total = Decimal(0)
    comparable = 0
    for qty, unit in items:
        if qty is not None and unit == target_unit:
            total += Decimal(qty)
            comparable += 1
    target = Decimal(target_quantity)
    return PlanProgress(len(items), comparable, total, total - target, pct(total, target))
