"""POST /work-logs/{id}/resolve-conflict (FR-WORK-06; ADR-0148, ADR-0065, API spec Core v1.26 section 5).

The sync (WO-204) keeps a conflict as ``sync_status='SYNC_FAILED'`` + ``sync_conflict_data = {field: {local, server}}``.
An administrator (FARM_OWNER / FARM_MANAGER) picks one side: ``KEEP_LOCAL`` writes the local values, ``KEEP_SERVER``
keeps the current ones; both end in ``SYNCED`` with the data cleared, a history row per field and one audit row.
Case-text deviations (RESULT-WO-209 section 5): ``resolution`` values are ``KEEP_LOCAL|KEEP_SERVER`` (the case text
says SERVER|CLIENT); ``reason`` is optional (ADR-0148, ADR-0176 section 4; WO-209b changed it from required); the case lists
FIELD_WORKER among the allowed roles, the API spec says administrators only (403 for FIELD_WORKER here).
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import pytest
from wle_tcmark import LOGS, NOBODY, field_errors, tc

CONFLICT = {
    "details": {"local": "로컬에서 쓴 내용", "server": "서버 내용"},
    "category": {"local": "방제", "server": "파종"},
    "actual_qty": {"local": 12.5, "server": 10},
}


@pytest.fixture()
def conflicted(scene, rows):
    """(cycle, log) with a pending sync conflict on details, category and actual_qty."""
    c, log = scene(author="FIELD_WORKER", details="서버 내용", category="파종", actual_qty=10, actual_unit="kg")
    rows("UPDATE work_log SET sync_status='SYNC_FAILED', sync_conflict_data=%s::jsonb WHERE work_log_id=%s",
         (json.dumps(CONFLICT, ensure_ascii=False), log["work_log_id"]))
    return c, log


def _log(rows, log):
    return rows("SELECT * FROM work_log WHERE work_log_id = %s", (log["work_log_id"],))[0]


def _hist(rows, log):
    return rows("SELECT * FROM work_log_history WHERE work_log_id=%s ORDER BY changed_field", (log["work_log_id"],))


def _audits(rows, log):
    return rows("SELECT * FROM audit_log WHERE entity_type='work_log' AND entity_id=%s AND action_type='UPDATE'",
                (log["work_log_id"],))


def _resolve(api, log, body=None, role="FARM_OWNER", **kw):
    b = {"resolution": "KEEP_LOCAL", "reason": "현장 확인"} if body is None else body
    return api("POST", f"{LOGS}/{log['work_log_id']}/resolve-conflict", b, role=role, **kw)


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-09-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_keep_local_writes_the_local_values_and_ends_synced(tc, role, api, world, conflicted, rows):
    _c, log = conflicted
    r = _resolve(api, log, {"resolution": "KEEP_LOCAL", "reason": "로컬이 맞음"}, role=role,
                 farm_query=str(world["fid"]))
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["sync_status"] == "SYNCED" and j["sync_conflict_data"] is None
    assert j["details"] == "로컬에서 쓴 내용" and j["category"] == "방제" and Decimal(str(j["actual_qty"])) == Decimal("12.5")
    db = _log(rows, log)
    assert db["sync_status"] == "SYNCED" and db["sync_conflict_data"] is None
    assert db["details"] == "로컬에서 쓴 내용" and db["actual_qty"] == Decimal("12.5") and db["actual_unit"] == "kg"
    assert db["user_id"] == log["user_id"]  # the author is not touched by a conflict decision
    assert str(db["updated_by"]) == str(world["users"][role]["app_user_id"])
    hist = {h["changed_field"]: h for h in _hist(rows, log)}
    assert set(hist) == {"details", "category", "actual_qty"}
    assert (hist["details"]["before_value"], hist["details"]["after_value"]) == ("서버 내용", "로컬에서 쓴 내용")
    assert (hist["actual_qty"]["before_value"], hist["actual_qty"]["after_value"]) == ("10", "12.5")
    for h in hist.values():
        assert "동기화 충돌 해결" in h["change_reason"] and "로컬 값 유지" in h["change_reason"]
        assert "로컬이 맞음" in h["change_reason"] and str(h["changed_by"]) == str(world["users"][role]["app_user_id"])


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-09-IT")
def test_keep_server_keeps_the_values_clears_the_conflict_and_keeps_both_sides_in_the_history(tc, api, conflicted,
                                                                                            rows):
    _c, log = conflicted
    r = _resolve(api, log, {"resolution": "KEEP_SERVER", "reason": "서버가 최신"})
    assert r.status_code == 200, r.text
    db = _log(rows, log)
    assert db["sync_status"] == "SYNCED" and db["sync_conflict_data"] is None
    assert (db["details"], db["category"], db["actual_qty"]) == ("서버 내용", "파종", Decimal(10))
    hist = {h["changed_field"]: h for h in _hist(rows, log)}
    assert set(hist) == {"details", "category", "actual_qty"}
    for field, h in hist.items():
        assert "서버 값 유지" in h["change_reason"] and "서버가 최신" in h["change_reason"]
        assert h["before_value"] == h["after_value"]  # the server value stayed
        assert str(CONFLICT[field]["local"]) in h["change_reason"]  # the discarded local value is kept in the record


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-09-IT")
def test_field_worker_and_other_roles_cannot_resolve(tc, api, world, conflicted, rows):
    _c, log = conflicted
    for role in ("FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = _resolve(api, log, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    for hdr in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert _resolve(api, log, headers=hdr).status_code == 403
    assert _resolve(api, log, farm_query=str(world["fid_b"])).status_code == 403
    assert api("POST", f"{LOGS}/{NOBODY}/resolve-conflict", {"resolution": "KEEP_LOCAL", "reason": "r"}
               ).status_code == 403
    assert api("POST", f"{LOGS}/not-a-uuid/resolve-conflict", {"resolution": "KEEP_LOCAL", "reason": "r"}
               ).status_code == 404
    assert _resolve(api, log, headers={}).status_code == 401
    db = _log(rows, log)
    assert db["sync_status"] == "SYNC_FAILED" and db["sync_conflict_data"] == CONFLICT and _hist(rows, log) == []


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-10-IT")
@pytest.mark.parametrize("body,field", [
    ({"reason": "r"}, "resolution"),
    ({"resolution": "", "reason": "r"}, "resolution"),
    ({"resolution": None, "reason": "r"}, "resolution"),
    ({"resolution": "SERVER", "reason": "r"}, "resolution"),  # the case text's value; the spec value is KEEP_SERVER
    ({"resolution": "CLIENT", "reason": "r"}, "resolution"),
    ({"resolution": "keep_local", "reason": "r"}, "resolution"),
    ({"resolution": 1, "reason": "r"}, "resolution"),
    ({"resolution": ["KEEP_LOCAL"], "reason": "r"}, "resolution"),
    ({"resolution": "KEEP_LOCAL", "reason": "r", "details": "x"}, "details"),
    ({}, "resolution"),
])
def test_resolve_validation_is_400_and_changes_nothing(tc, body, field, api, conflicted, rows):
    _c, log = conflicted
    r = _resolve(api, log, body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in field_errors(r)
    db = _log(rows, log)
    assert db["sync_status"] == "SYNC_FAILED" and db["sync_conflict_data"] == CONFLICT
    assert _hist(rows, log) == [] and _audits(rows, log) == []


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-11-IT")
def test_resolve_reason_is_optional_and_one_audit_row_has_before_and_after(tc, api, world, conflicted, rows):
    """WO-209b (ADR-0176 section 4, QA-D-044): ``reason`` is optional (ADR-0148, API spec); a blank one is still 400.
    The history text always names the decision; the administrator's reason is added only when given."""
    _c, log = conflicted
    for body in ({"resolution": "KEEP_LOCAL", "reason": ""}, {"resolution": "KEEP_LOCAL", "reason": "  "}):
        r = _resolve(api, log, body)
        assert r.status_code == 400 and "reason" in field_errors(r), r.text
    assert _audits(rows, log) == [] and _log(rows, log)["sync_conflict_data"] == CONFLICT
    assert _resolve(api, log, {"resolution": "KEEP_LOCAL"}).status_code == 200  # no reason at all
    for h in _hist(rows, log):
        assert h["change_reason"].startswith("동기화 충돌 해결: 로컬 값 유지")
        assert " — " not in h["change_reason"]  # no administrator reason to append
    (a,) = _audits(rows, log)
    assert a["reason"] == "동기화 충돌 해결: 로컬 값 유지" and a["actor_role"] == "FARM_OWNER"
    assert str(a["performed_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    assert a["before_value"]["sync_status"] == "SYNC_FAILED" and a["before_value"]["sync_conflict_data"] == CONFLICT
    assert a["after_value"]["sync_status"] == "SYNCED" and a["after_value"]["sync_conflict_data"] is None
    assert a["after_value"]["details"] == "로컬에서 쓴 내용" and a["before_value"]["details"] == "서버 내용"


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-11-IT")
def test_resolve_with_a_reason_keeps_it_in_audit_and_history(tc, api, world, conflicted, rows):
    _c, log = conflicted
    assert _resolve(api, log, {"resolution": "KEEP_SERVER", "reason": "충돌 해결 사유"}).status_code == 200
    (a,) = _audits(rows, log)
    assert a["reason"] == "충돌 해결 사유" and a["actor_role"] == "FARM_OWNER"
    assert all("충돌 해결 사유" in h["change_reason"] for h in _hist(rows, log))


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
def test_nothing_to_resolve_or_already_resolved_is_409(api, conflicted, scene, rows):
    _c, log = conflicted
    assert _resolve(api, log).status_code == 200
    again = _resolve(api, log)
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION", again.text
    assert len(_audits(rows, log)) == 1
    _c2, clean = scene()  # a log that never had a conflict
    r = _resolve(api, clean)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _audits(rows, clean) == [] and _hist(rows, clean) == []


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
def test_a_cancelled_log_cannot_be_resolved(api, conflicted, rows):
    _c, log = conflicted
    rows("UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s", (log["work_log_id"],))
    r = _resolve(api, log)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _log(rows, log)["sync_conflict_data"] == CONFLICT


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
def test_closed_month_is_409_closed_period_and_keeps_the_conflict(api, scene, rows, close_month):
    _c, log = scene(author="FIELD_WORKER", log_date=date(2028, 1, 9), details="서버 내용")
    rows("UPDATE work_log SET sync_status='SYNC_FAILED', sync_conflict_data=%s::jsonb WHERE work_log_id=%s",
         (json.dumps({"details": {"local": "로컬", "server": "서버 내용"}}, ensure_ascii=False), log["work_log_id"]))
    reopen = close_month("2028-01")
    r = _resolve(api, log)
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    db = _log(rows, log)
    assert db["sync_status"] == "SYNC_FAILED" and db["details"] == "서버 내용" and _hist(rows, log) == []
    reopen()
    assert _resolve(api, log).status_code == 200


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
def test_stale_expected_updated_at_is_409(api, conflicted, rows):
    _c, log = conflicted
    first = api("GET", f"{LOGS}/{log['work_log_id']}").json()
    rows("UPDATE work_log SET updated_at = updated_at + interval '1 second' WHERE work_log_id = %s",
         (log["work_log_id"],))
    r = _resolve(api, log, {"resolution": "KEEP_LOCAL", "reason": "r", "expected_updated_at": first["updated_at"]})
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE", r.text
    assert _log(rows, log)["sync_status"] == "SYNC_FAILED"


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
def test_the_resolved_log_leaves_the_failed_list_and_the_history_endpoint_shows_it(api, conflicted):
    c, log = conflicted
    q = f"{LOGS}?crop_cycle_id={c['crop_cycle_id']}&sync_status=SYNC_FAILED"
    assert [i["work_log_id"] for i in api("GET", q).json()["items"]] == [str(log["work_log_id"])]
    assert _resolve(api, log).status_code == 200
    assert api("GET", q).json()["items"] == []
    items = api("GET", f"{LOGS}/{log['work_log_id']}/history").json()["items"]
    assert {i["changed_field"] for i in items} == {"details", "category", "actual_qty"}


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
def test_keep_local_with_a_plan_of_another_cycle_is_400_and_atomic(api, scene, mk_plan, rows):
    _c, log = scene(author="FIELD_WORKER", details="서버 내용")
    other_cycle, _x = scene()
    foreign = mk_plan(other_cycle)
    data = {"details": {"local": "로컬", "server": "서버 내용"},
            "work_plan_id": {"local": str(foreign["work_plan_id"]), "server": None}}
    rows("UPDATE work_log SET sync_status='SYNC_FAILED', sync_conflict_data=%s::jsonb WHERE work_log_id=%s",
         (json.dumps(data, ensure_ascii=False), log["work_log_id"]))
    r = _resolve(api, log)
    assert r.status_code == 400 and "work_plan_id" in field_errors(r), r.text
    db = _log(rows, log)
    assert db["details"] == "서버 내용" and db["sync_status"] == "SYNC_FAILED" and db["work_plan_id"] is None
    assert _hist(rows, log) == [] and _audits(rows, log) == []


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
def test_keep_local_relinks_the_plan_and_releases_a_plan_left_without_logs(api, scene, mk_plan, rows):
    c, log = scene(author="FIELD_WORKER", details="서버 내용")
    old = mk_plan(c, status="COMPLETED")
    new = mk_plan(c)
    rows("UPDATE work_log SET work_plan_id=%s WHERE work_log_id=%s", (old["work_plan_id"], log["work_log_id"]))
    data = {"work_plan_id": {"local": str(new["work_plan_id"]), "server": str(old["work_plan_id"])}}
    rows("UPDATE work_log SET sync_status='SYNC_FAILED', sync_conflict_data=%s::jsonb WHERE work_log_id=%s",
         (json.dumps(data), log["work_log_id"]))
    assert _resolve(api, log).status_code == 200
    assert str(_log(rows, log)["work_plan_id"]) == str(new["work_plan_id"])
    status = {str(r["work_plan_id"]): r["status"] for r in rows(
        "SELECT work_plan_id, status FROM work_plan WHERE work_plan_id = ANY(%s::uuid[])",
        ([str(old["work_plan_id"]), str(new["work_plan_id"])],))}
    assert status[str(old["work_plan_id"])] == "PLANNED" and status[str(new["work_plan_id"])] == "PLANNED"
    (h,) = _hist(rows, log)
    assert h["changed_field"] == "work_plan_id" and h["before_value"] == str(old["work_plan_id"])
    assert h["after_value"] == str(new["work_plan_id"])
