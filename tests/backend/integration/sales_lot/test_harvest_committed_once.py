"""W3 defect found by WO-407: ``harvest.committed_quantity`` counted a stored lot twice (``initial_qty`` plus the INBOUND
event that the lot registration writes with the same quantity). The stored quantity is the sum of the INBOUND events
(WO-409 total-supervisor note 1). The harvest correction floor is what the tests check through the public API.

@trace FR-HARV-05
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest
from sl_tcmark import tc

WHY = "정정 사유"


@pytest.fixture()
def post_lot(client, world):
    return lambda body, role="FARM_OWNER": client.post("/api/v1/storage-lots", json=body, headers=world["h"][role])


@pytest.fixture()
def patch_h(client, world):
    def _p(hid, body, role="FARM_OWNER"):
        return client.patch(f"/api/v1/harvest-logs/{hid}", json=body, headers=world["h"][role])

    return _p


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-13-IT")
def test_a_registered_lot_counts_once_in_the_harvest_floor(tc, patch_h, mk_cycle, mk_harvest, mk_lot, rows):
    c = mk_cycle()
    h = mk_harvest(c, 3800)
    mk_lot(c, 1000)  # initial 1000 + INBOUND 1000 as the registration writes: committed is 1000, not 2000
    assert patch_h(h["harvest_log_id"], {"marketable_qty": 999, "reason": WHY}).status_code == 409
    r = patch_h(h["harvest_log_id"], {"marketable_qty": 1000, "reason": WHY})
    assert r.status_code == 200, r.text
    (row,) = rows("SELECT marketable_qty FROM harvest_log WHERE harvest_log_id=%s", (h["harvest_log_id"],))
    assert D(row["marketable_qty"]) == D(1000)


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-13-IT")
def test_extra_inbound_events_add_to_the_floor_and_adjustments_do_not(tc, patch_h, mk_cycle, mk_harvest, mk_lot, rf):
    c = mk_cycle()
    h = mk_harvest(c, 3800)
    lot = mk_lot(c, 1000)
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="INBOUND", txn_qty=200,
              txn_date="2027-10-02")
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="ADJUSTMENT", txn_qty=50,
              txn_date="2027-10-03", reason="t")
    assert patch_h(h["harvest_log_id"], {"marketable_qty": 1199, "reason": WHY}).status_code == 409
    assert patch_h(h["harvest_log_id"], {"marketable_qty": 1200, "reason": WHY}).status_code == 200


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-13-IT")
def test_two_lots_and_a_lot_sale_are_counted_once_each(tc, patch_h, mk_cycle, mk_harvest, mk_lot, mk_sale):
    c = mk_cycle()
    h = mk_harvest(c, 3800)
    a, b = mk_lot(c, 600), mk_lot(c, 400, "2027-10-05")
    sale = mk_sale(c, [(a, 500)])  # taken out of lot A: inside the 1000 stored
    assert sale["sold_qty"] == 500
    assert patch_h(h["harvest_log_id"], {"marketable_qty": 999, "reason": WHY}).status_code == 409
    assert patch_h(h["harvest_log_id"], {"marketable_qty": 1000, "reason": WHY}).status_code == 200
    assert b is not None


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-13-IT")
def test_a_cancelled_lot_is_not_committed(tc, patch_h, mk_cycle, mk_harvest, mk_lot):
    c = mk_cycle()
    h = mk_harvest(c, 3800)
    mk_lot(c, 1000, cancelled=True)
    assert patch_h(h["harvest_log_id"], {"marketable_qty": 100, "reason": WHY}).status_code == 200


# @trace FR-HARV-05
@tc("TC-FR-HARV-05-13-IT")
def test_the_floor_and_the_lot_entry_limit_agree(tc, patch_h, post_lot, mk_cycle, mk_harvest, mk_lot):
    """What the storage module lets in (stock_in_limit) is exactly what the harvest floor protects."""
    c = mk_cycle()
    h = mk_harvest(c, 3800)
    r = post_lot({"crop_cycle_id": c["crop_cycle_id"], "initial_qty": 3800, "stored_at": "2027-10-01"})
    assert r.status_code == 201, r.text
    assert patch_h(h["harvest_log_id"], {"marketable_qty": 3799, "reason": WHY}).status_code == 409
    assert patch_h(h["harvest_log_id"], {"marketable_qty": 3800, "moisture_percent": 14, "reason": WHY}).status_code == 200
