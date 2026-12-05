"""Evidence photos of disaster logs and their delivery (WO-404; FR-DISASTER-01: ADR-0084, ADR-0087, ADR-0104, ADR-0106,
ADR-0150, ADR-0157 section 2, ADR-0177 section 1 applied to the Extended photo API).

``evidence_photo`` has no description column (DDL 11/14): the description is validated and written to the audit row only
(RESULT-WO-404 design gap), so these tests read it from ``audit_log``.
"""
from __future__ import annotations

import pytest
from disaster_tcmark import (
    DENIED_ROLES,
    WRITE_ROLES,
    distinct_image,
    field_errors,
    image_bytes,
    tc,
)


def _photos(rows, log_id) -> list[dict]:
    return rows("SELECT * FROM evidence_photo WHERE disaster_log_id = %s AND cancelled_at IS NULL ORDER BY created_at",
                (log_id,))


@tc("TC-FR-DISASTER-01-11-IT")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_add_evidence_photo_stores_row_file_and_audit(tc, mk_log, add_photo, scene, rows, storage, role):
    log = mk_log(scene(), role=role, photos=1)
    r = add_photo(log["disaster_log_id"], role=role, channel="PC", description="논 전체 침수")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["file_id"] and body["upload_channel"] == "PC" and body["disaster_log_id"] == log["disaster_log_id"]
    assert "file_url" not in body and "key" not in body  # the relative storage key never leaves
    saved = _photos(rows, log["disaster_log_id"])
    assert len(saved) == 2 and str(saved[1]["evidence_photo_id"]) == body["file_id"]  # file_id = photo primary key
    assert saved[1]["upload_channel"] == "PC" and saved[1]["inventory_txn_id"] is None
    assert storage.read(saved[1]["file_url"])  # the cleaned image is on the volume
    audit = rows("SELECT * FROM audit_log WHERE entity_type = 'evidence_photo' AND entity_id = %s", (body["file_id"],))
    assert len(audit) == 1 and audit[0]["action_type"] == "CREATE" and audit[0]["actor_role"] == role
    assert audit[0]["after_value"]["description"] == "논 전체 침수"


@tc("TC-FR-DISASTER-01-12-IT")
@pytest.mark.parametrize(
    "mutate",
    [("del", "file"), ("del", "description"), ("del", "channel"), ("set", "description", ""),
     ("set", "description", "   "), ("set", "channel", ""), ("set", "channel", "WEB"), ("set", "channel", "pc"),
     ("set", "file", b"")],
)
def test_add_evidence_photo_validation_400_and_no_change(tc, mk_log, add_photo, scene, rows, mutate):
    log = mk_log(scene(), photos=1)
    kwargs: dict = {}
    if mutate[0] == "del":
        kwargs = {"file": False} if mutate[1] == "file" else {mutate[1]: None}
    elif mutate[1] == "file":
        kwargs = {"data": mutate[2]}
    else:
        kwargs = {mutate[1]: mutate[2]}
    n_audit = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = add_photo(log["disaster_log_id"], **kwargs)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert mutate[1] in field_errors(r), r.json()
    assert len(_photos(rows, log["disaster_log_id"])) == 1
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n_audit


def test_add_evidence_photo_checks_the_file_itself(mk_log, add_photo, scene, rows):
    log = mk_log(scene(), photos=1)
    lid = log["disaster_log_id"]
    text_file = add_photo(lid, data=b"just text", filename="a.jpg")
    assert text_file.status_code == 415  # decided from the bytes, not the name
    big = add_photo(lid, data=b"\xff\xd8\xff" + b"0" * (10 * 1024 * 1024 + 10))
    assert big.status_code == 413
    assert len(_photos(rows, lid)) == 1


@tc("TC-FR-DISASTER-01-17-IT")
def test_total_of_five_and_the_sixth_is_409(tc, mk_log, add_photo, scene, rows):
    log = mk_log(scene(), photos=2)
    lid = log["disaster_log_id"]
    for i in range(3):
        assert add_photo(lid, data=distinct_image(i + 1)).status_code == 201
    assert len(_photos(rows, lid)) == 5
    sixth = add_photo(lid)
    assert sixth.status_code == 409, sixth.text
    assert any(fe["code"] == "PHOTO_LIMIT" for fe in sixth.json()["field_errors"])
    assert len(_photos(rows, lid)) == 5


def test_pc_channel_takes_at_most_three_photos(mk_log, add_photo, scene, rows, post_d, good):
    log = mk_log(scene(), photos=1)
    lid = log["disaster_log_id"]
    for i in range(3):
        assert add_photo(lid, channel="PC", data=distinct_image(i + 11)).status_code == 201
    fourth_pc = add_photo(lid, channel="PC")
    assert fourth_pc.status_code == 409 and any(fe["code"] == "PC_PHOTO_LIMIT" for fe in fourth_pc.json()["field_errors"])
    assert add_photo(lid, channel="MOBILE").status_code == 201  # the 5th photo, from a phone
    assert len(_photos(rows, lid)) == 5
    # the create counts the same limits: four PC files in one request are 409
    cycle = {"crop_cycle_id": log["crop_cycle_id"]}
    r = post_d(good(cycle, channel="PC"), photos=4)
    assert r.status_code == 409 and any(fe["code"] == "PC_PHOTO_LIMIT" for fe in r.json()["field_errors"])
    ok = post_d(good(cycle, channel="PC"), photos=3)
    assert ok.status_code == 201 and {p["upload_channel"] for p in ok.json()["evidence_photos"]} == {"PC"}


def test_add_photo_to_cancelled_log_or_closed_month(mk_log, add_photo, cancel_d, scene, lock_month, rows):
    cycle = scene()
    done = mk_log(cycle)
    log = mk_log(cycle)
    assert cancel_d(done["disaster_log_id"], {"reason": "오기록"}).status_code == 200
    r = add_photo(done["disaster_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    lock_month("2027-05")
    closed = add_photo(log["disaster_log_id"])
    assert closed.status_code == 409 and closed.json()["error_code"] == "CLOSED_PERIOD"
    # the close check comes first, also on the cancelled log
    assert add_photo(done["disaster_log_id"]).json()["error_code"] == "CLOSED_PERIOD"
    assert len(_photos(rows, log["disaster_log_id"])) == 1


def test_add_photo_scope(mk_log, add_photo, scene, world):
    log = mk_log(scene())
    lid = log["disaster_log_id"]
    for role in DENIED_ROLES:
        assert add_photo(lid, role=role).status_code == 403
    assert add_photo(lid, headers=world["h_b"]).status_code == 403
    assert add_photo(lid, headers=world["h_lonely"]).status_code == 403
    assert add_photo(lid, headers=world["h_fw2"]).status_code == 403  # a worker without an assignment
    assert add_photo(lid, farm_query=str(world["fid_b"])).status_code == 403
    assert add_photo("not-a-uuid").status_code == 404
    assert add_photo("00000000-0000-4000-8000-000000000000").status_code == 403


# ---- Idempotency-Key on the photo upload (ADR-0177 #1 applied to Extended photos) -----------------------------------

def test_same_key_resend_replays_the_first_response_without_a_new_file(mk_log, add_photo, scene, rows, world):
    log = mk_log(scene())
    lid = log["disaster_log_id"]
    h = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "dz-photo-key-0001"}
    first = add_photo(lid, headers=h)
    again = add_photo(lid, headers=h)
    assert first.status_code == 201 and again.status_code == 201
    assert again.json()["file_id"] == first.json()["file_id"]
    assert len(_photos(rows, lid)) == 2  # the create photo + exactly one more
    other = add_photo(lid, headers=h, data=distinct_image(77))  # same key, another file
    assert other.status_code == 409 and other.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    h2 = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "dz-photo-key-0002"}
    assert add_photo(lid, headers=h2, data=distinct_image(78)).status_code == 201  # a new key is a new upload
    assert add_photo(lid).status_code == 201  # no header: the plain behaviour
    assert len(_photos(rows, lid)) == 4


def test_a_failed_upload_leaves_the_key_free(mk_log, add_photo, scene, world):
    log = mk_log(scene())
    h = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "dz-photo-key-0003"}
    bad = add_photo(log["disaster_log_id"], headers=h, channel="WEB")
    assert bad.status_code == 400
    ok = add_photo(log["disaster_log_id"], headers=h, channel="MOBILE")
    assert ok.status_code == 201
    too_long = add_photo(log["disaster_log_id"], headers={**h, "Idempotency-Key": "k" * 200})
    assert too_long.status_code == 400


# ---- detail with photos and GET /files/{file_id} ---------------------------------------------------------------------

def test_detail_lists_photos_with_channel_and_no_storage_key(mk_log, add_photo, get_d, scene):
    log = mk_log(scene(), photos=1)
    add_photo(log["disaster_log_id"], channel="PC")
    d = get_d(f"/{log['disaster_log_id']}")
    assert d.status_code == 200
    photos = d.json()["evidence_photos"]
    assert [p["upload_channel"] for p in photos] == ["MOBILE", "PC"]
    assert all(p["file_id"] and "file_url" not in p for p in photos)
    assert d.json()["evidence_photo_count"] == 2


@tc("TC-FR-DISASTER-01-01-IT")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_get_file_serves_the_image_to_roles_with_view_permission(tc, mk_log, get_file, scene, role):
    log = mk_log(scene(), photos=1)
    file_id = log["evidence_photos"][0]["file_id"]
    r = get_file(file_id, role=role)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "image/jpeg" and r.content[:3] == b"\xff\xd8\xff"
    assert r.headers["cache-control"] == "private, no-store"


@tc("TC-FR-DISASTER-01-13-IT")
@pytest.mark.parametrize("role", DENIED_ROLES)
def test_get_file_denied_for_roles_without_the_view_permission(tc, mk_log, get_file, scene, role):
    log = mk_log(scene(), photos=1)
    r = get_file(log["evidence_photos"][0]["file_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


@tc("TC-FR-DISASTER-01-13-IT")
def test_get_file_denied_outside_the_account_or_the_assignment(tc, mk_log, get_file, scene, world):
    log = mk_log(scene(), photos=1)
    fid = log["evidence_photos"][0]["file_id"]
    assert get_file(fid, headers=world["h_b"]).status_code == 403  # another farm's owner
    assert get_file(fid, headers=world["h_lonely"]).status_code == 403
    assert get_file(fid, headers=world["h_fw_b"]).status_code == 403
    assert get_file(fid, headers=world["h_fw2"]).status_code == 403  # field worker of the farm, not assigned
    assert get_file("00000000-0000-4000-8000-000000000000").status_code == 404


def test_get_file_keeps_serving_the_photos_of_a_cancelled_log_to_viewers(mk_log, cancel_d, get_file, scene):
    # Assumption (RESULT-WO-404): a cancelled disaster record is kept for good (ADR-0019); its evidence stays viewable.
    log = mk_log(scene(), photos=1)
    assert cancel_d(log["disaster_log_id"], {"reason": "오기록"}).status_code == 200
    assert get_file(log["evidence_photos"][0]["file_id"]).status_code == 200


def test_a_cancelled_photo_is_404(mk_log, get_file, scene, rows):
    log = mk_log(scene(), photos=2)
    fid = log["evidence_photos"][0]["file_id"]
    rows("UPDATE evidence_photo SET cancelled_at = now(), cancel_reason = 't' WHERE evidence_photo_id = %s", (fid,))
    assert get_file(fid).status_code == 404


def test_evidence_of_other_targets_is_not_served_unless_a_check_is_registered(
    mk_log, get_file, scene, rows, rf, storage
):
    """A photo row of a stock event (inventory_txn, WO-408) has another owner: with no check registered it fails closed;
    ``register_evidence_target_check`` is the public hook that WO-408 uses."""
    import secrets

    from app.modules.disaster import owner_check as oc
    from app.modules.disaster import register_evidence_target_check

    # WO-408 registers the stock owner check when the storage_disposal package loads (it creates those photos), so the
    # "nothing registered yet" starting point is set up here: take the registration out and put it back at the end
    # (the assertions below are unchanged).
    registered = oc._target_checks.pop("inventory_txn", None)
    try:
        txn = rf.insert("inventory_txn")
        key = f"2027/05/{secrets.token_hex(8)}.jpg"
        storage.write(key, image_bytes())
        photo = rf.insert("evidence_photo", inventory_txn_id=txn["inventory_txn_id"], file_url=key)
        assert get_file(str(photo["evidence_photo_id"])).status_code == 403
        seen: list = []

        def allow(conn, user_id, row) -> bool:
            seen.append(row["inventory_txn_id"])
            return True

        register_evidence_target_check("inventory_txn", allow)
        try:
            assert get_file(str(photo["evidence_photo_id"])).status_code == 200
            assert seen
            with pytest.raises(ValueError):
                register_evidence_target_check("inventory_txn", allow)  # one check per target
        finally:
            oc._target_checks.pop("inventory_txn", None)
        assert get_file(str(photo["evidence_photo_id"])).status_code == 403
    finally:
        oc._target_checks.pop("inventory_txn", None)
        if registered is not None:  # put the registration of WO-408 back
            oc._target_checks["inventory_txn"] = registered
