"""Pure rules of the work-log module (WO-203): plan KPI (FR-PLAN-04) and plan-vs-actual comparison (FR-WORK-05).

KPI definition used (RESULT-WO-203 section 5): denominator = plans that are not CANCELLED; completed = status COMPLETED;
late = completed after the planned date; delayed = late completed + still-open plans in status DELAYED (ADR-0064: KPI is
status based) + open PLANNED plans whose planned date is already past (WO-209: only when ``today`` is given, the
overdue judgement of the WO-211 scan); on time = completed and not late. All three rates share the denominator;
rounding is one decimal, half up.

@trace FR-PLAN-04, FR-WORK-05
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from app.modules.work_log import rules

D = date
PLAN_DAY = D(2027, 5, 10)


def tc(*ids):
    return pytest.mark.parametrize("tc", ids)


def _plan(status: str, completed_on: date | None = None, planned: date = PLAN_DAY) -> rules.PlanFact:
    return rules.PlanFact(status=status, planned_date=planned, completed_on=completed_on)


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-07-UT")
def test_ten_plans_seven_completed_five_on_time_two_late(tc):
    plans = (
        [_plan("COMPLETED", PLAN_DAY) for _ in range(3)]  # on the planned day = on time
        + [_plan("COMPLETED", D(2027, 5, 9)) for _ in range(2)]  # earlier = on time
        + [_plan("COMPLETED", D(2027, 5, 11)) for _ in range(2)]  # after the planned day = late
        + [_plan("PLANNED") for _ in range(3)]
    )
    k = rules.compute_kpi(plans)
    assert (k.total_plans, k.completed_count, k.on_time_count, k.delayed_count) == (10, 7, 5, 2)
    assert k.completion_rate_pct == Decimal("70.0")
    assert k.delay_rate_pct == Decimal("20.0")
    assert k.on_time_rate_pct == Decimal("50.0")


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-08-UT", "TC-FR-PLAN-04-03-UT")
def test_no_plans_gives_no_rate_and_no_division_error(tc):
    k = rules.compute_kpi([])
    assert k.total_plans == 0 and k.cancelled_excluded == 0
    assert k.completion_rate_pct is None and k.delay_rate_pct is None and k.on_time_rate_pct is None


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-08-UT", "TC-FR-PLAN-04-03-UT")
def test_cancelled_plans_leave_the_denominator(tc):
    plans = [_plan("COMPLETED", PLAN_DAY), _plan("PLANNED"), _plan("CANCELLED"), _plan("CANCELLED")]
    k = rules.compute_kpi(plans)
    assert k.total_plans == 2 and k.cancelled_excluded == 2
    assert k.completion_rate_pct == Decimal("50.0")
    only_cancelled = rules.compute_kpi([_plan("CANCELLED"), _plan("CANCELLED")])
    assert only_cancelled.total_plans == 0 and only_cancelled.cancelled_excluded == 2
    assert only_cancelled.completion_rate_pct is None


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-03-UT")
def test_boundaries_all_done_none_done_all_late(tc):
    done = rules.compute_kpi([_plan("COMPLETED", PLAN_DAY)] * 4)
    assert (done.completion_rate_pct, done.delay_rate_pct, done.on_time_rate_pct) == (
        Decimal("100.0"), Decimal("0.0"), Decimal("100.0"))
    none_done = rules.compute_kpi([_plan("PLANNED")] * 3)
    assert (none_done.completion_rate_pct, none_done.delay_rate_pct, none_done.on_time_rate_pct) == (
        Decimal("0.0"), Decimal("0.0"), Decimal("0.0"))
    late = rules.compute_kpi([_plan("COMPLETED", D(2027, 6, 1))] * 2)
    assert (late.completion_rate_pct, late.delay_rate_pct, late.on_time_rate_pct) == (
        Decimal("100.0"), Decimal("100.0"), Decimal("0.0"))


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-03-UT")
def test_open_delayed_plans_count_as_delayed_and_overdue_planned_ones_only_with_today(tc):
    plans = [_plan("DELAYED"), _plan("PLANNED", planned=D(2020, 1, 1)), _plan("COMPLETED", PLAN_DAY),
             _plan("IN_PROGRESS")]
    status_only = rules.compute_kpi(plans)  # no today: the status alone decides (the earlier reading)
    assert status_only.total_plans == 4 and status_only.delayed_count == 1 and status_only.completed_count == 1
    assert status_only.on_time_count == 1 and status_only.delay_rate_pct == Decimal("25.0")
    k = rules.compute_kpi(plans, today=D(2027, 6, 1))  # WO-209: the past-due PLANNED plan is delayed as well
    assert k.total_plans == 4 and k.delayed_count == 2 and k.completed_count == 1 and k.on_time_count == 1
    assert k.delay_rate_pct == Decimal("50.0")


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-03-UT", "TC-FR-PLAN-04-07-UT")
def test_a_planned_plan_is_overdue_only_after_its_planned_day(tc):
    today = D(2027, 5, 10)
    on_day = rules.compute_kpi([_plan("PLANNED", planned=today)], today=today)  # the planned day itself is not past
    assert on_day.delayed_count == 0 and on_day.delay_rate_pct == Decimal("0.0")
    next_day = rules.compute_kpi([_plan("PLANNED", planned=today)], today=D(2027, 5, 11))
    assert next_day.delayed_count == 1 and next_day.delay_rate_pct == Decimal("100.0")
    cancelled = rules.compute_kpi([_plan("CANCELLED", planned=D(2020, 1, 1))], today=today)  # cancelled never counts
    assert cancelled.total_plans == 0 and cancelled.delayed_count == 0
    done = rules.compute_kpi([_plan("COMPLETED", D(2020, 1, 1), planned=D(2020, 1, 1))], today=today)
    assert done.delayed_count == 0 and done.on_time_count == 1  # completed on time is not delayed by the calendar


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-03-UT")
def test_a_completed_plan_without_completion_date_is_not_late(tc):
    k = rules.compute_kpi([_plan("COMPLETED", None)])
    assert k.completed_count == 1 and k.on_time_count == 1 and k.delayed_count == 0


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-03-UT")
@pytest.mark.parametrize("n,d,expected", [
    (1, 3, "33.3"), (2, 3, "66.7"), (1, 8, "12.5"), (1, 16, "6.3"), (1, 7, "14.3"), (0, 5, "0.0"), (5, 5, "100.0"),
    (1, 1000, "0.1"), (1, 2000, "0.1"), (1, 3000, "0.0"),
])
def test_rates_are_rounded_to_one_decimal_half_up(tc, n, d, expected):
    assert rules.pct(n, d) == Decimal(expected)


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-03-UT")
def test_pct_of_zero_denominator_is_none(tc):
    assert rules.pct(0, 0) is None and rules.pct(3, 0) is None


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-03-UT")
def test_unknown_status_is_rejected(tc):
    with pytest.raises(ValueError):
        rules.compute_kpi([_plan("DONE")])


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-03-UT")
def test_counts_are_consistent(tc):
    plans = [_plan("COMPLETED", PLAN_DAY), _plan("COMPLETED", D(2027, 5, 20)), _plan("DELAYED"), _plan("PLANNED"),
             _plan("CANCELLED")]
    k = rules.compute_kpi(plans)
    assert k.on_time_count + (k.delayed_count - 1) == k.completed_count  # one DELAYED plan is open, not completed
    assert k.total_plans + k.cancelled_excluded == len(plans)


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-06-IT")
def test_plan_progress_sums_same_unit_actuals_and_gives_difference_and_achievement(tc):
    p = rules.plan_progress(Decimal(100), "kg", [(Decimal(30), "kg"), (Decimal("45.5"), "kg"), (None, None)])
    assert p.actual_log_count == 3 and p.comparable_log_count == 2
    assert p.actual_total_qty == Decimal("75.5") and p.diff_qty == Decimal("-24.5")
    assert p.achievement_pct == Decimal("75.5")


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-06-IT")
def test_plan_progress_ignores_other_units_and_missing_targets(tc):
    mixed = rules.plan_progress(Decimal(10), "kg", [(Decimal(5), "kg"), (Decimal(99), "ton")])
    assert mixed.actual_total_qty == Decimal(5) and mixed.comparable_log_count == 1 and mixed.diff_qty == Decimal(-5)
    no_target = rules.plan_progress(None, None, [(Decimal(5), "kg")])
    assert no_target.actual_total_qty is None and no_target.diff_qty is None and no_target.achievement_pct is None
    zero_target = rules.plan_progress(Decimal(0), "kg", [(Decimal(5), "kg")])
    assert zero_target.diff_qty == Decimal(5) and zero_target.achievement_pct is None
    no_logs = rules.plan_progress(Decimal(10), "kg", [])
    assert no_logs.actual_log_count == 0 and no_logs.actual_total_qty == Decimal(0) and no_logs.diff_qty == Decimal(-10)
    assert no_logs.achievement_pct == Decimal("0.0")
    unitless_target = rules.plan_progress(Decimal(10), None, [(Decimal(5), "kg")])
    assert unitless_target.actual_total_qty is None
