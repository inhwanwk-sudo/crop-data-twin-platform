"""Pure rules of material stock, safety stock and the cost summary (no database).

Cases: TC-FR-MATERIAL-03-03/06/07 (cost: boundaries, 0, cancelled rows; actual price before standard; cash at the
purchase date, management cost at the usage date) and TC-FR-MATERIAL-08-08 (safety stock: boundaries, 0, cancelled rows,
unit mismatch). ADR-0012, ADR-0066, ADR-0077, ADR-0097.

@trace FR-MATERIAL-03, FR-MATERIAL-04, FR-MATERIAL-08
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal as D

import pytest
from app.modules.material_stock import rules


def tc(*ids: str):
    frs = sorted({m.group(1) for t in ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
    return lambda fn: pytest.mark.trace(*ids, *frs)(pytest.mark.parametrize("tc", list(ids))(fn))


# ---- FR-MATERIAL-03 -------------------------------------------------------------------------------------------------

# @trace FR-MATERIAL-03
@tc("TC-FR-MATERIAL-03-06-UT")
def test_actual_deal_price_wins_over_the_standard_price(tc):
    c = rules.resolve_unit_price(actual=D(1200), standard=D(1000))
    assert (c.price, c.source) == (D(1200), "ACTUAL")
    assert rules.line_cost(D(10), c.price) == D(12000)
    c = rules.resolve_unit_price(actual=None, standard=D(1000))
    assert (c.price, c.source) == (D(1000), "STANDARD")
    assert rules.line_cost(D(10), c.price) == D(10000)


# @trace FR-MATERIAL-03
@tc("TC-FR-MATERIAL-03-06-UT")
@pytest.mark.parametrize(
    ("actual", "standard", "price", "source"),
    [
        (D(0), D(1000), D(0), "ACTUAL"),  # a price of zero is a price: it is not "missing"
        (None, D(0), D(0), "STANDARD"),
        (None, None, None, "UNKNOWN"),  # neither is known: no price, the cost is 0 and shown as unpriced
    ],
)
def test_price_source_boundaries(tc, actual, standard, price, source):
    c = rules.resolve_unit_price(actual=actual, standard=standard)
    assert (c.price, c.source) == (price, source)


# @trace FR-MATERIAL-03
@tc("TC-FR-MATERIAL-03-03-UT")
@pytest.mark.parametrize(
    ("qty", "price", "expected"),
    [
        (D(10), D(1200), D(12000)),
        (D(0), D(1200), D(0)),
        (D(10), D(0), D(0)),
        (D("2.5"), D("333.333"), D("833.33")),  # 833.3325 half up
        (D("0.5"), D("1.01"), D("0.51")),  # 0.505 -> 0.51 (not banker rounding)
        (D("0.001"), D(1), D("0.00")),
        (D(10), None, D(0)),  # unknown price: cost 0
    ],
)
def test_line_cost_boundaries(tc, qty, price, expected):
    assert rules.line_cost(qty, price) == expected


# @trace FR-MATERIAL-03
@tc("TC-FR-MATERIAL-03-03-UT", "TC-FR-MATERIAL-03-07-UT")
def test_cash_basis_counts_the_purchase_day_and_management_basis_the_usage_day(tc):
    events = [
        rules.CostEvent(kind="PURCHASE", day=date(2027, 4, 1), amount=D(100000)),
        rules.CostEvent(kind="USAGE", day=date(2027, 5, 10), amount=D(40000)),
    ]
    s = rules.summarize_cost(events)
    assert s.cash.total == D(100000) and s.cash.by_month == {"2027-04": D(100000)}
    assert s.management.total == D(40000) and s.management.by_month == {"2027-05": D(40000)}


# @trace FR-MATERIAL-03
@tc("TC-FR-MATERIAL-03-03-UT", "TC-FR-MATERIAL-03-07-UT")
def test_cancelled_rows_and_zero_amounts_are_left_out(tc):
    events = [
        rules.CostEvent(kind="PURCHASE", day=date(2027, 4, 1), amount=D(100000)),
        rules.CostEvent(kind="PURCHASE", day=date(2027, 4, 2), amount=D(555), cancelled=True),
        rules.CostEvent(kind="USAGE", day=date(2027, 5, 10), amount=D(40000)),
        rules.CostEvent(kind="USAGE", day=date(2027, 5, 11), amount=D(777), cancelled=True),
        rules.CostEvent(kind="USAGE", day=date(2027, 5, 12), amount=D(0)),
    ]
    s = rules.summarize_cost(events)
    assert s.cash.total == D(100000) and s.cash.count == 1
    assert s.management.total == D(40000) and s.management.count == 1
    assert rules.summarize_cost([]).cash.total == D(0) and rules.summarize_cost([]).management.count == 0


# @trace FR-MATERIAL-03
@tc("TC-FR-MATERIAL-03-03-UT")
def test_a_purchase_is_never_management_cost_and_a_usage_is_never_cash(tc):
    s = rules.summarize_cost([rules.CostEvent(kind="PURCHASE", day=date(2027, 1, 31), amount=D(5))])
    assert s.management.total == D(0) and s.cash.total == D(5)
    s = rules.summarize_cost([rules.CostEvent(kind="USAGE", day=date(2027, 1, 31), amount=D(5))])
    assert s.cash.total == D(0) and s.management.total == D(5)
    with pytest.raises(ValueError):
        rules.summarize_cost([rules.CostEvent(kind="DISPOSAL", day=date(2027, 1, 31), amount=D(5))])


# ---- FR-MATERIAL-04 -------------------------------------------------------------------------------------------------

# @trace FR-MATERIAL-04
@pytest.mark.parametrize(
    ("txn_type", "qty", "stored"),
    [
        ("PURCHASE", D(100), D(100)),
        ("INBOUND", D("0.5"), D("0.5")),
        ("ADJUSTMENT", D(-3), D(-3)),  # signed: a correction down
        ("ADJUSTMENT", D(3), D(3)),
    ],
)
def test_manual_quantity_signs(txn_type, qty, stored):
    assert rules.manual_txn_qty(txn_type, qty) == stored


# @trace FR-MATERIAL-04
@pytest.mark.parametrize(
    ("txn_type", "qty"),
    [("PURCHASE", D(0)), ("PURCHASE", D(-1)), ("INBOUND", D(0)), ("ADJUSTMENT", D(0)), ("INBOUND", D(-2))],
)
def test_manual_quantity_must_move_stock_in_the_right_direction(txn_type, qty):
    with pytest.raises(ValueError):
        rules.manual_txn_qty(txn_type, qty)


# @trace FR-MATERIAL-04
def test_balance_is_the_sum_of_the_ledger_and_zero_rows_do_not_matter():
    assert rules.balance([D(100), D(-30), D(0), D(-70)]) == D(0)
    assert rules.balance([]) == D(0)
    assert rules.balance([D(10), D(-30)]) == D(-20)  # may go negative (warned, not refused)


# ---- FR-MATERIAL-08 -------------------------------------------------------------------------------------------------

BASE = [rules.Baseline(unit="kg", min_qty=D(50))]


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-08-UT")
@pytest.mark.parametrize(
    ("balance", "status"),
    [
        (D(60), "OK"),
        (D(50), "OK"),  # equal to the minimum is not short: only "balance < min" is
        (D("49.999"), "LOW"),
        (D(40), "LOW"),
        (D(0), "LOW"),
        (D(-5), "LOW"),
    ],
)
def test_short_only_when_balance_is_below_the_minimum(tc, balance, status):
    assert rules.safety_status(balance, "kg", BASE) == status


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-08-UT")
def test_zero_minimum_is_never_short_for_a_non_negative_balance(tc):
    zero = [rules.Baseline(unit="kg", min_qty=D(0))]
    assert rules.safety_status(D(0), "kg", zero) == "OK"
    assert rules.safety_status(D("-0.1"), "kg", zero) == "LOW"


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-08-UT")
def test_other_unit_is_not_judged_and_no_baseline_is_reported(tc):
    assert rules.safety_status(D(1), "포대", BASE) == "UNIT_CHECK"
    assert rules.safety_status(D(1), "kg", []) == "NO_BASELINE"
    assert rules.safety_status(D(1), None, BASE) == "UNIT_CHECK"
    both = BASE + [rules.Baseline(unit="포대", min_qty=D(3))]
    assert rules.safety_status(D(1), "포대", both) == "LOW"  # a baseline in the item's own unit decides


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-08-UT")
@pytest.mark.parametrize(
    ("before", "after", "crossed"),
    [
        (D(60), D(40), True),  # 60 -> 40 (< 50): the one alert
        (D(50), D(49), True),
        (D(40), D(30), False),  # already short: no second alert
        (D(60), D(50), False),  # reaching the minimum is not below it
        (D(30), D(80), False),  # stock in never alerts
        (D(60), D(60), False),
    ],
)
def test_alert_only_at_the_moment_the_balance_falls_below(tc, before, after, crossed):
    assert rules.crossed_below(before, after, D(50)) is crossed


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-08-UT")
def test_cancelled_ledger_facts_do_not_count(tc):
    facts = [
        rules.StockFact(qty=D(100)),
        rules.StockFact(qty=D(-40), cancelled=True),
        rules.StockFact(qty=D(-10)),
    ]
    assert rules.balance_of(facts) == D(90)


# @trace FR-MATERIAL-08
def test_effective_rows_and_versioning_dates():
    today = date(2027, 5, 10)
    assert rules.is_effective(date(2027, 5, 1), None, today) is True
    assert rules.is_effective(date(2027, 5, 10), date(2027, 5, 10), today) is True  # last day counts
    assert rules.is_effective(date(2027, 5, 1), date(2027, 5, 9), today) is False
    assert rules.is_effective(date(2027, 5, 11), None, today) is False  # not started yet
    # new baseline: today, but never the same day as (or before) the row it replaces
    assert rules.next_start(today, old_start=date(2027, 5, 1)) == today
    assert rules.next_start(today, old_start=today) == date(2027, 5, 11)
    assert rules.next_start(today, old_start=date(2027, 6, 1)) == date(2027, 6, 2)
    assert rules.closing_end(date(2027, 5, 11)) == date(2027, 5, 10)
