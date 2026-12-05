"""Disposal request: ``POST /storage-lots/{id}/disposals`` (FR-STORE-04; ADR-0014, ADR-0056, ADR-0104, ADR-0106,
ADR-0150, ADR-0054, ADR-0065, ADR-0176 section 2, ADR-0178 section 1).

A disposal is written as ``inventory_txn`` (DISPOSAL, ``approval_status='PENDING'``, positive quantity) with 1..5
``evidence_photo`` rows; it never reduces the stock before the approval.

@trace FR-STORE-04
"""
from __future__ import annotations

import pytest
from sd_tcmark import (
    CREATE_ROLES,
    NO_CREATE_ROLES,
    NOBODY,
    distinct_image,
    field_codes,
    field_errors,
    tc,
)


def _n(rows, table: str) -> int:
    return rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]


# ---- TC-FR-STORE-04-11 happy path ----------------------------------------------------------------------------------

@tc("TC-FR-STORE-04-11-IT")
@pytest.mark.parametrize("role", CREATE_ROLES)
def test_disposal_is_registered_pending_with_photos_and_the_stock_is_untouched(
    tc, role, scene, mk_lot, post_disposal, txn_rows, photo_rows, balance, storage, world
):
    cycle = scene()
    lot = mk_lot(cycle, 1000)
    r = post_disposal(lot["storage_lot_id"], role=role, photos=2)
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["txn_type"] == "DISPOSAL" and d["approval_status"] == "PENDING" and d["approved_by"] is None
    assert d["txn_qty"] == 100 and d["txn_date"] == "2027-05-11" and d["reason"] == "변질로 폐기"
    assert d["storage_lot_id"] == lot["storage_lot_id"]
    assert d["created_by"] == str(world["users"][role]["app_user_id"])
    assert len(d["evidence_photos"]) == 2 and all(p["file_id"] and p["upload_channel"] == "MOBILE" for p in d["evidence_photos"])
    assert all("file_url" not in p and "key" not in p for p in d["evidence_photos"])  # the storage key never leaves
    (row,) = [t for t in txn_rows(lot["storage_lot_id"]) if t["txn_type"] == "DISPOSAL"]
    assert str(row["inventory_txn_id"]) == d["inventory_txn_id"] and row["approval_status"] == "PENDING"
    saved = photo_rows(d["inventory_txn_id"])
    assert [str(p["evidence_photo_id"]) for p in saved] == [p["file_id"] for p in d["evidence_photos"]]  # file_id = PK
    assert all(p["disaster_log_id"] is None and storage.read(p["file_url"]) for p in saved)
    assert balance(lot["storage_lot_id"]) == 1000  # not deducted before the approval
    assert d["balance_qty"] == 1000 and d["pending_disposal_qty"] == 100


@tc("TC-FR-STORE-04-11-IT")
@pytest.mark.parametrize("role", NO_CREATE_ROLES)
def test_roles_without_storage_create_are_403_and_nothing_is_written(
    tc, role, scene, mk_lot, post_disposal, rows
):
    lot = mk_lot(scene(), 100)
    n_txn, n_photo = _n(rows, "inventory_txn"), _n(rows, "evidence_photo")
    r = post_disposal(lot["storage_lot_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert (_n(rows, "inventory_txn"), _n(rows, "evidence_photo")) == (n_txn, n_photo)


@tc("TC-FR-STORE-04-11-IT")
def test_other_farm_unassigned_worker_unknown_and_malformed_ids(
    tc, scene, mk_lot, post_disposal, world, rows
):
    lot = mk_lot(scene(), 100)
    n_txn = _n(rows, "inventory_txn")
    assert post_disposal(lot["storage_lot_id"], headers=world["h_b"]).status_code == 403
    assert post_disposal(lot["storage_lot_id"], headers=world["h_lonely"]).status_code == 403
    assert post_disposal(lot["storage_lot_id"], headers=world["h_fw2"]).status_code == 403  # no assignment (ADR-0168)
    assert post_disposal(lot["storage_lot_id"], farm_query=str(world["fid_b"])).status_code == 403
    assert post_disposal(NOBODY).status_code == 403  # an unknown id looks like another account's id
    assert post_disposal("not-a-uuid").status_code == 404
    assert _n(rows, "inventory_txn") == n_txn


@tc("TC-FR-STORE-04-11-IT")
def test_no_token_is_401(tc, scene, mk_lot, client, post_disposal):
    lot = mk_lot(scene(), 100)
    r = client.post(f"/api/v1/storage-lots/{lot['storage_lot_id']}/disposals", data={"txn_qty": "1"})
    assert r.status_code == 401


# ---- TC-FR-STORE-04-12 validation ----------------------------------------------------------------------------------

@tc("TC-FR-STORE-04-12-IT")
@pytest.mark.parametrize("name", ["txn_qty", "txn_date", "reason"])
def test_a_missing_required_field_is_400(tc, name, scene, mk_lot, post_disposal, good, rows):
    lot = mk_lot(scene(), 1000)
    n_txn, n_photo, n_audit = _n(rows, "inventory_txn"), _n(rows, "evidence_photo"), _n(rows, "audit_log")
    r = post_disposal(lot["storage_lot_id"], good(**{name: "__omit__"}))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert name in field_errors(r)
    assert (_n(rows, "inventory_txn"), _n(rows, "evidence_photo"), _n(rows, "audit_log")) == (n_txn, n_photo, n_audit)


@tc("TC-FR-STORE-04-12-IT")
def test_no_photo_at_all_is_400_evidence_photos_required(tc, scene, mk_lot, post_disposal, rows):
    lot = mk_lot(scene(), 1000)
    n_txn = _n(rows, "inventory_txn")
    r = post_disposal(lot["storage_lot_id"], photos=0)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert "evidence_photos" in field_errors(r) and "required" in field_codes(r)
    assert _n(rows, "inventory_txn") == n_txn


@tc("TC-FR-STORE-04-12-IT")
@pytest.mark.parametrize(
    "name,value",
    [("txn_qty", "-1"), ("txn_qty", "0"), ("txn_qty", "abc"), ("txn_qty", ""), ("txn_qty", "1000000000"),
     ("txn_date", "2027-13-40"), ("txn_date", "not-a-date"), ("txn_date", ""), ("reason", ""), ("reason", "   "),
     ("reason", "x" * 501), ("channel", "WEB"), ("channel", "pc")],
)
def test_format_violations_are_400_and_change_nothing(tc, name, value, scene, mk_lot, post_disposal, good, rows):
    lot = mk_lot(scene(), 1000)
    n_txn, n_photo, n_audit = _n(rows, "inventory_txn"), _n(rows, "evidence_photo"), _n(rows, "audit_log")
    r = post_disposal(lot["storage_lot_id"], good(**{name: value}))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert name in field_errors(r)
    assert (_n(rows, "inventory_txn"), _n(rows, "evidence_photo"), _n(rows, "audit_log")) == (n_txn, n_photo, n_audit)


@tc("TC-FR-STORE-04-12-IT")
def test_evidence_photos_sent_as_a_plain_value_is_400(tc, scene, mk_lot, post_disposal, good, rows):
    lot = mk_lot(scene(), 1000)
    n_txn = _n(rows, "inventory_txn")
    r = post_disposal(lot["storage_lot_id"], {**good(), "evidence_photos": ""}, photos=0)
    assert r.status_code == 400 and "evidence_photos" in field_errors(r)
    assert _n(rows, "inventory_txn") == n_txn


@tc("TC-FR-STORE-04-12-IT")
def test_server_owned_and_unknown_fields_are_400(tc, scene, mk_lot, post_disposal, good, rows):
    lot = mk_lot(scene(), 1000)
    n_txn = _n(rows, "inventory_txn")
    for extra in ("approval_status", "approved_by", "txn_type", "created_by", "whatever"):
        r = post_disposal(lot["storage_lot_id"], {**good(), extra: "APPROVED"})
        assert r.status_code == 400 and extra in field_errors(r), extra
    assert _n(rows, "inventory_txn") == n_txn


def test_the_photo_itself_is_checked_from_its_bytes(scene, mk_lot, post_disposal, rows, photo_rows):
    lot = mk_lot(scene(), 1000)
    n_txn, n_photo = _n(rows, "inventory_txn"), _n(rows, "evidence_photo")
    assert post_disposal(lot["storage_lot_id"], photos=[b"just text"]).status_code == 415
    assert post_disposal(lot["storage_lot_id"], photos=[b"\xff\xd8\xff" + b"0" * (10 * 1024 * 1024 + 10)]).status_code == 413
    assert post_disposal(lot["storage_lot_id"], photos=[distinct_image(1), b""]).status_code == 400
    assert (_n(rows, "inventory_txn"), _n(rows, "evidence_photo")) == (n_txn, n_photo)  # one bad file: no row, no file


# ---- TC-FR-STORE-04-13 audit ---------------------------------------------------------------------------------------

@tc("TC-FR-STORE-04-13-IT")
@pytest.mark.parametrize("role", CREATE_ROLES)
def test_reason_is_required_and_the_audit_row_has_actor_role_reason_and_values(
    tc, role, scene, mk_lot, post_disposal, good, audits, world, rows
):
    lot = mk_lot(scene(), 1000)
    n_audit = _n(rows, "audit_log")
    assert post_disposal(lot["storage_lot_id"], good(reason="__omit__"), role=role).status_code == 400
    assert _n(rows, "audit_log") == n_audit
    r = post_disposal(lot["storage_lot_id"], good(reason="냄새·변질 확인"), role=role)
    assert r.status_code == 201
    (a,) = audits("inventory_txn", r.json()["inventory_txn_id"])
    assert a["action_type"] == "CREATE" and a["actor_role"] == role and a["reason"] == "냄새·변질 확인"
    assert str(a["performed_by"]) == str(world["users"][role]["app_user_id"])
    assert a["before_value"] is None
    after = a["after_value"]
    assert after["txn_type"] == "DISPOSAL" and after["approval_status"] == "PENDING" and float(after["txn_qty"]) == 100
    assert len(after["evidence_photo_ids"]) == 1  # the photos are part of the one audit row


# ---- TC-FR-STORE-04-18 acceptance: photos 1..5, no deduction before the approval ------------------------------------

@tc("TC-FR-STORE-04-18-IT")
@pytest.mark.parametrize("count", [1, 2, 5])
def test_one_to_five_photos_are_accepted_and_the_stock_stays(
    tc, count, scene, mk_lot, post_disposal, balance, get_lots, photo_rows
):
    cycle = scene()
    lot = mk_lot(cycle, 1000)
    r = post_disposal(lot["storage_lot_id"], role="FIELD_WORKER", photos=count)
    assert r.status_code == 201, r.text
    assert len(photo_rows(r.json()["inventory_txn_id"])) == count
    assert balance(lot["storage_lot_id"]) == 1000
    shown = next(i for i in get_lots({"crop_cycle_id": cycle["crop_cycle_id"]}).json()["items"]
                 if i["storage_lot_id"] == lot["storage_lot_id"])
    assert shown["balance_qty"] == 1000 and shown["pending_disposal_qty"] == 100  # shown apart, not deducted


@tc("TC-FR-STORE-04-18-IT")
def test_zero_photos_and_six_photos_are_refused(tc, scene, mk_lot, post_disposal, rows, balance):
    lot = mk_lot(scene(), 1000)
    n_txn, n_photo = _n(rows, "inventory_txn"), _n(rows, "evidence_photo")
    zero = post_disposal(lot["storage_lot_id"], role="FIELD_WORKER", photos=0)
    assert zero.status_code == 400 and "evidence_photos" in field_errors(zero)
    six = post_disposal(lot["storage_lot_id"], role="FIELD_WORKER", photos=6)
    assert six.status_code == 400 and "PHOTO_LIMIT" in field_codes(six)
    assert (_n(rows, "inventory_txn"), _n(rows, "evidence_photo")) == (n_txn, n_photo)
    assert balance(lot["storage_lot_id"]) == 1000


def test_pc_channel_takes_at_most_three_files_in_one_request(scene, mk_lot, post_disposal, good, rows):
    lot = mk_lot(scene(), 1000)
    n_txn = _n(rows, "inventory_txn")
    four = post_disposal(lot["storage_lot_id"], good(channel="PC"), photos=4)
    assert four.status_code == 409 and "PC_PHOTO_LIMIT" in field_codes(four)
    assert _n(rows, "inventory_txn") == n_txn
    ok = post_disposal(lot["storage_lot_id"], good(channel="PC"), photos=3)
    assert ok.status_code == 201 and {p["upload_channel"] for p in ok.json()["evidence_photos"]} == {"PC"}
    mobile = post_disposal(lot["storage_lot_id"], good(channel="MOBILE"), photos=5)
    assert mobile.status_code == 201


def test_the_channel_defaults_to_mobile(scene, mk_lot, post_disposal, good):
    lot = mk_lot(scene(), 1000)
    r = post_disposal(lot["storage_lot_id"], good(channel="__omit__"))
    assert r.status_code == 201 and r.json()["evidence_photos"][0]["upload_channel"] == "MOBILE"


# ---- stock, state and closing rules --------------------------------------------------------------------------------

def test_a_quantity_above_the_balance_is_409_with_the_shortage(scene, mk_lot, post_disposal, good, rows):
    lot = mk_lot(scene(), 100)
    n_txn = _n(rows, "inventory_txn")
    r = post_disposal(lot["storage_lot_id"], good(txn_qty="130.5"))
    assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", r.text
    assert "insufficient_stock" in field_codes(r) and "30.5" in r.json()["message"]
    assert _n(rows, "inventory_txn") == n_txn
    assert post_disposal(lot["storage_lot_id"], good(txn_qty="100")).status_code == 201  # exactly the balance is allowed


def test_a_cancelled_lot_and_a_cycle_in_the_wrong_state_are_409(scene, mk_lot, post_disposal, client, world, rf, rows):
    lot = mk_lot(scene(), 100)
    assert client.post(f"/api/v1/storage-lots/{lot['storage_lot_id']}/cancel", json={"reason": "오등록"},
                       headers=world["h"]["FARM_OWNER"]).status_code == 200
    r = post_disposal(lot["storage_lot_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    cycle = scene()
    lot2 = mk_lot(cycle, 100)
    rows("UPDATE crop_cycle SET status = 'CANCELLED' WHERE crop_cycle_id = %s", (cycle["crop_cycle_id"],))
    r2 = post_disposal(lot2["storage_lot_id"])
    assert r2.status_code == 409 and r2.json()["error_code"] == "INVALID_STATE_TRANSITION"


def test_a_closed_month_is_409_closed_period_before_every_other_check(
    scene, mk_lot, post_disposal, good, lock_month, rows
):
    cycle = scene()
    lot = mk_lot(cycle, 100)
    lock_month("2027-05")
    n_txn = _n(rows, "inventory_txn")
    r = post_disposal(lot["storage_lot_id"], good(txn_qty="100000"))  # would also be a shortage: the close check is first
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _n(rows, "inventory_txn") == n_txn
    assert post_disposal(lot["storage_lot_id"], good(txn_date="2027-06-01")).status_code == 201  # another month is open


def test_a_closed_season_is_409_closed_period(scene, mk_lot, post_disposal, good, lock_season, rows):
    cycle = scene()
    lot = mk_lot(cycle, 100)
    lock_season(cycle)
    n_txn = _n(rows, "inventory_txn")
    s = post_disposal(lot["storage_lot_id"], good(txn_date="2027-07-01"))
    assert s.status_code == 409 and s.json()["error_code"] == "CLOSED_PERIOD", s.text
    assert _n(rows, "inventory_txn") == n_txn


def test_a_field_worker_who_sends_a_money_key_gets_403_others_get_400(scene, mk_lot, post_disposal, good, rows):
    lot = mk_lot(scene(), 100)
    n_txn = _n(rows, "inventory_txn")
    for key in ("estimated_loss_amount", "storage_loss_amount"):
        fw = post_disposal(lot["storage_lot_id"], {**good(), key: "1000"}, role="FIELD_WORKER")
        assert fw.status_code == 403 and "money_not_allowed" in field_codes(fw), key
        fo = post_disposal(lot["storage_lot_id"], {**good(), key: "1000"}, role="FARM_OWNER")
        assert fo.status_code == 400 and key in field_errors(fo)
    assert _n(rows, "inventory_txn") == n_txn


def test_the_response_holds_no_money_key(scene, mk_lot, post_disposal):
    lot = mk_lot(scene(), 100)
    for role in CREATE_ROLES:
        body = post_disposal(lot["storage_lot_id"], role=role, photos=1).json()
        assert not {"amount", "storage_loss_amount", "unit_cost_per_kg", "estimated_loss_amount"} & set(body)


def test_the_disposal_is_listed_with_its_photos_on_the_lot_transactions(
    scene, mk_lot, mk_disposal, get_txns, post_disposal
):
    lot = mk_lot(scene(), 1000)
    d = mk_disposal(lot, 50, photos=3)
    got = get_txns(lot["storage_lot_id"]).json()
    item = next(i for i in got["items"] if i["inventory_txn_id"] == d["inventory_txn_id"])
    assert item["approval_status"] == "PENDING" and len(item["evidence_photos"]) == 3
    assert got["balance_qty"] == 1000 and got["pending_disposal_qty"] == 50


def test_disposal_is_online_only_and_not_accepted_by_sync(client, world, scene, mk_lot, rows):
    cycle = scene()
    lot = mk_lot(cycle, 10)
    n = _n(rows, "inventory_txn")
    h = world["h"]["FARM_OWNER"]
    item = {"client_temp_id": "d-1", "crop_cycle_id": cycle["crop_cycle_id"], "type": "STORAGE_DISPOSAL",
            "storage_lot_id": lot["storage_lot_id"], "txn_qty": 1}
    r = client.post("/api/v1/work-logs/sync", json={"items": [item]}, headers=h)
    assert r.status_code == 200 and r.json()["summary"]["synced"] == 0 and r.json()["summary"]["error"] == 1, r.text
    for path in ("/api/v1/storage-lots/sync", f"/api/v1/storage-lots/{lot['storage_lot_id']}/disposals/sync"):
        assert 400 <= client.post(path, json={"items": [item]}, headers=h).status_code < 500
    assert _n(rows, "inventory_txn") == n


def test_a_prep_account_may_still_register_a_disposal(world, mk_cycle, rf, post_disposal, client):
    """Registration is not a money/approval endpoint of 0.5.3, so FARM_STARTUP_PREP is not blocked (like the lots)."""
    cycle = mk_cycle("PREP")
    rf.insert("harvest_log", crop_cycle_id=cycle["crop_cycle_id"], harvest_date="2027-05-01", raw_harvest_qty=500,
              marketable_qty=500)
    lot = client.post("/api/v1/storage-lots", json={"crop_cycle_id": cycle["crop_cycle_id"], "initial_qty": 100},
                      headers=world["h_prep"])
    assert lot.status_code == 201, lot.text
    r = post_disposal(lot.json()["storage_lot_id"], headers=world["h_prep"])
    assert r.status_code == 201, r.text
