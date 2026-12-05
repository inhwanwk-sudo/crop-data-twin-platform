"""Crops: GET/POST/PATCH /crops, POST /crops/{id}/cancel (WO-101; FR-MASTER-01; API spec Core v1.26 section 1).

PATCH note: a PATCH is a partial update, so the template step "remove a required field" does not apply to it
(a body without a field leaves that column unchanged). Format/range violations are tested; see RESULT-WO-101.
"""
from __future__ import annotations

import pytest
from helpers import ALLOWED_MANAGE, ALLOWED_VIEW, API, detail_id, make_crop
from mc_tcmark import tcs


def _count(rows, table="crop_master"):
    return rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]


@tcs("TC-FR-MASTER-01-01-IT", "TC-FR-MASTER-09-01-IT")
@pytest.mark.parametrize("role", ALLOWED_VIEW)  # ADR-0166: reads need CODE_MASTER_VIEW
def test_get_crops_lists_seed(tc, client, hdr, role):
    r = client.get(f"{API}/crops", headers=hdr[role])
    assert r.status_code == 200, r.text
    codes = {c["crop_code"] for c in r.json()["items"]}
    assert {"RICE", "ONION", "GARLIC", "SWEETPOTATO", "PEPPER"} <= codes
    one = next(c for c in r.json()["items"] if c["crop_code"] == "RICE")
    assert one["category_detail_id"] and one["name"] == "벼" and one["cancelled_at"] is None
    assert client.get(f"{API}/crops/{one['crop_id']}", headers=hdr[role]).json()["crop_code"] == "RICE"


@tcs("TC-FR-MASTER-01-02-IT", "TC-FR-MASTER-09-02-IT")
@pytest.mark.parametrize("role", ALLOWED_MANAGE)
def test_post_crop_creates_row_and_audit(tc, client, hdr, rows, track, uniq, role):
    cat = detail_id(rows, "CROP_CATEGORY", "VEGETABLE")
    r = client.post(f"{API}/crops", json={"crop_code": uniq, "category_detail_id": cat, "name": "시험작물"},
                    headers=hdr[role])
    assert r.status_code == 201, r.text
    body = r.json()
    track("crop_master", "crop_id", body["crop_id"])
    assert body["crop_code"] == uniq and body["category_detail_id"] == cat and body["created_by"]
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s", (body["crop_id"],))
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["actor_role"] == role


@tcs("TC-FR-MASTER-01-03-IT", "TC-FR-MASTER-09-03-IT")
@pytest.mark.parametrize(
    "mutate",
    [
        ("del", "crop_code"), ("del", "category_detail_id"), ("del", "name"),
        ("set", "crop_code", ""), ("set", "category_detail_id", "not-a-uuid"), ("set", "name", ""),
        ("set", "crop_code", "RICE-X"),  # hyphen: ADR-0159, answered by the app before the DB CHECK
        ("set", "crop_code", "RICE"),  # duplicate
        ("set", "category_detail_id", "00000000-0000-4000-8000-000000000000"),  # no such detail
    ],
)
def test_post_crop_validation_400_and_no_change(tc, client, hdr, rows, uniq, mutate):
    body = {"crop_code": uniq, "category_detail_id": detail_id(rows, "CROP_CATEGORY", "GRAIN"), "name": "시험"}
    field = mutate[1]
    if mutate[0] == "del":
        body.pop(field)
    else:
        body[field] = mutate[2]
    n = _count(rows)
    r = client.post(f"{API}/crops", json=body, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert any(f["field"] == field for f in r.json()["field_errors"]), r.json()
    assert _count(rows) == n


def test_post_crop_category_must_be_a_crop_category_detail(client, hdr, rows):
    wrong = detail_id(rows, "UNIT_TYPE", "WEIGHT")  # a detail of another category group
    r = client.post(f"{API}/crops", json={"crop_code": "ZZ1", "category_detail_id": wrong, "name": "x"},
                    headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["field_errors"][0]["field"] == "category_detail_id"


@tcs("TC-FR-MASTER-01-04-IT", "TC-FR-MASTER-09-04-IT")
@pytest.mark.parametrize("role", ALLOWED_MANAGE)
def test_patch_crop_updates_and_audits(tc, client, hdr, rows, track, uniq, role):
    c = make_crop(client, hdr["SYS_ADMIN"], track, uniq, rows=rows)
    veg = detail_id(rows, "CROP_CATEGORY", "VEGETABLE")
    r = client.patch(f"{API}/crops/{c['crop_id']}", json={"name": "수정작물", "category_detail_id": veg,
                                                         "crop_code": uniq + "X"}, headers=hdr[role])
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "수정작물" and r.json()["category_detail_id"] == veg
    assert r.json()["crop_code"] == uniq + "X"  # unreferenced crop: the code may still be corrected
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (c["crop_id"],))
    assert len(a) == 1 and a[0]["before_value"]["name"] == "시험작물" and a[0]["after_value"]["name"] == "수정작물"
    assert client.patch(f"{API}/crops/{c['crop_id']}", json={}, headers=hdr[role]).status_code == 200  # no-op


@tcs("TC-FR-MASTER-01-05-IT", "TC-FR-MASTER-09-05-IT")
@pytest.mark.parametrize(
    "bad",
    [{"crop_code": ""}, {"category_detail_id": "not-a-uuid"}, {"name": ""}, {"name": None}, {"crop_code": None},
     {"crop_code": "A-B"}, {"crop_code": "RICE"}, {"is_active": False}, {"cancelled_at": "2026-01-01"}],
)
def test_patch_crop_validation_400_and_no_change(tc, client, hdr, rows, track, uniq, bad):
    c = make_crop(client, hdr["SYS_ADMIN"], track, uniq, rows=rows)
    before = rows("SELECT * FROM crop_master WHERE crop_id = %s", (c["crop_id"],))
    r = client.patch(f"{API}/crops/{c['crop_id']}", json=bad, headers=hdr["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert r.json()["field_errors"]
    assert rows("SELECT * FROM crop_master WHERE crop_id = %s", (c["crop_id"],)) == before


def test_crop_code_is_frozen_once_a_crop_cycle_uses_it(client, hdr, rows, rf, track, uniq):
    """crop_code is part of crop_cycle_id (ADR-0006/0050/0159): a referenced code cannot change (assumption A3)."""
    c = make_crop(client, hdr["SYS_ADMIN"], track, uniq, rows=rows)
    cyc = rf.insert("crop_cycle", crop_id=c["crop_id"])
    track("crop_cycle", "crop_cycle_id", cyc["crop_cycle_id"])
    r = client.patch(f"{API}/crops/{c['crop_id']}", json={"crop_code": uniq + "Z"}, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert client.patch(f"{API}/crops/{c['crop_id']}", json={"name": "이름만"}, headers=hdr["SYS_ADMIN"]).status_code == 200


@tcs("TC-FR-MASTER-01-15-IT")
@pytest.mark.parametrize("role", ALLOWED_MANAGE)
def test_cancel_crop_sets_columns(tc, client, hdr, rows, track, uniq, role):
    c = make_crop(client, hdr["SYS_ADMIN"], track, uniq, rows=rows)
    r = client.post(f"{API}/crops/{c['crop_id']}/cancel", json={"reason": "테스트 사유"}, headers=hdr[role])
    assert r.status_code == 200, r.text
    row = rows("SELECT * FROM crop_master WHERE crop_id = %s", (c["crop_id"],))[0]  # not deleted
    assert row["cancelled_at"] and row["cancelled_by"] and row["cancel_reason"] == "테스트 사유"


@tcs("TC-FR-MASTER-01-16-IT")
@pytest.mark.parametrize("bad", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}])
def test_cancel_crop_requires_reason(tc, client, hdr, rows, track, uniq, bad):
    c = make_crop(client, hdr["SYS_ADMIN"], track, uniq, rows=rows)
    r = client.post(f"{API}/crops/{c['crop_id']}/cancel", json=bad, headers=hdr["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert any(f["field"] == "reason" for f in r.json()["field_errors"])
    assert rows("SELECT cancelled_at FROM crop_master WHERE crop_id = %s", (c["crop_id"],))[0]["cancelled_at"] is None


@tcs("TC-FR-MASTER-01-17-IT")
def test_cancel_crop_twice_is_409_and_referenced_crop_is_409(tc, client, hdr, rows, rf, track, uniq):
    c = make_crop(client, hdr["SYS_ADMIN"], track, uniq, rows=rows)
    url = f"{API}/crops/{c['crop_id']}/cancel"
    assert client.post(url, json={"reason": "첫"}, headers=hdr["SYS_ADMIN"]).status_code == 200
    snap = rows("SELECT * FROM crop_master WHERE crop_id = %s", (c["crop_id"],))
    r = client.post(url, json={"reason": "둘"}, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert rows("SELECT * FROM crop_master WHERE crop_id = %s", (c["crop_id"],)) == snap
    # a crop used by a not-cancelled crop cycle cannot be cancelled (spec: 취소되지 않은 작형이 참조하면 409)
    d = make_crop(client, hdr["SYS_ADMIN"], track, uniq + "B", rows=rows)
    cyc = rf.insert("crop_cycle", crop_id=d["crop_id"])
    track("crop_cycle", "crop_cycle_id", cyc["crop_cycle_id"])
    r2 = client.post(f"{API}/crops/{d['crop_id']}/cancel", json={"reason": "사용 중"}, headers=hdr["SYS_ADMIN"])
    assert r2.status_code == 409 and r2.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert rows("SELECT cancelled_at FROM crop_master WHERE crop_id = %s", (d["crop_id"],))[0]["cancelled_at"] is None


@tcs("TC-FR-MASTER-01-18-IT")
def test_cancel_crop_audit_has_actor_role_reason_before_after(tc, client, hdr, rows, track, uniq):
    c = make_crop(client, hdr["SYS_ADMIN"], track, uniq, rows=rows)
    url = f"{API}/crops/{c['crop_id']}/cancel"
    assert client.post(url, json={}, headers=hdr["FARM_OWNER"]).status_code == 400
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'",
                (c["crop_id"],))[0]["n"] == 0
    assert client.post(url, json={"reason": "구조 개편"}, headers=hdr["FARM_OWNER"]).status_code == 200
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (c["crop_id"],))
    assert len(a) == 1 and a[0]["entity_type"] == "crop_master"
    assert a[0]["actor_role"] == "FARM_OWNER" and a[0]["reason"] == "구조 개편" and a[0]["performed_by"]
    assert a[0]["before_value"]["cancelled_at"] is None and a[0]["after_value"]["cancelled_at"]


@tcs("TC-FR-MASTER-01-19-IT", "TC-FR-MASTER-09-12-IT")
@pytest.mark.parametrize("role", ["NO_MEMBERSHIP_FO"])
def test_get_crops_denied_roles_403(tc, client, hdr, role):
    # ADR-0166 (supersedes the case text): GET needs CODE_MASTER_VIEW, so FM/SM/AM/CO are now ALLOWED to read
    # (case 01-19 original: denied FM, FW, SM, AM, CO -> qa correction requested, see RESULT-WO-101b).
    # ADR-0167 (DDL 23) also gives FIELD_WORKER CODE_MASTER_VIEW (case 01-19 lists FW as denied: qa correction).
    # Still denied: a role name without any membership.
    r = client.get(f"{API}/crops", headers=hdr[role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


@pytest.mark.parametrize("role", ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"])
def test_view_only_roles_read_but_cannot_write_crops(client, hdr, rows, role):
    assert client.get(f"{API}/crops", headers=hdr[role]).status_code == 200
    n = _count(rows)
    body = {"crop_code": "NOPE2", "category_detail_id": detail_id(rows, "CROP_CATEGORY", "GRAIN"), "name": "x"}
    assert client.post(f"{API}/crops", json=body, headers=hdr[role]).status_code == 403
    rice = client.get(f"{API}/crops", headers=hdr[role]).json()["items"][0]["crop_id"]
    assert client.patch(f"{API}/crops/{rice}", json={"name": "x"}, headers=hdr[role]).status_code == 403
    assert client.post(f"{API}/crops/{rice}/cancel", json={"reason": "x"}, headers=hdr[role]).status_code == 403
    assert _count(rows) == n


def test_anonymous_gets_401(client):
    r = client.get(f"{API}/crops")
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"


@tcs("TC-FR-MASTER-01-22-IT")
def test_sys_admin_registers_edits_and_retires_a_crop(tc, client, hdr, rows, track, uniq):
    h = hdr["SYS_ADMIN"]  # no farm membership: global resource (PD-27)
    cat = detail_id(rows, "CROP_CATEGORY", "GRAIN")
    r1 = client.post(f"{API}/crops", json={"crop_code": uniq, "category_detail_id": cat, "name": "벼 시험"}, headers=h)
    assert r1.status_code == 201
    cid = r1.json()["crop_id"]
    track("crop_master", "crop_id", cid)
    assert client.patch(f"{API}/crops/{cid}", json={"name": "벼 시험(수정)"}, headers=h).status_code == 200
    assert client.post(f"{API}/crops/{cid}/cancel", json={"reason": "비활성화"}, headers=h).status_code == 200
    selectable = {c["crop_id"] for c in client.get(f"{API}/crops?selectable=true", headers=h).json()["items"]}
    assert cid not in selectable and selectable  # gone from the new-input list ...
    everything = {c["crop_id"]: c for c in client.get(f"{API}/crops", headers=h).json()["items"]}
    assert everything[cid]["cancelled_at"] and everything[cid]["name"] == "벼 시험(수정)"  # ... history keeps it
    assert client.get(f"{API}/crops/{cid}", headers=h).status_code == 200
    assert client.patch(f"{API}/crops/{cid}", json={"name": "다시"}, headers=h).status_code == 409  # retired


@tcs("TC-FR-MASTER-01-24-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "FARM_MANAGER"])
def test_non_admin_roles_cannot_create_crops(tc, client, hdr, rows, role):
    n = _count(rows)
    body = {"crop_code": "NOPE", "category_detail_id": detail_id(rows, "CROP_CATEGORY", "GRAIN"), "name": "x"}
    r = client.post(f"{API}/crops", json=body, headers=hdr[role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _count(rows) == n
