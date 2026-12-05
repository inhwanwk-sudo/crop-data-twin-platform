"""Pure calculation rules of material usage (no database): cost, stock deduction, zero correction, cancelled rows
(FR-MATERIAL-05, FR-MATERIAL-07; ADR-0012, ADR-0054, ADR-0077, ADR-0097, ADR-0110).

@trace FR-MATERIAL-05, FR-MATERIAL-07
"""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest
from app.modules.material_usage import rules


def tc(*ids: str):
    frs = sorted({m.group(1) for t in ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
    return lambda fn: pytest.mark.trace(*ids, *frs)(pytest.mark.parametrize("tc", list(ids))(fn))


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-05-UT")
@pytest.mark.parametrize(
    ("qty", "price", "total"),
    [
        (D(20), D(1500), D(30000)),
        (D(0), D(1500), D(0)),  # zero correction: the row stays, the cost is zero
        (D(15), D(0), D(0)),  # a price of zero is a price
        (D("2.5"), D("333.333"), D("833.33")),  # 833.3325 -> half up
        (D("0.5"), D("1.01"), D("0.51")),  # 0.505 -> 0.51, not banker's rounding
        (D("0.001"), D(1), D("0.00")),
        (D(999999999999), D(999999999999), D("999999999998000000000001.00")),  # upper bound, exact
        (D(1), None, None),  # no price known: no total
        (D(0), None, None),
    ],
)
def test_total_cost_is_quantity_times_price_half_up_two_places(tc, qty, price, total):
    assert rules.compute_total(qty, price) == total


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-05-UT")
def test_cost_row_amount_and_stock_deduction_follow_the_quantity(tc):
    assert rules.cost_amount(D(30000)) == D(30000)
    assert rules.cost_amount(None) == D(0)
    assert rules.stock_deduction_qty(D(20)) == D(-20)  # deduction is negative (DDL: usage deduction < 0)
    assert rules.stock_deduction_qty(D(0)) == D(0)
    assert rules.stock_deduction_qty(D(0)) + D(0) == D(0)  # no negative zero artefact in the sum


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-05-UT")
def test_cancelled_rows_drop_out_of_the_totals(tc):
    facts = [
        rules.UsageFact(D(10), D(100), cancelled=False),
        rules.UsageFact(D(5), D(200), cancelled=False),
        rules.UsageFact(D(0), D(999), cancelled=True),  # zero-corrected row: no cost, no stock
        rules.UsageFact(D(7), D(50), cancelled=True),  # cancelled with the work log before it was zeroed
        rules.UsageFact(D(3), None, cancelled=False),  # unknown price counts 0 cost, stock still counts
    ]
    t = rules.summarize(facts)
    assert t.live_count == 3 and t.cost == D("2000.00") and t.stock_qty == D(-18)
    empty = rules.summarize([])
    assert empty.live_count == 0 and empty.cost == D(0) and empty.stock_qty == D(0)
    assert rules.summarize([rules.UsageFact(D(0), D(5), cancelled=True)]).live_count == 0


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-05-UT")
def test_a_correction_to_zero_is_a_cancel_and_a_zeroed_row_is_final(tc):
    assert rules.correction_kind(D(20), D(15)) == "UPDATE"
    assert rules.correction_kind(D(20), D(20)) == "UPDATE"
    assert rules.correction_kind(D(20), D(0)) == "CANCEL"
    with pytest.raises(rules.AlreadyCancelled):
        rules.correction_kind(D(0), D(5))
    with pytest.raises(rules.AlreadyCancelled):
        rules.correction_kind(D(0), D(0))
    assert rules.is_cancelled(D(0)) and not rules.is_cancelled(D("0.001"))


# @trace FR-MATERIAL-05
@tc("TC-FR-MATERIAL-05-06-IT")
def test_major_class_is_four_fixed_values_with_a_cost_detail_code(tc):
    assert rules.MATERIAL_TYPES == ("SEED", "FERTILIZER", "PESTICIDE", "OTHER")
    assert [rules.cost_detail_code(t) for t in rules.MATERIAL_TYPES] == [
        "SEED_COST", "FERTILIZER_COST", "PESTICIDE_COST", "MATERIAL"]
    with pytest.raises(KeyError):
        rules.cost_detail_code("MACHINE")


# @trace FR-MATERIAL-05
@tc("TC-FR-MATERIAL-05-07-IT")
@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("요소비료 (46%)", "요소비료(46%)"),
        ("비료A", "비료a"), ("비료 A", "비료a"), (" 비료A ", "비료a"), ("비료Ａ", "비료a"),  # full width -> half width
        ("비료   A", "비료a"), ("Ｂ 비료", "b비료"), ("NK\t비료\n2호", "nk비료2호"),
        ("　전각　공백　", "전각공백"),
    ],
)
def test_item_key_is_trimmed_half_width_lower_case_without_spaces(tc, name, key):
    assert rules.material_name_key(name) == key
    assert rules.material_name_key(key) == key  # idempotent


# @trace FR-MATERIAL-01
@tc("TC-FR-MATERIAL-01-07-IT")
def test_negative_balance_is_a_warning_condition(tc):
    assert rules.is_negative_balance(D("-0.001")) and not rules.is_negative_balance(D(0))
    assert not rules.is_negative_balance(D(5))
