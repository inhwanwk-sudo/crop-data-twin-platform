"""Stock events: record, transfer, read, balance = sum of events (FR-STORE-02; ADR-0003, 0014, 0054, 0055, 0056, 0168,
0178 #1; WO-407).

@trace FR-STORE-02
"""
from __future__ import annotations

from datetime import date

import pytest
from storage_tcmark import (
    CREATE_ROLES,
    NO_CREATE_ROLES,
    NO_VIEW_ROLES,
    VIEW_ROLES,
    field_errors,
    oracle_balance,
    tc,
)


def _n(rows, table: str) -> int:
    return rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]


def body(kind="INBOUND", qty=100.0, day="2027-05-10", reason="테스트 사유", **over):
    b = {"txn_type": kind, "txn_qty": qty, "txn_date": day, "reason": reason}
    b.update(over)
    return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}


def tbody(target, qty=100.0, day="2027-05-10", reason="테스트 사유", **over):
    b = {"target_storage_lot_id": target, "txn_qty": qty, "txn_date": day, "reason": reason}
    b.update(over)
    return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}


# ---- POST /storage-lots/{id}/transactions ----------------------------------------------------------------------------

@pytest.mark.parametrize("role", CREATE_ROLES)
@pytest.mark.parametrize("kind,qty,delta", [("INBOUND", 100.0, 100), ("LOSS", 30.0, -30), ("ADJUSTMENT", 15.0, 15),
                                           ("ADJUSTMENT", -25.0, -25)])
@tc("TC-FR-STORE-02-03-IT")
def test_roles_with_storage_create_record_inbound_loss_and_adjustment(
    tc, role, kind, qty, delta, scene, mk_lot, post_txn, txn_rows, get_lots
):
    cycle = scene()
    lot = mk_lot(cycle, 1000, role=role)  # the lot of the role itself (a FIELD_WORKER adjusts only their own lot)
    r = post_txn(lot["storage_lot_id"], body(kind, qty), role=role)
    assert r.status_code == 201, r.text
    t = r.json()
    assert t["txn_type"] == kind and float(t["txn_qty"]) == qty and t["txn_date"] == "2027-05-10"
    assert t["reason"] == "테스트 사유" and t["approval_status"] is None
    assert float(t["balance_qty"]) == 1000 + delta
    assert oracle_balance(txn_rows(lot["storage_lot_id"])) == 1000 + delta
    listed = get_lots({"crop_cycle_id": cycle["crop_cycle_id"]}, role="FARM_OWNER").json()["items"]
    assert float(next(x for x in listed if x["storage_lot_id"] == lot["storage_lot_id"])["balance_qty"]) == 1000 + delta


@pytest.mark.parametrize(
    "mutation,expected_field",
    [
        ({"txn_type": "__omit__"}, "txn_type"),
        ({"txn_qty": "__omit__"}, "txn_qty"),
        ({"txn_date": "__omit__"}, "txn_date"),
        ({"reason": "__omit__"}, "reason"),
        ({"txn_type": "__INVALID__"}, "txn_type"),
        ({"txn_type": "OUTBOUND"}, "txn_type"),  # a sales allocation writes these
        ({"txn_type": "DISPOSAL"}, "txn_type"),
        ({"txn_type": "TRANSFER"}, "txn_type"),
        ({"txn_type": 5}, "txn_type"),
        ({"txn_qty": -1}, "txn_qty"),
        ({"txn_qty": 0}, "txn_qty"),
        ({"txn_qty": "abc"}, "txn_qty"),
        ({"txn_qty": True}, "txn_qty"),
        ({"txn_date": "2027-13-40"}, "txn_date"),
        ({"txn_date": 20270510}, "txn_date"),
        ({"reason": ""}, "reason"),
        ({"reason": "  "}, "reason"),
        ({"surprise": 1}, "surprise"),
    ],
)
@tc("TC-FR-STORE-02-04-IT")
def test_event_format_and_required_violations_are_400(tc, mutation, expected_field, scene, mk_lot, post_txn, rows):
    lot = mk_lot(scene(), 1000)
    n, n_audit = _n(rows, "inventory_txn"), _n(rows, "audit_log")
    r = post_txn(lot["storage_lot_id"], body(**mutation))
    assert r.status_code == 400, r.text
    assert r.json()["error_code"] == "VALIDATION_FAILED" and expected_field in field_errors(r)
    assert (_n(rows, "inventory_txn"), _n(rows, "audit_log")) == (n, n_audit)


@pytest.mark.trace("TC-FR-STORE-02-04-IT", "FR-STORE-02")
def test_a_zero_adjustment_and_a_negative_inbound_or_loss_are_400(scene, mk_lot, post_txn):
    lot = mk_lot(scene(), 1000)
    for kind, qty in (("ADJUSTMENT", 0), ("INBOUND", -5), ("LOSS", -5)):
        assert post_txn(lot["storage_lot_id"], body(kind, qty)).status_code == 400, kind


@tc("TC-FR-STORE-02-05-IT")
def test_event_reason_is_mandatory_and_audit_keeps_actor_role_reason_and_after(
    tc, scene, mk_lot, post_txn, audits, world, rows
):
    lot = mk_lot(scene(), 1000)
    n = len(audits("inventory_txn", lot["inbound_txn_id"]))
    assert post_txn(lot["storage_lot_id"], body("LOSS", 20, reason="__omit__")).status_code == 400
    ok = post_txn(lot["storage_lot_id"], body("LOSS", 20, reason="건조 감모"), role="FARM_MANAGER")
    assert ok.status_code == 201, ok.text
    a = audits("inventory_txn", ok.json()["inventory_txn_id"])
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["before_value"] is None
    assert a[0]["reason"] == "건조 감모" and a[0]["actor_role"] == "FARM_MANAGER"
    assert str(a[0]["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a[0]["after_value"]["txn_type"] == "LOSS" and float(a[0]["after_value"]["txn_qty"]) == 20
    assert len(audits("inventory_txn", lot["inbound_txn_id"])) == n  # the lot's own audit is on the lot row


@pytest.mark.trace("FR-STORE-02")
def test_a_balance_that_would_go_negative_is_409_and_the_exact_balance_is_allowed(
    scene, mk_lot, post_txn, txn_rows, rows
):
    lot = mk_lot(scene(), 100)
    lid = lot["storage_lot_id"]
    n = _n(rows, "inventory_txn")
    over = post_txn(lid, body("LOSS", 100.001))
    assert over.status_code == 409 and "txn_qty" in field_errors(over), over.text
    assert "0.001" in over.json()["message"]  # the shortage is told to the screen
    neg = post_txn(lid, body("ADJUSTMENT", -100.5))
    assert neg.status_code == 409
    assert _n(rows, "inventory_txn") == n
    assert post_txn(lid, body("LOSS", 100)).status_code == 201  # exactly to zero
    assert oracle_balance(txn_rows(lid)) == 0
    assert post_txn(lid, body("LOSS", 0.001)).status_code == 409
    assert post_txn(lid, body("ADJUSTMENT", 5)).status_code == 201  # and upward again


@pytest.mark.trace("FR-STORE-02")
def test_a_disposal_pending_does_not_reduce_the_balance_but_approved_does(scene, mk_lot, mk_txn, post_txn, txn_rows):
    lot = mk_lot(scene(), 100)
    lid = lot["storage_lot_id"]
    mk_txn(lid, "DISPOSAL", 60, "PENDING")
    mk_txn(lid, "DISPOSAL", 50, "REJECTED")
    assert post_txn(lid, body("LOSS", 100)).status_code == 201  # the pending 60 and the rejected 50 do not count
    assert oracle_balance(txn_rows(lid)) == 0
    approved = mk_lot(scene(), 100)
    mk_txn(approved["storage_lot_id"], "DISPOSAL", 60, "APPROVED")
    assert post_txn(approved["storage_lot_id"], body("LOSS", 41)).status_code == 409  # 100 - 60 = 40
    assert post_txn(approved["storage_lot_id"], body("LOSS", 40)).status_code == 201


@pytest.mark.trace("FR-STORE-02")
def test_a_later_inbound_obeys_the_entry_limit_and_adjustments_do_not(scene, mk_lot, post_txn):
    cycle = scene(harvest_qty=500)
    lot = mk_lot(cycle, 400)
    assert post_txn(lot["storage_lot_id"], body("INBOUND", 100.001)).status_code == 409
    assert post_txn(lot["storage_lot_id"], body("INBOUND", 100)).status_code == 201
    assert post_txn(lot["storage_lot_id"], body("ADJUSTMENT", 50)).status_code == 201  # a correction, not a stock-in


@pytest.mark.trace("FR-STORE-02")
def test_events_are_guarded_by_close_period_first_then_lot_and_cycle_state(
    scene, mk_lot, post_txn, cancel_lot, lock_month, lock_season, mk_cycle, rf, rows
):
    cycle = scene()
    lot = mk_lot(cycle, 100)
    lid = lot["storage_lot_id"]
    lock_month("2027-06")
    n = _n(rows, "inventory_txn")
    closed = post_txn(lid, body("LOSS", 1, day="2027-06-15"))
    assert _n(rows, "inventory_txn") == n
    assert closed.status_code == 409 and closed.json()["error_code"] == "CLOSED_PERIOD", closed.text
    assert post_txn(lid, body("LOSS", 1, day="2027-07-15")).status_code == 201  # another month is open
    season = scene()
    lot2 = mk_lot(season, 100)
    lock_season(season)
    s = post_txn(lot2["storage_lot_id"], body("LOSS", 1, day="2027-08-15"))
    assert s.status_code == 409 and s.json()["error_code"] == "CLOSED_PERIOD"
    # a cancelled lot takes no event; the closed month still answers first
    cancelled = mk_lot(scene(), 10)
    assert cancel_lot(cancelled["storage_lot_id"], {"reason": "x"}).status_code == 200
    r = post_txn(cancelled["storage_lot_id"], body("INBOUND", 1))
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert post_txn(cancelled["storage_lot_id"], body("INBOUND", 1, day="2027-06-20")).json()["error_code"] \
        == "CLOSED_PERIOD"
    # a cycle that is not storing any more (the cycle moved on to CLOSED)
    done = scene()
    lot3 = mk_lot(done, 10)
    rows("UPDATE crop_cycle SET status = 'CLOSED' WHERE crop_cycle_id = %s", (done["crop_cycle_id"],))
    assert post_txn(lot3["storage_lot_id"], body("LOSS", 1)).json()["error_code"] == "INVALID_STATE_TRANSITION"


@pytest.mark.parametrize("role", NO_CREATE_ROLES)
@pytest.mark.trace("FR-STORE-02")
def test_roles_without_storage_create_cannot_record_events(role, scene, mk_lot, post_txn, rows):
    lot = mk_lot(scene(), 100)
    n = _n(rows, "inventory_txn")
    assert post_txn(lot["storage_lot_id"], body("LOSS", 1), role=role).status_code == 403
    assert _n(rows, "inventory_txn") == n


@pytest.mark.trace("FR-STORE-02")
def test_other_accounts_unassigned_workers_and_unknown_lots(scene, mk_lot, post_txn, world):
    lot = mk_lot(scene(), 100)
    lid = lot["storage_lot_id"]
    for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert post_txn(lid, body("LOSS", 1), headers=headers).status_code == 403
    assert post_txn("not-a-uuid", body("LOSS", 1)).status_code == 404
    assert post_txn("00000000-0000-0000-0000-000000000000", body("LOSS", 1)).status_code == 403


@pytest.mark.trace("FR-STORE-02")
def test_a_field_worker_records_loss_but_adjusts_only_their_own_lot_and_sends_no_money(
    scene, mk_lot, post_txn
):
    cycle = scene()
    others = mk_lot(cycle, 100)  # written by the owner
    assert post_txn(others["storage_lot_id"], body("LOSS", 1), role="FIELD_WORKER").status_code == 201
    assert post_txn(others["storage_lot_id"], body("ADJUSTMENT", 1), role="FIELD_WORKER").status_code == 403
    r = post_txn(others["storage_lot_id"], body("LOSS", 1, storage_loss_amount=5), role="FIELD_WORKER")
    assert r.status_code == 403 and r.json()["field_errors"][0]["code"] == "money_not_allowed"


@pytest.mark.trace("FR-STORE-02")
def test_events_are_immutable_there_is_no_update_or_delete_route(app, client, scene, mk_lot, world, txn_rows):
    """inventory_txn has no UPDATE / DELETE path: a mistake is corrected by an ADJUSTMENT (ADR-0054)."""
    for route in app.routes:
        path = getattr(route, "path", "")
        methods = set(getattr(route, "methods", None) or ())
        if "transactions" in path or "transfers" in path or "inventory" in path:
            assert not (methods & {"PUT", "PATCH", "DELETE"}), (path, methods)
    lot = mk_lot(scene(), 100)
    txn = txn_rows(lot["storage_lot_id"])[0]["inventory_txn_id"]
    h = world["h"]["FARM_OWNER"]
    for method in ("put", "patch", "delete"):
        r = getattr(client, method)(f"/api/v1/storage-lots/{lot['storage_lot_id']}/transactions/{txn}", headers=h)
        assert r.status_code in (404, 405), (method, r.status_code)
        r2 = getattr(client, method)(f"/api/v1/inventory-txns/{txn}", headers=h)
        assert r2.status_code in (404, 405), (method, r2.status_code)


@pytest.mark.trace("FR-STORE-02")
def test_a_wrong_adjustment_is_corrected_by_an_opposite_adjustment(scene, mk_lot, post_txn, txn_rows):
    lot = mk_lot(scene(), 100)
    lid = lot["storage_lot_id"]
    wrong = post_txn(lid, body("ADJUSTMENT", 40, reason="실수"))
    assert wrong.status_code == 201
    assert post_txn(lid, body("ADJUSTMENT", -40, reason="실수 정정")).status_code == 201
    assert oracle_balance(txn_rows(lid)) == 100 and len(txn_rows(lid)) == 3  # nothing was erased


# ---- POST /storage-lots/{id}/transfers --------------------------------------------------------------------------------

@pytest.mark.parametrize("role", CREATE_ROLES)
@tc("TC-FR-STORE-02-06-IT")
def test_a_transfer_writes_two_rows_in_one_transaction(tc, role, scene, mk_lot, post_transfer, txn_rows):
    cycle = scene()
    src = mk_lot(cycle, 500, role=role)
    dst = mk_lot(cycle, 100, role=role)
    r = post_transfer(src["storage_lot_id"], tbody(dst["storage_lot_id"], 120.0), role=role)
    assert r.status_code == 201, r.text
    j = r.json()
    assert float(j["source_balance_qty"]) == 380 and float(j["target_balance_qty"]) == 220
    out_row, in_row = j["departure"], j["arrival"]
    assert out_row["txn_type"] == "TRANSFER" and float(out_row["txn_qty"]) == -120
    assert out_row["counterpart_storage_lot_id"] == dst["storage_lot_id"]
    assert in_row["txn_type"] == "TRANSFER" and float(in_row["txn_qty"]) == 120
    assert in_row["counterpart_storage_lot_id"] == src["storage_lot_id"]
    assert oracle_balance(txn_rows(src["storage_lot_id"])) == 380
    assert oracle_balance(txn_rows(dst["storage_lot_id"])) == 220
    assert sum(float(t["txn_qty"]) for lot in (src, dst) for t in txn_rows(lot["storage_lot_id"])
               if t["txn_type"] == "TRANSFER") == 0  # a transfer moves stock, it does not make or lose any


@pytest.mark.parametrize(
    "mutation,expected_field",
    [
        ({"target_storage_lot_id": "__omit__"}, "target_storage_lot_id"),
        ({"txn_qty": "__omit__"}, "txn_qty"),
        ({"txn_date": "__omit__"}, "txn_date"),
        ({"reason": "__omit__"}, "reason"),
        ({"target_storage_lot_id": "not-a-uuid"}, "target_storage_lot_id"),
        ({"txn_qty": -1}, "txn_qty"),
        ({"txn_qty": 0}, "txn_qty"),
        ({"txn_date": "2027-13-40"}, "txn_date"),
        ({"reason": ""}, "reason"),
    ],
)
@tc("TC-FR-STORE-02-07-IT")
def test_transfer_format_and_required_violations_are_400(
    tc, mutation, expected_field, scene, mk_lot, post_transfer, rows
):
    cycle = scene()
    src, dst = mk_lot(cycle, 500), mk_lot(cycle, 100)
    n = _n(rows, "inventory_txn")
    r = post_transfer(src["storage_lot_id"], tbody(dst["storage_lot_id"], **mutation))
    assert r.status_code == 400, r.text
    assert expected_field in field_errors(r)
    assert _n(rows, "inventory_txn") == n


@tc("TC-FR-STORE-02-08-IT")
def test_transfer_reason_is_mandatory_and_audited_once(tc, scene, mk_lot, post_transfer, audits, rows, world):
    cycle = scene()
    src, dst = mk_lot(cycle, 500), mk_lot(cycle, 100)
    assert post_transfer(src["storage_lot_id"], tbody(dst["storage_lot_id"], reason="__omit__")).status_code == 400
    ok = post_transfer(src["storage_lot_id"], tbody(dst["storage_lot_id"], 50, reason="창고 이동"), role="FARM_MANAGER")
    assert ok.status_code == 201, ok.text
    a = audits("inventory_txn", ok.json()["departure"]["inventory_txn_id"])
    assert len(a) == 1 and a[0]["action_type"] == "TRANSFER" and a[0]["reason"] == "창고 이동"
    assert a[0]["actor_role"] == "FARM_MANAGER" and a[0]["before_value"] is None
    after = a[0]["after_value"]
    assert float(after["departure"]["txn_qty"]) == -50 and float(after["arrival"]["txn_qty"]) == 50
    assert audits("inventory_txn", ok.json()["arrival"]["inventory_txn_id"]) == []  # one audit row per transfer


@pytest.mark.trace("FR-STORE-02")
def test_a_transfer_that_fails_leaves_no_row_and_the_rules_are_checked(
    scene, mk_lot, post_transfer, cancel_lot, lock_month, mk_cycle, harvest, post_lot, good, world, rows
):
    def post_lot_b(c_b) -> str:
        made = post_lot(good(c_b, initial_qty=10), headers=world["h_b"])
        assert made.status_code == 201, made.text
        return made.json()["storage_lot_id"]

    cycle = scene()
    src, dst = mk_lot(cycle, 100), mk_lot(cycle, 100)
    other_cycle = scene()
    elsewhere = mk_lot(other_cycle, 100)  # same account, another cycle: 422 (spec, INFERENCE)
    c_b = mk_cycle(farm="B")
    harvest(c_b, 100)
    lot_b = post_lot_b(c_b)  # a lot of ANOTHER account is answered like no lot at all (no existence hint)
    gone = mk_lot(cycle, 5)
    assert cancel_lot(gone["storage_lot_id"], {"reason": "x"}).status_code == 200
    n = _n(rows, "inventory_txn")
    over = post_transfer(src["storage_lot_id"], tbody(dst["storage_lot_id"], 100.001))
    assert over.status_code == 409 and "txn_qty" in field_errors(over)
    same = post_transfer(src["storage_lot_id"], tbody(src["storage_lot_id"], 1))
    assert same.status_code == 422 and "target_storage_lot_id" in field_errors(same)
    cross = post_transfer(src["storage_lot_id"], tbody(elsewhere["storage_lot_id"], 1))
    assert cross.status_code == 422 and "target_storage_lot_id" in field_errors(cross)
    foreign = post_transfer(src["storage_lot_id"], tbody(lot_b, 1))
    assert foreign.status_code == 422 and "target_storage_lot_id" in field_errors(foreign)
    ghost = post_transfer(src["storage_lot_id"], tbody("00000000-0000-0000-0000-000000000000", 1))
    assert ghost.status_code == 422 and "target_storage_lot_id" in field_errors(ghost)
    assert post_transfer(src["storage_lot_id"], tbody(gone["storage_lot_id"], 1)).json()["error_code"] \
        == "INVALID_STATE_TRANSITION"
    assert post_transfer(gone["storage_lot_id"], tbody(dst["storage_lot_id"], 1)).json()["error_code"] \
        == "INVALID_STATE_TRANSITION"
    lock_month("2027-06")
    closed = post_transfer(src["storage_lot_id"], tbody(dst["storage_lot_id"], 1, day="2027-06-10"))
    assert closed.status_code == 409 and closed.json()["error_code"] == "CLOSED_PERIOD"
    assert _n(rows, "inventory_txn") == n


@pytest.mark.trace("FR-STORE-02")
def test_transfer_access_rules(scene, mk_lot, post_transfer, world, rows):
    cycle = scene()
    src, dst = mk_lot(cycle, 100), mk_lot(cycle, 100)
    n = _n(rows, "inventory_txn")
    for role in NO_CREATE_ROLES:
        assert post_transfer(src["storage_lot_id"], tbody(dst["storage_lot_id"], 1), role=role).status_code == 403
    for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert post_transfer(src["storage_lot_id"], tbody(dst["storage_lot_id"], 1), headers=headers).status_code == 403
    assert _n(rows, "inventory_txn") == n


# ---- GET /storage-lots/{id}/transactions ------------------------------------------------------------------------------

@pytest.mark.parametrize("role", VIEW_ROLES)
@tc("TC-FR-STORE-02-01-IT")
def test_roles_with_storage_view_read_the_events_with_disposal_photos(
    tc, role, scene, mk_lot, mk_txn, post_txn, get_txns, rf, world
):
    cycle = scene()
    lot = mk_lot(cycle, 1000)
    lid = lot["storage_lot_id"]
    post_txn(lid, body("LOSS", 10))
    disposal = mk_txn(lid, "DISPOSAL", 20, "PENDING")
    photo = rf.insert("evidence_photo", inventory_txn_id=disposal["inventory_txn_id"], file_url="x/a.jpg",
                      upload_channel="PC")
    gone = rf.insert("evidence_photo", inventory_txn_id=disposal["inventory_txn_id"], file_url="x/b.jpg",
                     cancelled_at="2027-06-01T00:00:00+00:00", cancel_reason="t")
    r = get_txns(lid, role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert {"items", "total", "limit", "offset"} <= set(j) and j["total"] == 3
    by = {t["txn_type"]: t for t in j["items"]}
    assert set(by) == {"INBOUND", "LOSS", "DISPOSAL"}
    shot = by["DISPOSAL"]["evidence_photos"]
    assert len(shot) == 1 and shot[0]["file_id"] == str(photo["evidence_photo_id"]) and shot[0]["upload_channel"] == "PC"
    assert str(gone["evidence_photo_id"]) not in str(shot) and "file_url" not in str(j)  # no storage key, no cancelled
    assert "evidence_photos" not in by["LOSS"] or by["LOSS"]["evidence_photos"] == []
    assert by["DISPOSAL"]["approval_status"] == "PENDING"
    assert float(j["balance_qty"]) == 990  # the pending disposal is not in the balance


@pytest.mark.trace("FR-STORE-02")
def test_events_are_paged_in_the_order_they_happened(scene, mk_lot, post_txn, get_txns):
    lot = mk_lot(scene(), 1000)
    lid = lot["storage_lot_id"]
    for i in range(1, 5):
        assert post_txn(lid, body("LOSS", i, day=f"2027-05-{10 + i}")).status_code == 201
    page = get_txns(lid, {"limit": 2, "offset": 0}).json()
    assert page["total"] == 5 and len(page["items"]) == 2 and page["limit"] == 2
    all_ = get_txns(lid).json()["items"]
    assert next(t["txn_type"] for t in all_) == "INBOUND"
    assert get_txns(lid, {"limit": 0}).status_code in (400, 422)
    assert get_txns(lid, {"limit": 100000}).status_code in (400, 422)


@pytest.mark.parametrize("role", NO_VIEW_ROLES)
@tc("TC-FR-STORE-02-09-IT")
def test_roles_without_storage_view_are_403_on_the_events(tc, role, scene, mk_lot, get_txns):
    lot = mk_lot(scene(), 100)
    r = get_txns(lot["storage_lot_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


@tc("TC-FR-STORE-02-09-IT")
def test_other_accounts_and_unassigned_workers_are_403_on_the_events(tc, scene, mk_lot, get_txns, world):
    lot = mk_lot(scene(), 100)
    for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert get_txns(lot["storage_lot_id"], headers=headers).status_code == 403
    assert get_txns("not-a-uuid").status_code == 404
    assert get_txns("00000000-0000-0000-0000-000000000000").status_code == 403


# ---- GET /storage-lots -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", VIEW_ROLES)
@tc("TC-FR-STORE-02-02-IT")
def test_roles_with_storage_view_list_lots_with_balance_and_pending_disposal(
    tc, role, scene, mk_lot, mk_txn, get_lots, cancel_lot
):
    cycle = scene()
    lot = mk_lot(cycle, 1000, lot_code="LIST-" + cycle["crop_cycle_id"][-4:])
    mk_txn(lot["storage_lot_id"], "DISPOSAL", 30, "PENDING")
    mk_txn(lot["storage_lot_id"], "DISPOSAL", 20, "APPROVED")
    gone = mk_lot(cycle, 10)
    assert cancel_lot(gone["storage_lot_id"], {"reason": "x"}).status_code == 200
    r = get_lots({"crop_cycle_id": cycle["crop_cycle_id"]}, role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["total"] == 1 and j["limit"] > 0 and j["offset"] == 0
    item = j["items"][0]
    assert item["storage_lot_id"] == lot["storage_lot_id"] and item["lot_code"] == lot["lot_code"]
    assert float(item["balance_qty"]) == 980 and float(item["pending_disposal_qty"]) == 30
    assert {"crop_cycle_id", "location", "initial_qty", "unit", "stored_at", "cancelled_at"} <= set(item)


@pytest.mark.trace("FR-STORE-02")
def test_the_lot_list_needs_a_cycle_or_an_account_pages_and_hides_other_cycles(
    scene, mk_lot, get_lots, world, mk_cycle, harvest
):
    c1, c2 = scene(), scene()
    for _ in range(3):
        mk_lot(c1, 10)
    mk_lot(c2, 10)
    only1 = get_lots({"crop_cycle_id": c1["crop_cycle_id"], "limit": 2}).json()
    assert only1["total"] == 3 and len(only1["items"]) == 2
    assert all(i["crop_cycle_id"] == c1["crop_cycle_id"] for i in only1["items"])
    rest = get_lots({"crop_cycle_id": c1["crop_cycle_id"], "limit": 2, "offset": 2}).json()
    assert len(rest["items"]) == 1
    assert get_lots({"crop_cycle_id": "bad"}).status_code == 400
    assert get_lots().status_code == 400  # neither a cycle nor an account
    farm = get_lots({"farm_business_id": str(world["fid"])})
    assert farm.status_code == 200 and farm.json()["total"] >= 4
    # a field worker sees only the cycles they are assigned to
    unassigned = mk_cycle()
    harvest(unassigned, 100)
    mk_lot(unassigned, 10)
    fw = get_lots({"farm_business_id": str(world["fid"]), "limit": 500}, role="FIELD_WORKER").json()["items"]
    assert fw and all(i["crop_cycle_id"] != unassigned["crop_cycle_id"] for i in fw)
    assert get_lots({"crop_cycle_id": unassigned["crop_cycle_id"]}, role="FIELD_WORKER").status_code == 403


@pytest.mark.parametrize("role", NO_VIEW_ROLES)
@pytest.mark.trace("FR-STORE-02")
def test_roles_without_storage_view_cannot_list_lots(role, scene, mk_lot, get_lots):
    cycle = scene()
    mk_lot(cycle, 10)
    assert get_lots({"crop_cycle_id": cycle["crop_cycle_id"]}, role=role).status_code == 403


@pytest.mark.trace("FR-STORE-02")
def test_other_accounts_cannot_list_lots(scene, mk_lot, get_lots, world):
    cycle = scene()
    mk_lot(cycle, 10)
    for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert get_lots({"crop_cycle_id": cycle["crop_cycle_id"]}, headers=headers).status_code == 403


# ---- the six event types and the balance as the sum of events -----------------------------------------------------

@tc("TC-FR-STORE-02-13-IT")
def test_the_six_event_types_are_recorded_and_told_apart(
    tc, scene, mk_lot, post_txn, post_transfer, get_txns, mk_txn, mk_sale, engine, ctx_of, txn_rows
):
    from app.modules.storage import record_outbound

    cycle = scene()
    lot = mk_lot(cycle, 1000)
    other = mk_lot(cycle, 10)
    lid = lot["storage_lot_id"]
    assert post_txn(lid, body("LOSS", 50)).status_code == 201
    assert post_txn(lid, body("ADJUSTMENT", -5)).status_code == 201
    assert post_transfer(lid, tbody(other["storage_lot_id"], 20)).status_code == 201
    sale = mk_sale(cycle, 300, "PENDING")
    with engine.begin() as conn:
        record_outbound(conn, ctx_of(), lid, 300, date(2027, 5, 12), sale["sales_log_id"])
    mk_txn(lid, "DISPOSAL", 10, "APPROVED")
    kinds = [t["txn_type"] for t in get_txns(lid).json()["items"]]
    assert sorted(set(kinds)) == ["ADJUSTMENT", "DISPOSAL", "INBOUND", "LOSS", "OUTBOUND", "TRANSFER"]
    assert oracle_balance(txn_rows(lid)) == 1000 - 50 - 5 - 20 - 300 - 10
    for bad in ("OUTBOUND", "DISPOSAL", "TRANSFER", "EXPORT", "inbound"):
        assert post_txn(lid, body(bad, 1)).status_code == 400, bad


@tc("TC-FR-STORE-02-14-IT")
def test_stock_is_the_sum_of_events_1000_in_300_out_50_loss_is_650(
    tc, scene, mk_lot, post_txn, mk_sale, engine, ctx_of, get_lots, get_txns, txn_rows
):
    from app.modules.storage import lot_balance, record_outbound

    cycle = scene()
    lot = mk_lot(cycle, 1000)
    lid = lot["storage_lot_id"]
    sale = mk_sale(cycle, 300, "PENDING")
    with engine.begin() as conn:
        record_outbound(conn, ctx_of(), lid, 300, date(2027, 5, 12), sale["sales_log_id"])
    assert post_txn(lid, body("LOSS", 50)).status_code == 201
    with engine.connect() as conn:
        assert float(lot_balance(conn, lid)) == 650
    assert oracle_balance(txn_rows(lid)) == 650
    assert float(get_txns(lid).json()["balance_qty"]) == 650
    item = get_lots({"crop_cycle_id": cycle["crop_cycle_id"]}).json()["items"][0]
    assert float(item["balance_qty"]) == 650
    # no stored balance column exists: the sum IS the stock
    assert "current_qty" not in item and "stock_qty" not in item


# ---- public service functions (WO-408, 409, 411 use them) -------------------------------------------------------

@pytest.mark.trace("FR-STORE-02")
def test_record_outbound_and_restore_work_in_the_callers_transaction(
    scene, mk_lot, mk_sale, engine, ctx_of, txn_rows, audits, rows
):
    from app.core.errors import AppError
    from app.modules.storage import lot_balance, record_outbound, record_restore

    cycle = scene()
    lot = mk_lot(cycle, 100)
    lid = lot["storage_lot_id"]
    sale = mk_sale(cycle, 60, "PENDING")
    with engine.begin() as conn:
        out = record_outbound(conn, ctx_of(), lid, 60, date(2027, 5, 12), sale["sales_log_id"])
    assert out["txn_type"] == "OUTBOUND" and float(out["txn_qty"]) == 60
    assert str(out["related_sales_log_id"]) == str(sale["sales_log_id"])
    # more than the balance: 409 and nothing is written (the shortage is in the message)
    n = len(txn_rows(lid))
    with pytest.raises(AppError) as e1, engine.begin() as conn:
        record_outbound(conn, ctx_of(), lid, 40.5, date(2027, 5, 12), sale["sales_log_id"])
    assert e1.value.status_code == 409 and "0.5" in e1.value.message and len(txn_rows(lid)) == n
    for qty in (0, -1):
        with pytest.raises(AppError) as e2, engine.begin() as conn:
            record_outbound(conn, ctx_of(), lid, qty, date(2027, 5, 12), sale["sales_log_id"])
        assert e2.value.status_code == 400
    # restore: ADJUSTMENT (+) linked to the sale, with a reason
    with engine.begin() as conn:
        back = record_restore(conn, ctx_of(), lid, 60, date(2027, 5, 13), sale["sales_log_id"], "판매 취소")
    assert back["txn_type"] == "ADJUSTMENT" and float(back["txn_qty"]) == 60 and back["reason"] == "판매 취소"
    with engine.connect() as conn:
        assert float(lot_balance(conn, lid)) == 100
    # a rolled-back caller transaction takes the event with it
    with pytest.raises(RuntimeError), engine.begin() as conn:
        record_outbound(conn, ctx_of(), lid, 10, date(2027, 5, 12), sale["sales_log_id"])
        raise RuntimeError("caller fails")
    with engine.connect() as conn:
        assert float(lot_balance(conn, lid)) == 100
    # a cancelled lot takes none; an unknown lot is 404
    gone = mk_lot(scene(), 10)
    rows("UPDATE storage_lot SET cancelled_at = now(), cancel_reason = 't' WHERE storage_lot_id = %s",
         (gone["storage_lot_id"],))
    with pytest.raises(AppError) as e3, engine.begin() as conn:
        record_outbound(conn, ctx_of(), gone["storage_lot_id"], 1, date(2027, 5, 12), sale["sales_log_id"])
    assert e3.value.status_code == 409
    with pytest.raises(AppError) as e4, engine.begin() as conn:
        record_outbound(conn, ctx_of(), "00000000-0000-0000-0000-000000000000", 1, date(2027, 5, 12),
                        sale["sales_log_id"])
    assert e4.value.status_code == 404
    with pytest.raises(AppError) as e5, engine.begin() as conn:
        record_restore(conn, ctx_of(), lid, 5, date(2027, 5, 13), sale["sales_log_id"], "  ")
    assert e5.value.status_code == 400


@pytest.mark.trace("FR-STORE-02")
def test_list_lots_of_cycle_and_has_live_lot(scene, mk_lot, cancel_lot, engine):
    from app.modules.storage import has_live_lot, list_lots_of_cycle

    cycle = scene()
    with engine.connect() as conn:
        assert has_live_lot(conn, cycle["crop_cycle_id"]) is False
        assert list_lots_of_cycle(conn, cycle["crop_cycle_id"]) == []
    a, b = mk_lot(cycle, 10), mk_lot(cycle, 20)
    cancel_lot(b["storage_lot_id"], {"reason": "x"})
    with engine.connect() as conn:
        assert has_live_lot(conn, cycle["crop_cycle_id"]) is True
        live = list_lots_of_cycle(conn, cycle["crop_cycle_id"])
        assert [x["storage_lot_id"] for x in live] == [a["storage_lot_id"]] and float(live[0]["balance_qty"]) == 10
        every = list_lots_of_cycle(conn, cycle["crop_cycle_id"], include_cancelled=True)
        assert {x["storage_lot_id"] for x in every} == {a["storage_lot_id"], b["storage_lot_id"]}


@pytest.mark.trace("FR-STORE-02")
def test_the_stock_events_are_online_only_and_not_accepted_by_sync(client, world, scene, mk_lot, rows):
    cycle = scene()
    lot = mk_lot(cycle, 10)
    n = _n(rows, "inventory_txn")
    h = world["h"]["FARM_OWNER"]
    item = {"client_temp_id": "t-1", "crop_cycle_id": cycle["crop_cycle_id"], "type": "STORAGE",
            "storage_lot_id": lot["storage_lot_id"], "txn_type": "LOSS", "txn_qty": 1}
    r = client.post("/api/v1/work-logs/sync", json={"items": [item]}, headers=h)
    assert r.status_code == 200 and r.json()["summary"]["synced"] == 0 and r.json()["summary"]["error"] == 1, r.text
    for path in ("/api/v1/storage-lots/sync", f"/api/v1/storage-lots/{lot['storage_lot_id']}/transactions/sync"):
        assert 400 <= client.post(path, json={"items": [item]}, headers=h).status_code < 500
    assert _n(rows, "inventory_txn") == n


# ---- evidence photos of a DISPOSAL are served by GET /files only through the stock owner check -------------------------

@pytest.mark.trace("FR-STORE-02")
def test_stock_evidence_photos_are_served_to_the_lots_viewers_only_once_the_check_is_registered(
    client, world, scene, mk_lot, mk_txn, rf, storage
):
    import io
    import secrets

    from app.modules.disaster import owner_check as oc
    from app.modules.disaster.owner_check import register_owner_check
    from app.modules.storage import register_stock_evidence_check
    from PIL import Image

    cycle = scene()
    lot = mk_lot(cycle, 100)
    disposal = mk_txn(lot["storage_lot_id"], "DISPOSAL", 5, "PENDING")
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (1, 2, 3)).save(buf, "JPEG")
    key = f"2027/05/{secrets.token_hex(8)}.jpg"
    storage.write(key, buf.getvalue())
    photo = rf.insert("evidence_photo", inventory_txn_id=disposal["inventory_txn_id"], file_url=key)
    url = f"/api/v1/files/{photo['evidence_photo_id']}"
    register_owner_check()
    oc._target_checks.pop("inventory_txn", None)
    try:
        assert client.get(url, headers=world["h"]["FARM_OWNER"]).status_code == 403  # fail closed until registered
        register_stock_evidence_check()
        register_stock_evidence_check()  # idempotent
        for role in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "CONSULTANT"):
            assert client.get(url, headers=world["h"][role]).status_code == 200, role
        for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "SYS_ADMIN"):
            assert client.get(url, headers=world["h"][role]).status_code == 403, role
        for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):
            assert client.get(url, headers=headers).status_code == 403
    finally:
        oc._target_checks.pop("inventory_txn", None)
