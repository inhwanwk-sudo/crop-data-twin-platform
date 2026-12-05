"""Photos of growth observations and their delivery (WO-401; FR-GROW-01: ADR-0084, 0087, 0150, 0157 section 2, 0177 #1).

``observation_photo`` is shared with the pest logs (WO-402): the growth check is registered through the public hook of
the pest module (``register_observation_target_check``), never through ``files.register_file_owner_check`` directly.
"""
from __future__ import annotations

import pytest
from growth_tcmark import (
    NO_VIEW_ROLES,
    NO_WRITE_ROLES,
    VIEW_ROLES,
    WRITE_ROLES,
    distinct_image,
    field_errors,
    tc,
)


def _photos(rows, oid) -> list[dict]:
    return rows("SELECT * FROM observation_photo WHERE growth_observation_id = %s AND cancelled_at IS NULL "
                "ORDER BY created_at", (oid,))


@tc("TC-FR-GROW-01-08-IT")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_add_photo_stores_row_file_and_audit(tc, mk_obs, add_photo, scene, rows, storage, role):
    obs = mk_obs(scene(), role=role)
    r = add_photo(obs["observation_id"], role=role, channel="PC", description="출수 상태")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["file_id"] and body["upload_channel"] == "PC" and body["description"] == "출수 상태"
    assert body["growth_observation_id"] == obs["observation_id"]
    assert "file_url" not in body and "key" not in body  # the relative storage key never leaves
    (saved,) = _photos(rows, obs["observation_id"])
    assert str(saved["photo_id"]) == body["file_id"] and saved["upload_channel"] == "PC"
    assert saved["pest_log_id"] is None and saved["description"] == "출수 상태" and storage.read(saved["file_url"])
    a = rows("SELECT * FROM audit_log WHERE entity_type = 'observation_photo' AND entity_id = %s", (body["file_id"],))
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["actor_role"] == role


@tc("TC-FR-GROW-01-09-IT")
@pytest.mark.parametrize(
    "mutate",
    [("del", "file"), ("del", "description"), ("del", "channel"), ("set", "description", ""),
     ("set", "description", "   "), ("set", "channel", ""), ("set", "channel", "WEB"), ("set", "channel", "pc"),
     ("set", "file", b"")],
)
def test_add_photo_validation_400_and_no_change(tc, mk_obs, add_photo, scene, rows, mutate):
    obs = mk_obs(scene())
    if mutate[0] == "del":
        kwargs = {"file": False} if mutate[1] == "file" else {mutate[1]: None}
    elif mutate[1] == "file":
        kwargs = {"data": mutate[2]}
    else:
        kwargs = {mutate[1]: mutate[2]}
    n_audit = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = add_photo(obs["observation_id"], **kwargs)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert mutate[1] in field_errors(r), r.json()
    assert not _photos(rows, obs["observation_id"])
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n_audit


def test_add_photo_checks_the_file_itself(mk_obs, add_photo, scene, rows):
    oid = mk_obs(scene())["observation_id"]
    assert add_photo(oid, data=b"just text", filename="a.jpg").status_code == 415  # decided from the bytes
    assert add_photo(oid, data=b"\xff\xd8\xff" + b"0" * (10 * 1024 * 1024 + 10)).status_code == 413
    assert not _photos(rows, oid)


@pytest.mark.trace("FR-GROW-01")
def test_total_of_five_and_the_sixth_is_409(mk_obs, add_photo, scene, rows):
    oid = mk_obs(scene())["observation_id"]
    for i in range(5):
        assert add_photo(oid, data=distinct_image(i + 1)).status_code == 201
    sixth = add_photo(oid)
    assert sixth.status_code == 409, sixth.text
    assert any(fe["code"] == "PHOTO_LIMIT" for fe in sixth.json()["field_errors"])
    assert len(_photos(rows, oid)) == 5


@pytest.mark.trace("FR-GROW-01")
def test_pc_channel_takes_at_most_three_photos(mk_obs, add_photo, scene, rows):
    oid = mk_obs(scene())["observation_id"]
    for i in range(3):
        assert add_photo(oid, channel="PC", data=distinct_image(i + 11)).status_code == 201
    fourth = add_photo(oid, channel="PC")
    assert fourth.status_code == 409 and any(fe["code"] == "PC_PHOTO_LIMIT" for fe in fourth.json()["field_errors"])
    assert add_photo(oid, channel="MOBILE").status_code == 201
    assert add_photo(oid, channel="MOBILE", data=distinct_image(31)).status_code == 201
    assert len(_photos(rows, oid)) == 5


@pytest.mark.trace("FR-GROW-01")
def test_cancelled_photos_do_not_count_toward_the_limit(mk_obs, add_photo, scene, rows):
    oid = mk_obs(scene())["observation_id"]
    for i in range(5):
        add_photo(oid, data=distinct_image(i + 40))
    rows("UPDATE observation_photo SET cancelled_at = now(), cancel_reason = 't' WHERE photo_id = "
         "(SELECT photo_id FROM observation_photo WHERE growth_observation_id = %s LIMIT 1)", (oid,))
    assert add_photo(oid, data=distinct_image(50)).status_code == 201


@pytest.mark.trace("FR-GROW-01")
def test_add_photo_to_cancelled_observation_or_closed_month(mk_obs, add_photo, cancel_g, scene, lock_month):
    cycle = scene()
    done, live = mk_obs(cycle), mk_obs(cycle)
    assert cancel_g(done["observation_id"], {"reason": "오기록"}).status_code == 200
    r = add_photo(done["observation_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    lock_month("2027-05")
    assert add_photo(live["observation_id"]).json()["error_code"] == "CLOSED_PERIOD"
    assert add_photo(done["observation_id"]).json()["error_code"] == "CLOSED_PERIOD"  # close check first


@pytest.mark.trace("FR-GROW-01")
def test_add_photo_scope_and_field_worker_own_record(mk_obs, add_photo, scene, world):
    cycle = scene()
    own = mk_obs(cycle, role="FIELD_WORKER")["observation_id"]
    other = mk_obs(cycle, role="FARM_OWNER")["observation_id"]
    for role in NO_WRITE_ROLES:
        assert add_photo(own, role=role).status_code == 403
    for h in (world["h_b"], world["h_lonely"], world["h_fw2"], world["h_fw_b"]):
        assert add_photo(own, headers=h).status_code == 403
    assert add_photo(own, farm_query=str(world["fid_b"])).status_code == 403
    assert add_photo(other, role="FIELD_WORKER").status_code == 403  # a worker adds only to a record they wrote
    assert add_photo(own, role="FIELD_WORKER").status_code == 201
    assert add_photo(other, role="FARM_MANAGER").status_code == 201
    assert add_photo("not-a-uuid").status_code == 404
    assert add_photo("00000000-0000-4000-8000-000000000000").status_code == 403


# ---- Idempotency-Key (ADR-0177 #1 applied to the Extended photos) ----------------------------------------------------

@pytest.mark.trace("FR-GROW-01")
def test_same_key_resend_replays_the_first_response_without_a_new_file(mk_obs, add_photo, scene, rows, world):
    oid = mk_obs(scene())["observation_id"]
    h = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "gr-photo-key-0001"}
    first, again = add_photo(oid, headers=h), add_photo(oid, headers=h)
    assert first.status_code == 201 and again.status_code == 201
    assert again.json()["file_id"] == first.json()["file_id"] and len(_photos(rows, oid)) == 1
    other = add_photo(oid, headers=h, data=distinct_image(77))  # same key, another file
    assert other.status_code == 409 and other.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    h2 = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "gr-photo-key-0002"}
    assert add_photo(oid, headers=h2, data=distinct_image(78)).status_code == 201
    assert add_photo(oid).status_code == 201  # no header: the plain behaviour
    assert len(_photos(rows, oid)) == 3


@pytest.mark.trace("FR-GROW-01")
def test_a_failed_upload_leaves_the_key_free(mk_obs, add_photo, scene, world):
    oid = mk_obs(scene())["observation_id"]
    h = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "gr-photo-key-0003"}
    assert add_photo(oid, headers=h, channel="WEB").status_code == 400
    assert add_photo(oid, headers=h, channel="MOBILE").status_code == 201
    assert add_photo(oid, headers={**h, "Idempotency-Key": "k" * 200}).status_code == 400


# ---- GET /files/{file_id} -----------------------------------------------------------------------------------------

@tc("TC-FR-GROW-01-01-IT")
@pytest.mark.parametrize("role", VIEW_ROLES)
def test_get_file_serves_the_image_to_roles_with_view_permission(tc, mk_obs, add_photo, get_file, scene, role):
    oid = mk_obs(scene())["observation_id"]
    fid = add_photo(oid).json()["file_id"]
    r = get_file(fid, role=role)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "image/jpeg" and r.content[:3] == b"\xff\xd8\xff"
    assert r.headers["cache-control"] == "private, no-store"


@tc("TC-FR-GROW-01-10-IT")
@pytest.mark.parametrize("role", NO_VIEW_ROLES)
def test_get_file_denied_for_roles_without_the_view_permission(tc, mk_obs, add_photo, get_file, scene, role):
    fid = add_photo(mk_obs(scene())["observation_id"]).json()["file_id"]
    r = get_file(fid, role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


@tc("TC-FR-GROW-01-10-IT")
def test_get_file_denied_outside_the_account_or_the_assignment(tc, mk_obs, add_photo, get_file, scene, world):
    fid = add_photo(mk_obs(scene())["observation_id"]).json()["file_id"]
    for h in (world["h_b"], world["h_lonely"], world["h_fw_b"], world["h_fw2"]):
        assert get_file(fid, headers=h).status_code == 403
    assert get_file("00000000-0000-4000-8000-000000000000").status_code == 404


@pytest.mark.trace("FR-GROW-01")
def test_get_file_keeps_serving_photos_of_a_cancelled_observation_and_404s_a_cancelled_photo(
    mk_obs, add_photo, cancel_g, get_file, scene, rows
):
    oid = mk_obs(scene())["observation_id"]
    f1 = add_photo(oid).json()["file_id"]
    f2 = add_photo(oid, data=distinct_image(5)).json()["file_id"]
    rows("UPDATE observation_photo SET cancelled_at = now(), cancel_reason = 't' WHERE photo_id = %s", (f2,))
    assert get_file(f2).status_code == 404
    assert cancel_g(oid, {"reason": "오기록"}).status_code == 200
    assert get_file(f1).status_code == 200  # the record stays for good (ADR-0019)


@pytest.mark.trace("FR-GROW-01")
def test_the_growth_check_is_registered_through_the_pest_hook(get_file):
    from app.modules.pest import owner_check as pest_oc

    get_file("00000000-0000-4000-8000-000000000000")  # re-registers
    assert "growth_observation" in pest_oc._target_checks
