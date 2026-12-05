"""The ``extended.loss_factors`` widget of the dashboard when Extended rows exist (FR-STORE-03, FR-DISASTER-02; ADR-0055,
ADR-0180 #1, #2; WO-407). Added beside the W3 dashboard tests, which stay untouched: with no storage lot and no disaster
row the widget is the W3 empty list. The widget is the sum of the loss factors of the cycles of the roll-up; it never
changes a money total.

@trace FR-STORE-03, FR-DISASTER-02
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from confirm_tcmark import tc
from dashboard_fixtures import VIEWERS, all_keys

KEYS = {"storage_loss_qty", "storage_loss_amount", "disaster_estimated_loss_amount", "disaster_is_estimate"}


def D(v) -> Decimal:
    return Decimal(str(v))


def _lot_with_loss(rf, cycle: dict, loss_qty: int) -> dict:
    lot = rf.insert("storage_lot", crop_cycle_id=cycle["crop_cycle_id"], initial_qty=1000, unit="kg",
                    stored_at=date(2027, 5, 10))
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="INBOUND", txn_qty=1000,
              txn_date=date(2027, 5, 10))
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="LOSS", txn_qty=loss_qty,
              txn_date=date(2027, 5, 11))
    return lot


@pytest.mark.parametrize("role", [r for r in VIEWERS if r != "FARM_MANAGER"])  # FM has no "extended" widget
@tc("TC-FR-STORE-03-07-IT", "TC-FR-DISASTER-02-07-IT")
def test_the_widget_adds_up_the_loss_factors_of_the_cycles_and_changes_no_total(
    tc, role, build_scene, get_dash, get_profit, rf, rows
):
    s = build_scene()
    plain = get_dash({"period": str(s.year)}, role=role).json()
    assert plain["extended"]["loss_factors"] == []  # the W3 empty widget
    _lot_with_loss(rf, s.a, 50)
    _lot_with_loss(rf, s.b, 20)
    detail = rows("SELECT d.detail_id FROM code_detail d JOIN code_category k USING (category_id) "
                  "WHERE k.category_group = 'DISASTER_TYPE' AND d.detail_code = 'TYPHOON'")[0]["detail_id"]
    rf.insert("disaster_log", crop_cycle_id=s.c["crop_cycle_id"], field_id=s.c["field_id"], disaster_detail_id=detail,
              start_date=date(2027, 5, 10), damaged_area_m2=10, estimated_loss_amount=300000)
    wired = get_dash({"period": str(s.year)}, role=role).json()
    lf = wired["extended"]["loss_factors"]
    assert isinstance(lf, dict) and set(lf) == KEYS, lf
    expected_amount = Decimal(0)
    for cyc, qty in ((s.a, 50), (s.b, 20)):  # the same figures the profit view of each cycle shows
        per_cycle = get_profit(cyc["crop_cycle_id"]).json()["loss_factors"]
        assert D(per_cycle["storage_loss_qty"]) == qty
        expected_amount += D(per_cycle["storage_loss_amount"])
    assert D(lf["storage_loss_qty"]) == 70 and D(lf["storage_loss_amount"]) == expected_amount
    assert D(lf["disaster_estimated_loss_amount"]) == 300000 and lf["disaster_is_estimate"] is True
    assert wired["totals"] == plain["totals"] and wired["groups"] == plain["groups"]  # no second deduction


@tc("TC-FR-STORE-03-07-IT")
def test_cycles_of_other_years_and_accounts_are_not_added_to_the_widget(tc, build_scene, get_dash, rf, world):
    s = build_scene()
    other_year = build_scene()
    _lot_with_loss(rf, other_year.a, 999)
    _lot_with_loss(rf, s.other, 888)  # a cycle of farm B in the same year
    assert get_dash({"period": str(s.year)}).json()["extended"]["loss_factors"] == []
    _lot_with_loss(rf, s.a, 5)
    lf = get_dash({"period": str(s.year)}).json()["extended"]["loss_factors"]
    assert D(lf["storage_loss_qty"]) == 5


@tc("TC-FR-STORE-03-07-IT")
def test_a_field_worker_never_gets_the_widget_or_any_loss_key(tc, build_scene, get_dash, rf, client, world, admin):
    from factories.memberships import assign_field

    s = build_scene()
    _lot_with_loss(rf, s.a, 50)
    assert get_dash({"period": str(s.year)}, role="FIELD_WORKER").status_code == 403  # the metrics route refuses FW
    assign_field(admin, world["users"]["FIELD_WORKER"], s.a["crop_cycle_id"])
    r = client.get("/api/v1/dashboard/worker", params={"farm_business_id": str(world["fid"]), "period": str(s.year)},
                   headers=world["h"]["FIELD_WORKER"])
    assert r.status_code == 200, r.text
    assert not {k for k in all_keys(r.json()) if "loss" in k or k == "extended"}
