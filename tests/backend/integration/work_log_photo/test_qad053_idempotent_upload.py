"""Photo upload idempotency (WO-230; QA-D-053; ADR-0177 decision 1, ADR-0157; FR-WORK-10, ADR-0018/0085).

``POST /work-logs/{id}/photos`` takes an optional ``Idempotency-Key`` header. Same user + same key + same path + same
content: the first response is replayed (same ``file_id``), no new row and no new file. Same key + other content:
409 IDEMPOTENCY_CONFLICT. No header: the behaviour of WO-210 is unchanged. A new key is a new photo (the 5-per-log limit
protects against double effects). Errors are not stored, so the same key may be resent after the request is fixed.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from photo_tcmark import API, image_bytes

# @trace FR-WORK-10


@pytest.fixture()
def send(client, world):
    """send(log_id, role='FIELD_WORKER', key=None, data=None, channel='MOBILE', headers=None) -> response."""

    def _s(log_id, role: str = "FIELD_WORKER", key: str | None = None, data: bytes | None = None,
           channel: str = "MOBILE", headers: dict | None = None, ctype: str = "image/jpeg"):
        h = dict(headers if headers is not None else world["h"][role])
        if key is not None:
            h["Idempotency-Key"] = key
        return client.post(
            f"{API}/{log_id}/photos", data={"channel": channel},
            files={"file": ("a.jpg", image_bytes() if data is None else data, ctype)}, headers=h,
        )

    return _s


def _photos(rows, log_id) -> list[dict]:
    return rows("SELECT * FROM work_log_photo WHERE work_log_id = %s ORDER BY created_at", (log_id,))


def _file_count(storage) -> int:
    return sum(len(f) for _r, _d, f in os.walk(storage.root))


def test_QAD053_same_key_resend_replays_the_first_response_and_stores_one_photo(mk_log, send, rows, storage):
    lid = mk_log()["work_log_id"]
    before_files = _file_count(storage)
    first = send(lid, key="k-same-1")
    second = send(lid, key="k-same-1")
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert second.json() == first.json()  # the same file_id, the first response unchanged
    assert len(_photos(rows, lid)) == 1
    assert _file_count(storage) == before_files + 1  # no second (orphan) file
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='work_log_photo' AND entity_id=%s",
                (_photos(rows, lid)[0]["photo_id"],))[0]["n"] == 1


def test_QAD053_same_key_with_another_file_is_409_idempotency_conflict(mk_log, send, rows, storage):
    lid = mk_log()["work_log_id"]
    assert send(lid, key="k-diff-1").status_code == 201
    files_after_first = _file_count(storage)
    r = send(lid, key="k-diff-1", data=image_bytes(color=(200, 10, 10), size=(20, 20)))
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT", r.text
    assert len(_photos(rows, lid)) == 1 and _file_count(storage) == files_after_first


def test_QAD053_same_key_with_another_channel_is_409(mk_log, send, rows):
    lid = mk_log()["work_log_id"]
    assert send(lid, role="FARM_OWNER", key="k-chan-1", channel="MOBILE").status_code == 201
    r = send(lid, role="FARM_OWNER", key="k-chan-1", channel="PC")
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT", r.text
    assert len(_photos(rows, lid)) == 1


def test_QAD053_a_new_key_is_a_new_photo_and_the_limit_still_holds(mk_log, send, rows):
    """A response lost + the client minting a NEW key is not detectable: it is a new photo (contract). The 5-per-log
    limit is what stops runaway duplicates: the sixth is 409 PHOTO_LIMIT."""
    lid = mk_log()["work_log_id"]
    codes = [send(lid, key=f"k-new-{i}").status_code for i in range(6)]
    assert codes == [201, 201, 201, 201, 201, 409], codes
    assert len(_photos(rows, lid)) == 5
    r = send(lid, key="k-new-0")  # the replay of an old key is still the first answer, even on a full log
    assert r.status_code == 201 and len(_photos(rows, lid)) == 5


def test_QAD053_without_the_header_every_call_is_a_new_photo(mk_log, send, rows):
    lid = mk_log()["work_log_id"]
    assert send(lid).status_code == 201 and send(lid).status_code == 201
    assert len(_photos(rows, lid)) == 2


@pytest.mark.parametrize("key", ["", "   ", "x" * 129])
def test_QAD053_blank_or_too_long_key_is_400_and_stores_nothing(mk_log, send, rows, key):
    lid = mk_log()["work_log_id"]
    r = send(lid, key=key)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert any(fe["field"] == "Idempotency-Key" for fe in r.json()["field_errors"])
    assert _photos(rows, lid) == []


def test_QAD053_key_is_scoped_by_user_and_by_work_log(mk_log, send, rows):
    a, b = mk_log(), mk_log()
    assert send(a["work_log_id"], role="FARM_OWNER", key="k-scope").status_code == 201
    assert send(a["work_log_id"], role="FARM_MANAGER", key="k-scope").status_code == 201  # another user
    assert send(b["work_log_id"], role="FARM_OWNER", key="k-scope").status_code == 201  # another path
    assert len(_photos(rows, a["work_log_id"])) == 2 and len(_photos(rows, b["work_log_id"])) == 1


def test_QAD053_a_failed_request_is_not_stored_so_the_same_key_can_be_fixed_and_resent(mk_log, send, rows):
    lid = mk_log()["work_log_id"]
    bad = send(lid, key="k-fix", data=b"not an image at all")
    assert bad.status_code in (400, 415), bad.text
    good = send(lid, key="k-fix")
    assert good.status_code == 201, good.text
    assert len(_photos(rows, lid)) == 1


def test_QAD053_refusals_keep_working_with_a_key(mk_log, send, rows, world):
    own = mk_log(author_role="FIELD_WORKER")
    other = mk_log(author_role="FARM_MANAGER")
    r = send(other["work_log_id"], role="FIELD_WORKER", key="k-deny")
    assert r.status_code == 403 and _photos(rows, other["work_log_id"]) == []
    cancelled = mk_log(cancelled=True)
    r = send(cancelled["work_log_id"], key="k-canc")
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _photos(rows, cancelled["work_log_id"]) == []
    # a refusal is not stored: after the (impossible) retry on the own log the same key works
    assert send(own["work_log_id"], key="k-deny").status_code == 201


def test_QAD053_replay_after_a_valid_first_call_is_not_a_second_effect_when_the_photo_was_cancelled(
        mk_log, send, rows, client, world):
    """The first response is replayed as is (it names the cancelled photo); no new photo appears."""
    lid = mk_log()["work_log_id"]
    first = send(lid, key="k-after-cancel")
    pid = first.json()["file_id"]
    c = client.post(f"{API}/{lid}/photos/{pid}/cancel", json={"reason": "오입력"}, headers=world["h"]["FIELD_WORKER"])
    assert c.status_code == 200, c.text
    again = send(lid, key="k-after-cancel")
    assert again.status_code == 201 and again.json()["file_id"] == pid
    assert len(_photos(rows, lid)) == 1


@pytest.mark.parametrize("round_no", [1, 2, 3])
def test_QAD053_parallel_resends_of_one_key_store_exactly_one_photo(round_no, mk_log, send, rows, storage):
    lid = mk_log()["work_log_id"]
    before_files = _file_count(storage)
    key = f"k-race-{round_no}"
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _i: send(lid, key=key), range(4)))
    codes = [r.status_code for r in results]
    assert 201 in codes and set(codes) <= {201, 409}, codes
    for r in results:
        if r.status_code == 409:
            assert r.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    ids = {r.json()["file_id"] for r in results if r.status_code == 201}
    assert len(ids) == 1
    assert len(_photos(rows, lid)) == 1 and _file_count(storage) == before_files + 1


def test_QAD053_channel_and_size_limits_still_hold_with_a_key(mk_log, send, rows):
    lid = mk_log(author_role="FARM_OWNER")["work_log_id"]
    codes = [send(lid, role="FARM_OWNER", key=f"k-pc-{i}", channel="PC").status_code for i in range(4)]
    assert codes == [201, 201, 201, 409], codes
    big = image_bytes(size=(16, 16)) + b"\0" * (10 * 1024 * 1024 + 1)
    r = send(lid, role="FARM_OWNER", key="k-big", data=big)
    assert r.status_code in (400, 413, 415), r.text
    assert len(_photos(rows, lid)) == 3
