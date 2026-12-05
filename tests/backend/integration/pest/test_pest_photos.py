"""Photos of pest logs and their delivery (FR-PEST-01; ADR-0056, ADR-0084, ADR-0087, ADR-0150, ADR-0157 section 2,
ADR-0177 section 1 applied to the Extended photo API).

``observation_photo.photo_id`` is the ``file_id`` of the API (ADR-0157). The relative storage key never leaves the server.

@trace FR-PEST-01
"""
from __future__ import annotations

import pytest
from pest_tcmark import (
    DENIED_VIEW,
    DENIED_WRITE,
    NOBODY,
    VIEW_ROLES,
    WRITE_ROLES,
    distinct_image,
    field_errors,
    tc,
)


def _photos(rows, log_id) -> list[dict]:
    return rows("SELECT * FROM observation_photo WHERE pest_log_id = %s AND cancelled_at IS NULL ORDER BY created_at",
                (log_id,))


# @trace FR-PEST-01
@tc("TC-FR-PEST-01-07-IT")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_add_photo_stores_row_file_and_audit(tc, mk_log, add_photo, scene, rows, storage, role, world):
    log = mk_log(scene(), role=role)
    r = add_photo(log["pest_log_id"], role=role, channel="PC", description="잎집 병반")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["file_id"] and body["upload_channel"] == "PC" and body["pest_log_id"] == log["pest_log_id"]
    assert body["description"] == "잎집 병반"
    assert "file_url" not in body and "key" not in body  # the relative storage key never leaves
    (saved,) = _photos(rows, log["pest_log_id"])
    assert str(saved["photo_id"]) == body["file_id"]  # file_id = the photo row's primary key (ADR-0157)
    assert saved["upload_channel"] == "PC" and saved["growth_observation_id"] is None
    assert saved["description"] == "잎집 병반" and str(saved["created_by"]) == str(world["users"][role]["app_user_id"])
    assert storage.read(saved["file_url"])  # the cleaned image is on the volume
    audit = rows("SELECT * FROM audit_log WHERE entity_type = 'observation_photo' AND entity_id = %s", (body["file_id"],))
    assert len(audit) == 1 and audit[0]["action_type"] == "CREATE" and audit[0]["actor_role"] == role


# @trace FR-PEST-01
@tc("TC-FR-PEST-01-08-IT")
@pytest.mark.parametrize(
    "mutate",
    [("del", "file"), ("del", "description"), ("del", "channel"), ("set", "description", ""),
     ("set", "description", "   "), ("set", "channel", ""), ("set", "channel", "WEB"), ("set", "channel", "pc"),
     ("set", "file", b"")],
)
def test_add_photo_validation_400_and_no_change(tc, mk_log, add_photo, scene, rows, mutate):
    log = mk_log(scene())
    if mutate[0] == "del":
        kwargs = {"file": False} if mutate[1] == "file" else {mutate[1]: None}
    elif mutate[1] == "file":
        kwargs = {"data": mutate[2]}
    else:
        kwargs = {mutate[1]: mutate[2]}
    n_audit = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = add_photo(log["pest_log_id"], **kwargs)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert mutate[1] in field_errors(r), r.json()
    assert _photos(rows, log["pest_log_id"]) == []
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n_audit


def test_add_photo_checks_the_file_itself(mk_log, add_photo, scene, rows):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    assert add_photo(pid, data=b"just text", filename="a.jpg").status_code == 415  # decided from the bytes
    assert add_photo(pid, data=b"\xff\xd8\xff" + b"0" * (10 * 1024 * 1024 + 10)).status_code == 413
    assert _photos(rows, pid) == []


def test_total_of_five_and_the_sixth_is_409(mk_log, add_photo, scene, rows):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    for i in range(5):
        assert add_photo(pid, data=distinct_image(i + 1)).status_code == 201
    sixth = add_photo(pid)
    assert sixth.status_code == 409, sixth.text
    assert any(fe["code"] == "PHOTO_LIMIT" for fe in sixth.json()["field_errors"])
    assert len(_photos(rows, pid)) == 5


def test_pc_channel_takes_at_most_three_photos(mk_log, add_photo, scene, rows):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    for i in range(3):
        assert add_photo(pid, channel="PC", data=distinct_image(i + 11)).status_code == 201
    fourth = add_photo(pid, channel="PC")
    assert fourth.status_code == 409 and any(fe["code"] == "PC_PHOTO_LIMIT" for fe in fourth.json()["field_errors"])
    assert add_photo(pid, channel="MOBILE", data=distinct_image(21)).status_code == 201
    assert add_photo(pid, channel="MOBILE", data=distinct_image(22)).status_code == 201
    assert len(_photos(rows, pid)) == 5
    assert add_photo(pid, channel="MOBILE").status_code == 409  # the total limit also holds for the phone


def test_a_cancelled_photo_does_not_count_for_the_limit(mk_log, add_photo, scene, rows):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    ids = [add_photo(pid, data=distinct_image(i + 31)).json()["file_id"] for i in range(5)]
    rows("UPDATE observation_photo SET cancelled_at = now(), cancel_reason = 't' WHERE photo_id = %s", (ids[0],))
    assert add_photo(pid, data=distinct_image(40)).status_code == 201
    assert len(_photos(rows, pid)) == 5


def test_add_photo_to_cancelled_log_or_closed_month(mk_log, add_photo, cancel_p, scene, lock_month, rows):
    cycle = scene()
    done = mk_log(cycle)
    log = mk_log(cycle)
    assert cancel_p(done["pest_log_id"], {"reason": "오기록"}).status_code == 200
    r = add_photo(done["pest_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    lock_month("2027-05")
    closed = add_photo(log["pest_log_id"])
    assert closed.status_code == 409 and closed.json()["error_code"] == "CLOSED_PERIOD"
    assert add_photo(done["pest_log_id"]).json()["error_code"] == "CLOSED_PERIOD"  # the lock is judged first
    assert _photos(rows, log["pest_log_id"]) == []


def test_add_photo_scope(mk_log, add_photo, scene, world):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    for role in DENIED_WRITE:
        assert add_photo(pid, role=role).status_code == 403, role
    assert add_photo(pid, headers=world["h_b"]).status_code == 403
    assert add_photo(pid, headers=world["h_lonely"]).status_code == 403
    assert add_photo(pid, headers=world["h_fw2"]).status_code == 403
    assert add_photo(pid, farm_query=str(world["fid_b"])).status_code == 403
    assert add_photo("not-a-uuid").status_code == 404
    assert add_photo(NOBODY).status_code == 403


# ---- Idempotency-Key on the photo upload (ADR-0177 #1 applied to the Extended photos) -------------------------------

def test_same_key_resend_replays_the_first_response_without_a_new_file(mk_log, add_photo, scene, rows, world):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    h = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "pest-photo-key-0001"}
    first = add_photo(pid, headers=h)
    again = add_photo(pid, headers=h)
    assert first.status_code == 201 and again.status_code == 201
    assert again.json()["file_id"] == first.json()["file_id"]
    assert len(_photos(rows, pid)) == 1
    other = add_photo(pid, headers=h, data=distinct_image(77))  # same key, another file
    assert other.status_code == 409 and other.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    h2 = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "pest-photo-key-0002"}
    assert add_photo(pid, headers=h2, data=distinct_image(78)).status_code == 201  # a new key is a new upload
    assert add_photo(pid, data=distinct_image(79)).status_code == 201  # no header: the plain behaviour
    assert len(_photos(rows, pid)) == 3


def test_a_failed_upload_leaves_the_key_free_and_a_long_key_is_400(mk_log, add_photo, scene, world, rows):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    h = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "pest-photo-key-0003"}
    assert add_photo(pid, headers=h, channel="WEB").status_code == 400
    assert add_photo(pid, headers=h, channel="MOBILE").status_code == 201
    assert add_photo(pid, headers={**h, "Idempotency-Key": "k" * 200}).status_code == 400
    assert len(_photos(rows, pid)) == 1


# ---- detail with photos and GET /files/{file_id} -----------------------------------------------------------------------------

def test_detail_lists_photos_with_channel_description_and_no_storage_key(mk_log, add_photo, get_p, scene):
    log = mk_log(scene())
    add_photo(log["pest_log_id"], channel="MOBILE", description="첫 사진")
    add_photo(log["pest_log_id"], channel="PC", description="둘째 사진", data=distinct_image(3))
    d = get_p(f"/{log['pest_log_id']}")
    assert d.status_code == 200
    photos = d.json()["photos"]
    assert [p["upload_channel"] for p in photos] == ["MOBILE", "PC"]
    assert [p["description"] for p in photos] == ["첫 사진", "둘째 사진"]
    assert all(p["file_id"] and "file_url" not in p for p in photos)
    assert d.json()["photo_count"] == 2


@tc("TC-FR-PEST-01-07-IT")
@pytest.mark.parametrize("role", VIEW_ROLES)
def test_get_file_serves_the_image_to_roles_with_view_permission(tc, mk_log, add_photo, get_file, scene, role):
    log = mk_log(scene())
    file_id = add_photo(log["pest_log_id"]).json()["file_id"]
    r = get_file(file_id, role=role)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "image/jpeg" and r.content[:3] == b"\xff\xd8\xff"
    assert r.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("role", DENIED_VIEW)
def test_get_file_denied_for_roles_without_the_view_permission(role, mk_log, add_photo, get_file, scene):
    log = mk_log(scene())
    r = get_file(add_photo(log["pest_log_id"]).json()["file_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


def test_get_file_denied_outside_the_account_or_the_assignment(mk_log, add_photo, get_file, scene, world):
    log = mk_log(scene())
    fid = add_photo(log["pest_log_id"]).json()["file_id"]
    assert get_file(fid, headers=world["h_b"]).status_code == 403
    assert get_file(fid, headers=world["h_lonely"]).status_code == 403
    assert get_file(fid, headers=world["h_fw_b"]).status_code == 403
    assert get_file(fid, headers=world["h_fw2"]).status_code == 403  # field worker of the farm, not assigned
    assert get_file(NOBODY).status_code == 404


def test_get_file_keeps_serving_the_photos_of_a_cancelled_log_and_404_for_a_cancelled_photo(
    mk_log, add_photo, cancel_p, get_file, scene, rows
):
    log = mk_log(scene())
    a = add_photo(log["pest_log_id"]).json()["file_id"]
    b = add_photo(log["pest_log_id"], data=distinct_image(5)).json()["file_id"]
    assert cancel_p(log["pest_log_id"], {"reason": "오기록"}).status_code == 200
    assert get_file(a).status_code == 200  # the record stays for good (ADR-0019), so does its evidence
    rows("UPDATE observation_photo SET cancelled_at = now(), cancel_reason = 't' WHERE photo_id = %s", (b,))
    assert get_file(b).status_code == 404


def test_photos_of_a_growth_observation_are_served_only_through_a_registered_target_check(
    get_file, rows, rf, storage
):
    """``observation_photo`` serves two parents (growth observation = WO-401, pest log = this module); ``core.files``
    allows one check per table, so this module's check dispatches on the row. With no growth check registered a growth
    photo is not served (fail closed); ``register_observation_target_check`` is the public hook for WO-401."""
    import secrets

    from app.modules.pest import owner_check as oc
    from app.modules.pest import register_observation_target_check
    from pest_tcmark import image_bytes

    # the growth package registers its own check at application start (one check per target): step it aside for this
    # test and put it back at the end
    growth_check = oc._target_checks.pop("growth_observation", None)
    obs = rf.insert("growth_observation")
    key = f"2027/05/{secrets.token_hex(8)}.jpg"
    storage.write(key, image_bytes())
    photo = rf.insert("observation_photo", growth_observation_id=obs["observation_id"], file_url=key)
    assert get_file(str(photo["photo_id"])).status_code == 403
    seen: list = []

    def allow(conn, user_id, row) -> bool:
        seen.append(row["growth_observation_id"])
        return True

    register_observation_target_check("growth_observation", allow)
    try:
        assert get_file(str(photo["photo_id"])).status_code == 200
        assert seen
        with pytest.raises(ValueError):
            register_observation_target_check("growth_observation", allow)  # one check per target
        with pytest.raises(ValueError):
            register_observation_target_check("pest_log", allow)  # not a foreign target
    finally:
        oc._target_checks.pop("growth_observation", None)
    assert get_file(str(photo["photo_id"])).status_code == 403
    if growth_check is not None:
        oc._target_checks["growth_observation"] = growth_check
