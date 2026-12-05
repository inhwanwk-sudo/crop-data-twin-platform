"""WO-436 regression guards (ADR-0182 decisions 1-4): behaviours the DDL 29 column replacement and the own-record rule must keep.

New tests only; no assertion of an earlier test was changed for these. Real PostgreSQL in a throwaway schema (conftest).
"""
from __future__ import annotations

import datetime as dt

import pytest
from harness import err, field_names

D = dt.date(2027, 5, 10)


@pytest.mark.trace("FR-COST-08", "FR-EQUIP-03")
def test_a_legacy_machine_link_row_is_still_read_and_summed_as_the_machine(env):
    """Rows written before DDL 29 carry ``source_table='equipment_code'`` / ``source_id``: they must read back as the machine."""
    c = env.cycle()
    eq = env.code("EQUIPMENT_TYPE", "TRACTOR")
    row = env.rf.insert("cost_log", crop_cycle_id=c["crop_cycle_id"], cost_category="EQUIPMENT", cost_origin="DIRECT",
                        cost_detail_code_id=env.code("COST_CATEGORY", "FUEL_COST"), amount=30000, recognition_basis="CASH",
                        incurred_date=D, source_table="equipment_code", source_id=eq)
    r = env.call("GET", "/api/v1/cost-logs", "FARM_OWNER", params={"crop_cycle_id": c["crop_cycle_id"]})
    assert r.status_code == 200, r.text[:200]
    item = next(i for i in r.json()["items"] if i["cost_log_id"] == str(row["cost_log_id"]))
    assert item["equipment_code_id"] == eq and item["source_table"] is None


@pytest.mark.trace("FR-SALE-07")
def test_changing_the_channel_away_from_other_clears_the_stored_name_and_a_name_only_correction_is_stored(env):
    c = env.cycle()
    env.rf.insert("harvest_log", crop_cycle_id=c["crop_cycle_id"], harvest_date=D, raw_harvest_qty=1200, marketable_qty=1000,
                  moisture_percent=20)
    body = {"crop_cycle_id": c["crop_cycle_id"], "buyer_name": "구매처", "sold_qty": 100, "unit_price_amount": 2500,
            "sold_at": "2027-11-02", "sales_channel": "OTHER", "sales_channel_name": "직거래 장터"}
    made = env.call("POST", "/api/v1/sales-logs", "FARM_OWNER", body, idem=True)
    assert made.status_code == 201, made.text[:200]
    sid = made.json()["sales_log_id"]
    stored = "SELECT sales_channel, sales_channel_name FROM sales_log WHERE sales_log_id = %s"
    token = env.one("SELECT updated_at AS t FROM sales_log WHERE sales_log_id = %s", (sid,))["t"].isoformat()
    renamed = env.call("PATCH", f"/api/v1/sales-logs/{sid}", "FARM_OWNER",
                       {"sales_channel_name": "농협 직판장", "reason": "명칭 정정", "expected_updated_at": token}, idem=True)
    assert renamed.status_code == 200, renamed.text[:300]
    assert env.one(stored, (sid,))["sales_channel_name"] == "농협 직판장"
    token = env.one("SELECT updated_at AS t FROM sales_log WHERE sales_log_id = %s", (sid,))["t"].isoformat()
    moved = env.call("PATCH", f"/api/v1/sales-logs/{sid}", "FARM_OWNER",
                     {"sales_channel": "DIRECT", "reason": "채널 정정", "expected_updated_at": token}, idem=True)
    assert moved.status_code == 200, moved.text[:300]
    row = env.one(stored, (sid,))
    assert row["sales_channel"] == "DIRECT" and row["sales_channel_name"] is None


@pytest.mark.trace("FR-SETTLE-06")
def test_a_payment_cancel_stamps_updated_by_and_updated_at_and_the_old_token_is_stale(env):
    from targets_extra import tok_payment, x_payment

    m = x_payment(env, "FARM_OWNER")
    old = tok_payment(env, m, "FARM_OWNER")
    r = env.call("POST", m.path + "/cancel", "FARM_OWNER", {"reason": "오입금"}, idem=True)
    assert r.status_code == 200, r.text[:200]
    row = env.one("SELECT updated_at AS t, updated_by AS u, cancelled_at AS c FROM payment_log WHERE payment_log_id = %s", (m.pk,))
    assert str(row["u"]) == str(env.uid("FARM_OWNER")) and row["c"] is not None
    assert row["t"].isoformat() != old


@pytest.mark.trace("FR-AUTH-25")
@pytest.mark.parametrize("path,body", [
    ("/api/v1/fields/{id}", {"name": "정정"}),
    ("/api/v1/crop-cycles/{id}", {"target_harvest_qty": 10}),
])
def test_a_correction_with_a_blank_or_missing_reason_is_a_400_before_any_state_or_permission_detail(env, path, body):
    """ADR-0182 decision 1: the reason is judged first for an allowed caller; the data does not change."""
    if "crop-cycles" in path:
        pk = env.cycle(status="PLANNED")["crop_cycle_id"]
        table, col = "crop_cycle", "crop_cycle_id"
    else:
        pk = env.rf.insert("field", farm_business_id=env.fid)["field_id"]
        table, col = "field", "field_id"
    before = env.snapshot(table, col, pk)
    for bad in ({}, {"reason": ""}, {"reason": "   "}):
        r = env.call("PATCH", path.format(id=pk), "FARM_OWNER", {**body, **bad})
        assert r.status_code == 400 and err(r) == "VALIDATION_FAILED" and "reason" in field_names(r), r.text[:200]
    assert env.snapshot(table, col, pk) == before
