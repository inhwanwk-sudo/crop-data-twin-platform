"""Pure rules of the lot-allocation sales: FIFO suggestion, allocation checks, per-lot differences
(FR-SALE-03, FR-SALE-08; ADR-0055, ADR-0068, ADR-0054).

@trace FR-SALE-03, FR-SALE-08
"""
from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal as D

import pytest
from app.modules.sales_lot import rules
from sl_tcmark import tc


def lot(lid: str, balance, stored: date | None, created: int = 0, code: str | None = None) -> rules.LotStock:
    return rules.LotStock(lid, code if code is not None else lid, stored, datetime(2027, 10, 1, 0, created, tzinfo=UTC),
                          D(str(balance)))


# @trace FR-SALE-08
@tc("TC-FR-SALE-08-06-UT")
def test_oldest_stored_lot_is_recommended_first_300_plus_400(tc):
    lots = [lot("C", 400, date(2027, 10, 10)), lot("A", 300, date(2027, 10, 1)), lot("B", 500, date(2027, 10, 5))]
    s = rules.suggest_fifo(lots, D(700))
    assert [(i.storage_lot_id, i.suggested_qty) for i in s.items] == [("A", D(300)), ("B", D(400))]
    assert s.suggested_total == D(700) and s.shortage_qty == D(0)


# @trace FR-SALE-03, FR-SALE-08
@tc("TC-FR-SALE-03-07-UT", "TC-FR-SALE-08-03-UT")
class TestCalcBoundaries:
    def test_exact_fit_takes_the_whole_lot_and_no_shortage(self, tc):
        s = rules.suggest_fifo([lot("A", 300, date(2027, 10, 1))], D(300))
        assert [(i.storage_lot_id, i.suggested_qty) for i in s.items] == [("A", D(300))] and s.shortage_qty == D(0)

    def test_shortage_when_the_stock_is_not_enough(self, tc):
        s = rules.suggest_fifo([lot("A", 300, date(2027, 10, 1)), lot("B", 100, date(2027, 10, 2))], D(450))
        assert s.suggested_total == D(400) and s.shortage_qty == D(50)

    def test_zero_balance_and_negative_balance_lots_are_skipped(self, tc):
        s = rules.suggest_fifo([lot("A", 0, date(2027, 10, 1)), lot("B", -5, date(2027, 10, 2)),
                                lot("C", 10, date(2027, 10, 3))], D(5))
        assert [i.storage_lot_id for i in s.items] == ["C"] and s.suggested_qty_of("C") == D(5)

    def test_no_lots_means_everything_is_short(self, tc):
        s = rules.suggest_fifo([], D(70))
        assert s.items == [] and s.shortage_qty == D(70) and s.suggested_total == D(0)

    def test_decimals_are_exact(self, tc):
        s = rules.suggest_fifo([lot("A", "0.1", date(2027, 10, 1)), lot("B", "0.2", date(2027, 10, 2))], D("0.3"))
        assert s.suggested_total == D("0.3") and s.shortage_qty == D(0)

    def test_same_stored_date_goes_by_created_at_then_lot_code_then_id(self, tc):
        same = date(2027, 10, 1)
        by_created = rules.fifo_order([lot("X", 1, same, created=5), lot("Y", 1, same, created=1)])
        assert [x.storage_lot_id for x in by_created] == ["Y", "X"]
        by_code = rules.fifo_order([lot("1", 1, same, code="L-B"), lot("2", 1, same, code="L-A")])
        assert [x.storage_lot_id for x in by_code] == ["2", "1"]
        by_id = rules.fifo_order([lot("b", 1, same, code="Z"), lot("a", 1, same, code="Z")])
        assert [x.storage_lot_id for x in by_id] == ["a", "b"]

    def test_a_lot_without_stored_date_goes_last(self, tc):
        order = rules.fifo_order([lot("N", 1, None), lot("A", 1, date(2099, 1, 1))])
        assert [x.storage_lot_id for x in order] == ["A", "N"]

    @pytest.mark.parametrize("bad", [D(0), D(-1)])
    def test_sold_qty_must_be_positive(self, tc, bad):
        with pytest.raises(ValueError):
            rules.suggest_fifo([lot("A", 1, date(2027, 10, 1))], bad)

    def test_suggestion_does_not_change_the_input(self, tc):
        lots = [lot("A", 300, date(2027, 10, 1))]
        rules.suggest_fifo(lots, D(100))
        assert lots[0].balance == D(300)

    def test_total_and_duplicates(self, tc):
        assert rules.total_allocated([D(400), D("300.5")]) == D("700.5")
        assert rules.total_allocated([]) == D(0)
        assert rules.duplicate_lots(["a", "b", "a", "c", "b"]) == ["a", "b"]
        assert rules.duplicate_lots(["a", "b"]) == []

    def test_sum_matches_is_exact_not_rounded(self, tc):
        assert rules.sum_matches([D("0.1"), D("0.2")], D("0.3"))
        assert not rules.sum_matches([D(600)], D(700))
        assert not rules.sum_matches([D("699.999")], D(700))

    def test_cancelled_sales_do_not_count_in_a_sold_total(self, tc):
        assert rules.live_allocated_total([(D(400), "PENDING"), (D(300), "CANCELLED"), (D(5), "CONFIRMED")]) == D(405)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-07-UT", "TC-FR-SALE-03-12-IT")
class TestDifferences:
    def test_more_less_new_and_dropped_lots(self, tc):
        cur = {"A": D(400), "B": D(300)}
        tgt = {"A": D(250), "B": D(450), "C": D(0)}
        d = rules.diff_allocations(cur, tgt)
        assert [(x.storage_lot_id, x.delta) for x in d] == [("A", D(-150)), ("B", D(150))]

    def test_a_lot_left_out_of_the_target_goes_to_zero_and_is_restored(self, tc):
        d = rules.diff_allocations({"A": D(400), "B": D(300)}, {"A": D(700)})
        assert [(x.storage_lot_id, x.delta) for x in d] == [("A", D(300)), ("B", D(-300))]

    def test_new_lot_is_a_pure_outbound(self, tc):
        d = rules.diff_allocations({}, {"A": D(5)})
        assert [(x.storage_lot_id, x.delta, x.is_outbound) for x in d] == [("A", D(5), True)]

    def test_unchanged_is_empty(self, tc):
        assert rules.diff_allocations({"A": D(1), "B": D(0)}, {"A": D(1)}) == []

    def test_deltas_are_in_lot_id_order(self, tc):
        d = rules.diff_allocations({"b": D(1), "a": D(1)}, {"b": D(2), "a": D(2)})
        assert [x.storage_lot_id for x in d] == ["a", "b"]

    def test_net_effect_equals_the_change_of_the_sold_quantity(self, tc):
        cur, tgt = {"A": D(400), "B": D(300)}, {"A": D(100), "B": D(900)}
        assert sum(x.delta for x in rules.diff_allocations(cur, tgt)) == sum(tgt.values()) - sum(cur.values())
