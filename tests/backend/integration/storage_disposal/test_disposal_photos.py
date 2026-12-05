"""Evidence photos added to a disposal: ``POST /inventory-txns/{id}/evidence-photos`` and the delivery through
``GET /files/{file_id}`` (FR-STORE-04; ADR-0084, ADR-0104, ADR-0106, ADR-0150, ADR-0157 section 2, ADR-0177 section 1
applied to the Extended photo API, ADR-0178 section 1).

``evidence_photo.description`` exists only from DDL 29 (ADR-0181 #3, not on the live DB before Gate 5), so the description
is validated and kept in the audit row, like the disaster photos.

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


@pytest.fixture()
def disposal_of(scene, mk_lot, mk_disposal):
    """disposal_of(role='FIELD_WORKER', photos=1, qty=100) -> (cycle, lot, disposal) with one live photo."""

    def _d(role: str = "FIELD_WORKER", photos: int = 1, qty: int = 100):
        cycle = scene()
        lot = mk_lot(cycle, 1000)
        return cycle, lot, mk_disposal(lot, qty, role=role, photos=photos)

    return _d


# ---- TC-FR-STORE-04-04 happy path ----------------------------------------------------------------------------------

@tc("TC-FR-STORE-04-04-IT")
@pytest.mark.parametrize("role", CREATE_ROLES)
def test_add_evidence_photo_stores_row_file_and_audit(tc, role, disposal_of, add_photo, photo_rows, storage, rows):
    _, _, d = disposal_of(role=role)  # a worker adds to the disposal he registered himself
    r = add_photo(d["inventory_txn_id"], role=role, channel="PC", description="폐기 전 사진")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["file_id"] and body["upload_channel"] == "PC" and body["inventory_txn_id"] == d["inventory_txn_id"]
    assert "file_url" not in body and "key" not in body  # the relative storage key never leaves
    saved = photo_rows(d["inventory_txn_id"])
    assert len(saved) == 2 and str(saved[1]["evidence_photo_id"]) == body["file_id"]  # file_id = photo primary key
    assert saved[1]["upload_channel"] == "PC" and saved[1]["disaster_log_id"] is None
    assert storage.read(saved[1]["file_url"])
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type = 'evidence_photo' AND entity_id = %s", (body["file_id"],))
    assert a["action_type"] == "CREATE" and a["actor_role"] == role and a["after_value"]["description"] == "폐기 전 사진"


@tc("TC-FR-STORE-04-04-IT")
def test_a_field_worker_adds_only_to_the_disposal_he_wrote(tc, disposal_of, add_photo, photo_rows):
    _, _, by_owner = disposal_of(role="FARM_OWNER")
    r = add_photo(by_owner["inventory_txn_id"], role="FIELD_WORKER")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert len(photo_rows(by_owner["inventory_txn_id"])) == 1
    assert add_photo(by_owner["inventory_txn_id"], role="FARM_MANAGER").status_code == 201  # a manager adds to any


@tc("TC-FR-STORE-04-04-IT")
def test_add_photo_scope(tc, disposal_of, add_photo, world):
    _, _, d = disposal_of()
    tid = d["inventory_txn_id"]
    for role in NO_CREATE_ROLES:
        assert add_photo(tid, role=role).status_code == 403, role
    assert add_photo(tid, headers=world["h_b"]).status_code == 403
    assert add_photo(tid, headers=world["h_lonely"]).status_code == 403
    assert add_photo(tid, headers=world["h_fw2"]).status_code == 403  # a worker without an assignment
    assert add_photo(tid, farm_query=str(world["fid_b"])).status_code == 403
    assert add_photo("not-a-uuid").status_code == 404
    assert add_photo(NOBODY).status_code == 403


# ---- TC-FR-STORE-04-05 validation ----------------------------------------------------------------------------------

@tc("TC-FR-STORE-04-05-IT")
@pytest.mark.parametrize(
    "mutate",
    [("del", "file"), ("del", "description"), ("del", "channel"), ("set", "description", ""),
     ("set", "description", "   "), ("set", "description", "x" * 501), ("set", "channel", ""), ("set", "channel", "WEB"),
     ("set", "channel", "pc"), ("set", "file", b"")],
)
def test_add_evidence_photo_validation_400_and_no_change(tc, mutate, disposal_of, add_photo, photo_rows, rows):
    _, _, d = disposal_of()
    kwargs: dict = {}
    if mutate[0] == "del":
        kwargs = {"file": False} if mutate[1] == "file" else {mutate[1]: None}
    elif mutate[1] == "file":
        kwargs = {"data": mutate[2]}
    else:
        kwargs = {mutate[1]: mutate[2]}
    n_audit = _n(rows, "audit_log")
    r = add_photo(d["inventory_txn_id"], **kwargs)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert mutate[1] in field_errors(r), r.json()
    assert len(photo_rows(d["inventory_txn_id"])) == 1 and _n(rows, "audit_log") == n_audit


def test_add_evidence_photo_checks_the_file_itself(disposal_of, add_photo, photo_rows):
    _, _, d = disposal_of()
    tid = d["inventory_txn_id"]
    assert add_photo(tid, data=b"just text", filename="a.jpg").status_code == 415  # decided from the bytes, not the name
    assert add_photo(tid, data=b"\xff\xd8\xff" + b"0" * (10 * 1024 * 1024 + 10)).status_code == 413
    assert len(photo_rows(tid)) == 1


# ---- TC-FR-STORE-04-06 closed period -------------------------------------------------------------------------------

@tc("TC-FR-STORE-04-06-IT")
def test_closed_month_is_409_closed_period_and_nothing_is_added(
    tc, disposal_of, add_photo, lock_month, photo_rows, decide
):
    _, _, d = disposal_of()
    _, _, decided = disposal_of()
    assert decide(decided["inventory_txn_id"], "reject", body={"reason": "x"}).status_code == 200
    lock_month("2027-05")  # the month of txn_date 2027-05-11
    r = add_photo(d["inventory_txn_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert len(photo_rows(d["inventory_txn_id"])) == 1
    # the close check comes before the state check
    assert add_photo(decided["inventory_txn_id"]).json()["error_code"] == "CLOSED_PERIOD"


@tc("TC-FR-STORE-04-06-IT")
def test_closed_season_is_409_closed_period(tc, disposal_of, add_photo, lock_season, photo_rows):
    cycle, _, d = disposal_of()
    lock_season(cycle)
    r = add_photo(d["inventory_txn_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert len(photo_rows(d["inventory_txn_id"])) == 1


# ---- states and limits ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_a_decided_disposal_takes_no_more_photos(action, body, disposal_of, add_photo, decide, photo_rows):
    _, _, d = disposal_of()
    assert decide(d["inventory_txn_id"], action, body=body).status_code == 200
    r = add_photo(d["inventory_txn_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert len(photo_rows(d["inventory_txn_id"])) == 1


def test_only_a_disposal_takes_evidence_photos(scene, mk_lot, txn_rows, add_photo):
    lot = mk_lot(scene(), 100)
    (inbound,) = txn_rows(lot["storage_lot_id"])  # the INBOUND event of the lot
    r = add_photo(inbound["inventory_txn_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"


def test_total_of_five_and_the_sixth_is_409(disposal_of, add_photo, photo_rows):
    _, _, d = disposal_of(photos=2)
    tid = d["inventory_txn_id"]
    for i in range(3):
        assert add_photo(tid, data=distinct_image(i + 1)).status_code == 201
    assert len(photo_rows(tid)) == 5
    sixth = add_photo(tid)
    assert sixth.status_code == 409, sixth.text
    assert "PHOTO_LIMIT" in field_codes(sixth)
    assert len(photo_rows(tid)) == 5


def test_pc_channel_takes_at_most_three_photos(disposal_of, add_photo, photo_rows):
    _, _, d = disposal_of(photos=1)
    tid = d["inventory_txn_id"]
    for i in range(3):
        assert add_photo(tid, channel="PC", data=distinct_image(i + 11)).status_code == 201
    fourth_pc = add_photo(tid, channel="PC")
    assert fourth_pc.status_code == 409 and "PC_PHOTO_LIMIT" in field_codes(fourth_pc)
    assert add_photo(tid, channel="MOBILE").status_code == 201  # the 5th photo, from a phone
    assert len(photo_rows(tid)) == 5


def test_a_cancelled_photo_does_not_count_against_the_limit(disposal_of, add_photo, photo_rows, rows):
    _, _, d = disposal_of(photos=5)
    tid = d["inventory_txn_id"]
    assert add_photo(tid).status_code == 409
    first = photo_rows(tid)[0]["evidence_photo_id"]
    rows("UPDATE evidence_photo SET cancelled_at = now(), cancel_reason = 't' WHERE evidence_photo_id = %s", (str(first),))
    assert add_photo(tid).status_code == 201
    assert len(photo_rows(tid)) == 5


def test_parallel_uploads_never_pass_the_total_limit(disposal_of, client, world, photo_rows):
    from concurrent.futures import ThreadPoolExecutor

    from sd_tcmark import TXNS, image_bytes

    _, _, d = disposal_of(photos=4)  # one slot left
    tid = d["inventory_txn_id"]

    def go(i):
        return client.post(
            f"{TXNS}/{tid}/evidence-photos", data={"channel": "MOBILE", "description": "d"},
            files={"file": ("a.jpg", image_bytes(color=(i, 5, 5)), "image/jpeg")}, headers=world["h"]["FARM_OWNER"],
        ).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = sorted(pool.map(go, range(4)))
    assert codes == [201, 409, 409, 409]
    assert len(photo_rows(tid)) == 5


# ---- Idempotency-Key on the photo upload (ADR-0177 #1 applied to the Extended photos) -------------------------------

def test_same_key_resend_replays_the_first_response_without_a_new_file(disposal_of, add_photo, photo_rows, world):
    _, _, d = disposal_of()
    tid = d["inventory_txn_id"]
    h = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "sd-photo-key-0001"}
    first = add_photo(tid, headers=h)
    again = add_photo(tid, headers=h)
    assert first.status_code == 201 and again.status_code == 201
    assert again.json()["file_id"] == first.json()["file_id"]
    assert len(photo_rows(tid)) == 2  # the registration photo + exactly one more
    other = add_photo(tid, headers=h, data=distinct_image(77))  # same key, another file
    assert other.status_code == 409 and other.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    h2 = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "sd-photo-key-0002"}
    assert add_photo(tid, headers=h2, data=distinct_image(78)).status_code == 201  # a new key is a new upload
    assert add_photo(tid).status_code == 201  # no header: the plain behaviour
    assert len(photo_rows(tid)) == 4


def test_a_failed_upload_leaves_the_key_free(disposal_of, add_photo, world):
    _, _, d = disposal_of()
    h = {**world["h"]["FARM_OWNER"], "Idempotency-Key": "sd-photo-key-0003"}
    assert add_photo(d["inventory_txn_id"], headers=h, channel="WEB").status_code == 400
    assert add_photo(d["inventory_txn_id"], headers=h, channel="MOBILE").status_code == 201
    too_long = add_photo(d["inventory_txn_id"], headers={**h, "Idempotency-Key": "k" * 200})
    assert too_long.status_code == 400


# ---- GET /files/{file_id}: the stock owner check (WO-407 hook, registered by this module) --------------------------

@tc("TC-FR-STORE-04-04-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "CONSULTANT"])
def test_the_photo_is_served_to_the_viewers_of_the_lot(tc, role, disposal_of, get_file):
    _, _, d = disposal_of()
    r = get_file(d["evidence_photos"][0]["file_id"], role=role)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "image/jpeg" and r.content[:3] == b"\xff\xd8\xff"


@tc("TC-FR-STORE-04-04-IT")
def test_the_photo_is_not_served_to_others(tc, disposal_of, get_file, world):
    _, _, d = disposal_of()
    fid = d["evidence_photos"][0]["file_id"]
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "SYS_ADMIN"):
        assert get_file(fid, role=role).status_code == 403, role
    for headers in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert get_file(fid, headers=headers).status_code == 403


def test_a_cancelled_photo_is_404(disposal_of, get_file, rows):
    _, _, d = disposal_of(photos=2)
    fid = d["evidence_photos"][0]["file_id"]
    rows("UPDATE evidence_photo SET cancelled_at = now(), cancel_reason = 't' WHERE evidence_photo_id = %s", (fid,))
    assert get_file(fid).status_code == 404
