"""TC-FR-AUTH-25-88 (UT, CALC) — "계산 규칙 단위 테스트 — 경계값·0·취소 제외" (WO-501).

The catalogue does not name the pure function. FR-AUTH-25 itself says cancelled records leave cost, profit and sales
aggregates, so the targets are the two pure functions that decide inclusion of a cancelled row:
``cost.rules.summarize`` / ``is_included`` (cost totals, ADR-0097/0098) and ``profit.rules.realized_sales`` /
``confirmation_status`` (realised sales, FR-PROFIT-07). No database. Chosen because every correction/cancel of the sweep ends in
one of these two sums (cost rows, sales/settlement/payment rows); see RESULT-WO-501 assumption 3.
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.modules.cost import rules as C
from app.modules.profit import rules as P

D = Decimal


def fact(amount, cancelled=False, category="ETC", basis="MANAGEMENT", **kw):
    return C.CostFact(amount=D(str(amount)), cost_category=category, detail_code=kw.get("detail_code"), recognition_basis=basis,
                      source_table=kw.get("source_table"), cost_origin=kw.get("cost_origin", "DIRECT"),
                      subsidy_type_code=kw.get("subsidy"), cancelled=cancelled)


@pytest.mark.trace("TC-FR-AUTH-25-88(UT)", "FR-AUTH-25")
@pytest.mark.parametrize("tc", ["TC-FR-AUTH-25-88(UT)"])
def test_cancelled_rows_are_in_no_total_and_boundaries_hold(tc):
    for basis in C.BASES:
        # zero rows -> zero total, zero count
        t = C.summarize([], basis)
        assert t.total == 0 and t.row_count == 0 and t.by_category == {}
        # every row cancelled -> same as no rows
        t = C.summarize([fact(1000, True), fact(250.5, True)], basis)
        assert t.total == 0 and t.row_count == 0
        # amount 0 is a live row (counted, adds nothing)
        t = C.summarize([fact(0)], basis)
        assert t.total == 0 and t.row_count == 1
        # live + cancelled: only the live one
        t = C.summarize([fact(1000), fact(2000, True), fact("0.01")], basis)
        assert t.total == D("1000.01") and t.row_count == 2
        # a large amount and decimals add exactly (Decimal, no float drift)
        t = C.summarize([fact("999999999999.99"), fact("0.01")], basis)
        assert t.total == D("1000000000000.00")
        # cancelling the same figure removes exactly its amount
        live = [fact(1500), fact(700)]
        assert C.summarize(live + [fact(700, True)], basis).total == C.summarize(live, basis).total


@pytest.mark.trace("TC-FR-AUTH-25-88(UT)", "FR-AUTH-25")
@pytest.mark.parametrize("tc", ["TC-FR-AUTH-25-88(UT)"])
def test_cancelled_is_excluded_per_category_and_a_subsidy_row_never_counts_as_cost(tc):
    rows = [fact(100, category="MATERIAL"), fact(400, True, category="MATERIAL"), fact(50, category="LABOR")]
    t = C.summarize(rows, "MANAGEMENT")
    assert t.by_category == {"MATERIAL": D(100), "LABOR": D(50)} and t.total == 150
    assert C.is_included(fact(10, subsidy="OPERATING"), "MANAGEMENT") is False
    assert C.is_included(fact(10, True), "CASH") is False
    with pytest.raises(ValueError):
        C.summarize([], "NOT_A_BASIS")


@pytest.mark.trace("TC-FR-AUTH-25-88(UT)", "FR-AUTH-25")
@pytest.mark.parametrize("tc", ["TC-FR-AUTH-25-88(UT)"])
def test_realised_sales_ignore_cancelled_and_pending_and_zero_sales_is_provisional(tc):
    S = P.SaleFact
    assert P.realized_sales([], D(0)) == P.Realized(D(0), D(0), 0)
    only_cancelled = [S("CANCELLED", D(100), D(250000), False), S("CANCELLED", D(1), D(0), True)]
    assert P.realized_sales(only_cancelled, D(0)).count == 0
    mixed = [S("CONFIRMED", D(100), D(250000), False), S("CANCELLED", D(900), D(9999999), False),
             S("PENDING", D(50), D(125000), False)]
    r = P.realized_sales(mixed, D(0))
    assert (r.qty_kg, r.net_amount, r.count) == (D(100), D(250000), 1)
    zero_amount = [S("CONFIRMED", D(10), D(0), False)]  # a confirmed sale of amount 0 is still a sale
    assert P.realized_sales(zero_amount, D(0)).count == 1
    # partial settlement is never shown as confirmed (FR-PROFIT-07): 0 live sales and 0 settled are PROVISIONAL
    assert P.confirmation_status(0, 0) == P.PROVISIONAL
    assert P.confirmation_status(3, 0) == P.PROVISIONAL
    assert P.confirmation_status(3, 1) == P.PARTIALLY_CONFIRMED
    assert P.confirmation_status(3, 3) == P.CONFIRMED
