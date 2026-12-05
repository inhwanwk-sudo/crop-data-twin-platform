"""Pure rules of the cost allocation: shares by weight, remainder, re-allocation plan, live total (no database).

@trace FR-COST-03, FR-COST-09
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from app.modules.cost_allocation import rules

D = Decimal


def _tc(*ids: str):
    import re

    frs = sorted({m.group(1) for t in ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
    return lambda fn: pytest.mark.trace(*ids, *frs)(pytest.mark.parametrize("tc", list(ids))(fn))


# @trace FR-COST-03
@_tc("TC-FR-COST-03-08-UT")
def test_area_split_1000000_over_2000_and_3000(tc):
    got = rules.split_by_weights(D(1000000), [("A", D(2000)), ("B", D(3000))])
    assert got == {"A": D(400000), "B": D(600000)}


# @trace FR-COST-03
@_tc("TC-FR-COST-03-08-UT")
def test_remainder_goes_to_the_largest_weight_first_one_on_a_tie(tc):
    got = rules.split_by_weights(D("100000.01"), [("A", D(1)), ("B", D(1)), ("C", D(1))])
    assert got == {"A": D("33333.35"), "B": D("33333.33"), "C": D("33333.33")}  # tie: the first listed
    got = rules.split_by_weights(D("100"), [("A", D(1)), ("B", D(5)), ("C", D(1))])  # 14.2857... / 71.4285... / 14.2857...
    assert got == {"A": D("14.28"), "B": D("71.44"), "C": D("14.28")}  # the largest share takes the rest
    assert sum(got.values()) == D("100")


# @trace FR-COST-03
@_tc("TC-FR-COST-03-05-UT")
@pytest.mark.parametrize("total", [D("0.01"), D("0.02"), D("1"), D("99999999.99"), D("123456.78"), D(1000000)])
@pytest.mark.parametrize("weights", [[1, 1], [1, 2, 3], [7, 7, 7, 7], [2000, 3000, 1], ["0.5", "0.25"]])
def test_the_total_is_always_kept_to_the_last_cent(tc, total, weights):
    ws = [(f"C{i}", D(str(w))) for i, w in enumerate(weights)]
    got = rules.split_by_weights(total, ws)
    assert set(got) == {k for k, _ in ws} and sum(got.values()) == total
    assert all(v >= 0 and v == v.quantize(D("0.01")) for v in got.values())


# @trace FR-COST-03
@_tc("TC-FR-COST-03-05-UT")
def test_boundaries_zero_weight_zero_total_and_invalid_input(tc):
    assert rules.split_by_weights(D(100), [("A", D(0)), ("B", D(4))]) == {"A": D(0), "B": D(100)}  # zero weight: no share
    assert rules.split_by_weights(D(0), [("A", D(1)), ("B", D(1))]) == {"A": D(0), "B": D(0)}
    assert rules.split_by_weights(D("0.01"), [("A", D(1)), ("B", D(1))]) == {"A": D("0.01"), "B": D(0)}
    for bad_total, bad_weights in [(D(-1), [("A", D(1))]), (D(10), []), (D(10), [("A", D(0)), ("B", D(0))]),
                                   (D(10), [("A", D(-1)), ("B", D(2))]), (D(10), [("A", D(1)), ("A", D(2))]),
                                   (D("1.234"), [("A", D(1))])]:
        with pytest.raises(ValueError):
            rules.split_by_weights(bad_total, bad_weights)


# @trace FR-COST-03
@_tc("TC-FR-COST-03-08-UT")
def test_period_days_counts_both_ends(tc):
    assert rules.period_days(date(2027, 4, 1), date(2027, 4, 10)) == 10
    assert rules.period_days(date(2027, 4, 1), date(2027, 4, 1)) == 1
    with pytest.raises(ValueError):
        rules.period_days(date(2027, 4, 2), date(2027, 4, 1))


# @trace FR-COST-03
@_tc("TC-FR-COST-03-05-UT")
def test_explicit_amounts_must_equal_the_total_and_name_exactly_the_targets(tc):
    ok = {"A": D(700000), "B": D(300000)}
    assert rules.check_explicit_amounts(D(1000000), ["A", "B"], ok) == ok
    for amounts in ({"A": D(700000), "B": D(299999)}, {"A": D(700000)}, {"A": D(700000), "B": D(300000), "C": D(0)},
                    {"A": D(1100000), "B": D(-100000)}):
        with pytest.raises(ValueError):
            rules.check_explicit_amounts(D(1000000), ["A", "B"], amounts)


# @trace FR-COST-09
@_tc("TC-FR-COST-09-13-UT")
def test_reallocation_plan_keeps_dropped_cycles_at_zero_and_adds_new_ones(tc):
    shares = {"A": D(1200000)}
    plan = rules.plan_reallocation(["A", "B"], shares)
    assert plan.amounts == {"A": D(1200000), "B": D(0)}
    assert plan.update == ["A", "B"] and plan.insert == [] and plan.zeroed == ["B"]
    plan = rules.plan_reallocation(["A", "B"], {"A": D(500), "C": D(700)})
    assert plan.amounts == {"A": D(500), "B": D(0), "C": D(700)} and plan.insert == ["C"] and plan.zeroed == ["B"]
    assert sum(plan.amounts.values()) == D(1200)  # the sum of the group is the new total
    plan = rules.plan_reallocation(["A", "B"], {"A": D(400), "B": D(600)})  # nobody dropped
    assert plan.zeroed == [] and plan.insert == []


# @trace FR-COST-09
@_tc("TC-FR-COST-09-13-UT")
def test_live_total_leaves_out_cancelled_rows_and_empty_groups_are_zero(tc):
    assert rules.live_total([(D(400000), False), (D(600000), False)]) == D(1000000)
    assert rules.live_total([(D(400000), False), (D(600000), True)]) == D(400000)
    assert rules.live_total([(D(400000), True)]) == D(0)
    assert rules.live_total([]) == D(0)
    assert rules.live_total([(D("0.10"), False), (D("0.20"), False)]) == D("0.30")  # exact decimals
