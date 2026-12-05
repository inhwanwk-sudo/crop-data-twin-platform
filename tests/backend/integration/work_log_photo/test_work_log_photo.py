"""Work-log photo API (WO-210; FR-WORK-10; ADR-0084/0087/0149/0150/0157 section 2/0163 section 3).

Cases: TC-FR-WORK-10-01..11 and 15..17 (IT). Decisions taken where the case text and the approved API spec differ are
listed in RESULT-WO-210 section 5 (gif/11MB statuses, description required, who may cancel).
"""
from __future__ import annotations

import io

from photo_tcmark import (
    API,
    FILES,
    NOBODY,
    UPLOAD_ROLES,
    VIEW_ROLES,
    fake_gps_exif,
    field_errors,
    image_bytes,
    tc,
)
from PIL import Image


def _photos(rows, log_id) -> list[dict]:
    return rows("SELECT * FROM work_log_photo WHERE work_log_id = %s ORDER BY created_at", (log_id,))


def _count(rows, log_id) -> int:
    return len(_photos(rows, log_id))


def _close_month(rf, world, ym="2027-05"):
    return rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE", period_year_month=ym)


# ---- upload -----------------------------------------------------------------------------------------------------

# @trace FR-WORK-10
@tc("TC-FR-WORK-10-03-IT", "TC-FR-WORK-10-15-IT")
def test_roles_with_create_permission_upload_201(tc, mk_log, upload, rows, storage):
    for role in UPLOAD_ROLES:
        log = mk_log(author_role=role)  # own log for the field worker; managers may use any log of the account
        r = upload(log["work_log_id"], role=role, channel="PC" if role != "FIELD_WORKER" else "MOBILE")
        assert r.status_code == 201, (role, r.text)
        j = r.json()
        assert j["file_id"] and j["upload_channel"] in ("MOBILE", "PC") and j["description"] == "논둑"
        assert "file_url" not in j and "photo_id" not in j
        (db,) = _photos(rows, log["work_log_id"])
        assert str(db["photo_id"]) == j["file_id"] and db["upload_channel"] == j["upload_channel"]
        key = db["file_url"]
        assert not key.startswith("/") and ":" not in key and ".." not in key  # relative key only (ADR-0084)
        assert storage.exists(key)
        assert db["cancelled_at"] is None and str(db["created_by"]) == str(db["user_id"])


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-03-IT")
def test_manager_can_add_to_a_workers_log_but_a_field_worker_cannot(tc, mk_log, upload, rows, world):
    log = mk_log(author_role="FIELD_WORKER")
    assert upload(log["work_log_id"], role="FARM_MANAGER", channel="PC").status_code == 201
    other = mk_log(author_role="FARM_MANAGER")  # a manager's log: the field worker is assigned but is not the author
    r = upload(other["work_log_id"], role="FIELD_WORKER")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _count(rows, other["work_log_id"]) == 0
    r = upload(log["work_log_id"], headers=world["h_fw2"])  # a second field worker on the same cycle
    assert r.status_code == 403 and _count(rows, log["work_log_id"]) == 1


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-04-IT")
def test_missing_or_blank_fields_are_400_and_nothing_is_stored(tc, mk_log, upload, rows, storage):
    log = mk_log()
    lid = log["work_log_id"]
    r = upload(lid, role="FIELD_WORKER", file=False)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED" and "file" in field_errors(r), r.text
    r = upload(lid, role="FIELD_WORKER", channel=None)
    assert r.status_code == 400 and "channel" in field_errors(r), r.text
    r = upload(lid, role="FIELD_WORKER", channel="")
    assert r.status_code == 400 and "channel" in field_errors(r), r.text
    r = upload(lid, role="FIELD_WORKER", channel="TABLET")
    assert r.status_code == 400 and "channel" in field_errors(r), r.text
    r = upload(lid, role="FIELD_WORKER", data=b"")  # empty file
    assert r.status_code == 400 and "file" in field_errors(r), r.text
    r = upload(lid, role="FIELD_WORKER", description="")  # blank description is not a value
    assert r.status_code == 400 and "description" in field_errors(r), r.text
    r = upload(lid, role="FIELD_WORKER", description="x" * 501)
    assert r.status_code == 400 and "description" in field_errors(r), r.text
    assert _count(rows, lid) == 0


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-04-IT")
def test_description_is_optional_per_the_api_spec(tc, mk_log, upload, rows):
    """The case text lists description among the fields to remove one by one; API spec Core v1.26 section 5 does not
    mark it required (only file and channel). Written to the spec, reported in RESULT-WO-210 section 5."""
    log = mk_log()
    r = upload(log["work_log_id"], role="FIELD_WORKER", description=None)
    assert r.status_code == 201 and r.json()["description"] is None, r.text


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-04-IT")
def test_bad_path_ids_and_unknown_log(tc, upload, world):
    assert upload("not-a-uuid").status_code == 404
    r = upload(NOBODY)
    assert r.status_code == 403  # unknown id = the same 403 as another account's id (QA-D-036)


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-05-IT")
def test_closed_month_and_closed_season_are_409_on_upload(tc, mk_log, upload, rows, rf, world):
    log = mk_log(log_date=__import__("datetime").date(2027, 5, 31))
    cp = _close_month(rf, world)
    r = upload(log["work_log_id"], role="FIELD_WORKER")
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"], r.text
    assert _count(rows, log["work_log_id"]) == 0
    rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s", (cp["close_period_id"],))
    assert upload(log["work_log_id"], role="FIELD_WORKER").status_code == 201  # reopened
    other = mk_log()
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=other["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    r = upload(other["work_log_id"], role="FIELD_WORKER")
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-03-IT")
def test_cancelled_log_takes_no_photo(tc, mk_log, upload, rows):
    log = mk_log(cancelled=True)
    r = upload(log["work_log_id"], role="FIELD_WORKER")
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _count(rows, log["work_log_id"]) == 0


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-15-IT")
def test_five_photos_then_sixth_is_409_and_formats_and_sizes(tc, mk_log, upload, rows, storage):
    log = mk_log()
    lid = log["work_log_id"]
    formats = [("JPEG", "image/jpeg"), ("PNG", "image/png"), ("HEIF", "image/heic"), ("JPEG", "image/jpeg"),
               ("PNG", "image/png")]
    for fmt, ctype in formats:
        r = upload(lid, role="FIELD_WORKER", data=image_bytes(fmt), ctype=ctype)
        assert r.status_code == 201, (fmt, r.text)
    stored = _photos(rows, lid)
    assert len(stored) == 5
    assert [p["file_url"].rsplit(".", 1)[-1] for p in stored] == ["jpg", "png", "jpg", "jpg", "png"]  # HEIC -> JPEG
    r = upload(lid, role="FIELD_WORKER")
    assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", r.text
    assert "PHOTO_LIMIT" in {fe["code"] for fe in r.json()["field_errors"]}
    assert _count(rows, lid) == 5
    # format / size errors keep the statuses of the approved API spec (415 / 413), also when the log is full
    r = upload(lid, role="FIELD_WORKER", data=image_bytes("GIF"), filename="a.gif", ctype="image/gif")
    assert r.status_code == 415, r.text
    r = upload(lid, role="FIELD_WORKER", data=b"\x00" * (10 * 1024 * 1024 + 1))
    assert r.status_code == 413, r.text
    assert _count(rows, lid) == 5


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-15-IT")
def test_declared_type_is_not_trusted_and_metadata_is_dropped(tc, mk_log, upload, rows, storage):
    log = mk_log()
    lid = log["work_log_id"]
    pdf = b"%PDF-1.4\n" + b"0" * 64
    assert upload(lid, role="FIELD_WORKER", data=pdf, filename="x.jpg", ctype="image/jpeg").status_code == 415
    r = upload(lid, role="FIELD_WORKER", data=image_bytes("JPEG", exif=fake_gps_exif()))
    assert r.status_code == 201, r.text
    (db,) = _photos(rows, lid)
    with Image.open(io.BytesIO(storage.read(db["file_url"]))) as im:
        assert 0x8825 not in im.getexif()  # no GPS


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-03-IT")
def test_pc_channel_limit_is_three_and_total_is_five(tc, mk_log, upload, rows, mk_photo):
    log = mk_log()
    lid = log["work_log_id"]
    for _ in range(3):
        assert upload(lid, role="FARM_MANAGER", channel="PC").status_code == 201
    r = upload(lid, role="FARM_MANAGER", channel="PC")
    assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", r.text
    assert "PC_PHOTO_LIMIT" in {fe["code"] for fe in r.json()["field_errors"]}
    assert _count(rows, lid) == 3
    assert upload(lid, role="FIELD_WORKER", channel="MOBILE").status_code == 201  # mobile still takes the 4th
    assert upload(lid, role="FIELD_WORKER", channel="MOBILE").status_code == 201  # and the 5th (total 5)
    r = upload(lid, role="FIELD_WORKER", channel="MOBILE")
    assert r.status_code == 409 and "PHOTO_LIMIT" in {fe["code"] for fe in r.json()["field_errors"]}
    assert _count(rows, lid) == 5


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-15-IT")
def test_cancelled_photos_do_not_count_toward_either_limit(tc, mk_log, upload, rows, mk_photo):
    log = mk_log()
    lid = log["work_log_id"]
    for _ in range(3):
        mk_photo(log, channel="PC", cancelled=True)
    for _ in range(2):
        mk_photo(log, channel="MOBILE", cancelled=True)
    for _ in range(3):
        assert upload(lid, role="FARM_OWNER", channel="PC").status_code == 201
    assert upload(lid, role="FARM_OWNER", channel="PC").status_code == 409
    assert _count(rows, lid) == 5 + 3


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-03-IT")
def test_farm_query_of_another_account_is_403(tc, mk_log, upload, world):
    log = mk_log()
    r = upload(log["work_log_id"], role="FARM_OWNER", farm_query=str(world["fid_b"]))
    assert r.status_code == 403, r.text
    assert upload(log["work_log_id"], role="FARM_OWNER", farm_query=str(world["fid"])).status_code == 201


# ---- list -------------------------------------------------------------------------------------------------------

# @trace FR-WORK-10
@tc("TC-FR-WORK-10-02-IT")
def test_list_excludes_cancelled_and_hides_the_storage_key(tc, mk_log, mk_photo, client, world):
    log = mk_log()
    live = mk_photo(log, channel="PC", creator_role="FARM_MANAGER")
    mk_photo(log, cancelled=True)
    for role in VIEW_ROLES:
        r = client.get(f"{API}/{log['work_log_id']}/photos", headers=world["h"][role])
        assert r.status_code == 200, (role, r.text)
        items = r.json()["items"]
        assert [i["file_id"] for i in items] == [str(live["photo_id"])]
        item = items[0]
        assert {"file_id", "description", "upload_channel", "created_at", "created_by"} <= set(item)
        assert item["upload_channel"] == "PC" and item["created_by"] == str(world["users"]["FARM_MANAGER"]["app_user_id"])
        assert "file_url" not in item and live["file_url"] not in r.text


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-02-IT")
def test_list_is_scoped(tc, mk_log, mk_photo, client, world):
    log = mk_log(assign_fw2=False)
    mk_photo(log)
    p = f"{API}/{log['work_log_id']}/photos"
    assert client.get(p, headers=world["h_fw2"]).status_code == 403  # not assigned to the cycle
    assert client.get(p, headers=world["h_b"]).status_code == 403  # another account
    assert client.get(p, headers=world["h_lonely"]).status_code == 403
    assert client.get(p).status_code == 401
    assert client.get(p, headers=world["h"]["SALES_MANAGER"]).status_code == 403  # no WORK_LOG_VIEW
    assert client.get(f"{API}/{NOBODY}/photos", headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(f"{API}/zzz/photos", headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert client.get(p, params={"farm_business_id": str(world["fid_b"])}, headers=world["h"]["FARM_OWNER"]
                      ).status_code == 403


# ---- cancel -----------------------------------------------------------------------------------------------------

# @trace FR-WORK-10
@tc("TC-FR-WORK-10-06-IT", "TC-FR-WORK-10-16-IT")
def test_cancel_sets_columns_keeps_row_and_leaves_the_list(tc, mk_log, mk_photo, client, world, rows):
    for role in UPLOAD_ROLES:
        log = mk_log(author_role=role)
        photo = mk_photo(log, creator_role=role)
        r = client.post(f"{API}/{log['work_log_id']}/photos/{photo['photo_id']}/cancel", json={"reason": "잘못 찍음"},
                        headers=world["h"][role])
        assert r.status_code == 200, (role, r.text)
        assert r.json()["file_id"] == str(photo["photo_id"]) and r.json()["cancelled_at"] is not None
        assert "file_url" not in r.json()
        (db,) = _photos(rows, log["work_log_id"])  # not deleted
        assert db["cancelled_at"] is not None and db["cancel_reason"] == "잘못 찍음"
        assert str(db["cancelled_by"]) == str(world["users"][role]["app_user_id"])
        lst = client.get(f"{API}/{log['work_log_id']}/photos", headers=world["h"][role])
        assert lst.json()["items"] == []


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-16-IT")
def test_cancel_by_someone_else_is_403(tc, mk_log, mk_photo, client, world, rows):
    log = mk_log(author_role="FIELD_WORKER")
    photo = mk_photo(log, creator_role="FIELD_WORKER")
    url = f"{API}/{log['work_log_id']}/photos/{photo['photo_id']}/cancel"
    r = client.post(url, json={"reason": "x"}, headers=world["h_fw2"])  # another field worker of the same cycle
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert client.post(url, json={"reason": "x"}, headers=world["h_b"]).status_code == 403
    assert client.post(url, json={"reason": "x"}, headers=world["h"]["CONSULTANT"]).status_code == 403
    assert _photos(rows, log["work_log_id"])[0]["cancelled_at"] is None


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-16-IT")
def test_manager_cancels_a_photo_the_manager_added(tc, mk_log, mk_photo, client, world, rows):
    log = mk_log(author_role="FIELD_WORKER")
    mine = mk_photo(log, channel="PC", creator_role="FARM_MANAGER")
    theirs = mk_photo(log, creator_role="FIELD_WORKER")
    base = f"{API}/{log['work_log_id']}/photos"
    assert client.post(f"{base}/{mine['photo_id']}/cancel", json={"reason": "x"},
                       headers=world["h"]["FARM_MANAGER"]).status_code == 200
    r = client.post(f"{base}/{theirs['photo_id']}/cancel", json={"reason": "x"}, headers=world["h"]["FARM_MANAGER"])
    assert r.status_code == 403, r.text  # the spec says own work only (assumption in RESULT section 5)


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-07-IT", "TC-FR-WORK-10-16-IT")
def test_cancel_without_reason_is_400(tc, mk_log, mk_photo, client, world, rows):
    log = mk_log()
    photo = mk_photo(log, creator_role="FIELD_WORKER")
    url = f"{API}/{log['work_log_id']}/photos/{photo['photo_id']}/cancel"
    h = world["h"]["FIELD_WORKER"]
    for body in ({}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5}):
        r = client.post(url, json=body, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (body, r.text)
        assert "reason" in field_errors(r)
    assert _photos(rows, log["work_log_id"])[0]["cancelled_at"] is None
    assert rows("SELECT 1 FROM audit_log WHERE entity_type='work_log_photo' AND entity_id=%s",
                (photo["photo_id"],)) == []


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-08-IT", "TC-FR-WORK-10-16-IT")
def test_cancel_in_a_closed_month_is_409(tc, mk_log, mk_photo, client, world, rows, rf):
    log = mk_log(log_date=__import__("datetime").date(2027, 5, 31))
    photo = mk_photo(log, creator_role="FIELD_WORKER")
    cp = _close_month(rf, world)
    url = f"{API}/{log['work_log_id']}/photos/{photo['photo_id']}/cancel"
    r = client.post(url, json={"reason": "x"}, headers=world["h"]["FIELD_WORKER"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"], r.text
    assert _photos(rows, log["work_log_id"])[0]["cancelled_at"] is None
    rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s", (cp["close_period_id"],))
    assert client.post(url, json={"reason": "x"}, headers=world["h"]["FIELD_WORKER"]).status_code == 200


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-09-IT")
def test_second_cancel_is_409_invalid_state_and_unchanged(tc, mk_log, mk_photo, client, world, rows):
    log = mk_log()
    photo = mk_photo(log, creator_role="FIELD_WORKER")
    url = f"{API}/{log['work_log_id']}/photos/{photo['photo_id']}/cancel"
    h = world["h"]["FIELD_WORKER"]
    assert client.post(url, json={"reason": "first"}, headers=h).status_code == 200
    r = client.post(url, json={"reason": "second"}, headers=h)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _photos(rows, log["work_log_id"])[0]["cancel_reason"] == "first"
    assert len(rows("SELECT 1 FROM audit_log WHERE entity_type='work_log_photo' AND entity_id=%s",
                    (photo["photo_id"],))) == 1


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-10-IT")
def test_cancel_writes_one_audit_row_with_before_and_after(tc, mk_log, mk_photo, client, world, rows):
    log = mk_log()
    photo = mk_photo(log, creator_role="FIELD_WORKER")
    url = f"{API}/{log['work_log_id']}/photos/{photo['photo_id']}/cancel"
    assert client.post(url, json={}, headers=world["h"]["FIELD_WORKER"]).status_code == 400
    assert client.post(url, json={"reason": "초점 흐림"}, headers=world["h"]["FIELD_WORKER"]).status_code == 200
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='work_log_photo' AND entity_id=%s", (photo["photo_id"],))
    assert a["action_type"] == "CANCEL" and a["reason"] == "초점 흐림" and a["actor_role"] == "FIELD_WORKER"
    assert str(a["performed_by"]) == str(world["users"]["FIELD_WORKER"]["app_user_id"])
    assert a["before_value"]["cancelled_at"] is None and a["after_value"]["cancelled_at"] is not None


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-06-IT")
def test_cancel_path_mismatches_are_404_or_403(tc, mk_log, mk_photo, client, world, rows):
    a, b = mk_log(), mk_log()
    pb = mk_photo(b, creator_role="FIELD_WORKER")
    h = world["h"]["FIELD_WORKER"]
    r = client.post(f"{API}/{a['work_log_id']}/photos/{pb['photo_id']}/cancel", json={"reason": "x"}, headers=h)
    assert r.status_code == 404, r.text  # the photo belongs to another log
    r = client.post(f"{API}/{a['work_log_id']}/photos/{NOBODY}/cancel", json={"reason": "x"}, headers=h)
    assert r.status_code == 404
    r = client.post(f"{API}/{a['work_log_id']}/photos/not-a-uuid/cancel", json={"reason": "x"}, headers=h)
    assert r.status_code == 404
    assert _photos(rows, b["work_log_id"])[0]["cancelled_at"] is None


# ---- GET /files/{file_id} ---------------------------------------------------------------------------------------

# @trace FR-WORK-10
@tc("TC-FR-WORK-10-01-IT", "TC-FR-WORK-10-17-IT")
def test_file_is_served_to_roles_that_may_view_the_log(tc, mk_log, mk_photo, client, world, storage):
    log = mk_log()
    photo = mk_photo(log)
    for role in VIEW_ROLES:
        r = client.get(f"{FILES}/{photo['photo_id']}", headers=world["h"][role])
        assert r.status_code == 200, (role, r.text)
        assert r.headers["content-type"] == "image/jpeg" and r.content == storage.read(photo["file_url"])
        assert r.headers["cache-control"] == "private, no-store" and photo["file_url"] not in str(r.headers)


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-11-IT", "TC-FR-WORK-10-17-IT")
def test_file_is_403_without_permission_or_scope(tc, mk_log, mk_photo, client, world):
    log = mk_log(assign_fw2=False)
    photo = mk_photo(log)
    url = f"{FILES}/{photo['photo_id']}"
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "SYS_ADMIN"):  # no WORK_LOG_VIEW in the seed
        r = client.get(url, headers=world["h"][role])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    for h in (world["h_b"], world["h_fw2"], world["h_lonely"]):  # other account / not assigned / no membership
        assert client.get(url, headers=h).status_code == 403
    assert client.get(url).status_code == 401
    assert client.get(f"{FILES}/{NOBODY}", headers=world["h"]["FARM_OWNER"]).status_code == 404


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-17-IT")
def test_cancelled_photo_is_404_before_the_permission_check(tc, mk_log, mk_photo, client, world):
    log = mk_log()
    photo = mk_photo(log, cancelled=True)
    url = f"{FILES}/{photo['photo_id']}"
    assert client.get(url, headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert client.get(url, headers=world["h_b"]).status_code == 404  # no permission info for a stranger either


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-17-IT")
def test_uploaded_then_cancelled_photo_is_no_longer_served(tc, mk_log, upload, client, world):
    log = mk_log()
    j = upload(log["work_log_id"], role="FIELD_WORKER").json()
    assert client.get(f"{FILES}/{j['file_id']}", headers=world["h"]["FIELD_WORKER"]).status_code == 200
    url = f"{API}/{log['work_log_id']}/photos/{j['file_id']}/cancel"
    assert client.post(url, json={"reason": "x"}, headers=world["h"]["FIELD_WORKER"]).status_code == 200
    assert client.get(f"{FILES}/{j['file_id']}", headers=world["h"]["FIELD_WORKER"]).status_code == 404


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-17-IT")
def test_registered_at_app_start_and_fail_closed_without_the_check(tc, app, mk_log, mk_photo, client, world):
    from app.core import files

    assert "work_log_photo" in files._checks  # registered by importing the module, no manual call
    log = mk_log()
    photo = mk_photo(log)
    url = f"{FILES}/{photo['photo_id']}"
    assert client.get(url, headers=world["h"]["FARM_OWNER"]).status_code == 200
    files.clear_file_owner_checks()  # the owner check is missing: the file must not be served
    assert client.get(url, headers=world["h"]["FARM_OWNER"]).status_code == 403


# @trace FR-WORK-10
@tc("TC-FR-WORK-10-17-IT")
def test_no_static_path_to_the_volume(tc, client, world, mk_log, mk_photo):
    photo = mk_photo(mk_log())
    for p in ("/uploads/" + photo["file_url"], "/static/" + photo["file_url"], "/api/v1/uploads/" + photo["file_url"],
              "/files/" + photo["file_url"]):
        assert client.get(p, headers=world["h"]["FARM_OWNER"]).status_code == 404
