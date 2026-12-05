"""Reopen request and approval (FR-AUTH-22; ADR-0043, ADR-0054, ADR-0080, ADR-0102, ADR-0109).

POST /close-periods/{id}/reopen-requests (CLOSE_PERIOD_REOPEN_REQUEST: FARM_MANAGER, FARM_OWNER), POST /close-periods/{id}/
reopen (CLOSE_PERIOD_REOPEN: FARM_OWNER, SYS_ADMIN; requester != approver; reason required; a request must be pending),
GET /close-periods/reopen-requests?status=REQUESTED. There is no reject and no cancel of a request (2026-09-30). Both POSTs
are money/approval endpoints of API spec 0.5.3 (IdempotentRoute, prep-account block).

@trace FR-AUTH-22
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from close_fixtures import MONTH
from confirm_tcmark import field_errors, tc

DENIED_REQUEST = ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
DENIED_APPROVE = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]


def _period(rows, cpid):
    return rows("SELECT * FROM close_period WHERE close_period_id = %s", (cpid,))[0]


def _audit(rows, cpid, action, entity="close_period"):
    return rows("SELECT * FROM audit_log WHERE entity_type = %s AND entity_id = %s AND action_type = %s",
                (entity, cpid, action))


# ---- POST /close-periods/{id}/reopen-requests -----------------------------------------------------------------------

@tc("TC-FR-AUTH-22-08-IT")
def test_owner_and_manager_can_request_a_reopen(tc, closed_month, req_reopen, rows, world):
    for i, role in enumerate(("FARM_MANAGER", "FARM_OWNER")):
        cp = closed_month(f"2027-0{i + 1}")
        r = req_reopen(cp["close_period_id"], role=role)
        assert r.status_code == 201, (role, r.text)
        body = r.json()
        assert body["close_period_id"] == cp["close_period_id"] and body["reopen_requested_at"]
        assert body["reopen_requested_by"] == str(world["users"][role]["app_user_id"])
        assert body["reopen_request_reason"] == "마감 후 오입력 정정" and body["is_active"] is True
        row = _period(rows, cp["close_period_id"])
        assert row["reopen_requested_at"] is not None and row["is_active"] is True and row["reopened_at"] is None


@tc("TC-FR-AUTH-22-08-IT")
def test_roles_without_the_request_right_get_403(tc, closed_month, req_reopen, rows):
    cp = closed_month()
    for role in DENIED_REQUEST:
        r = req_reopen(cp["close_period_id"], role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    assert _period(rows, cp["close_period_id"])["reopen_requested_at"] is None


@tc("TC-FR-AUTH-22-08-IT")
def test_other_accounts_unknown_period_and_prep_account_are_refused(
    tc, closed_month, req_reopen, world, rows, rf, client
):
    cp = closed_month()
    assert req_reopen(cp["close_period_id"], headers=world["h_b"]).status_code == 403
    assert req_reopen(cp["close_period_id"], headers=world["h_lonely"]).status_code == 403
    assert req_reopen("00000000-0000-0000-0000-000000000000").status_code == 403
    assert req_reopen("not-a-uuid").status_code == 404
    assert req_reopen(cp["close_period_id"], query={"farm_business_id": str(world["fid_b"])}).status_code == 403
    prep = rf.insert("close_period", farm_business_id=world["prep_farm"]["farm_business_id"],
                     close_type="MONTHLY_CLOSE", period_year_month="2027-03", is_active=True)
    r = req_reopen(prep["close_period_id"], headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert req_reopen(cp["close_period_id"], headers={}).status_code == 401
    assert _period(rows, prep["close_period_id"])["reopen_requested_at"] is None


@tc("TC-FR-AUTH-22-09-IT", "TC-FR-AUTH-22-12-IT")
def test_the_request_needs_a_reason(tc, closed_month, req_reopen, rows, audits):
    cp = closed_month()
    cpid = cp["close_period_id"]
    for body in (None, {}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5}, {"reason": ["a"]},
                 {"reason": "x" * 501}, {"reason": "ok", "is_active": False}, {"reason": "ok", "reopened_by": "x"}):
        r = req_reopen(cpid, body=body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (body, r.text)
    assert "reason" in field_errors(req_reopen(cpid, body={}))
    assert _period(rows, cpid)["reopen_requested_at"] is None and audits(cpid, "REOPEN_REQUEST") == []


@tc("TC-FR-AUTH-22-12-IT")
def test_the_request_is_audited_with_actor_role_reason_and_before_after(tc, closed_month, req_reopen, audits, world):
    cp = closed_month()
    cpid = cp["close_period_id"]
    assert req_reopen(cpid, body={"reason": "  3월 판매일 오입력  "}).status_code == 201
    a = audits(cpid, "REOPEN_REQUEST")
    assert len(a) == 1 and a[0]["reason"] == "3월 판매일 오입력" and a[0]["actor_role"] == "FARM_MANAGER"
    assert str(a[0]["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a[0]["before_value"]["reopen_requested_at"] is None
    assert a[0]["after_value"]["reopen_requested_at"] and a[0]["after_value"]["reopen_request_reason"] == "3월 판매일 오입력"


@tc("TC-FR-AUTH-22-10-IT")
def test_a_request_needs_a_locked_period_and_only_one_may_wait(tc, closed_month, req_reopen, reopen, rows, audits):
    """Case text says 409 CLOSED_PERIOD for 'a closed period'; the spec says the opposite (only a closed period can be
    requested, a duplicate or a period that is already open is 409). The spec is followed, see RESULT section 5."""
    cp = closed_month()
    cpid = cp["close_period_id"]
    assert req_reopen(cpid).status_code == 201
    dup = req_reopen(cpid, role="FARM_OWNER")
    assert dup.status_code == 409 and dup.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert len(audits(cpid, "REOPEN_REQUEST")) == 1
    assert reopen(cpid).status_code == 200
    again = req_reopen(cpid)  # the period is open now: nothing to reopen
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert "재오픈" in again.json()["message"] or "열려" in again.json()["message"]
    assert len(audits(cpid, "REOPEN_REQUEST")) == 1


@tc("TC-FR-AUTH-22-11-IT")
def test_request_same_key_replays_and_requests_once(tc, closed_month, req_reopen, audits):
    cpid = closed_month()["close_period_id"]
    a, b = req_reopen(cpid, key="rq-same-1"), req_reopen(cpid, key="rq-same-1")
    assert a.status_code == b.status_code == 201 and a.json() == b.json()
    assert len(audits(cpid, "REOPEN_REQUEST")) == 1


@tc("TC-FR-AUTH-22-11-IT")
def test_request_same_key_other_body_is_409_no_key_is_400_and_4xx_is_not_stored(
    tc, closed_month, req_reopen, audits
):
    cpid = closed_month()["close_period_id"]
    assert req_reopen(cpid, key="rq-diff-1", body={"reason": "a"}).status_code == 201
    r = req_reopen(cpid, key="rq-diff-1", body={"reason": "b"})
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    cp2 = closed_month("2027-04")["close_period_id"]
    r = req_reopen(cp2, key=None)
    assert r.status_code == 400 and "Idempotency-Key" in field_errors(r)
    assert req_reopen(cp2, key="rq-fix-1", body={}).status_code == 400
    assert req_reopen(cp2, key="rq-fix-1", body={"reason": "고침"}).status_code == 201
    assert len(audits(cpid, "REOPEN_REQUEST")) == 1 and len(audits(cp2, "REOPEN_REQUEST")) == 1


@tc("TC-FR-AUTH-22-11-IT")
def test_request_with_a_new_key_after_a_lost_response_is_409_and_audits_once(tc, closed_month, req_reopen, audits):
    cpid = closed_month()["close_period_id"]
    assert req_reopen(cpid, key="rq-lost-1").status_code == 201
    r = req_reopen(cpid, key="rq-lost-2")
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert len(audits(cpid, "REOPEN_REQUEST")) == 1


@tc("TC-FR-AUTH-22-11-IT")
def test_concurrent_requests_with_new_keys_store_one(tc, closed_month, req_reopen, audits):
    cpid = closed_month()["close_period_id"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        out = list(pool.map(lambda i: req_reopen(cpid, key=f"rq-race-{i}"), range(4)))
    assert sorted(r.status_code for r in out) == [201, 409, 409, 409], [r.text for r in out]
    assert len(audits(cpid, "REOPEN_REQUEST")) == 1


# ---- POST /close-periods/{id}/reopen ----------------------------------------------------------------------------------

def _requested(closed_month, req_reopen, ym=MONTH, role="FARM_MANAGER"):
    cpid = closed_month(ym)["close_period_id"]
    assert req_reopen(cpid, role=role).status_code == 201
    return cpid


@tc("TC-FR-AUTH-22-03-IT", "TC-FR-AUTH-22-16-IT")
def test_owner_approves_a_request_of_the_manager(tc, closed_month, req_reopen, reopen, rows, world):
    cpid = _requested(closed_month, req_reopen)
    r = reopen(cpid, role="FARM_OWNER", body={"reason": "  승인합니다  "})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["is_active"] is False and body["reopened_at"] and body["reopen_reason"] == "승인합니다"
    assert body["reopened_by"] == str(world["users"]["FARM_OWNER"]["app_user_id"])
    row = _period(rows, cpid)
    assert row["is_active"] is False and row["reopened_at"] is not None and row["reopen_reason"] == "승인합니다"
    assert str(row["reopened_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])


@tc("TC-FR-AUTH-22-03-IT", "TC-FR-AUTH-22-18-IT")
def test_system_admin_approves_with_a_reason_and_an_extra_event_is_audited(
    tc, closed_month, req_reopen, reopen, rows, world
):
    cpid = _requested(closed_month, req_reopen, role="FARM_OWNER")  # the sole owner asked: only SYS_ADMIN can approve
    assert reopen(cpid, role="FARM_OWNER").status_code == 403  # requester != approver (ADR-0102)
    r = reopen(cpid, role="SYS_ADMIN", body={"reason": "농장주 단독 계정 승인"})
    assert r.status_code == 200, r.text
    row = _period(rows, cpid)
    assert row["is_active"] is False and str(row["reopened_by"]) == str(world["users"]["SYS_ADMIN"]["app_user_id"])
    events = _audit(rows, cpid, "APPROVE", entity="CLOSE_PERIOD_REOPEN_BY_SYS_ADMIN")
    assert len(events) == 1 and events[0]["after_value"]["reason"] == "농장주 단독 계정 승인"
    assert _audit(rows, cpid, "REOPEN")[0]["actor_role"] == "SYS_ADMIN"


@tc("TC-FR-AUTH-22-18-IT")
def test_system_admin_without_a_reason_is_400_and_the_period_stays_closed(tc, closed_month, req_reopen, reopen, rows):
    cpid = _requested(closed_month, req_reopen, role="FARM_OWNER")
    for body in (None, {}, {"reason": ""}, {"reason": "  "}):
        r = reopen(cpid, role="SYS_ADMIN", body=body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (body, r.text)
    assert _period(rows, cpid)["is_active"] is True


@tc("TC-FR-AUTH-22-03-IT")
def test_system_admin_cannot_close_a_period(tc, close_month, close_season, settled_cycle):
    assert close_month(role="SYS_ADMIN").status_code == 403
    assert close_season(settled_cycle(), role="SYS_ADMIN").status_code == 403


@tc("TC-FR-AUTH-22-03-IT")
def test_roles_without_the_approval_right_get_403(tc, closed_month, req_reopen, reopen, rows):
    cpid = _requested(closed_month, req_reopen)
    for role in DENIED_APPROVE:
        r = reopen(cpid, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    assert _period(rows, cpid)["is_active"] is True


@tc("TC-FR-AUTH-22-03-IT")
def test_other_accounts_unknown_period_prep_account_and_no_token_are_refused(
    tc, closed_month, req_reopen, reopen, world, rows, rf
):
    cpid = _requested(closed_month, req_reopen)
    assert reopen(cpid, headers=world["h_b"]).status_code == 403
    assert reopen(cpid, headers=world["h_lonely"]).status_code == 403
    assert reopen("00000000-0000-0000-0000-000000000000").status_code == 403
    assert reopen("not-a-uuid").status_code == 404
    assert reopen(cpid, query={"farm_business_id": str(world["fid_b"])}).status_code == 403
    prep = rf.insert("close_period", farm_business_id=world["prep_farm"]["farm_business_id"],
                     close_type="MONTHLY_CLOSE", period_year_month="2027-03", is_active=True,
                     reopen_requested_at="2027-04-01 10:00+09")
    r = reopen(prep["close_period_id"], headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert reopen(cpid, headers={}).status_code == 401
    assert _period(rows, cpid)["is_active"] is True and _period(rows, prep["close_period_id"])["is_active"] is True


@tc("TC-FR-AUTH-22-04-IT", "TC-FR-AUTH-22-07-IT")
def test_approval_needs_a_reason(tc, closed_month, req_reopen, reopen, rows, audits):
    cpid = _requested(closed_month, req_reopen)
    for body in (None, {}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5}, {"reason": "x" * 501},
                 {"reason": "ok", "is_active": False}, {"reason": "ok", "reopened_by": "x"}):
        r = reopen(cpid, body=body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (body, r.text)
    assert "reason" in field_errors(reopen(cpid, body={}))
    assert _period(rows, cpid)["is_active"] is True and audits(cpid, "REOPEN") == []


@tc("TC-FR-AUTH-22-07-IT")
def test_approval_is_audited_with_actor_role_reason_and_before_after(tc, closed_month, req_reopen, reopen, audits, world):
    cpid = _requested(closed_month, req_reopen)
    assert reopen(cpid, body={"reason": "승인 사유"}).status_code == 200
    a = audits(cpid, "REOPEN")
    assert len(a) == 1 and a[0]["reason"] == "승인 사유" and a[0]["actor_role"] == "FARM_OWNER"
    assert str(a[0]["performed_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    assert a[0]["before_value"]["is_active"] is True and a[0]["after_value"]["is_active"] is False
    assert a[0]["after_value"]["reopened_at"] and a[0]["before_value"]["reopened_at"] is None


@tc("TC-FR-AUTH-22-06-IT")
def test_without_a_pending_request_the_approval_is_409(tc, closed_month, reopen, rows, audits):
    cpid = closed_month()["close_period_id"]
    r = reopen(cpid)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _period(rows, cpid)["is_active"] is True and audits(cpid, "REOPEN") == []


@tc("TC-FR-AUTH-22-06-IT", "TC-FR-AUTH-22-05-IT")
def test_an_approved_request_cannot_be_approved_again_and_audits_once(
    tc, closed_month, req_reopen, reopen, audits
):
    cpid = _requested(closed_month, req_reopen)
    assert reopen(cpid, key="ro-lost-1").status_code == 200
    r = reopen(cpid, key="ro-lost-2")  # response lost, client retries with a new key
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert len(audits(cpid, "REOPEN")) == 1


@tc("TC-FR-AUTH-22-05-IT")
def test_approval_same_key_replays_and_approves_once(tc, closed_month, req_reopen, reopen, audits):
    cpid = _requested(closed_month, req_reopen)
    a, b = reopen(cpid, key="ro-same-1"), reopen(cpid, key="ro-same-1")
    assert a.status_code == b.status_code == 200 and a.json() == b.json()
    assert len(audits(cpid, "REOPEN")) == 1


@tc("TC-FR-AUTH-22-05-IT")
def test_approval_same_key_other_body_is_409_no_key_is_400_and_4xx_is_not_stored(
    tc, closed_month, req_reopen, reopen, audits
):
    cpid = _requested(closed_month, req_reopen)
    r = reopen(cpid, key=None)
    assert r.status_code == 400 and "Idempotency-Key" in field_errors(r)
    assert reopen(cpid, key="ro-fix-1", body={}).status_code == 400
    assert reopen(cpid, key="ro-fix-1", body={"reason": "고침"}).status_code == 200
    r = reopen(cpid, key="ro-fix-1", body={"reason": "다른 사유"})
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    assert len(audits(cpid, "REOPEN")) == 1


@tc("TC-FR-AUTH-22-05-IT")
def test_concurrent_approvals_with_new_keys_approve_once(tc, closed_month, req_reopen, reopen, audits):
    cpid = _requested(closed_month, req_reopen)
    with ThreadPoolExecutor(max_workers=4) as pool:
        out = list(pool.map(lambda i: reopen(cpid, key=f"ro-race-{i}"), range(4)))
    assert sorted(r.status_code for r in out) == [200, 409, 409, 409], [r.text for r in out]
    assert len(audits(cpid, "REOPEN")) == 1


@tc("TC-FR-AUTH-22-17-IT")
def test_the_requester_cannot_approve_the_own_request(tc, closed_month, req_reopen, reopen, rows, audits):
    cpid = _requested(closed_month, req_reopen, role="FARM_OWNER")
    r = reopen(cpid, role="FARM_OWNER")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _period(rows, cpid)["is_active"] is True and audits(cpid, "REOPEN") == []


@tc("TC-FR-AUTH-22-17-IT", "TC-FR-AUTH-22-16-IT")
def test_another_owner_can_approve_the_request_of_an_owner(
    tc, closed_month, req_reopen, reopen, second_owner, rows
):
    cpid = _requested(closed_month, req_reopen, role="FARM_OWNER")
    assert reopen(cpid, headers=second_owner["h"]).status_code == 200
    assert _period(rows, cpid)["is_active"] is False


@tc("TC-FR-AUTH-22-16-IT")
def test_writes_stay_409_until_the_owner_approves_then_the_month_is_open_again(
    tc, closed_month, req_reopen, reopen, world, client, rf
):
    cpid = _requested(closed_month, req_reopen)
    cycle = rf.insert("crop_cycle", farm_business_id=world["fid"], field_id=rf.insert(
        "field", farm_business_id=world["fid"])["field_id"], status="IN_PROGRESS")
    code = rf.insert("work_code")["work_code_id"]
    body = {"crop_cycle_id": cycle["crop_cycle_id"], "work_code_id": str(code), "log_date": "2027-03-10"}
    h = world["h"]["FARM_OWNER"]
    r = client.post("/api/v1/work-logs", json=body, headers=h)
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"  # still locked while pending
    assert reopen(cpid).status_code == 200
    assert client.post("/api/v1/work-logs", json=body, headers=h).status_code == 201


@tc("TC-FR-AUTH-22-16-IT")
def test_a_reopened_season_gives_the_cycle_its_status_back_and_stays_in_history(
    tc, close_season, settled_cycle, req_reopen, reopen, periods, rows
):
    c = settled_cycle()
    cp = close_season(c).json()
    assert req_reopen(cp["close_period_id"]).status_code == 201
    assert reopen(cp["close_period_id"]).status_code == 200
    assert rows("SELECT status FROM crop_cycle WHERE crop_cycle_id = %s", (c["crop_cycle_id"],))[0]["status"] == "SETTLED"
    hist = rows("SELECT previous_status, new_status FROM crop_cycle_history WHERE crop_cycle_id = %s",
                (c["crop_cycle_id"],))
    assert {"previous_status": "CLOSED", "new_status": "SETTLED"} in hist
    assert close_season(c).status_code == 201  # the season can be closed again (a new row)
    assert len(periods("SEASON_CLOSE", cycle=c["crop_cycle_id"])) == 2


# ---- GET /close-periods/reopen-requests -------------------------------------------------------------------------------

@tc("TC-FR-AUTH-22-02-IT")
def test_owner_and_manager_list_the_waiting_requests(tc, closed_month, req_reopen, list_requests, world, close_season,
                                                      settled_cycle):
    p1 = closed_month("2027-01")["close_period_id"]
    closed_month("2027-02")  # closed but no request: not listed
    assert req_reopen(p1, role="FARM_MANAGER").status_code == 201
    c = settled_cycle()
    p3 = close_season(c).json()["close_period_id"]
    assert req_reopen(p3, role="FARM_OWNER").status_code == 201
    for role in ("FARM_OWNER", "FARM_MANAGER"):
        r = list_requests({"status": "REQUESTED"}, role=role)
        assert r.status_code == 200, (role, r.text)
        data = r.json()
        assert data["total"] == 2 and len(data["items"]) == 2 and data["limit"] and data["offset"] == 0
        by_id = {i["close_period_id"]: i for i in data["items"]}
        a, b = by_id[p1], by_id[p3]
        assert a["period_year_month"] == "2027-01" and a["close_type"] == "MONTHLY_CLOSE" and a["crop_cycle_id"] is None
        assert a["requested_by"] == str(world["users"]["FARM_MANAGER"]["app_user_id"])
        assert a["request_reason"] == "마감 후 오입력 정정" and a["requested_at"]
        assert b["close_type"] == "SEASON_CLOSE" and b["crop_cycle_id"] == c["crop_cycle_id"]
        assert b["period_year_month"] is None


@tc("TC-FR-AUTH-22-02-IT")
def test_the_list_drops_approved_requests_pages_and_rejects_bad_query_values(
    tc, closed_month, req_reopen, reopen, list_requests
):
    ids = [_requested(closed_month, req_reopen, ym=f"2027-0{i}") for i in (1, 2, 3)]
    assert reopen(ids[0]).status_code == 200
    assert list_requests({"status": "REQUESTED"}).json()["total"] == 2
    assert list_requests().json()["total"] == 2  # REQUESTED is the default
    page = list_requests({"limit": 1, "offset": 1}).json()
    assert page["total"] == 2 and len(page["items"]) == 1 and page["limit"] == 1 and page["offset"] == 1
    for bad in ({"status": "APPROVED"}, {"status": ""}, {"limit": 0}, {"limit": 501}, {"offset": -1}):
        r = list_requests(bad)
        assert r.status_code in (400, 422), (bad, r.text)


@tc("TC-FR-AUTH-22-02-IT")
def test_the_list_is_limited_to_the_farm_and_refused_to_other_roles_and_accounts(
    tc, closed_month, req_reopen, list_requests, world
):
    _requested(closed_month, req_reopen)
    for role in ("FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = list_requests(role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    assert list_requests(headers=world["h_b"]).status_code == 403  # farm B owner asking for farm A
    assert list_requests(headers=world["h_lonely"]).status_code == 403
    own = list_requests(headers=world["h_b"], farm=world["fid_b"])
    assert own.status_code == 200 and own.json()["total"] == 0
    assert list_requests(farm=False).status_code == 400  # the farm is required
    assert list_requests(headers={}).status_code == 401


# ---- GET /approvals/pending (FR-AUTH-22 row of the endpoint table; the endpoint is owned by WO-305) --------------------

@tc("TC-FR-AUTH-22-01-IT")
def test_the_unified_pending_list_answers_for_a_role_with_the_right(tc, get_pending, world):
    r = get_pending({"farm_business_id": str(world["fid"])})
    assert r.status_code == 200, r.text
    data = r.json()
    assert isinstance(data["items"], list) and {"total", "limit", "offset"} <= set(data)


@tc("TC-FR-AUTH-22-13-IT")
def test_the_unified_pending_list_is_empty_for_roles_without_a_sales_right_and_refuses_other_accounts(
    tc, get_pending, world
):
    for role in ("FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"):
        # WO-413 (ADR-0063 item 4, ADR-0180 section 3, QA-D-066): was ``403 PERMISSION_DENIED`` for these three roles
        r = get_pending({"farm_business_id": str(world["fid"])}, role=role)
        assert r.status_code == 200 and r.json()["items"] == [], (role, r.text)
    assert get_pending({"farm_business_id": str(world["fid"])}, headers=world["h_b"]).status_code == 403
    assert get_pending({"farm_business_id": str(world["fid"])}, headers=world["h_lonely"]).status_code == 403
