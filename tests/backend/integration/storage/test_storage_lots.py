"""Storage lots: register, correct, cancel (FR-STORE-01; ADR-0003, 0014, 0019, 0054, 0055, 0056, 0057, 0168, 0176 #2,
0178 #1; WO-407).

@trace FR-STORE-01
"""
from __future__ import annotations

from datetime import date

import pytest
from storage_tcmark import (
    CREATE_ROLES,
    NO_CREATE_ROLES,
    NOBODY,
    field_errors,
    oracle_balance,
    seoul_today,
    tc,
)


def _n(rows, table: str) -> int:
    return rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]


# ---- POST /storage-lots (FR-STORE-01) ------------------------------------------------------------------------------

@pytest.mark.parametrize("role", CREATE_ROLES)
@tc("TC-FR-STORE-01-01-IT")
def test_roles_with_storage_create_register_a_lot_and_an_inbound_event(
    tc, role, scene, good, post_lot, txn_rows, audits, rows
):
    cycle = scene()
    code = "테스트-" + role + cycle["crop_cycle_id"][-4:]
    body = good(cycle, lot_code=code, location="테스트", initial_qty=100.0, unit="테스트",
                stored_at="2027-05-10T09:00:00+09:00")
    r = post_lot(body, role=role)
    assert r.status_code == 201, r.text
    lot = r.json()
    assert lot["crop_cycle_id"] == cycle["crop_cycle_id"] and lot["lot_code"] == code
    assert lot["location"] == "테스트" and lot["unit"] == "테스트" and lot["stored_at"] == "2027-05-10"
    assert float(lot["initial_qty"]) == 100 and float(lot["balance_qty"]) == 100
    events = txn_rows(lot["storage_lot_id"])
    assert len(events) == 1 and events[0]["txn_type"] == "INBOUND" and float(events[0]["txn_qty"]) == 100
    assert events[0]["approval_status"] is None and str(events[0]["inventory_txn_id"]) == lot["inbound_txn_id"]
    a = audits("storage_lot", lot["storage_lot_id"])
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["before_value"] is None
    assert a[0]["after_value"]["lot_code"] == code


@pytest.mark.parametrize(
    "mutation,expected_field",
    [
        ({"crop_cycle_id": "__omit__"}, "crop_cycle_id"),
        ({"initial_qty": "__omit__"}, "initial_qty"),
        ({"crop_cycle_id": "not-a-uuid"}, "crop_cycle_id"),
        ({"crop_cycle_id": 7}, "crop_cycle_id"),
        ({"lot_code": ""}, "lot_code"),
        ({"lot_code": "   "}, "lot_code"),
        ({"lot_code": "x" * 61}, "lot_code"),
        ({"location": ""}, "location"),
        ({"initial_qty": -1}, "initial_qty"),
        ({"initial_qty": 0}, "initial_qty"),
        ({"initial_qty": "abc"}, "initial_qty"),
        ({"initial_qty": True}, "initial_qty"),
        ({"initial_qty": None}, "initial_qty"),
        ({"initial_qty": 1e12}, "initial_qty"),
        ({"unit": ""}, "unit"),
        ({"stored_at": "2027-13-40"}, "stored_at"),
        ({"stored_at": 20270510}, "stored_at"),
        ({"surprise": 1}, "surprise"),
    ],
)
@tc("TC-FR-STORE-01-02-IT")
def test_format_and_required_violations_are_400_and_change_nothing(
    tc, mutation, expected_field, scene, good, post_lot, rows
):
    cycle = scene()
    n_lot, n_txn, n_audit = _n(rows, "storage_lot"), _n(rows, "inventory_txn"), _n(rows, "audit_log")
    body = good(cycle, **mutation)
    r = post_lot(body)
    assert r.status_code == 400, r.text
    assert r.json()["error_code"] == "VALIDATION_FAILED" and expected_field in field_errors(r)
    assert (_n(rows, "storage_lot"), _n(rows, "inventory_txn"), _n(rows, "audit_log")) == (n_lot, n_txn, n_audit)


@pytest.mark.trace("TC-FR-STORE-01-02-IT", "FR-STORE-01")
def test_lot_code_location_unit_and_stored_at_are_optional_as_the_spec_says(scene, good, post_lot, rows):
    """The case text lists lot_code and location as required fields; the spec (Extended 5, 0.0.7 D) says lot_code is
    assigned by the server when omitted and location is optional: the spec wins (RESULT-WO-407 section 5)."""
    cycle = scene()
    body = good(cycle, lot_code="__omit__", location="__omit__", unit="__omit__", stored_at="__omit__")
    r = post_lot(body)
    assert r.status_code == 201, r.text
    lot = r.json()
    assert lot["lot_code"] and lot["location"] is None and lot["unit"] == "kg"
    assert lot["stored_at"] == seoul_today().isoformat()  # the day of the call, evaluated at call time


@tc("TC-FR-STORE-01-11-IT")
def test_harvest_is_stored_by_lot_with_an_inbound_event_and_unique_code(
    tc, scene, good, post_lot, cancel_lot, txn_rows, rows
):
    cycle = scene()
    r = post_lot(good(cycle, lot_code="L-1", initial_qty=1000, stored_at="2027-05-10", location="창고"))
    assert r.status_code == 201, r.text
    lot = r.json()
    assert [t["txn_type"] for t in txn_rows(lot["storage_lot_id"])] == ["INBOUND"]
    # the same code in the same account: 409 (also from another cycle of the account)
    dup = post_lot(good(cycle, lot_code="L-1", initial_qty=10))
    assert dup.status_code == 409 and "lot_code" in field_errors(dup)
    other = scene()
    assert post_lot(good(other, lot_code="L-1", initial_qty=10)).status_code == 409
    for bad_qty in (0, -5):
        assert post_lot(good(cycle, initial_qty=bad_qty)).status_code == 400
    c = cancel_lot(lot["storage_lot_id"], {"reason": "입고 오류"})
    assert c.status_code == 200, c.text
    assert rows("SELECT cancelled_at FROM storage_lot WHERE storage_lot_id = %s", (lot["storage_lot_id"],))[0][
        "cancelled_at"] is not None
    # the code of a cancelled lot is free again
    assert post_lot(good(cycle, lot_code="L-1", initial_qty=10)).status_code == 201


@pytest.mark.trace("FR-STORE-01")
def test_auto_lot_codes_are_distinct(scene, good, post_lot):
    cycle = scene()
    codes = set()
    for _ in range(3):
        r = post_lot(good(cycle, lot_code="__omit__", initial_qty=10))
        assert r.status_code == 201, r.text
        codes.add(r.json()["lot_code"])
    assert len(codes) == 3


@pytest.mark.trace("FR-STORE-01")
def test_the_same_code_is_free_in_another_account(mk_cycle, harvest, good, post_lot, world):
    c_b = mk_cycle(farm="B")
    harvest(c_b, 500)
    c_a = mk_cycle(farm="A")
    harvest(c_a, 500)
    code = "SHARED-" + c_a["crop_cycle_id"][-4:]
    assert post_lot(good(c_a, lot_code=code, initial_qty=10)).status_code == 201
    assert post_lot(good(c_b, lot_code=code, initial_qty=10), headers=world["h_b"]).status_code == 201


# ---- the entry limit (ADR-0055) --------------------------------------------------------------------------------------

@pytest.mark.trace("FR-STORE-01")
def test_entry_limit_is_marketable_minus_core_sales_minus_existing_lots(
    scene, harvest, mk_sale, good, post_lot, cancel_lot, mk_lot, rf, rows
):
    cycle = scene(harvest_qty=1000)
    harvest(cycle, 500, cancelled=True)  # a cancelled harvest adds nothing
    mk_sale(cycle, 200, "CONFIRMED")
    mk_sale(cycle, 100, "PENDING")
    mk_sale(cycle, 999, "CANCELLED")  # a cancelled sale takes nothing
    # 1000 - 300 = 700 left to store
    assert post_lot(good(cycle, initial_qty=700.001)).status_code == 409
    first = mk_lot(cycle, 400)
    gone = mk_lot(cycle, 300)
    r = post_lot(good(cycle, initial_qty=0.001))
    assert r.status_code == 409 and "initial_qty" in field_errors(r), r.text
    assert cancel_lot(gone["storage_lot_id"], {"reason": "오기입"}).status_code == 200  # a cancelled lot frees its qty
    assert post_lot(good(cycle, initial_qty=300.001)).status_code == 409
    assert post_lot(good(cycle, initial_qty=300)).status_code == 201  # the boundary itself is allowed
    assert first["storage_lot_id"]


@pytest.mark.trace("FR-STORE-01")
def test_the_entry_limit_ignores_what_was_sold_out_of_a_lot(scene, mk_sale, mk_lot, good, post_lot, rf):
    """A sale that came out of a lot (an allocation row) is not a Core-style sale: it must not shrink the limit twice."""
    cycle = scene(harvest_qty=1000)
    lot = mk_lot(cycle, 600)
    sale = mk_sale(cycle, 200, "CONFIRMED")
    rf.insert("sales_lot_allocation", sales_log_id=sale["sales_log_id"], storage_lot_id=lot["storage_lot_id"],
              allocated_qty=200)
    assert post_lot(good(cycle, initial_qty=400)).status_code == 201  # 1000 - 0 core sales - 600 stored
    assert post_lot(good(cycle, initial_qty=0.5)).status_code == 409


@pytest.mark.trace("FR-STORE-01")
def test_without_a_harvest_nothing_can_be_stored(scene, good, post_lot):
    cycle = scene(harvest_qty=None)
    r = post_lot(good(cycle, initial_qty=1))
    assert r.status_code == 409 and "initial_qty" in field_errors(r)


# ---- guards: close period first, cycle state, access -----------------------------------------------------------------

@pytest.mark.trace("FR-STORE-01")
def test_a_closed_month_or_season_is_409_closed_period_before_any_state_check(
    scene, good, post_lot, lock_month, lock_season, rows
):
    cycle = scene(status="PLANNED")  # also a state the cycle may not store in
    lock_month("2027-05")
    n = _n(rows, "storage_lot")
    r = post_lot(good(cycle, stored_at="2027-05-20"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert "재오픈" in r.json()["message"] or "reopen" in r.json()["message"].lower()
    open_month = post_lot(good(cycle, stored_at="2027-06-02"))  # another month: now the state decides
    assert open_month.status_code == 409 and open_month.json()["error_code"] == "INVALID_STATE_TRANSITION"
    cycle2 = scene()
    lock_season(cycle2)
    s = post_lot(good(cycle2, stored_at="2027-07-01"))
    assert s.status_code == 409 and s.json()["error_code"] == "CLOSED_PERIOD"
    assert _n(rows, "storage_lot") == n


@pytest.mark.parametrize("status", ["PLANNED", "SETTLED", "CLOSED", "CANCELLED", "FAILED"])
@pytest.mark.trace("FR-STORE-01")
def test_a_cycle_that_cannot_store_is_409_invalid_state(status, scene, good, post_lot):
    cycle = scene(status=status)
    r = post_lot(good(cycle))
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text


@pytest.mark.trace("FR-STORE-01")
def test_a_harvested_cycle_can_store(scene, good, post_lot):
    assert post_lot(good(scene(status="HARVESTED"))).status_code == 201


@pytest.mark.parametrize("role", NO_CREATE_ROLES)
@tc("TC-FR-STORE-01-07-IT")
def test_roles_without_storage_create_are_403(tc, role, scene, good, post_lot, rows):
    cycle = scene()
    n = _n(rows, "storage_lot")
    r = post_lot(good(cycle), role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _n(rows, "storage_lot") == n


@tc("TC-FR-STORE-01-07-IT")
def test_other_accounts_and_unassigned_field_workers_are_403(tc, scene, good, post_lot, world, rows):
    cycle = scene()
    n = _n(rows, "storage_lot")
    for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):  # farm B owner, no membership, unassigned FW
        r = post_lot(good(cycle), headers=headers)
        assert r.status_code == 403, r.text
    # the named account must be the cycle's account
    assert post_lot(good(cycle), farm_query=str(world["fid_b"])).status_code == 403
    assert post_lot(good(cycle, crop_cycle_id="2027-NOSUCH-RICE-V1-TRANSPLANT_GENERAL-0001")).status_code == 403
    assert _n(rows, "storage_lot") == n


@pytest.mark.trace("FR-STORE-01")
def test_a_field_worker_sending_money_is_403_and_others_get_400(scene, good, post_lot):
    cycle = scene()
    r = post_lot(good(cycle, unit_cost_per_kg=100), role="FIELD_WORKER")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert "unit_cost_per_kg" in field_errors(r)
    assert r.json()["field_errors"][0]["code"] == "money_not_allowed"
    o = post_lot(good(cycle, unit_cost_per_kg=100))  # an owner: an unknown field, not a permission matter
    assert o.status_code == 400


# ---- PATCH /storage-lots/{id} (FR-AUTH-25 pattern B) -----------------------------------------------------------------

@pytest.mark.trace("FR-STORE-01")
def test_patch_changes_code_and_location_with_reason_and_audit(scene, mk_lot, patch_lot, audits, rows):
    cycle = scene()
    lot = mk_lot(cycle, 100, lot_code="A-1", location="창고 A")
    r = patch_lot(lot["storage_lot_id"], {"lot_code": "A-2", "location": "창고 B", "reason": "라벨 변경"},
                  role="FARM_MANAGER")
    assert r.status_code == 200, r.text
    assert r.json()["lot_code"] == "A-2" and r.json()["location"] == "창고 B" and float(r.json()["initial_qty"]) == 100
    a = [x for x in audits("storage_lot", lot["storage_lot_id"]) if x["action_type"] == "UPDATE"]
    assert len(a) == 1 and a[0]["reason"] == "라벨 변경" and a[0]["actor_role"] == "FARM_MANAGER"
    assert a[0]["before_value"]["lot_code"] == "A-1" and a[0]["after_value"]["lot_code"] == "A-2"
    # a field left out is unchanged, and a location can be cleared with an explicit null
    r2 = patch_lot(lot["storage_lot_id"], {"location": None, "reason": "위치 삭제"})
    assert r2.status_code == 200 and r2.json()["lot_code"] == "A-2" and r2.json()["location"] is None


@pytest.mark.parametrize(
    "body,expected",
    [
        ({"lot_code": "B"}, "reason"),  # no reason
        ({"lot_code": "B", "reason": ""}, "reason"),
        ({"lot_code": "B", "reason": "  "}, "reason"),
        ({"initial_qty": 5, "reason": "x"}, "initial_qty"),  # the quantity is not editable
        ({"lot_code": None, "reason": "x"}, "lot_code"),
        ({"lot_code": "", "reason": "x"}, "lot_code"),
        ({"crop_cycle_id": "2027-A-B-C-D-0001", "reason": "x"}, "crop_cycle_id"),
        ({"reason": "x"}, "reason"),  # nothing to change
    ],
)
@pytest.mark.trace("FR-STORE-01")
def test_patch_violations_are_400_and_change_nothing(body, expected, scene, mk_lot, patch_lot, rows, audits):
    cycle = scene()
    lot = mk_lot(cycle, 100, lot_code="P-" + cycle["crop_cycle_id"][-4:])
    before = rows("SELECT * FROM storage_lot WHERE storage_lot_id = %s", (lot["storage_lot_id"],))[0]
    r = patch_lot(lot["storage_lot_id"], body)
    assert r.status_code == 400, r.text
    assert expected in field_errors(r)
    assert rows("SELECT * FROM storage_lot WHERE storage_lot_id = %s", (lot["storage_lot_id"],))[0] == before
    assert [a for a in audits("storage_lot", lot["storage_lot_id"]) if a["action_type"] == "UPDATE"] == []


@pytest.mark.trace("FR-STORE-01")
def test_patch_guards_duplicate_cancelled_stale_closed_and_foreign_rows(
    scene, mk_lot, patch_lot, cancel_lot, lock_month, world
):
    cycle = scene()
    a = mk_lot(cycle, 100, lot_code="D-" + cycle["crop_cycle_id"][-4:] + "a")
    b = mk_lot(cycle, 100, lot_code="D-" + cycle["crop_cycle_id"][-4:] + "b")
    dup = patch_lot(b["storage_lot_id"], {"lot_code": a["lot_code"], "reason": "x"})
    assert dup.status_code == 409 and "lot_code" in field_errors(dup)
    same = patch_lot(b["storage_lot_id"], {"lot_code": b["lot_code"], "location": "새 위치", "reason": "x"})
    assert same.status_code == 200  # its own code is not a duplicate
    stale = patch_lot(b["storage_lot_id"], {"location": "또", "reason": "x", "expected_updated_at": a["updated_at"]})
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE"
    # FIELD_WORKER only corrects the lots they wrote
    assert patch_lot(b["storage_lot_id"], {"location": "FW", "reason": "x"}, role="FIELD_WORKER").status_code == 403
    mine = mk_lot(cycle, 10, role="FIELD_WORKER")
    assert patch_lot(mine["storage_lot_id"], {"location": "FW", "reason": "x"}, role="FIELD_WORKER").status_code == 200
    assert patch_lot(b["storage_lot_id"], {"location": "x", "reason": "x"}, headers=world["h_b"]).status_code == 403
    assert patch_lot("not-a-uuid", {"location": "x", "reason": "x"}).status_code == 404
    unknown = patch_lot("00000000-0000-0000-0000-000000000000", {"location": "x", "reason": "x"})
    assert unknown.status_code == 403
    lock_month("2027-05")
    closed = patch_lot(b["storage_lot_id"], {"location": "마감", "reason": "x"})
    assert closed.status_code == 409 and closed.json()["error_code"] == "CLOSED_PERIOD"


@pytest.mark.trace("FR-STORE-01")
def test_a_cancelled_lot_cannot_be_patched(scene, mk_lot, patch_lot, cancel_lot):
    lot = mk_lot(scene(), 100)
    assert cancel_lot(lot["storage_lot_id"], {"reason": "취소"}).status_code == 200
    r = patch_lot(lot["storage_lot_id"], {"location": "x", "reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"


# ---- POST /storage-lots/{id}/cancel (pattern A) ------------------------------------------------------------------

@pytest.mark.parametrize("role", CREATE_ROLES)
@tc("TC-FR-STORE-01-03-IT")
def test_roles_with_storage_create_cancel_their_lot(tc, role, scene, mk_lot, cancel_lot, rows, txn_rows):
    cycle = scene()
    lot = mk_lot(cycle, 100, role=role)  # FIELD_WORKER cancels the lot they wrote
    r = cancel_lot(lot["storage_lot_id"], {"reason": "테스트 사유"}, role=role)
    assert r.status_code == 200, r.text
    assert r.json()["cancelled_at"] is not None and r.json()["cancel_reason"] == "테스트 사유"
    assert float(r.json()["balance_qty"]) == 0  # a cancelled lot has no stock
    row = rows("SELECT * FROM storage_lot WHERE storage_lot_id = %s", (lot["storage_lot_id"],))[0]
    assert row["cancelled_at"] is not None and row["cancel_reason"] == "테스트 사유"
    assert len(txn_rows(lot["storage_lot_id"])) == 1  # the history stays (no physical delete)


@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": 5}, {"other": "x"}])
@tc("TC-FR-STORE-01-04-IT")
def test_cancel_needs_a_reason(tc, body, scene, mk_lot, cancel_lot, rows):
    lot = mk_lot(scene(), 100)
    r = cancel_lot(lot["storage_lot_id"], body)
    assert r.status_code == 400 and "reason" in field_errors(r), r.text
    assert rows("SELECT cancelled_at FROM storage_lot WHERE storage_lot_id = %s", (lot["storage_lot_id"],))[0][
        "cancelled_at"] is None


@tc("TC-FR-STORE-01-05-IT")
def test_a_second_cancel_is_409_and_nothing_changes(tc, scene, mk_lot, cancel_lot, audits):
    lot = mk_lot(scene(), 100)
    assert cancel_lot(lot["storage_lot_id"], {"reason": "첫 번째"}).status_code == 200
    again = cancel_lot(lot["storage_lot_id"], {"reason": "두 번째"})
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION", again.text
    assert len([a for a in audits("storage_lot", lot["storage_lot_id"]) if a["action_type"] == "CANCEL"]) == 1


@tc("TC-FR-STORE-01-06-IT")
def test_cancel_audit_keeps_actor_role_reason_and_before_after(tc, scene, mk_lot, cancel_lot, audits, world):
    lot = mk_lot(scene(), 100)
    assert cancel_lot(lot["storage_lot_id"], {}).status_code == 400
    assert [a for a in audits("storage_lot", lot["storage_lot_id"]) if a["action_type"] == "CANCEL"] == []
    assert cancel_lot(lot["storage_lot_id"], {"reason": "입고 취소"}, role="FARM_MANAGER").status_code == 200
    a = [x for x in audits("storage_lot", lot["storage_lot_id"]) if x["action_type"] == "CANCEL"]
    assert len(a) == 1 and a[0]["reason"] == "입고 취소" and a[0]["actor_role"] == "FARM_MANAGER"
    assert str(a[0]["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a[0]["before_value"]["cancelled_at"] is None and a[0]["after_value"]["cancelled_at"] is not None


@pytest.mark.trace("FR-STORE-01")
def test_a_lot_with_other_events_or_allocations_cannot_be_cancelled(
    scene, mk_lot, cancel_lot, post_txn, mk_txn, mk_sale, rf, rows
):
    cycle = scene()
    # (a) a further INBOUND is not an obstacle
    only_inbound = mk_lot(cycle, 100)
    assert post_txn(only_inbound["storage_lot_id"],
                    {"txn_type": "INBOUND", "txn_qty": 5, "txn_date": "2027-05-11", "reason": "추가 입고"}
                    ).status_code == 201
    assert cancel_lot(only_inbound["storage_lot_id"], {"reason": "ok"}).status_code == 200
    # (b) a loss
    lossy = mk_lot(cycle, 100)
    assert post_txn(lossy["storage_lot_id"],
                    {"txn_type": "LOSS", "txn_qty": 1, "txn_date": "2027-05-11", "reason": "감모"}).status_code == 201
    r = cancel_lot(lossy["storage_lot_id"], {"reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] in ("CONFLICT", "INVALID_STATE_TRANSITION"), r.text
    # (c) a raw event of another type, (d) a sales allocation (even of a cancelled sale: the row stays as history)
    for kind, qty, approval in (("OUTBOUND", 1, None), ("DISPOSAL", 1, "PENDING"), ("ADJUSTMENT", 1, None)):
        lot = mk_lot(cycle, 100)
        mk_txn(lot["storage_lot_id"], kind, qty, approval)
        assert cancel_lot(lot["storage_lot_id"], {"reason": "x"}).status_code == 409, kind
    allocated = mk_lot(cycle, 100)
    sale = mk_sale(cycle, 10, "CANCELLED")
    rf.insert("sales_lot_allocation", sales_log_id=sale["sales_log_id"], storage_lot_id=allocated["storage_lot_id"],
              allocated_qty=10)
    assert cancel_lot(allocated["storage_lot_id"], {"reason": "x"}).status_code == 409
    assert rows("SELECT cancelled_at FROM storage_lot WHERE storage_lot_id = %s", (allocated["storage_lot_id"],))[0][
        "cancelled_at"] is None


@pytest.mark.trace("FR-STORE-01")
def test_cancel_is_guarded_by_close_period_and_access(scene, mk_lot, cancel_lot, lock_month, world):
    cycle = scene()
    lot = mk_lot(cycle, 100)
    assert cancel_lot(lot["storage_lot_id"], {"reason": "x"}, role="FIELD_WORKER").status_code == 403  # not their lot
    assert cancel_lot(lot["storage_lot_id"], {"reason": "x"}, headers=world["h_b"]).status_code == 403
    assert cancel_lot(lot["storage_lot_id"], {"reason": "x"}, role="SALES_MANAGER").status_code == 403
    assert cancel_lot("not-a-uuid", {"reason": "x"}).status_code == 404
    lock_month("2027-05")
    r = cancel_lot(lot["storage_lot_id"], {"reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"


@pytest.mark.trace("FR-STORE-01")
def test_a_cancelled_lot_is_out_of_the_balance_and_lets_the_cycle_sell_without_lots_again(
    scene, mk_lot, cancel_lot, engine, get_lots
):
    from app.modules.storage import has_live_lot, lot_balance

    cycle = scene()
    lot = mk_lot(cycle, 250)
    with engine.connect() as conn:
        assert has_live_lot(conn, cycle["crop_cycle_id"]) is True
        assert float(lot_balance(conn, lot["storage_lot_id"])) == 250
    assert cancel_lot(lot["storage_lot_id"], {"reason": "x"}).status_code == 200
    with engine.connect() as conn:
        assert has_live_lot(conn, cycle["crop_cycle_id"]) is False
        assert float(lot_balance(conn, lot["storage_lot_id"])) == 0
    assert get_lots({"crop_cycle_id": cycle["crop_cycle_id"]}).json()["items"] == []


@pytest.mark.trace("FR-STORE-01")
def test_the_inbound_event_matches_the_oracle(scene, mk_lot, txn_rows):
    lot = mk_lot(scene(), 321.5)
    assert oracle_balance(txn_rows(lot["storage_lot_id"])) == 321.5
    assert date.fromisoformat(lot["stored_at"]) == date(2027, 5, 10)
    assert NOBODY
