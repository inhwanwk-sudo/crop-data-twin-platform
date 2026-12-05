"""Pure rules of the harvest module (no database): stage consistency, quantity bounds, period and totals without
cancelled rows, and the committed-quantity floor of a correction (FR-HARV-02, FR-HARV-03, FR-HARV-04, FR-HARV-05).

@trace FR-HARV-02, FR-HARV-03, FR-HARV-04, FR-HARV-05
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal as D

import pytest
from app.modules.harvest import rules


def tc(*ids: str):
    frs = sorted({m.group(1) for t in ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
    return lambda fn: pytest.mark.trace(*ids, *frs)(pytest.mark.parametrize("tc", list(ids))(fn))


def _fields(**kw):
    base = {"raw": D(5000), "dried": None, "processed": None, "marketable": None, "non_marketable": None}
    base.update(kw)
    return {i.field for i in rules.stage_issues(**base)}


# @trace FR-HARV-03
@tc("TC-FR-HARV-03-08-UT")
@pytest.mark.parametrize(
    ("kw", "bad"),
    [
        ({}, set()),  # only the raw quantity is fine
        ({"dried": D(4200), "processed": D(4000), "marketable": D(3800), "non_marketable": D(200)}, set()),  # TC-03-07 chain
        ({"dried": D(5001)}, {"dried_qty"}),  # dried > raw
        ({"dried": D(5000)}, set()),  # equal is allowed
        ({"dried": D(4200), "processed": D(4201)}, {"processed_qty"}),  # processed > dried
        ({"processed": D(5001)}, {"processed_qty"}),  # no dried stage: the base is raw
        ({"processed": D(4000), "marketable": D(3801), "non_marketable": D(200)}, {"marketable_qty", "non_marketable_qty"}),
        ({"processed": D(4000), "marketable": D(3800), "non_marketable": D(201)}, {"marketable_qty", "non_marketable_qty"}),
        ({"processed": D(4000), "non_marketable": D(4001)}, {"non_marketable_qty"}),  # one alone above the base
        ({"processed": D(4000), "marketable": D(4001)}, {"marketable_qty"}),  # one alone above the base
        ({"dried": D(4200), "marketable": D(4201)}, {"marketable_qty"}),  # no processed: the base is dried
        ({"marketable": D(5001)}, {"marketable_qty"}),  # no other stage: the base is raw
        ({"marketable": D(-1)}, {"marketable_qty"}),  # negative
        ({"dried": D("-0.5")}, {"dried_qty"}),
        ({"processed": D(0), "marketable": D(0), "non_marketable": D(0)}, set()),  # zero stages are allowed
    ],
)
def test_stage_consistency(tc, kw, bad):
    assert _fields(**kw) == bad


# @trace FR-HARV-04
@tc("TC-FR-HARV-04-01-IT")
@pytest.mark.parametrize(
    ("raw", "ok"),
    [(D(0), False), (D(-1), False), (D("-0.5"), False), (D("0.001"), True), (D(1), True), (D("999999999999.9"), True)],
)
def test_raw_quantity_must_be_positive(tc, raw, ok):
    assert rules.raw_issue(raw) is None if ok else rules.raw_issue(raw) is not None


def _f(day, raw, mkt=None, cancelled=False):
    return rules.HarvestFact(harvest_date=day, raw_harvest_qty=D(raw), marketable_qty=None if mkt is None else D(mkt),
                             cancelled=cancelled)


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-03-UT")
def test_period_is_min_to_max_and_cancelled_rows_are_left_out(tc):
    facts = [_f(date(2027, 10, 15), 5000, 3800), _f(date(2027, 10, 18), 100, 50), _f(date(2027, 10, 25), 70, 70)]
    s = rules.summarize(facts)
    assert (s.count, s.period_start, s.period_end) == (3, date(2027, 10, 15), date(2027, 10, 25))
    assert (s.raw_total, s.marketable_total) == (D(5170), D(3920))
    s2 = rules.summarize(facts[:2] + [_f(date(2027, 10, 25), 70, 70, cancelled=True)])
    assert (s2.count, s2.period_end, s2.raw_total, s2.marketable_total) == (2, date(2027, 10, 18), D(5100), D(3850))


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-03-UT")
def test_empty_and_all_cancelled_and_single_day_boundaries(tc):
    for facts in ([], [_f(date(2027, 10, 15), 5, cancelled=True)]):
        s = rules.summarize(facts)
        assert (s.count, s.period_start, s.period_end, s.raw_total, s.marketable_total) == (0, None, None, D(0), D(0))
    one = rules.summarize([_f(date(2027, 10, 15), "0.5")])
    assert (one.period_start, one.period_end, one.raw_total, one.marketable_total) == (
        date(2027, 10, 15), date(2027, 10, 15), D("0.5"), D(0))  # a missing marketable quantity counts 0


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-13-IT")
@pytest.mark.parametrize(
    ("after", "committed", "below"),
    [(D(2500), D(3000), True), (D(3000), D(3000), False), (D("2999.999"), D(3000), True), (D(0), D(0), False),
     (D(3800), D(3000), False)],
)
def test_marketable_floor_is_the_committed_quantity(tc, after, committed, below):
    assert rules.below_committed(after, committed) is below


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-13-IT")
def test_committed_quantity_counts_direct_sales_plus_stored_lots_once(tc):
    # 3000 sold directly, nothing stored
    assert rules.committed_quantity(sales_total=D(3000), sold_from_lots=D(0), lots_total=D(0)) == D(3000)
    # 3000 sold of which 1000 came out of a lot of 1500: direct 2000 + stored 1500 (the 1000 is inside the lot)
    assert rules.committed_quantity(sales_total=D(3000), sold_from_lots=D(1000), lots_total=D(1500)) == D(3500)
    # allocation larger than the sales total (inconsistent data) never makes the direct part negative
    assert rules.committed_quantity(sales_total=D(100), sold_from_lots=D(150), lots_total=D(10)) == D(10)
