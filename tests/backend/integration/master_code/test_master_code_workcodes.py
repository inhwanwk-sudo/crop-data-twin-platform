"""Standard work codes: GET/POST/PATCH /work-codes (WO-101; FR-MASTER-01, ADR-0047; API spec Core v1.26 section 1)."""
from __future__ import annotations

import pytest
from helpers import ALLOWED_MANAGE, ALLOWED_VIEW, API, DENIED_MANAGE, detail_id
from mc_tcmark import tcs


def _body(rows, uniq):
    return {
        "work_code": "RICE-" + uniq,  # hyphens are allowed in work codes (only crop_code/cultivation_type forbid them)
        "work_area_detail_id": detail_id(rows, "WORK_AREA", "WATER"),
        "growth_stage_detail_id": detail_id(rows, "GROWTH_STAGE", "RICE-STAGE-SEED"),
        "work_name": "시험 작업",
    }


def _make(client, h, rows, track, uniq, **over):
    r = client.post(f"{API}/work-codes", json={**_body(rows, uniq), **over}, headers=h)
    assert r.status_code == 201, r.text
    track("work_code", "work_code_id", r.json()["work_code_id"])
    return r.json()


def _n(rows):
    return rows("SELECT count(*) AS n FROM work_code")[0]["n"]


@tcs("TC-FR-MASTER-01-06-IT")
@pytest.mark.parametrize("role", ALLOWED_VIEW)  # ADR-0166: reads need CODE_MASTER_VIEW
def test_get_work_codes_lists_the_28_seed_codes(tc, client, hdr, role):
    r = client.get(f"{API}/work-codes", headers=hdr[role])
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert len(items) == 28 and all(i["work_code"] and i["work_name"] for i in items)
    one = client.get(f"{API}/work-codes/{items[0]['work_code_id']}", headers=hdr[role])
    assert one.status_code == 200 and one.json()["work_code"] == items[0]["work_code"]


@tcs("TC-FR-MASTER-01-07-IT")
@pytest.mark.parametrize("role", ALLOWED_MANAGE)
def test_post_work_code(tc, client, hdr, rows, track, uniq, role):
    b = _body(rows, uniq)
    r = client.post(f"{API}/work-codes", json=b, headers=hdr[role])
    assert r.status_code == 201, r.text
    track("work_code", "work_code_id", r.json()["work_code_id"])
    assert r.json()["work_code"] == b["work_code"] and r.json()["is_active"] is True
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s", (r.json()["work_code_id"],))
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["actor_role"] == role


@tcs("TC-FR-MASTER-01-08-IT")
@pytest.mark.parametrize(
    "mutate",
    [
        ("del", "work_code"), ("del", "work_area_detail_id"), ("del", "growth_stage_detail_id"), ("del", "work_name"),
        ("set", "work_code", ""), ("set", "work_area_detail_id", "not-a-uuid"),
        ("set", "growth_stage_detail_id", "not-a-uuid"), ("set", "work_name", ""),
        ("set", "work_code", "RICE-PLAN-001"),  # duplicate of a seed code
        ("set", "work_area_detail_id", "00000000-0000-4000-8000-000000000000"),
    ],
)
def test_post_work_code_validation_400_and_no_change(tc, client, hdr, rows, uniq, mutate):
    body = _body(rows, uniq)
    field = mutate[1]
    if mutate[0] == "del":
        body.pop(field)
    else:
        body[field] = mutate[2]
    n = _n(rows)
    r = client.post(f"{API}/work-codes", json=body, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert any(f["field"] == field for f in r.json()["field_errors"])
    assert _n(rows) == n


def test_post_work_code_details_must_belong_to_the_right_category(client, hdr, rows, uniq):
    b = _body(rows, uniq)
    b["work_area_detail_id"] = detail_id(rows, "GROWTH_STAGE", "RICE-STAGE-SEED")  # a stage is not a work area
    r = client.post(f"{API}/work-codes", json=b, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["field_errors"][0]["field"] == "work_area_detail_id"
    b = _body(rows, uniq)
    b["growth_stage_detail_id"] = detail_id(rows, "WORK_AREA", "WATER")
    r = client.post(f"{API}/work-codes", json=b, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["field_errors"][0]["field"] == "growth_stage_detail_id"


@tcs("TC-FR-MASTER-01-09-IT")
@pytest.mark.parametrize("role", ALLOWED_MANAGE)
def test_patch_work_code(tc, client, hdr, rows, track, uniq, role):
    w = _make(client, hdr["SYS_ADMIN"], rows, track, uniq)
    stage = detail_id(rows, "GROWTH_STAGE", "RICE-STAGE-FIELD")
    r = client.patch(f"{API}/work-codes/{w['work_code_id']}",
                     json={"work_name": "수정 작업", "growth_stage_detail_id": stage, "work_code": "RICE-" + uniq + "X"},
                     headers=hdr[role])
    assert r.status_code == 200, r.text
    assert r.json()["work_name"] == "수정 작업" and r.json()["growth_stage_detail_id"] == stage
    assert r.json()["work_code"] == "RICE-" + uniq + "X"  # unreferenced: correctable
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (w["work_code_id"],))
    assert len(a) == 1 and a[0]["before_value"]["work_name"] == "시험 작업"


@tcs("TC-FR-MASTER-01-10-IT")
@pytest.mark.parametrize(
    "bad",
    [{"work_code": ""}, {"work_area_detail_id": "not-a-uuid"}, {"growth_stage_detail_id": "not-a-uuid"},
     {"work_name": ""}, {"work_name": None}, {"work_code": "RICE-PLAN-001"}, {"crop_id": None}],
)
def test_patch_work_code_validation_400_and_no_change(tc, client, hdr, rows, track, uniq, bad):
    w = _make(client, hdr["SYS_ADMIN"], rows, track, uniq)
    before = rows("SELECT * FROM work_code WHERE work_code_id = %s", (w["work_code_id"],))
    r = client.patch(f"{API}/work-codes/{w['work_code_id']}", json=bad, headers=hdr["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert rows("SELECT * FROM work_code WHERE work_code_id = %s", (w["work_code_id"],)) == before


def test_work_code_deactivation_needs_reason_audited_and_leaves_history(client, hdr, rows, track, uniq):
    w = _make(client, hdr["SYS_ADMIN"], rows, track, uniq)
    url = f"{API}/work-codes/{w['work_code_id']}"
    assert client.patch(url, json={"is_active": False}, headers=hdr["SYS_ADMIN"]).status_code == 400
    r = client.patch(url, json={"is_active": False, "reason": "사용 종료"}, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 200 and r.json()["is_active"] is False
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (w["work_code_id"],))
    assert len(a) == 1 and a[0]["reason"] == "사용 종료" and a[0]["before_value"]["is_active"] is True
    # twice: 409; row still readable (no physical delete), out of the new-input list
    assert client.patch(url, json={"is_active": False, "reason": "again"}, headers=hdr["SYS_ADMIN"]).status_code == 409
    assert client.get(url, headers=hdr["SYS_ADMIN"]).status_code == 200
    sel = {i["work_code_id"] for i in client.get(f"{API}/work-codes?selectable=true", headers=hdr["SYS_ADMIN"]).json()["items"]}
    assert w["work_code_id"] not in sel and len(sel) == 28


def test_work_code_string_is_frozen_once_a_plan_uses_it(client, hdr, rows, rf, track, uniq):
    w = _make(client, hdr["SYS_ADMIN"], rows, track, uniq)
    plan = rf.insert("work_plan", work_code_id=w["work_code_id"])
    track("work_plan", "work_plan_id", plan["work_plan_id"])
    r = client.patch(f"{API}/work-codes/{w['work_code_id']}", json={"work_code": "RICE-" + uniq + "Q"},
                     headers=hdr["SYS_ADMIN"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert client.patch(f"{API}/work-codes/{w['work_code_id']}", json={"work_name": "표시명만"},
                        headers=hdr["SYS_ADMIN"]).status_code == 200


@tcs("TC-FR-MASTER-01-23-IT")
def test_work_codes_cost_and_unit_codes_are_managed_the_same_way(tc, client, hdr, rows, track, uniq):
    h = hdr["SYS_ADMIN"]
    w = _make(client, h, rows, track, uniq)
    assert client.patch(f"{API}/work-codes/{w['work_code_id']}", json={"work_name": "새 이름"}, headers=h).status_code == 200
    for group, parent in (("COST_CATEGORY", "MATERIAL"), ("UNIT_TYPE", None)):
        cat = detail_id(rows, group, parent) if parent else None
        cid = rows("SELECT category_id FROM code_category WHERE category_group = %s", (group,))[0]["category_id"]
        body = {"category_id": str(cid), "detail_code": "X" + uniq + group[:1], "detail_name": "시험"}
        if cat:
            body["parent_detail_id"] = cat
        r = client.post(f"{API}/code-details", json=body, headers=h)
        assert r.status_code == 201, r.text
        did = r.json()["detail_id"]
        track("code_detail", "detail_id", did)
        assert client.patch(f"{API}/code-details/{did}", json={"detail_name": "바뀐 이름"}, headers=h).status_code == 200
        r2 = client.patch(f"{API}/code-details/{did}", json={"detail_code": "OTHER"}, headers=h)
        assert r2.status_code == 400 and any(f["field"] == "detail_code" for f in r2.json()["field_errors"])
        row = rows("SELECT detail_code, detail_name FROM code_detail WHERE detail_id = %s", (did,))[0]
        assert row["detail_code"] == body["detail_code"] and row["detail_name"] == "바뀐 이름"


@pytest.mark.parametrize("role", DENIED_MANAGE)
def test_work_codes_writes_denied_403_for_non_managers(client, hdr, rows, uniq, role):
    n = _n(rows)
    assert client.post(f"{API}/work-codes", json=_body(rows, uniq), headers=hdr[role]).status_code == 403
    assert _n(rows) == n


@pytest.mark.parametrize("role", ["NO_MEMBERSHIP_FO"])
def test_work_codes_read_denied_without_view(client, hdr, role):
    for path in ("/work-codes", "/crops"):
        r = client.get(f"{API}{path}", headers=hdr[role])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
