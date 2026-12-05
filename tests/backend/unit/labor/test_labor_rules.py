"""Pure calculation rules of labor usage and the standard daily rate versions (no database).

FR-LABOR-02 labor cost = days x rate, FR-LABOR-03 cash vs management basis, FR-LABOR-05 correction and zero cancel,
FR-LABOR-06 effective-date versions (ADR-0054 pattern C), FR-LABOR-07 DAY/JOB and hours -> days (ADR-0067, ADR-0098).

@trace FR-LABOR-02, FR-LABOR-03, FR-LABOR-05, FR-LABOR-06, FR-LABOR-07
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal as D

import pytest
from app.modules.labor import rules


def tc(*ids: str):
    frs = sorted(
        {m.group(1) for t in ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))}
    )
    return lambda fn: pytest.mark.trace(*ids, *frs)(
        pytest.mark.parametrize("tc", list(ids))(fn)
    )


# @trace FR-LABOR-07
@tc("TC-FR-LABOR-07-05-UT", "TC-FR-LABOR-07-02-UT")
@pytest.mark.parametrize(
    ("hours", "per_day", "days"),
    [
        (
            D(4),
            D(8),
            D("0.5"),
        ),  # the case: farm 8 hours a day, 4 hours entered -> 0.5 day
        (D(3), D(6), D("0.5")),
        (D(8), D(8), D(1)),
        (D(0), D(8), D(0)),
        (D(12), D(8), D("1.5")),  # more than a day is fine
        (
            D("0.5"),
            D(24),
            D("0.5") / D(24),
        ),  # upper edge of the setting (24), no rounding of the days
        (
            D(1),
            D(3),
            D(1) / D(3),
        ),  # not rounded: NUMERIC is kept, only money is rounded
    ],
)
def test_hours_become_days_with_the_farm_setting(tc, hours, per_day, days):
    assert rules.hours_to_days(hours, per_day) == days


# @trace FR-LABOR-07
@tc("TC-FR-LABOR-07-05-UT")
def test_resolve_days_prefers_the_confirmed_days_and_falls_back_to_the_farm_setting(tc):
    assert rules.resolve_days(D(4), None, D(8)) == D("0.5")
    assert rules.resolve_days(D(4), D(2), D(8)) == D(
        2
    )  # ADR-0067: hours are a suggestion, the saved days count
    assert rules.resolve_days(None, D(3), D(8)) == D(3)
    assert rules.resolve_days(None, None, D(8)) is None
    assert rules.resolve_days(D(4), None, None) == D(
        "0.5"
    )  # farm without a setting -> default 8
    assert rules.DEFAULT_HOURS_PER_DAY == D(8)


# @trace FR-LABOR-07
@tc("TC-FR-LABOR-07-02-UT", "TC-FR-LABOR-07-06-UT")
@pytest.mark.parametrize(
    ("labor_type", "given", "basis"),
    [
        ("SELF", None, "DAY"),
        ("FAMILY", "DAY", "DAY"),
        ("HIRED", None, "DAY"),
        ("HIRED", "JOB", "JOB"),
        ("CONTRACTED", None, "JOB"),
        ("CONTRACTED", "JOB", "JOB"),
    ],
)
def test_pay_basis_defaults_and_allowed_pairs(tc, labor_type, given, basis):
    assert rules.normalize_pay_basis(labor_type, given) == basis


# @trace FR-LABOR-07
@tc("TC-FR-LABOR-07-02-UT")
@pytest.mark.parametrize(
    ("labor_type", "given"),
    [
        ("CONTRACTED", "DAY"),
        ("SELF", "JOB"),
        ("FAMILY", "JOB"),
        ("HIRED", "WEEK"),
        ("NOBODY", None),
        ("", None),
    ],
)
def test_pay_basis_rejects_impossible_pairs(tc, labor_type, given):
    with pytest.raises(rules.LaborRuleError):
        rules.normalize_pay_basis(labor_type, given)


# @trace FR-LABOR-02, FR-LABOR-03
@tc(
    "TC-FR-LABOR-02-06-UT",
    "TC-FR-LABOR-03-06-UT",
    "TC-FR-LABOR-02-03-UT",
    "TC-FR-LABOR-03-03-UT",
)
@pytest.mark.parametrize(
    ("paid", "days", "rate", "cash", "mgmt"),
    [
        (
            True,
            D(2),
            D(150000),
            D(300000),
            D(300000),
        ),  # hired 2 days x 150,000: both bases equal
        (
            True,
            D(1),
            D(150000),
            D(150000),
            D(150000),
        ),  # 8 hours at 8 hours/day = 1 day -> 150,000
        (
            False,
            D(1),
            D(120000),
            D(0),
            D(120000),
        ),  # unpaid own labor: cash 0, management = standard rate
        (
            False,
            D(3),
            D(100000),
            D(0),
            D(300000),
        ),  # ADR-0098: management - cash = 300,000
        (True, D("0.5"), D("333.33"), D("166.67"), D("166.67")),  # 166.665 -> half up
        (True, D(0), D(150000), D(0), D(0)),  # zero days = zero cost
        (False, D(0), D(150000), D(0), D(0)),
        (True, D(2), D(0), D(0), D(0)),  # a rate of zero is a rate
        (
            True,
            D(1) / D(3),
            D(100),
            D("33.33"),
            D("33.33"),
        ),  # unrounded days, rounded money
        (
            True,
            D(999999999),
            D(999999999),
            D("999999998000000001.00"),
            D("999999998000000001.00"),
        ),  # exact
    ],
)
def test_day_basis_amounts_cash_and_management(tc, paid, days, rate, cash, mgmt):
    a = rules.compute_amounts("DAY", paid, days, rate)
    assert (a.cash, a.management) == (cash, mgmt)


# @trace FR-LABOR-02, FR-LABOR-03
@tc("TC-FR-LABOR-02-03-UT", "TC-FR-LABOR-03-03-UT")
def test_missing_rate_or_days_give_zero_not_an_error(tc):
    assert rules.compute_amounts("DAY", True, D(2), None) == rules.Amounts(D(0), D(0))
    assert rules.compute_amounts("DAY", True, None, D(100)) == rules.Amounts(D(0), D(0))
    assert rules.compute_amounts("JOB", True, None, None) == rules.Amounts(D(0), D(0))


# @trace FR-LABOR-07
@tc("TC-FR-LABOR-07-06-UT", "TC-FR-LABOR-07-02-UT")
@pytest.mark.parametrize("paid", [True, False])
@pytest.mark.parametrize("days", [None, D(0), D(1), D(30)])
def test_contract_amount_is_taken_as_is_and_equal_on_both_bases(tc, paid, days):
    a = rules.compute_amounts(
        "JOB", paid, days, D(500000)
    )  # days play no part, paid flag plays no part
    assert (a.cash, a.management) == (D(500000), D(500000))
    assert rules.compute_amounts("JOB", paid, days, D("0.005")).cash == D(
        "0.01"
    )  # half up


# @trace FR-LABOR-07
@tc("TC-FR-LABOR-07-06-UT")
@pytest.mark.parametrize(
    ("labor_type", "basis", "uses"),
    [
        ("SELF", "DAY", True),
        ("FAMILY", "DAY", True),
        ("HIRED", "DAY", True),
        ("HIRED", "JOB", False),
        ("CONTRACTED", "JOB", False),
    ],
)
def test_standard_rate_applies_to_day_basis_only(tc, labor_type, basis, uses):
    assert rules.uses_standard_rate(labor_type, basis) is uses


# @trace FR-LABOR-05
@tc("TC-FR-LABOR-05-05-UT")
@pytest.mark.parametrize(
    ("hours", "days", "expected"),
    [
        (None, D(0), True),
        (D(0), None, True),
        (D(0), D(0), True),
        (D(0), D(2), False),
        (D(8), D(0), True),
        (D(8), None, False),
        (None, D(1), False),
        (D("0.001"), None, False),
        (None, None, False),
    ],
)
def test_zero_hours_or_days_is_the_cancel_correction(tc, hours, days, expected):
    assert rules.is_cancel_request(hours, days) is expected


# @trace FR-LABOR-05
@tc("TC-FR-LABOR-05-05-UT")
def test_a_row_is_cancelled_when_its_days_are_zero(tc):
    assert rules.is_cancelled(D(0)) is True
    assert rules.is_cancelled(None) is False
    assert rules.is_cancelled(D("0.0001")) is False


# @trace FR-LABOR-02, FR-LABOR-03, FR-LABOR-05
@tc("TC-FR-LABOR-02-03-UT", "TC-FR-LABOR-03-03-UT", "TC-FR-LABOR-05-05-UT")
def test_summary_groups_by_type_and_leaves_cancelled_rows_out(tc):
    facts = [
        rules.UsageFact("SELF", D(2), D(0), D(240000)),
        rules.UsageFact("SELF", D(1), D(0), D(120000)),
        rules.UsageFact("HIRED", D(2), D(300000), D(300000)),
        rules.UsageFact(
            "HIRED", D(0), D(0), D(0), cancelled=True
        ),  # cancelled: not counted at all
        rules.UsageFact(
            "HIRED", D(0), D(150000), D(150000)
        ),  # zero days but not flagged: counted by its figures
        rules.UsageFact("CONTRACTED", None, D(500000), D(500000)),
    ]
    s = rules.summarize(facts)
    assert s.usage_count == 5
    assert (s.cash, s.management) == (D(950000), D(1310000))
    assert s.difference == D(360000)  # ADR-0098: management - cash = own labor
    by = {g.labor_type: g for g in s.by_type}
    assert (
        by["SELF"].usage_count == 2
        and by["SELF"].work_days == D(3)
        and by["SELF"].management == D(360000)
    )
    assert by["HIRED"].usage_count == 2 and by["HIRED"].cash == D(450000)
    assert by["CONTRACTED"].work_days == D(0) and by["CONTRACTED"].cash == D(500000)
    empty = rules.summarize([])
    assert (empty.usage_count, empty.cash, empty.management, empty.by_type) == (
        0,
        D(0),
        D(0),
        (),
    )


# ---- standard rate versions (FR-LABOR-06) ------------------------------------------------------------------------


def span(rate_id, start, end=None):
    return rules.RateSpan(rate_id, start, end)


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-08-UT", "TC-FR-LABOR-06-11-IT")
def test_new_version_closes_the_previous_one_the_day_before(tc):
    plan = rules.plan_rate_insert([span("a", date(2027, 1, 1))], date(2027, 7, 1))
    assert (plan.close_id, plan.close_to, plan.new_end) == (
        "a",
        date(2027, 6, 30),
        None,
    )


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-08-UT")
def test_previous_version_ended_earlier_is_left_alone_and_a_later_version_bounds_the_new_one(
    tc,
):
    gap = rules.plan_rate_insert(
        [span("a", date(2027, 1, 1), date(2027, 3, 31))], date(2027, 7, 1)
    )
    assert (gap.close_id, gap.close_to, gap.new_end) == (None, None, None)
    inside = rules.plan_rate_insert(
        [span("a", date(2027, 1, 1), date(2027, 12, 31))], date(2027, 7, 1)
    )
    assert (inside.close_id, inside.close_to) == ("a", date(2027, 6, 30))
    middle = rules.plan_rate_insert(
        [span("a", date(2027, 1, 1)), span("c", date(2027, 10, 1))], date(2027, 7, 1)
    )
    assert (middle.close_id, middle.close_to, middle.new_end) == (
        "a",
        date(2027, 6, 30),
        date(2027, 9, 30),
    )
    first = rules.plan_rate_insert([span("c", date(2027, 10, 1))], date(2027, 1, 1))
    assert (first.close_id, first.new_end) == (None, date(2027, 9, 30))
    none = rules.plan_rate_insert([], date(2027, 1, 1))
    assert (none.close_id, none.new_end) == (None, None)


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-08-UT")
def test_same_start_date_is_a_conflict(tc):
    with pytest.raises(rules.DuplicateStart):
        rules.plan_rate_insert([span("a", date(2027, 1, 1))], date(2027, 1, 1))


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-12-IT", "TC-FR-LABOR-06-08-UT")
def test_rate_on_a_day_follows_the_version_of_that_day(tc):
    spans = [
        span("a", date(2027, 1, 1), date(2027, 6, 30)),
        span("b", date(2027, 7, 1)),
    ]
    assert rules.rate_on(spans, date(2027, 5, 31)).rate_id == "a"
    assert (
        rules.rate_on(spans, date(2027, 6, 30)).rate_id == "a"
    )  # the end day still belongs to the old version
    assert rules.rate_on(spans, date(2027, 7, 1)).rate_id == "b"
    assert rules.rate_on(spans, date(2030, 1, 1)).rate_id == "b"
    assert rules.rate_on(spans, date(2026, 12, 31)) is None  # before the first version
    ended = [span("a", date(2027, 1, 1), date(2027, 3, 31))]
    assert (
        rules.rate_on(ended, date(2027, 4, 1)) is None
    )  # after an explicit end: no rate


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-08-UT")
def test_end_date_rules(tc):
    s = date(2027, 5, 1)
    assert rules.check_end_date(s, date(2027, 5, 1)) is True  # one day long is fine
    assert rules.check_end_date(s, date(2027, 12, 31)) is True
    assert rules.check_end_date(s, date(2027, 4, 30)) is False  # before the start
