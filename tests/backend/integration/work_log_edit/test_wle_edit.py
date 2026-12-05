"""PATCH /work-logs/{id} and GET /work-logs/{id}/history (FR-WORK-06, FR-WORK-07, FR-WORK-08; ADR-0045, ADR-0054 B).

Real PostgreSQL in a throwaway schema (conftest). Case texts that disagree with the approved API spec or with the WO
partial-update rule are noted in RESULT-WO-209 section 5 (the text is never bent to fit the code):
* "remove each required field one by one -> 400": PATCH is a partial update, so a missing field is 200; only the reason,
  an empty value, an explicit null, an unknown field and a body without any change are 400.
* the body names the reason ``reason`` (cases) and ``change_reason`` (API spec); both are accepted.
"""
from __future__ import annotations

from datetime import date

import pytest
from wle_tcmark import (
    DENY_EDIT,
    DENY_VIEW,
    EDIT_ROLES,
    LOGS,
    NOBODY,
    VIEW_ROLES,
    field_errors,
    tc,
)

H_KEYS = {"history_id", "work_log_id", "changed_field", "before_value", "after_value", "change_reason", "changed_by",
          "changed_at"}


def _log(rows, log):
    return rows("SELECT * FROM work_log WHERE work_log_id = %s", (log["work_log_id"],))[0]


def _hist(rows, log):
    return rows("SELECT * FROM work_log_history WHERE work_log_id = %s ORDER BY changed_at, history_id",
                (log["work_log_id"],))


def _audits(rows, log, action="UPDATE"):
    return rows("SELECT * FROM audit_log WHERE entity_type='work_log' AND entity_id=%s AND action_type=%s "
                "ORDER BY performed_at", (log["work_log_id"], action))


@pytest.fixture()
def fresh(scene):
    """A cycle (FIELD_WORKER assigned) and a log of the owner with known values."""
    return scene(details="처음 내용", category="파종", extra_data={"area": 10})


# @trace FR-WORK-06, FR-WORK-07
@tc("TC-FR-WORK-06-01-IT", "TC-FR-WORK-07-01-IT")
@pytest.mark.parametrize("role", EDIT_ROLES)
def test_patch_by_each_allowed_role(tc, role, api, world, scene, rows):
    _c, log = scene(author=role, details="처음 내용", category="파종")
    r = api("PATCH", f"{LOGS}/{log['work_log_id']}",
            {"details": "수정된 내용", "category": "관수", "reason": "오기 정정"}, role=role,
            farm_query=str(world["fid"]))
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["details"] == "수정된 내용" and j["category"] == "관수" and j["work_log_id"] == str(log["work_log_id"])
    db = _log(rows, log)
    assert db["details"] == "수정된 내용" and db["category"] == "관수"
    assert str(db["updated_by"]) == str(world["users"][role]["app_user_id"])
    assert db["user_id"] == log["user_id"] and db["log_date"] == log["log_date"]  # authorship and date never move
    assert [(h["changed_field"], h["before_value"], h["after_value"]) for h in _hist(rows, log)] == [
        ("details", "처음 내용", "수정된 내용"), ("category", "파종", "관수")]


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-01-IT")
def test_change_reason_is_accepted_as_the_spec_name(tc, api, fresh, rows):
    _c, log = fresh
    r = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "스펙 이름", "change_reason": "정정"})
    assert r.status_code == 200, r.text
    assert _hist(rows, log)[0]["change_reason"] == "정정"
    both = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "x", "reason": "a", "change_reason": "b"})
    assert both.status_code == 400 and "reason" in field_errors(both)


# @trace FR-WORK-06, FR-WORK-07
@tc("TC-FR-WORK-06-02-IT", "TC-FR-WORK-07-02-IT")
@pytest.mark.parametrize("bad", [
    ({"details": "", "reason": "r"}, "details"),
    ({"details": "   ", "reason": "r"}, "details"),
    ({"category": "", "reason": "r"}, "category"),
    ({"details": "x" * 2001, "reason": "r"}, "details"),
    ({"category": "c" * 101, "reason": "r"}, "category"),
    ({"details": None, "reason": "r"}, "details"),
    ({"category": None, "reason": "r"}, "category"),
    ({"extra_data": None, "reason": "r"}, "extra_data"),
    ({"extra_data": "text", "reason": "r"}, "extra_data"),
    ({"details": 5, "reason": "r"}, "details"),
    ({"actual_qty": 5, "reason": "r"}, "actual_qty"),  # only resolve-conflict changes it (ADR-0148)
    ({"actual_unit": "kg", "reason": "r"}, "actual_unit"),
    ({"user_id": "x", "details": "x", "reason": "r"}, "user_id"),
    ({"log_date": "2027-01-01", "reason": "r"}, "log_date"),
    ({"cancelled_at": "2027-01-01", "reason": "r"}, "cancelled_at"),
    ({"details": "x"}, "reason"),
    ({"details": "x", "reason": ""}, "reason"),
    ({"details": "x", "reason": "  "}, "reason"),
    ({"details": "x", "reason": 3}, "reason"),
    ({"reason": "r"}, "details"),  # nothing to change
    ({}, "reason"),
])
def test_patch_validation_is_400_and_changes_nothing(tc, bad, api, fresh, rows):
    body, field = bad
    _c, log = fresh
    before = _log(rows, log)
    r = api("PATCH", f"{LOGS}/{log['work_log_id']}", body)
    assert r.status_code == 400, r.text
    assert r.json()["error_code"] == "VALIDATION_FAILED" and field in field_errors(r), r.text
    assert _log(rows, log) == before and _hist(rows, log) == [] and _audits(rows, log) == []


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-02-IT")
def test_malformed_body_is_400_not_500(tc, client, world, fresh):
    _c, log = fresh
    h = {**world["h"]["FARM_OWNER"], "Content-Type": "application/json"}
    for raw in (b"[]", b"null", b"not json", b'"text"'):
        r = client.patch(f"{LOGS}/{log['work_log_id']}", content=raw, headers=h)
        assert r.status_code in (400, 422) and r.status_code != 500, (raw, r.text)


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-02-IT")
def test_a_missing_field_is_a_partial_update_not_an_error(tc, api, fresh, rows):
    """Case text 'remove each required field -> 400' conflicts with the WO partial-update rule (RESULT 5 A-1)."""
    _c, log = fresh
    r = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "필드 하나만", "reason": "부분 수정"})
    assert r.status_code == 200, r.text
    db = _log(rows, log)
    assert db["details"] == "필드 하나만" and db["category"] == "파종" and db["extra_data"] == {"area": 10}
    assert [h["changed_field"] for h in _hist(rows, log)] == ["details"]


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-01-IT")
def test_values_equal_to_the_current_ones_are_a_no_change_400(tc, api, fresh, rows):
    _c, log = fresh
    r = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "처음 내용", "category": "파종", "reason": "그대로"})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert _hist(rows, log) == [] and _audits(rows, log) == []
    mixed = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "처음 내용", "category": "수확", "reason": "일부"})
    assert mixed.status_code == 200
    assert [h["changed_field"] for h in _hist(rows, log)] == ["category"]  # the unchanged field leaves no row


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-01-IT")
def test_extra_data_is_replaced_and_recorded_as_json_text(tc, api, fresh, rows):
    _c, log = fresh
    r = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"extra_data": {"area": 12, "note": "비"}, "reason": "면적 정정"})
    assert r.status_code == 200, r.text
    assert _log(rows, log)["extra_data"] == {"area": 12, "note": "비"}
    (h,) = _hist(rows, log)
    assert h["changed_field"] == "extra_data" and h["before_value"] == '{"area": 10}'
    assert h["after_value"] == '{"area": 12, "note": "비"}'
    big = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"extra_data": {"k": "x" * 10001}, "reason": "큰 값"})
    assert big.status_code == 400 and "extra_data" in field_errors(big)


# @trace FR-WORK-06, FR-WORK-07
@tc("TC-FR-WORK-06-03-IT", "TC-FR-WORK-07-03-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"])
def test_closed_month_is_409_closed_period_with_reopen_guidance(tc, role, api, scene, rows, close_month):
    _c, log = scene(author=role, log_date=date(2027, 8, 12), details="처음 내용")
    reopen = close_month("2027-08")
    r = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "마감 뒤 수정", "reason": "정정"}, role=role)
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert "재오픈" in r.json()["message"]
    assert _log(rows, log)["details"] == "처음 내용" and _hist(rows, log) == [] and _audits(rows, log) == []
    reopen()
    assert api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "재오픈 뒤", "reason": "정정"},
               role=role).status_code == 200


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-03-IT")
def test_closed_season_is_409_and_another_month_is_fine(tc, api, world, rf, scene, rows, close_month):
    c, log = scene(log_date=date(2027, 9, 3), details="처음 내용")
    reopen = close_month("2027-10")  # another month of the same farm does not lock this log
    assert api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "다른 달", "reason": "r"}).status_code == 200
    reopen()
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=c["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    r = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "시즌 마감 뒤", "reason": "r"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _log(rows, log)["details"] == "다른 달"


# @trace FR-WORK-06, FR-WORK-07
@tc("TC-FR-WORK-06-04-IT", "TC-FR-WORK-07-04-IT")
def test_reason_is_required_and_the_audit_row_has_before_and_after(tc, api, world, fresh, rows):
    _c, log = fresh
    url = f"{LOGS}/{log['work_log_id']}"
    assert api("PATCH", url, {"details": "사유 없음"}).status_code == 400
    assert _audits(rows, log) == []
    assert api("PATCH", url, {"details": "사유 있음", "category": "방제", "reason": "현장 확인"}).status_code == 200
    (a,) = _audits(rows, log)
    assert a["reason"] == "현장 확인" and a["actor_role"] == "FARM_OWNER"
    assert str(a["performed_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"]) and a["performed_at"]
    assert a["before_value"]["details"] == "처음 내용" and a["after_value"]["details"] == "사유 있음"
    assert a["before_value"]["category"] == "파종" and a["after_value"]["category"] == "방제"
    assert [h["change_reason"] for h in _hist(rows, log)] == ["현장 확인", "현장 확인"]


# @trace FR-WORK-06, FR-WORK-07
@tc("TC-FR-WORK-06-12-IT", "TC-FR-WORK-07-09-IT")
def test_denied_roles_other_accounts_and_unknown_ids_are_403(tc, api, world, fresh, rows):
    _c, log = fresh
    url = f"{LOGS}/{log['work_log_id']}"
    body = {"details": "침입", "reason": "r"}
    for role in DENY_EDIT:
        r = api("PATCH", url, body, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    for hdr in (world["h_b"], world["h_lonely"]):
        assert api("PATCH", url, body, headers=hdr).status_code == 403
    assert api("PATCH", url, body, farm_query=str(world["fid_b"])).status_code == 403
    assert api("PATCH", f"{LOGS}/{NOBODY}", body).status_code == 403  # unknown = another account (QA-D-036)
    assert api("PATCH", f"{LOGS}/not-a-uuid", body).status_code == 404
    assert api("PATCH", url, body, headers={}).status_code == 401
    assert _log(rows, log)["details"] == "처음 내용" and _hist(rows, log) == []


# @trace FR-WORK-07
@tc("TC-FR-WORK-07-09-IT", "TC-FR-WORK-07-13-IT")
def test_field_worker_edits_only_own_logs_of_assigned_cycles(tc, api, world, scene, mk_log, assign, mk_cycle, rows):
    c, own = scene(author="FIELD_WORKER", details="내 일지")
    other_author = mk_log(c, world["users"]["FARM_OWNER"], details="대표 일지")
    body = {"details": "수정", "reason": "정정"}
    assert api("PATCH", f"{LOGS}/{own['work_log_id']}", body, role="FIELD_WORKER").status_code == 200
    r = api("PATCH", f"{LOGS}/{other_author['work_log_id']}", body, role="FIELD_WORKER")
    assert r.status_code == 403, r.text
    assert _log(rows, other_author)["details"] == "대표 일지"
    # the second worker is not assigned to the cycle at all
    assert api("PATCH", f"{LOGS}/{own['work_log_id']}", body, headers=world["h_fw2"]).status_code == 403
    # the author loses the assignment -> no more edits (ADR-0168)
    c2 = mk_cycle()
    assign(c2, world["users"]["FIELD_WORKER"], revoked=True)
    revoked_log = mk_log(c2, world["users"]["FIELD_WORKER"], details="회수 전")
    assert api("PATCH", f"{LOGS}/{revoked_log['work_log_id']}", body, role="FIELD_WORKER").status_code == 403
    # the manager still may edit the worker's log (account-wide scope)
    assert api("PATCH", f"{LOGS}/{own['work_log_id']}", {"details": "관리자 수정", "reason": "검토"},
               role="FARM_MANAGER").status_code == 200
    assert _log(rows, own)["user_id"] == own["user_id"]  # the author stays the worker


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-16-IT")
def test_manager_and_owner_edit_the_own_account_only(tc, api, world, scene, mk_cycle, mk_log, rows):
    _c, log = scene(details="처음 내용")
    ok = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "본인 농가", "reason": "정정"}, role="FARM_MANAGER")
    assert ok.status_code == 200, ok.text
    other = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "타 농가", "reason": "정정"},
                headers=world["h_b"])
    assert other.status_code == 403
    assert api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "사유 없음"}, role="FARM_OWNER").status_code == 400
    assert _log(rows, log)["details"] == "본인 농가"
    got = api("GET", f"{LOGS}/{log['work_log_id']}", role="FARM_MANAGER")  # read + edit within the account
    assert got.status_code == 200 and got.json()["details"] == "본인 농가"


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-07-IT")
def test_a_cancelled_log_cannot_be_edited(tc, api, scene, rows):
    _c, log = scene(details="처음 내용", cancelled=True)
    r = api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "취소 뒤", "reason": "r"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _log(rows, log)["details"] == "처음 내용" and _hist(rows, log) == []


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-01-IT")
def test_stale_updated_at_is_409_concurrent_update(tc, api, fresh, rows):
    _c, log = fresh
    url = f"{LOGS}/{log['work_log_id']}"
    first = api("GET", url).json()
    assert api("PATCH", url, {"details": "먼저", "reason": "r"}).status_code == 200
    stale = api("PATCH", url, {"details": "늦게", "reason": "r", "expected_updated_at": first["updated_at"]})
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE", stale.text
    fresh_ts = api("GET", url).json()["updated_at"]
    assert api("PATCH", url, {"details": "최신", "reason": "r", "expected_updated_at": fresh_ts}).status_code == 200
    assert _log(rows, log)["details"] == "최신"


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-01-IT")
def test_a_field_still_in_conflict_cannot_be_edited_until_resolved(tc, api, fresh, rows):
    _c, log = fresh
    rows("UPDATE work_log SET sync_status='SYNC_FAILED', sync_conflict_data = %s::jsonb WHERE work_log_id = %s",
         ('{"details": {"local": "로컬", "server": "처음 내용"}}', log["work_log_id"]))
    url = f"{LOGS}/{log['work_log_id']}"
    r = api("PATCH", url, {"details": "충돌 중 수정", "reason": "r"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _log(rows, log)["details"] == "처음 내용" and _hist(rows, log) == []
    assert api("PATCH", url, {"category": "충돌 아닌 필드", "reason": "r"}).status_code == 200
    assert _log(rows, log)["sync_conflict_data"] is not None  # an edit of another field leaves the conflict open


# @trace FR-WORK-08
@tc("TC-FR-WORK-08-01-IT")
@pytest.mark.parametrize("role", VIEW_ROLES)
def test_history_is_listed_for_the_view_roles(tc, role, api, world, fresh):
    _c, log = fresh
    assert api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "한 번", "reason": "첫 정정"}).status_code == 200
    r = api("GET", f"{LOGS}/{log['work_log_id']}/history", role=role, farm_query=str(world["fid"]))
    assert r.status_code == 200, r.text
    (item,) = r.json()["items"]
    assert set(item) == H_KEYS
    assert item["work_log_id"] == str(log["work_log_id"]) and item["changed_field"] == "details"


# @trace FR-WORK-08
@tc("TC-FR-WORK-08-02-IT")
def test_history_denied_roles_other_accounts_unknown_ids(tc, api, world, fresh, scene):
    _c, log = fresh
    url = f"{LOGS}/{log['work_log_id']}/history"
    for role in DENY_VIEW:
        assert api("GET", url, role=role).status_code == 403, role
    for hdr in (world["h_b"], world["h_lonely"]):
        assert api("GET", url, headers=hdr).status_code == 403
    assert api("GET", url, farm_query=str(world["fid_b"])).status_code == 403
    assert api("GET", f"{LOGS}/{NOBODY}/history").status_code == 403
    assert api("GET", f"{LOGS}/not-a-uuid/history").status_code == 404
    assert api("GET", url, headers={}).status_code == 401
    assert api("GET", url, headers=world["h_fw2"]).status_code == 403  # a worker not assigned to the cycle


# @trace FR-WORK-08
@tc("TC-FR-WORK-08-06-IT")
def test_three_corrections_give_three_complete_history_rows(tc, api, world, fresh, rows):
    _c, log = fresh
    url = f"{LOGS}/{log['work_log_id']}"
    steps = [({"details": "둘째 내용", "reason": "사유 1"}, "details", "처음 내용", "둘째 내용"),
             ({"category": "관수", "reason": "사유 2"}, "category", "파종", "관수"),
             ({"details": "셋째 내용", "reason": "사유 3"}, "details", "둘째 내용", "셋째 내용")]
    for body, *_ in steps:
        assert api("PATCH", url, body).status_code == 200
    items = api("GET", f"{url}/history").json()["items"]
    assert len(items) == 3
    owner = str(world["users"]["FARM_OWNER"]["app_user_id"])
    for item, (body, field, before, after) in zip(items, steps, strict=True):
        assert item["changed_field"] == field and item["before_value"] == before and item["after_value"] == after
        assert item["change_reason"] == body["reason"] and item["changed_by"] == owner and item["changed_at"]
        assert set(item) == H_KEYS and all(item[k] is not None for k in H_KEYS)
    assert [i["changed_at"] for i in items] == sorted(i["changed_at"] for i in items)


# @trace FR-WORK-08
@tc("TC-FR-WORK-08-07-IT")
def test_an_edit_without_a_reason_is_refused_and_leaves_no_trace(tc, api, fresh, rows):
    _c, log = fresh
    before = _log(rows, log)
    for body in ({"details": "사유 생략"}, {"details": "빈 사유", "reason": ""}, {"details": "공백 사유", "reason": " \t"},
                 {"category": "null 사유", "reason": None}):
        r = api("PATCH", f"{LOGS}/{log['work_log_id']}", body)
        assert r.status_code == 400 and "reason" in field_errors(r), (body, r.text)
    assert _log(rows, log) == before and _hist(rows, log) == [] and _audits(rows, log) == []


# @trace FR-WORK-08
@tc("TC-FR-WORK-08-06-IT")
def test_history_of_a_cancelled_log_is_still_readable_and_the_history_is_per_log(tc, api, fresh, scene):
    _c, log = fresh
    assert api("PATCH", f"{LOGS}/{log['work_log_id']}", {"details": "취소 전 정정", "reason": "r"}).status_code == 200
    assert api("POST", f"{LOGS}/{log['work_log_id']}/cancel", {"reason": "잘못 입력"}).status_code == 200
    assert len(api("GET", f"{LOGS}/{log['work_log_id']}/history").json()["items"]) == 1
    _c2, other = scene()
    assert api("GET", f"{LOGS}/{other['work_log_id']}/history").json()["items"] == []
