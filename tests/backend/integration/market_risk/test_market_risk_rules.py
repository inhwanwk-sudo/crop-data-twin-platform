"""Pure rules of the market-risk module (WO-411; FR-RISK-01 internal cost, FR-RISK-02 decision values, FR-RISK-04 alert).

No database: the unit cost, the weighted average over cycles, the reference gap and the alert transition.
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from mr_tcmark import tc

D = Decimal


class _Rules:
    """Imports the module when a test runs, so a missing module is a failed test and not a collection error."""

    def __getattr__(self, name):
        from app.modules.market_risk import rules as real

        return getattr(real, name)


rules = _Rules()


# ---------------------------------------------------------------- unit cost of one cycle (FR-RISK-01)
@tc("TC-FR-RISK-01-10-UT")
@pytest.mark.parametrize(
    "cost,qty,expected",
    [
        (3_000_000, 3_000, D("1000.00")),  # representative value
        (1_300_000, 1_000, D("1300.00")),
        (0, 500, D("0.00")),  # no cost yet: a real zero, not "unknown"
        (1_000, 3, D("333.33")),  # 333.333... rounded to 2 places
        (2_000, 3, D("666.67")),  # 666.666... rounded half up
        (1, 8, D("0.13")),  # 0.125 -> half up
        (D("123456789012.50"), D("0.5"), D("246913578025.00")),  # large value, fractional quantity
        (-500, 100, D("-5.00")),  # subsidy larger than the cost: the sign is kept
        (1_000, 0, None),  # no marketable quantity: unknown, never a division error
        (1_000, D("0.000"), None),
        (0, 0, None),
        (1_000, -1, None),  # a negative quantity cannot be a divisor
    ],
)
def test_unit_cost_cycle(tc, cost, qty, expected):
    assert rules.unit_cost(D(str(cost)), D(str(qty))) == expected


# ---------------------------------------------------------------- weighted average over cycles (ADR-0107)
@tc("TC-FR-RISK-01-15-UT", "TC-FR-RISK-01-10-UT")
def test_weighted_average_example_of_the_case(tc):
    """A: 1,000 won/kg x 3,000 kg, B: 1,300 won/kg x 1,000 kg -> (1,000x3,000 + 1,300x1,000) / 4,000 = 1,075."""
    items = [rules.CycleCost("A", D(3_000_000), D(3_000)), rules.CycleCost("B", D(1_300_000), D(1_000))]
    w = rules.weighted_unit_cost(items)
    assert w.unit_cost == D("1075.00")
    assert w.total_cost == D(4_300_000) and w.total_qty == D(4_000)
    assert (w.included_cycle_count, w.excluded_cycle_count) == (2, 0)
    assert w.unit_cost != D("1150.00")  # the plain average of the two unit costs is the wrong answer


@tc("TC-FR-RISK-01-15-UT", "TC-FR-RISK-01-10-UT")
def test_weighted_average_excludes_zero_quantity_and_counts_it(tc):
    items = [rules.CycleCost("A", D(3_000_000), D(3_000)), rules.CycleCost("B", D(1_300_000), D(1_000)),
             rules.CycleCost("C", D(900_000), D(0))]  # cost but nothing to sell: out of the average, shown as excluded
    w = rules.weighted_unit_cost(items)
    assert w.unit_cost == D("1075.00") and w.total_cost == D(4_300_000)
    assert (w.included_cycle_count, w.excluded_cycle_count) == (2, 1)


@tc("TC-FR-RISK-01-10-UT")
def test_weighted_average_leaves_cancelled_cycles_out_of_everything(tc):
    items = [rules.CycleCost("A", D(3_000_000), D(3_000)),
             rules.CycleCost("X", D(9_999_999), D(10), cancelled=True),  # cancelled: neither included nor excluded
             rules.CycleCost("Y", D(5), D(0), cancelled=True)]
    w = rules.weighted_unit_cost(items)
    assert w.unit_cost == D("1000.00")
    assert (w.included_cycle_count, w.excluded_cycle_count) == (1, 0)


@tc("TC-FR-RISK-01-10-UT")
@pytest.mark.parametrize("raw", [[], [("A", 10, 0, False)], [("A", 1, 1, True)]])
def test_weighted_average_without_any_quantity_is_unknown(tc, raw):
    w = rules.weighted_unit_cost([rules.CycleCost(c, D(a), D(b), x) for c, a, b, x in raw])
    assert w.unit_cost is None and w.total_qty == D(0) and w.total_cost == D(0)


@tc("TC-FR-RISK-01-10-UT")
def test_weighted_average_boundary_single_cycle_equals_cycle_cost(tc):
    one = rules.CycleCost("A", D(1_000), D(3))
    assert rules.weighted_unit_cost([one]).unit_cost == rules.unit_cost(D(1_000), D(3)) == D("333.33")


# ---------------------------------------------------------------- reference gap (FR-RISK-01/02 response)
@tc("TC-FR-RISK-01-10-UT")
def test_reference_gap_values_and_flags(tc):
    g = rules.reference_gap(D(2100), D(1800), D(2500))
    assert g["cost_gap_pct"] == D("-14.29") and g["target_gap_pct"] == D("19.05")
    assert g["market_below_cost"] is False and g["market_below_target"] is True


@tc("TC-FR-RISK-01-10-UT")
def test_reference_gap_market_below_cost_is_a_loss_signal(tc):
    g = rules.reference_gap(D(1500), D(1800), None)
    assert g["cost_gap_pct"] == D("20.00") and g["market_below_cost"] is True
    assert g["target_gap_pct"] is None and g["market_below_target"] is None


@tc("TC-FR-RISK-01-10-UT")
def test_reference_gap_rounds_half_up_and_guards_zero(tc):
    assert rules.reference_gap(D(200), D("200.01"), None)["cost_gap_pct"] == D("0.01")  # 0.005 -> half up
    assert rules.reference_gap(D(100), D(100), D(100)) == {
        "cost_gap_pct": D("0.00"), "target_gap_pct": D("0.00"), "market_below_cost": False, "market_below_target": False}
    nothing = {"cost_gap_pct": None, "target_gap_pct": None, "market_below_cost": None, "market_below_target": None}
    assert rules.reference_gap(D(0), D(1), D(1)) == nothing  # no division by a zero market price
    assert rules.reference_gap(None, D(1), D(1)) == nothing
    assert rules.reference_gap(D(100), None, None) == nothing


# ---------------------------------------------------------------- alert rule (FR-RISK-04)
@tc("TC-FR-RISK-04-10-IT")
@pytest.mark.parametrize(
    "old,new,expected",
    [(None, "HIGH", True), ("LOW", "HIGH", True), ("MEDIUM", "HIGH", True), ("HIGH", "HIGH", False),
     ("HIGH", "LOW", False), ("HIGH", "MEDIUM", False), (None, "MEDIUM", False), (None, "LOW", False),
     (None, None, False), ("LOW", None, False)],
)
def test_alert_only_when_the_level_becomes_high(tc, old, new, expected):
    assert rules.becomes_high(old, new) is expected


@tc("TC-FR-RISK-04-10-IT")
def test_alert_recipients_are_one_constant(tc):
    """ADR-0180 / spec v1.10 HG-19: sales manager, farm manager and farm owner. The case text (RISK-04-10) names only the
    first two; the recipient set lives in this one constant so a case correction changes one line."""
    assert set(rules.ALERT_ROLES) == {"SALES_MANAGER", "FARM_MANAGER", "FARM_OWNER"}
    assert "FIELD_WORKER" not in rules.ALERT_ROLES


@tc("TC-FR-RISK-02-11-IT")
def test_closed_value_sets(tc):
    assert rules.RISK_LEVELS == ("LOW", "MEDIUM", "HIGH")
    assert rules.DECISION_ACTIONS == ("SELL_NOW", "HOLD_STORAGE", "PARTIAL_SALE", "REVIEW_CONTRACT")
    assert rules.RISK_TYPES == ("PRICE_DROP", "PRICE_SURGE", "STORAGE_LOSS", "MARKET_SHORTAGE")
