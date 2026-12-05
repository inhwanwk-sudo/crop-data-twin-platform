"""``loss_factors`` of the profit summary when Extended rows exist (FR-STORE-03, FR-DISASTER-02; ADR-0055, ADR-0180 #1,
#2; WO-407). Added beside the W3 profit tests, which stay untouched: with no storage lot and no disaster row the answer
is the W3 one (an empty list). The loss is shown beside the net profit and never subtracted from it again.

@trace FR-STORE-03, FR-DISASTER-02
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from confirm_tcmark import tc

KEYS = {"storage_loss_qty", "storage_loss_amount", "unit_cost_per_kg", "disaster_estimated_loss_amount",
        "disaster_is_estimate"}


def D(v) -> Decimal:
    return Decimal(str(v))


@pytest.fixture()
def lossy_scene(mk_cost, settled, rf, rows):
    """lossy_scene() -> (cycle, lot): a settled sale and a cost of 4,100,000 (the W3 profit scene), then a stock lot
    inserted with the row factory (the module under test only reads) with a 40 kg loss and an approved 10 kg disposal."""

    def _s():
        c, _sale, _st = settled(qty=3296, price=2500)
        mk_cost(c, 4100000)
        lot = rf.insert("storage_lot", crop_cycle_id=c["crop_cycle_id"], initial_qty=1000, unit="kg",
                        stored_at=date(2027, 5, 10))
        rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="INBOUND", txn_qty=1000,
                  txn_date=date(2027, 5, 10))
        return c, lot

    return _s


@tc("TC-FR-STORE-03-07-IT", "TC-FR-DISASTER-02-07-IT")
def test_loss_factors_stay_an_empty_list_without_extended_rows_and_become_an_object_with_them(
    tc, lossy_scene, get_profit, rf, rows, settled, mk_cost
):
    c, _sale, _st = settled(qty=3296, price=2500)
    mk_cost(c, 4100000)
    plain = get_profit(c["crop_cycle_id"]).json()
    assert plain["loss_factors"] == []  # the W3 shape (no lot, no disaster row)
    lot = rf.insert("storage_lot", crop_cycle_id=c["crop_cycle_id"], initial_qty=1000, unit="kg",
                    stored_at=date(2027, 5, 10))
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="LOSS", txn_qty=40,
              txn_date=date(2027, 5, 11))
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="DISPOSAL", txn_qty=10,
              txn_date=date(2027, 5, 11), approval_status="APPROVED")
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="DISPOSAL", txn_qty=99,
              txn_date=date(2027, 5, 11), approval_status="PENDING")
    marketable = D(rows("SELECT sum(marketable_qty) AS q FROM harvest_log WHERE crop_cycle_id = %s AND "
                        "cancelled_at IS NULL", (c["crop_cycle_id"],))[0]["q"])
    wired = get_profit(c["crop_cycle_id"]).json()
    lf = wired["loss_factors"]
    assert isinstance(lf, dict) and set(lf) == KEYS
    assert D(lf["storage_loss_qty"]) == 50
    assert D(lf["unit_cost_per_kg"]) == (D(wired["total_cost_amount"]) / marketable).quantize(Decimal("0.01"))
    assert D(lf["storage_loss_amount"]) == (50 * D(wired["total_cost_amount"]) / marketable).quantize(Decimal("0.01"))
    assert D(lf["disaster_estimated_loss_amount"]) == 0 and lf["disaster_is_estimate"] is True
    for key in ("net_profit_amount", "total_cost_amount", "total_sales_amount", "profit_rate_pct",
                "breakeven_qty_kg", "breakeven_price_per_kg", "target_gap", "confirmation_status"):
        assert wired[key] == plain[key], key  # ADR-0055: no second deduction, nothing else moves
    assert set(wired["by_basis"]) == {"CASH", "MANAGEMENT"}


@pytest.mark.parametrize("basis", ["CASH", "MANAGEMENT"])
@tc("TC-FR-STORE-03-07-IT")
def test_the_loss_amount_uses_the_total_cost_of_the_asked_basis(tc, basis, lossy_scene, get_profit, rf):
    c, lot = lossy_scene()
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="LOSS", txn_qty=40,
              txn_date=date(2027, 5, 11))
    view = get_profit(c["crop_cycle_id"], params={"basis": basis}).json()
    lf = view["loss_factors"]
    assert D(lf["storage_loss_qty"]) == 40
    # the unit cost is the total cost of THIS view over the marketable quantity; the amount is that cost times 40 kg
    assert abs(D(lf["storage_loss_amount"]) - D(lf["unit_cost_per_kg"]) * 40) <= Decimal("0.5")
    assert D(view["by_basis"][basis]["total_cost_amount"]) == D(view["total_cost_amount"])  # the view IS the basis


@tc("TC-FR-DISASTER-02-02-IT")
def test_a_disaster_row_alone_makes_the_object_and_a_cancelled_one_does_not(
    tc, settled, mk_cost, get_profit, rf, rows
):
    c, _sale, _st = settled(qty=3296, price=2500)
    mk_cost(c, 4100000)
    detail = rows("SELECT d.detail_id FROM code_detail d JOIN code_category k USING (category_id) "
                  "WHERE k.category_group = 'DISASTER_TYPE' AND d.detail_code = 'TYPHOON'")[0]["detail_id"]

    def log(amount, cancelled=False):
        extra = {"cancelled_at": "2027-06-01T00:00:00+00:00", "cancel_reason": "t"} if cancelled else {}
        return rf.insert("disaster_log", crop_cycle_id=c["crop_cycle_id"], field_id=c["field_id"],
                         disaster_detail_id=detail, start_date=date(2027, 5, 10), damaged_area_m2=10,
                         estimated_loss_amount=amount, **extra)

    before = get_profit(c["crop_cycle_id"]).json()
    log(777000, cancelled=True)
    assert get_profit(c["crop_cycle_id"]).json()["loss_factors"] == []  # a cancelled row is no Extended row
    log(250000)
    log(None)  # recorded but not yet estimated
    after = get_profit(c["crop_cycle_id"]).json()
    lf = after["loss_factors"]
    assert set(lf) == KEYS and D(lf["disaster_estimated_loss_amount"]) == 250000 and lf["disaster_is_estimate"] is True
    assert D(lf["storage_loss_qty"]) == 0
    assert after["net_profit_amount"] == before["net_profit_amount"]  # ADR-0055
