"""Pure rules of the cost module: the inclusion table of ADR-0098 per basis, cancelled rows, equipment holding costs
split from rentals (no database).

Placed under integration/cost because the WO-301 edit paths allow no other test folder (RESULT-WO-301 section 5).

@trace FR-COST-01, FR-EQUIP-03
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from app.modules.cost import rules
from app.modules.cost.rules import CostFact
from cost_tcmark import tc

D = Decimal


def fact(amount, category="ETC", code="OTHER_COST", basis="MANAGEMENT", source=None, origin="DIRECT", subsidy=None,
         cancelled=False, equipment=None, day=None) -> CostFact:
    return CostFact(
        amount=D(str(amount)), cost_category=category, detail_code=code, recognition_basis=basis, source_table=source,
        cost_origin=origin, subsidy_type_code=subsidy, cancelled=cancelled, equipment_code_id=equipment,
        incurred_date=day,
    )


# @trace FR-COST-01
@tc("TC-FR-COST-01-03-UT")
def test_inclusion_table_of_adr_0098_per_basis(tc):
    # rows both bases carry
    for f in (fact(100), fact(10, "LABOR", "LABOR_COST"), fact(10, "EQUIPMENT", "FUEL_COST"),
              fact(10, "EQUIPMENT", "EQUIPMENT_RENTAL_COST", source="equipment_usage"),
              fact(10, "ETC", "OTHER_COST", origin="ALLOCATED")):
        assert rules.is_included(f, "CASH") and rules.is_included(f, "MANAGEMENT"), f
    # purchase spending: cash only; usage: management only (ADR-0097)
    purchase = fact(30, "MATERIAL", "FERTILIZER_COST", basis="CASH", source="material_stock_txn")
    usage = fact(30, "MATERIAL", "FERTILIZER_COST", basis="MANAGEMENT", source="input_usage")
    assert rules.is_included(purchase, "CASH") and not rules.is_included(purchase, "MANAGEMENT")
    assert rules.is_included(usage, "MANAGEMENT") and not rules.is_included(usage, "CASH")
    # depreciation is not cash; the labor_usage cost row is the management figure (cash comes from labor_usage)
    dep = fact(50, "EQUIPMENT", "DEPRECIATION_COST")
    assert rules.is_included(dep, "MANAGEMENT") and not rules.is_included(dep, "CASH")
    labor_row = fact(200, "LABOR", "LABOR_COST", source="labor_usage")
    assert rules.is_included(labor_row, "MANAGEMENT") and not rules.is_included(labor_row, "CASH")
    # subsidies are shown apart, never in either total (ADR-0098 section 3, ADR-0156)
    sub = fact(70, "ETC", "OTHER_COST", subsidy="OPERATING_OFFSET")
    assert not rules.is_included(sub, "CASH") and not rules.is_included(sub, "MANAGEMENT")
    # a cancelled row is in no total
    gone = fact(100, cancelled=True)
    assert not rules.is_included(gone, "CASH") and not rules.is_included(gone, "MANAGEMENT")


# @trace FR-COST-01
@tc("TC-FR-COST-01-03-UT")
def test_totals_boundaries_zero_decimals_and_cancelled(tc):
    assert rules.summarize([], "CASH").total == 0 and rules.summarize([], "MANAGEMENT").total == 0
    facts = [fact(0), fact("0.1"), fact("0.2"), fact(100, cancelled=True), fact(5, "LABOR", "LABOR_COST")]
    s = rules.summarize(facts, "MANAGEMENT")
    assert s.total == D("5.3") and s.row_count == 4  # exact decimal sum, the cancelled row is out
    assert s.by_category == {"ETC": D("0.3"), "LABOR": D("5")}
    with pytest.raises(ValueError):
        rules.summarize(facts, "BOTH")
    # extra figures (labor cash taken from labor_usage.cash_cost_amount) join the cash total only
    s_cash = rules.summarize(facts + [fact(200, "LABOR", "LABOR_COST", source="labor_usage")], "CASH",
                             extra_labor_cash=D("150"))
    assert s_cash.total == D("155.3") and s_cash.by_category["LABOR"] == D("155")
    s_mgmt = rules.summarize(facts + [fact(200, "LABOR", "LABOR_COST", source="labor_usage")], "MANAGEMENT",
                             extra_labor_cash=D("150"))  # ignored for the management basis
    assert s_mgmt.total == D("205.3")


# @trace FR-COST-01
@tc("TC-FR-COST-01-03-UT")
def test_cash_and_management_difference_follows_the_adjustment_formula_of_adr_0098(tc):
    """management - cash = self/family labor + depreciation + (usage - purchase)."""
    facts = [
        fact(100),  # both
        fact(30, "MATERIAL", "FERTILIZER_COST", basis="CASH", source="material_stock_txn"),  # purchase
        fact(20, "MATERIAL", "FERTILIZER_COST", basis="MANAGEMENT", source="input_usage"),  # usage
        fact(50, "EQUIPMENT", "DEPRECIATION_COST"),
        fact(350, "LABOR", "LABOR_COST", source="labor_usage"),  # 200 self + 150 hired (management figure)
    ]
    cash = rules.summarize(facts, "CASH", extra_labor_cash=D("150")).total
    mgmt = rules.summarize(facts, "MANAGEMENT", extra_labor_cash=D("150")).total
    assert cash == D("280") and mgmt == D("520")
    assert mgmt - cash == D("200") + D("50") + (D("20") - D("30"))


# @trace FR-COST-01, FR-COST-08
@tc("TC-FR-COST-01-03-UT")
def test_manual_row_test_and_edit_block_reasons(tc):
    assert rules.is_manual(None, "DIRECT") and rules.is_manual("equipment_code", "DIRECT")
    assert not rules.is_manual("input_usage", "DIRECT") and not rules.is_manual(None, "ALLOCATED")
    assert rules.edit_block_reason(None, "DIRECT") is None
    assert "원천" in (rules.edit_block_reason("labor_usage", "DIRECT") or "")
    assert "배분" in (rules.edit_block_reason(None, "ALLOCATED") or "")


# @trace FR-EQUIP-03
@tc("TC-FR-EQUIP-03-06-UT")
def test_holding_costs_five_items_rental_apart_from_owned(tc):
    eq = "e1"
    facts = [
        fact(100, "EQUIPMENT", "DEPRECIATION_COST", equipment=eq),
        fact(40, "EQUIPMENT", "FUEL_COST", equipment=eq),
        fact(10, "EQUIPMENT", "REPAIR_COST", equipment=eq),
        fact(5, "EQUIPMENT", "INSURANCE_COST", equipment=eq),
        fact(60, "EQUIPMENT", "EQUIPMENT_RENTAL_COST", equipment=eq),
        fact(999, "EQUIPMENT", "FUEL_COST", equipment=eq, cancelled=True),  # cancelled: out
        fact(7, "EQUIPMENT", "EQUIPMENT_COST", equipment=eq),  # the parent code is not one of the five
        fact(8, "ETC", "OTHER_COST", equipment=eq),
    ]
    h = rules.summarize_holding(facts)
    assert [r.detail_code for r in h.items] == [
        "DEPRECIATION_COST", "FUEL_COST", "REPAIR_COST", "INSURANCE_COST", "EQUIPMENT_RENTAL_COST"
    ]  # always five rows, fixed order
    assert [r.amount for r in h.items] == [D(100), D(40), D(10), D(5), D(60)]
    assert h.owned_total == D(155) and h.rental_total == D(60) and h.total == D(215)
    assert [r.kind for r in h.items] == ["OWNED", "OWNED", "OWNED", "OWNED", "RENTAL"]
    empty = rules.summarize_holding([])
    assert [r.amount for r in empty.items] == [D(0)] * 5 and empty.total == 0 and len(empty.items) == 5


# @trace FR-EQUIP-03
@tc("TC-FR-EQUIP-03-06-UT")
def test_period_is_inclusive_and_open_ended(tc):
    d = date(2027, 5, 10)
    assert rules.in_period(d, None, None)
    assert rules.in_period(d, d, d)  # both ends inclusive
    assert rules.in_period(d, date(2027, 5, 1), None) and rules.in_period(d, None, date(2027, 5, 10))
    assert not rules.in_period(d, date(2027, 5, 11), None) and not rules.in_period(d, None, date(2027, 5, 9))
    assert not rules.in_period(None, date(2027, 5, 1), None)  # a row without a date is out of a bounded period
    assert rules.in_period(None, None, None)
    facts = [fact(10, "EQUIPMENT", "FUEL_COST", equipment="e", day=date(2027, 5, 9)),
             fact(20, "EQUIPMENT", "FUEL_COST", equipment="e", day=d),
             fact(40, "EQUIPMENT", "FUEL_COST", equipment="e", day=date(2027, 5, 11))]
    h = rules.summarize_holding(facts, date_from=d, date_to=d)
    assert next(i for i in h.items if i.detail_code == "FUEL_COST").amount == D(20)
