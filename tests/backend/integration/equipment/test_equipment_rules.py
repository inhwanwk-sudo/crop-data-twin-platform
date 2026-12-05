"""Pure calculation rules of equipment usage: no database (FR-EQUIP-02, FR-EQUIP-07; ADR-0012, ADR-0053, ADR-0054).

These are the unit cases (UT) of the WO; they live in this folder because the WO's writable test path is only
``tests/backend/integration/equipment/`` (RESULT-WO-208 section 5). They use no fixture, so no database is opened.

@trace FR-EQUIP-02, FR-EQUIP-07
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from eq_tcmark import tc

D = Decimal


def _rules():
    from app.modules.equipment import rules

    return rules


# @trace FR-EQUIP-02
@tc("TC-FR-EQUIP-02-06-UT")
def test_each_basis_uses_only_its_own_quantity(tc):
    r = _rules()
    assert r.compute_total("HOUR", D(3), D(5000), D(30000)) == D("90000.00")  # area is ignored
    assert r.compute_total("AREA", D(3), D(5000), D(12)) == D("60000.00")  # hours are ignored
    assert r.compute_total("AREA", None, D(5000), D("12.5")) == D("62500.00")
    assert r.compute_total("FLAT", D(3), D(5000), D(150000)) == D("150000.00")  # rental price taken as is
    assert r.compute_total("FLAT", None, D(1), D(150000)) == D("150000.00")
    # a rate on another basis never changes the result: same rate, three bases, three amounts
    assert len({r.compute_total(b, D(2), D(10), D(100)) for b in ("HOUR", "AREA", "FLAT")}) == 3


# @trace FR-EQUIP-02, FR-EQUIP-07
@tc("TC-FR-EQUIP-02-03-UT", "TC-FR-EQUIP-07-05-UT")
def test_boundaries_zero_rounding_and_unknown_rate(tc):
    r = _rules()
    assert r.compute_total("HOUR", D(0), D(0), D(30000)) == D(0)  # cancelled row costs nothing
    assert r.compute_total("FLAT", D(0), None, D(150000)) == D(0)  # even a flat price
    assert r.compute_total("HOUR", None, D(0), D(30000)) == D(0)
    assert r.compute_total("HOUR", D(3), None, None) is None  # no rate yet: unknown, not zero
    assert r.compute_total(None, D(3), None, D(100)) is None  # no basis: unknown
    assert r.compute_total("HOUR", D(3), None, D(0)) == D("0.00")  # a zero rate is a known zero
    assert r.compute_total("HOUR", D("0.5"), None, D("0.03")) == D("0.02")  # 0.015 -> half up
    assert r.compute_total("HOUR", D("2.5"), None, D("0.005")) == D("0.01")  # 0.0125 -> 0.01
    assert r.compute_total("HOUR", D("0.333"), None, D(10)) == D("3.33")
    big = D("999999999999")
    assert r.compute_total("HOUR", big, None, D(1)) == D("999999999999.00")
    assert r.cost_amount(None) == D(0) and r.cost_amount(D("12.30")) == D("12.30")


# @trace FR-EQUIP-07
@tc("TC-FR-EQUIP-07-05-UT")
def test_cancelled_means_hours_and_area_both_zero_or_absent(tc):
    r = _rules()
    assert r.is_cancelled(D(0), D(0)) and r.is_cancelled(None, D(0)) and r.is_cancelled(D(0), None)
    assert not r.is_cancelled(D("0.01"), D(0)) and not r.is_cancelled(None, D(1))
    assert r.correction_kind((D(3), None), (D(0), D(0))) == "CANCEL"
    assert r.correction_kind((D(3), None), (D(4), None)) == "UPDATE"
    with pytest.raises(r.AlreadyCancelled):
        r.correction_kind((D(0), D(0)), (D(3), None))


# @trace FR-EQUIP-01, FR-EQUIP-02
@tc("TC-FR-EQUIP-01-07-IT", "TC-FR-EQUIP-02-06-UT")
def test_state_rules_basis_needs_its_quantity_and_a_rate_needs_a_basis(tc):
    r = _rules()
    assert r.check_state(D(3), None, "HOUR", D(1)) == []
    assert r.check_state(D(3), None, None, None) == []  # owned equipment without any rate
    assert r.check_state(D(3), None, "HOUR", None) == []  # basis without a rate: cost stays 0 with a warning
    assert [f for f, _c, _m in r.check_state(None, D(5), "HOUR", D(1))] == ["usage_hours"]
    assert [f for f, _c, _m in r.check_state(D(0), D(5), "HOUR", D(1))] == ["usage_hours"]
    assert [f for f, _c, _m in r.check_state(D(3), None, "AREA", D(1))] == ["usage_area_m2"]
    assert [f for f, _c, _m in r.check_state(D(3), None, None, D(1))] == ["rate_basis"]
    assert r.check_state(D(3), None, "FLAT", D(1)) == []
    assert [f for f, _c, _m in r.check_state(None, None, None, None)] == ["usage_hours"]  # neither quantity


# @trace FR-EQUIP-02
@tc("TC-FR-EQUIP-02-03-UT")
def test_summary_leaves_cancelled_rows_out_and_splits_owned_from_rented(tc):
    r = _rules()
    facts = [
        r.UsageFact("OWNED", "HOUR", D(2), None, D(100)),
        r.UsageFact("RENTED", "AREA", None, D(5000), D(60000)),
        r.UsageFact("RENTED", "FLAT", D(1), None, D(150000)),
        r.UsageFact("RENTED", "HOUR", D(0), D(0), D(0)),  # cancelled by zero quantities
        r.UsageFact("RENTED", "HOUR", D(9), None, D(999), cancelled=True),  # cancelled by flag
        r.UsageFact("OWNED", None, D(1), None, None),  # no rate: counts, adds 0
    ]
    t = r.summarize(facts)
    assert t.live_count == 4 and t.usage_hours == D(4) and t.usage_area_m2 == D(5000)
    assert t.cost == D(210100)
    assert t.by_ownership == {"OWNED": D(100), "RENTED": D(210000)}
    assert t.by_basis == {"HOUR": D(100), "AREA": D(60000), "FLAT": D(150000), None: D(0)}
    empty = r.summarize([])
    assert empty.live_count == 0 and empty.cost == D(0) and empty.by_ownership == {} and empty.by_basis == {}


# @trace FR-EQUIP-02
@tc("TC-FR-EQUIP-02-06-UT")
def test_cost_detail_code_of_ownership(tc):
    r = _rules()
    assert r.cost_detail_code("RENTED") == "EQUIPMENT_RENTAL_COST"  # ADR-0053 child code
    assert r.cost_detail_code("OWNED") == "EQUIPMENT_COST"  # no child fits a per-use cost of own machines (A-3)
    with pytest.raises(KeyError):
        r.cost_detail_code("LEASED")
