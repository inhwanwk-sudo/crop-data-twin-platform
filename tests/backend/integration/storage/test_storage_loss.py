"""Storage loss of a cycle and the ``loss_factors`` of the profit view (FR-STORE-03, FR-DISASTER-02; ADR-0003, 0014,
0055, 0176 #2, 0180 #1, #2; WO-407).

The loss is a loss FACTOR: it is shown beside the net profit and never subtracted from it again (ADR-0055).

@trace FR-STORE-03, FR-DISASTER-02
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from storage_tcmark import (
    NO_PROFIT_ROLES,
    NO_VIEW_ROLES,
    PROFIT_ROLES,
    VIEW_ROLES,
    tc,
)

LOSS_KEYS = {"storage_loss_qty", "storage_loss_amount", "unit_cost_per_kg", "disaster_estimated_loss_amount",
             "disaster_is_estimate"}


def D(v) -> Decimal:
    return Decimal(str(v))


@pytest.fixture(scope="session")
def code(rows):
    def _c(detail_code: str) -> str:
        r = rows(
            """SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                WHERE c.category_group = 'DISASTER_TYPE' AND d.detail_code = %s""", (detail_code,))
        return str(r[0]["detail_id"])

    return _c


@pytest.fixture(scope="session")
def mk_disaster(rf, code, world):
    from factories.wo404_disaster import insert_disaster_log

    def _d(cycle: dict, amount, detail: str = "TYPHOON", cancelled: bool = False) -> dict:
        return insert_disaster_log(rf, code, cycle, world["users"]["FARM_OWNER"]["app_user_id"], detail=detail,
                                   amount=amount, cancelled=cancelled)

    return _d


@pytest.fixture()
def loss_scene(scene, mk_cost, mk_lot, post_txn, mk_txn):
    """loss_scene() -> (cycle, lot): harvest 1000 kg, cost 4,000,000 (= 4,000 per kg), a lot of 1000 kg with a loss of
    50 kg, an APPROVED disposal of 30 kg, a PENDING one of 20 kg and a REJECTED one of 10 kg."""

    def _s():
        cycle = scene(harvest_qty=1000)
        mk_cost(cycle, 4000000)
        lot = mk_lot(cycle, 1000)
        lid = lot["storage_lot_id"]
        assert post_txn(lid, {"txn_type": "LOSS", "txn_qty": 50, "txn_date": "2027-05-11", "reason": "감모"}
                        ).status_code == 201
        mk_txn(lid, "DISPOSAL", 30, "APPROVED")
        mk_txn(lid, "DISPOSAL", 20, "PENDING")
        mk_txn(lid, "DISPOSAL", 10, "REJECTED")
        return cycle, lot

    return _s


# ---- GET /crop-cycles/{id}/storage-loss ---------------------------------------------------------------------------

@pytest.mark.parametrize("role", VIEW_ROLES)
@tc("TC-FR-STORE-03-02-IT")
def test_roles_with_storage_view_read_the_storage_loss(tc, role, loss_scene, get_loss):
    cycle, _ = loss_scene()
    r = get_loss(cycle["crop_cycle_id"], role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["crop_cycle_id"] == cycle["crop_cycle_id"]
    assert D(j["storage_loss_qty"]) == 80  # LOSS 50 + the APPROVED disposal 30; pending and rejected are not a loss
    if role == "FIELD_WORKER":  # ADR-0176 #2: no money key at all
        assert not ({"storage_loss_amount", "unit_cost_per_kg"} & set(j)), j
        assert "4000" not in str(j) and "320000" not in str(j)
    else:
        assert D(j["unit_cost_per_kg"]) == 4000 and D(j["storage_loss_amount"]) == 320000
    assert D(j["loss_qty_by_type"]["LOSS"]) == 50 and D(j["loss_qty_by_type"]["DISPOSAL"]) == 30
    assert D(j["pending_disposal_qty"]) == 20


@pytest.mark.trace("TC-FR-STORE-03-02-IT", "FR-STORE-03")
def test_the_unit_cost_is_the_total_cost_over_the_marketable_quantity_and_null_without_a_denominator(
    scene, mk_cost, mk_lot, mk_txn, get_loss, harvest
):
    nothing = scene(harvest_qty=None)  # no harvest: a lot cannot be made, a loss row is seeded directly
    mk_cost(nothing, 1000)
    r = get_loss(nothing["crop_cycle_id"])
    assert r.status_code == 200 and D(r.json()["storage_loss_qty"]) == 0
    assert r.json()["storage_loss_amount"] is None and r.json()["unit_cost_per_kg"] is None
    # a cancelled harvest and a cancelled lot are out of the figures
    c = scene(harvest_qty=2000)
    harvest(c, 9999, cancelled=True)
    mk_cost(c, 3000000)
    lot = mk_lot(c, 100)
    mk_txn(lot["storage_lot_id"], "LOSS", 10)
    j = get_loss(c["crop_cycle_id"]).json()
    assert D(j["unit_cost_per_kg"]) == 1500 and D(j["storage_loss_amount"]) == 15000


@pytest.mark.trace("FR-STORE-03")
def test_a_cancelled_lot_and_cancelled_events_never_count_as_loss(
    scene, mk_lot, mk_txn, cancel_lot, mk_cost, get_loss, rows
):
    cycle = scene(harvest_qty=1000)
    mk_cost(cycle, 1000000)
    lot = mk_lot(cycle, 100)
    keep = mk_lot(cycle, 100)
    mk_txn(keep["storage_lot_id"], "LOSS", 7)
    # the lot with a loss cannot be cancelled through the API; a cancelled lot with a loss row (forced) is not counted
    rows("UPDATE storage_lot SET cancelled_at = now(), cancel_reason = 't' WHERE storage_lot_id = %s",
         (lot["storage_lot_id"],))
    mk_txn(lot["storage_lot_id"], "LOSS", 40)
    assert D(get_loss(cycle["crop_cycle_id"]).json()["storage_loss_qty"]) == 7


@pytest.mark.parametrize("role", NO_VIEW_ROLES)
@pytest.mark.trace("FR-STORE-03")
def test_roles_without_storage_view_cannot_read_the_loss(role, loss_scene, get_loss):
    cycle, _ = loss_scene()
    assert get_loss(cycle["crop_cycle_id"], role=role).status_code == 403


@pytest.mark.trace("FR-STORE-03")
def test_the_loss_of_other_accounts_unassigned_workers_and_unknown_cycles(loss_scene, get_loss, world):
    cycle, _ = loss_scene()
    for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert get_loss(cycle["crop_cycle_id"], headers=headers).status_code == 403
    assert get_loss("not-a-cycle").status_code == 404
    assert get_loss("2027-NOSUCH-RICE-V1-TRANSPLANT_GENERAL-0001").status_code == 403
    named_other = get_loss(cycle["crop_cycle_id"], params={"farm_business_id": str(world["fid_b"])})
    assert named_other.status_code == 403
    assert get_loss(cycle["crop_cycle_id"], params={"farm_business_id": "x"}).status_code == 400


@pytest.mark.trace("FR-STORE-03")
def test_the_loss_basis_follows_the_profit_basis(loss_scene, mk_cost, get_loss, get_profit):
    cycle, _ = loss_scene()
    mk_cost(cycle, 1000000, basis="CASH")
    cash = get_profit(cycle["crop_cycle_id"], params={"basis": "CASH"}).json()
    mgmt = get_profit(cycle["crop_cycle_id"], params={"basis": "MANAGEMENT"}).json()
    for basis, view in (("CASH", cash), ("MANAGEMENT", mgmt)):
        loss = get_loss(cycle["crop_cycle_id"], params={"basis": basis}).json()
        assert D(loss["unit_cost_per_kg"]) == D(view["total_cost_amount"]) / 1000
        assert D(loss["storage_loss_amount"]) == D(view["loss_factors"]["storage_loss_amount"])
    assert get_loss(cycle["crop_cycle_id"], params={"basis": "BOGUS"}).status_code == 400


# ---- loss_factors in the profit view (ADR-0055, ADR-0180) -----------------------------------------------------------

@pytest.mark.parametrize("role", PROFIT_ROLES)
@tc("TC-FR-STORE-03-01-IT")
def test_roles_with_profit_view_see_the_loss_factors_object(tc, role, loss_scene, get_profit):
    cycle, _ = loss_scene()
    r = get_profit(cycle["crop_cycle_id"], role=role)
    assert r.status_code == 200, r.text
    lf = r.json()["loss_factors"]
    assert isinstance(lf, dict) and set(lf) == LOSS_KEYS, lf
    assert D(lf["storage_loss_qty"]) == 80 and D(lf["unit_cost_per_kg"]) == 4000
    assert D(lf["storage_loss_amount"]) == 320000
    assert D(lf["disaster_estimated_loss_amount"]) == 0 and lf["disaster_is_estimate"] is True
    assert {"breakeven_qty_kg", "breakeven_price_per_kg", "target_gap", "net_profit_amount"} <= set(r.json())


@pytest.mark.parametrize("role", NO_PROFIT_ROLES)
@tc("TC-FR-STORE-03-03-IT")
def test_roles_without_profit_view_are_403_on_the_profit_summary(tc, role, loss_scene, get_profit):
    cycle, _ = loss_scene()
    r = get_profit(cycle["crop_cycle_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert "loss_factors" not in r.text


@tc("TC-FR-STORE-03-03-IT")
def test_other_accounts_are_403_on_the_profit_summary(tc, loss_scene, get_profit, world):
    cycle, _ = loss_scene()
    for headers in (world["h_b"], world["h_lonely"]):
        assert get_profit(cycle["crop_cycle_id"], headers=headers).status_code == 403


@tc("TC-FR-STORE-03-07-IT")
def test_loss_and_approved_disposal_reduce_the_stock_and_show_as_loss_factors_without_a_second_deduction(
    tc, scene, mk_cost, mk_sale, mk_lot, post_txn, mk_txn, get_lots, get_loss, get_profit
):
    cycle = scene(harvest_qty=1000)
    mk_cost(cycle, 4000000)
    mk_sale(cycle, 200, "CONFIRMED", amount=900000)  # a Core sale before the lots exist
    before = get_profit(cycle["crop_cycle_id"]).json()
    assert before["loss_factors"] == []  # no lot and no disaster row: the W3 answer, unchanged
    lot = mk_lot(cycle, 800)  # 1000 - 200 sold = 800 left to store
    assert get_profit(cycle["crop_cycle_id"]).json()["loss_factors"]["storage_loss_qty"] == 0
    lid = lot["storage_lot_id"]
    post_txn(lid, {"txn_type": "LOSS", "txn_qty": 50, "txn_date": "2027-05-11", "reason": "감모 50kg"})
    mk_txn(lid, "DISPOSAL", 30, "APPROVED")
    item = get_lots({"crop_cycle_id": cycle["crop_cycle_id"]}).json()["items"][0]
    assert D(item["balance_qty"]) == 800 - 80  # the sellable stock is 80 kg lower
    after = get_profit(cycle["crop_cycle_id"]).json()
    lf = after["loss_factors"]
    assert D(lf["storage_loss_qty"]) == 80 and D(lf["unit_cost_per_kg"]) == 4000 and D(lf["storage_loss_amount"]) == 320000
    loss = get_loss(cycle["crop_cycle_id"]).json()
    assert D(loss["storage_loss_qty"]) == D(lf["storage_loss_qty"]) and D(loss["storage_loss_amount"]) == D(
        lf["storage_loss_amount"])
    # the loss is never subtracted again: every money figure of the summary is the same as before
    for key in ("net_profit_amount", "total_cost_amount", "total_sales_amount", "profit_rate_pct",
                "other_income_amount", "breakeven_qty_kg", "breakeven_price_per_kg", "target_gap"):
        assert after[key] == before[key], key
    assert D(after["net_profit_amount"]) == 900000 - 4000000


@tc("TC-FR-DISASTER-02-02-IT", "TC-FR-DISASTER-02-07-IT")
def test_disaster_loss_is_wired_into_loss_factors_as_an_estimate_and_never_reduces_the_net_profit(
    tc, scene, mk_cost, mk_disaster, get_profit
):
    cycle = scene(harvest_qty=1000)
    mk_cost(cycle, 1000000)
    before = get_profit(cycle["crop_cycle_id"]).json()
    assert before["loss_factors"] == []
    mk_disaster(cycle, 123456)
    mk_disaster(cycle, 100000, detail="FLOOD")
    mk_disaster(cycle, None)  # recorded, not yet estimated: adds nothing
    mk_disaster(cycle, 777777, cancelled=True)  # a cancelled log is out
    after = get_profit(cycle["crop_cycle_id"]).json()
    lf = after["loss_factors"]
    assert isinstance(lf, dict) and set(lf) == LOSS_KEYS
    assert D(lf["disaster_estimated_loss_amount"]) == 223456 and lf["disaster_is_estimate"] is True
    assert D(lf["storage_loss_qty"]) == 0  # no lot: zero quantity, the disaster row alone makes the object
    assert after["net_profit_amount"] == before["net_profit_amount"]  # ADR-0055: never deducted again
    assert after["total_cost_amount"] == before["total_cost_amount"]


@pytest.mark.trace("FR-DISASTER-02")
def test_the_disaster_figure_matches_the_public_function_of_the_disaster_module(
    scene, mk_cost, mk_disaster, get_profit, engine
):
    from app.modules.disaster import disaster_loss_of_cycle

    cycle = scene(harvest_qty=100)
    mk_cost(cycle, 1000)
    mk_disaster(cycle, 5000.5)
    with engine.connect() as conn:
        total = disaster_loss_of_cycle(conn, cycle["crop_cycle_id"])["total_estimated_loss_amount"]
    lf = get_profit(cycle["crop_cycle_id"]).json()["loss_factors"]
    assert D(lf["disaster_estimated_loss_amount"]) == total == Decimal("5000.5")


@pytest.mark.trace("FR-STORE-03")
def test_rows_that_are_all_cancelled_leave_the_w3_answer(scene, mk_cost, mk_lot, mk_disaster, cancel_lot, get_profit):
    cycle = scene(harvest_qty=100)
    mk_cost(cycle, 1000)
    lot = mk_lot(cycle, 10)
    mk_disaster(cycle, 100, cancelled=True)
    assert isinstance(get_profit(cycle["crop_cycle_id"]).json()["loss_factors"], dict)  # a live lot makes the object
    assert cancel_lot(lot["storage_lot_id"], {"reason": "x"}).status_code == 200
    assert get_profit(cycle["crop_cycle_id"]).json()["loss_factors"] == []


@pytest.mark.trace("FR-STORE-03")
def test_a_lot_without_a_cost_shows_zero_loss_and_a_null_amount(scene, mk_lot, get_profit):
    cycle = scene(harvest_qty=100)  # no cost row at all: total cost 0
    mk_lot(cycle, 10)
    lf = get_profit(cycle["crop_cycle_id"]).json()["loss_factors"]
    assert D(lf["storage_loss_qty"]) == 0 and D(lf["unit_cost_per_kg"]) == 0 and D(lf["storage_loss_amount"]) == 0


@pytest.mark.trace("FR-STORE-03")
def test_the_public_function_storage_loss_of_cycle(scene, mk_cost, mk_lot, mk_txn, engine, harvest):
    from app.modules.storage import storage_loss_of_cycle

    cycle = scene(harvest_qty=500)
    mk_cost(cycle, 1000000)
    lot = mk_lot(cycle, 300)
    mk_txn(lot["storage_lot_id"], "LOSS", 25)
    mk_txn(lot["storage_lot_id"], "DISPOSAL", 5, "APPROVED")
    mk_txn(lot["storage_lot_id"], "DISPOSAL", 99, "PENDING")
    with engine.connect() as conn:
        out = storage_loss_of_cycle(conn, cycle["crop_cycle_id"])
        given = storage_loss_of_cycle(conn, cycle["crop_cycle_id"], total_cost_amount=Decimal(2000000))
    assert out["storage_loss_qty"] == 30 and out["unit_cost_per_kg"] == 2000 and out["storage_loss_amount"] == 60000
    assert given["unit_cost_per_kg"] == 4000 and given["storage_loss_amount"] == 120000
    assert out["marketable_qty_total"] == 500 and out["pending_disposal_qty"] == 99


@pytest.mark.trace("FR-STORE-03")
def test_the_amount_is_rounded_to_two_decimals_from_the_exact_ratio(scene, mk_cost, mk_lot, mk_txn, get_loss):
    cycle = scene(harvest_qty=3)
    mk_cost(cycle, 10)
    lot = mk_lot(cycle, 3)
    mk_txn(lot["storage_lot_id"], "LOSS", 1)
    j = get_loss(cycle["crop_cycle_id"]).json()
    assert D(j["unit_cost_per_kg"]) == Decimal("3.33") and D(j["storage_loss_amount"]) == Decimal("3.33")
