"""POST /quality-grade-changes/{history_id}/approve and /reject (FR-QUAL-04; ADR-0056 requester != approver, ADR-0105
no retroactive pricing, ADR-0059 idempotency, BMD-0017, ADR-0178 section 1; API spec Extended v1.10 sections 0.5, 4).

Both are approval endpoints of API spec 0.5.3: Idempotency-Key, prep-account block, closing lock before the state check,
new-key retry without a second effect.

@trace FR-QUAL-04
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from qc_tcmark import NOBODY, field_errors, tc


def _h(rows, hid):
    (row,) = rows("SELECT * FROM quality_test_history WHERE history_id=%s", (hid,))
    return row


def _t(rows, qid):
    (row,) = rows("SELECT * FROM quality_test WHERE quality_test_id=%s", (qid,))
    return row


def _audit(rows, hid, action):
    return rows("SELECT * FROM audit_log WHERE entity_type='quality_test_history' AND entity_id=%s AND action_type=%s",
                (hid, action))


# ---- approve --------------------------------------------------------------------------------------------------------

@tc("TC-FR-QUAL-04-04-IT")
@pytest.mark.parametrize("approver,requester", [("FARM_OWNER", "FARM_MANAGER"), ("FARM_MANAGER", "FARM_OWNER")])
def test_approve_by_permitted_roles_updates_history_and_the_grade(
    tc, approver, requester, mk_test, request_change, decide, grades, world, rows
):
    _, q = mk_test(official="GRADE1")
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"], role=requester).json()
    r = decide(h["history_id"], "approve", role=approver)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["approval_status"] == "APPROVED" and j["affects_existing_sales"] is False
    assert j["approved_by"] == str(world["users"][approver]["app_user_id"]) and j["approved_at"] is not None
    row = _h(rows, h["history_id"])
    assert row["approval_status"] == "APPROVED" and str(row["approved_by"]) == j["approved_by"]
    assert row["approved_at"] is not None
    t = _t(rows, q["quality_test_id"])
    assert str(t["official_grade_detail_id"]) == grades["PREMIUM"]
    assert t["updated_at"] > q_updated(q)
    assert j["quality_test"]["official_grade"]["detail_code"] == "PREMIUM"


def q_updated(q):
    from datetime import datetime

    return datetime.fromisoformat(q["updated_at"])


@tc("TC-FR-QUAL-04-04-IT")
def test_approving_a_buyer_change_leaves_the_official_grade_alone(
    tc, mk_test, request_change, decide, grades, buyer_grades, rows
):
    _, q = mk_test(official="GRADE1", buyer=buyer_grades[0])
    h = request_change(q["quality_test_id"], "BUYER", buyer_grades[1]).json()
    assert decide(h["history_id"], "approve").status_code == 200
    t = _t(rows, q["quality_test_id"])
    assert str(t["buyer_grade_detail_id"]) == buyer_grades[1] and str(t["official_grade_detail_id"]) == grades["GRADE1"]


@tc("TC-FR-QUAL-04-05-IT")
def test_approve_again_or_after_reject_is_409_and_nothing_changes(
    tc, pending, decide, mk_test, request_change, grades, rows
):
    _, _q, h = pending
    assert decide(h["history_id"], "approve").status_code == 200
    again = decide(h["history_id"], "approve")
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION", again.text
    assert len(_audit(rows, h["history_id"], "APPROVE")) == 1
    requester = decide(h["history_id"], "approve", role="FARM_MANAGER")  # the requester: refused before any state talk
    assert requester.status_code == 403
    _, q2 = mk_test()
    h2 = request_change(q2["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).json()
    assert decide(h2["history_id"], "reject", body={"reason": "아님"}).status_code == 200
    late = decide(h2["history_id"], "approve")
    assert late.status_code == 409 and late.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _h(rows, h2["history_id"])["approval_status"] == "REJECTED"
    assert str(_t(rows, q2["quality_test_id"])["official_grade_detail_id"]) == grades["GRADE1"]


@tc("TC-FR-QUAL-04-17-IT")
@pytest.mark.parametrize("who", ["FARM_MANAGER", "FARM_OWNER"])
def test_the_requester_cannot_approve_or_reject_his_own_request(
    tc, who, mk_test, request_change, decide, grades, rows
):
    _, q = mk_test(official="GRADE1")
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"], role=who).json()
    own = decide(h["history_id"], "approve", role=who)
    assert own.status_code == 403 and own.json()["error_code"] == "PERMISSION_DENIED", own.text
    own_reject = decide(h["history_id"], "reject", role=who, body={"reason": "스스로"})
    assert own_reject.status_code == 403
    row = _h(rows, h["history_id"])
    assert row["approval_status"] == "PENDING" and row["approved_by"] is None
    assert str(_t(rows, q["quality_test_id"])["official_grade_detail_id"]) == grades["GRADE1"]
    assert _audit(rows, h["history_id"], "APPROVE") == []
    other = "FARM_OWNER" if who == "FARM_MANAGER" else "FARM_MANAGER"
    assert decide(h["history_id"], "approve", role=other).status_code == 200  # another identity clears it


@tc("TC-FR-QUAL-04-04-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
@pytest.mark.parametrize("role", ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_roles_without_quality_approve_are_403(tc, action, body, role, pending, decide, rows):
    _, _q, h = pending
    r = decide(h["history_id"], action, role=role, body=body)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _h(rows, h["history_id"])["approval_status"] == "PENDING"


@tc("TC-FR-QUAL-04-04-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_other_farm_unknown_malformed_and_no_token(tc, action, body, pending, decide, client, world, rows):
    _, _q, h = pending
    assert decide(h["history_id"], action, headers=world["h_b"], body=body).status_code == 403
    assert decide(h["history_id"], action, headers=world["h_lonely"], body=body).status_code == 403
    assert decide(NOBODY, action, body=body).status_code == 403
    assert decide("abc", action, body=body).status_code == 404
    r = client.post(f"/api/v1/quality-grade-changes/{h['history_id']}/{action}", headers={"Idempotency-Key": "x-1"},
                    **({} if body is None else {"json": body}))
    assert r.status_code == 401
    assert _h(rows, h["history_id"])["approval_status"] == "PENDING"


@tc("TC-FR-QUAL-04-04-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_a_prep_account_cannot_decide(tc, action, body, mk_cycle, rf, decide, grades, world, rows):
    cycle = mk_cycle(farm="PREP")
    harvest = rf.insert("harvest_log", crop_cycle_id=cycle["crop_cycle_id"], harvest_date="2027-05-10",
                        raw_harvest_qty=100, moisture_percent=15)
    q = rf.insert("quality_test", harvest_log_id=harvest["harvest_log_id"], crop_cycle_id=cycle["crop_cycle_id"],
                  test_date="2027-05-10", moisture_percent=15)
    h = rf.insert("quality_test_history", quality_test_id=q["quality_test_id"], approval_status="PENDING",
                  grade_type="OFFICIAL", new_grade_code="PREMIUM", changed_by=world["users"]["FARM_MANAGER"]["app_user_id"])
    r = decide(h["history_id"], action, headers=world["h_prep"], body=body)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _h(rows, h["history_id"])["approval_status"] == "PENDING"


@tc("TC-FR-QUAL-04-05-IT")
def test_a_cancelled_test_cannot_have_its_request_decided(
    tc, pending, decide, rows
):
    _, q, h = pending
    rows("UPDATE quality_test SET cancelled_at=now(), cancel_reason='x' WHERE quality_test_id=%s", (q["quality_test_id"],))
    r = decide(h["history_id"], "approve")
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _h(rows, h["history_id"])["approval_status"] == "PENDING"


@tc("TC-FR-QUAL-04-05-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_a_closed_month_is_409_closed_period_before_the_state_check(
    tc, action, body, mk_test, request_change, decide, grades, lock_month, rows
):
    _, q = mk_test(test_date="2027-07-10")
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).json()
    rows("UPDATE quality_test_history SET approval_status='APPROVED' WHERE history_id=%s", (h["history_id"],))
    lock_month("2027-07")
    r = decide(h["history_id"], action, body=body)  # settled AND closed: the closing answer comes first
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _h(rows, h["history_id"])["approval_status"] == "APPROVED"  # untouched (the seeded state)


@tc("TC-FR-QUAL-04-05-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_a_closed_season_is_409_closed_period_and_changes_nothing(
    tc, action, body, mk_test, request_change, decide, grades, lock_season, rows
):
    c, q = mk_test()
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).json()
    lock_season(c)
    r = decide(h["history_id"], action, body=body)
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _h(rows, h["history_id"])["approval_status"] == "PENDING"
    assert str(_t(rows, q["quality_test_id"])["official_grade_detail_id"]) == grades["GRADE1"]


@tc("TC-FR-QUAL-04-04-IT")
def test_optimistic_lock_on_the_quality_test(tc, pending, decide, rows):
    _, q, h = pending
    stale = decide(h["history_id"], "approve", body={"expected_updated_at": "2020-01-01T00:00:00+00:00"})
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE", stale.text
    assert _h(rows, h["history_id"])["approval_status"] == "PENDING"
    ok = decide(h["history_id"], "approve", body={"expected_updated_at": q["updated_at"]})
    assert ok.status_code == 200, ok.text


@tc("TC-FR-QUAL-04-04-IT")
def test_unknown_body_fields_are_400(tc, pending, decide, rows):
    _, _q, h = pending
    r = decide(h["history_id"], "approve", body={"approval_status": "APPROVED", "approved_by": NOBODY})
    assert r.status_code == 400, r.text
    assert _h(rows, h["history_id"])["approval_status"] == "PENDING"


# ---- reject ---------------------------------------------------------------------------------------------------------

@tc("TC-FR-QUAL-04-06-IT")
@pytest.mark.parametrize("approver,requester", [("FARM_OWNER", "FARM_MANAGER"), ("FARM_MANAGER", "FARM_OWNER")])
def test_reject_by_permitted_roles_keeps_the_grade(
    tc, approver, requester, mk_test, request_change, decide, grades, world, rows
):
    _, q = mk_test(official="GRADE1")
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"], role=requester, reason="요청 사유").json()
    r = decide(h["history_id"], "reject", role=approver, body={"reason": "근거 부족"})
    assert r.status_code == 200, r.text
    assert r.json()["approval_status"] == "REJECTED" and r.json()["affects_existing_sales"] is False
    row = _h(rows, h["history_id"])
    assert row["approval_status"] == "REJECTED" and str(row["approved_by"]) == str(world["users"][approver]["app_user_id"])
    assert row["approved_at"] is not None
    assert row["reason"] == "요청 사유"  # the request reason is kept; the reject reason lives in the audit row
    t = _t(rows, q["quality_test_id"])
    assert str(t["official_grade_detail_id"]) == grades["GRADE1"]
    assert t["approved_by"] is None  # a rejection never touches the test row


@tc("TC-FR-QUAL-04-07-IT")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5},
                                  {"reason": "x" * 501}])
def test_reject_reason_violations_are_400(tc, body, pending, decide, rows):
    _, _q, h = pending
    r = decide(h["history_id"], "reject", body=body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert "reason" in field_errors(r)
    assert _h(rows, h["history_id"])["approval_status"] == "PENDING"


@tc("TC-FR-QUAL-04-07-IT")
def test_reject_without_any_body_is_400(tc, pending, decide, rows):
    _, _q, h = pending
    r = decide(h["history_id"], "reject")
    assert r.status_code == 400, r.text
    assert _h(rows, h["history_id"])["approval_status"] == "PENDING"


@tc("TC-FR-QUAL-04-08-IT")
def test_reject_again_or_after_approve_is_409_and_nothing_changes(tc, pending, decide, rows):
    _, _q, h = pending
    assert decide(h["history_id"], "reject", body={"reason": "아님"}).status_code == 200
    again = decide(h["history_id"], "reject", body={"reason": "또"})
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION", again.text
    assert len(_audit(rows, h["history_id"], "REJECT")) == 1


@tc("TC-FR-QUAL-04-08-IT")
def test_reject_after_approve_is_409_and_the_grade_stays_approved(
    tc, mk_test, request_change, decide, grades, rows
):
    _, q = mk_test()
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).json()
    assert decide(h["history_id"], "approve").status_code == 200
    r = decide(h["history_id"], "reject", role="FARM_OWNER", body={"reason": "번복"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _h(rows, h["history_id"])["approval_status"] == "APPROVED"
    assert str(_t(rows, q["quality_test_id"])["official_grade_detail_id"]) == grades["PREMIUM"]


@tc("TC-FR-QUAL-04-09-IT")
def test_reject_audit_row_has_actor_role_reason_and_before_after(tc, pending, decide, world, rows):
    _, _q, h = pending
    assert decide(h["history_id"], "reject", body={"reason": ""}).status_code == 400
    assert _audit(rows, h["history_id"], "REJECT") == []
    assert decide(h["history_id"], "reject", role="FARM_OWNER", body={"reason": "근거 없음"}).status_code == 200
    (a,) = _audit(rows, h["history_id"], "REJECT")
    assert str(a["performed_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    assert a["actor_role"] == "FARM_OWNER" and a["reason"] == "근거 없음"
    assert a["before_value"]["approval_status"] == "PENDING" and a["after_value"]["approval_status"] == "REJECTED"


@tc("TC-FR-QUAL-04-04-IT")
def test_approve_audit_row_has_actor_role_and_before_after(tc, pending, decide, world, rows):
    _, _q, h = pending
    assert decide(h["history_id"], "approve", body={"comment": "확인"}).status_code == 200
    (a,) = _audit(rows, h["history_id"], "APPROVE")
    assert a["actor_role"] == "FARM_OWNER" and str(a["performed_by"]) == str(
        world["users"]["FARM_OWNER"]["app_user_id"])
    assert a["before_value"]["approval_status"] == "PENDING" and a["after_value"]["approval_status"] == "APPROVED"
    assert a["reason"] == "확인"


# ---- idempotency (5 kinds, API spec 0.5.3 / Extended 0.5), both endpoints ------------------------------------------

_ACTIONS = [("approve", None, {"comment": "a"}, {"comment": "b"}),
            ("reject", {"reason": "첫째"}, {"reason": "첫째"}, {"reason": "둘째"})]


@tc("TC-FR-QUAL-04-04-IT")
@pytest.mark.parametrize("action,_b,body,other", _ACTIONS)
def test_same_key_same_body_replays_the_first_response_and_decides_once(
    tc, action, _b, body, other, pending, decide, rows
):
    _, _q, h = pending
    first = decide(h["history_id"], action, key="same-" + action, body=body)
    second = decide(h["history_id"], action, key="same-" + action, body=body)
    assert first.status_code == 200 and second.status_code == 200
    assert second.json() == first.json()
    assert len(_audit(rows, h["history_id"], action.upper())) == 1


@tc("TC-FR-QUAL-04-04-IT")
@pytest.mark.parametrize("action,_b,body,other", _ACTIONS)
def test_same_key_with_another_body_is_409_idempotency_conflict(
    tc, action, _b, body, other, pending, decide, rows
):
    _, _q, h = pending
    assert decide(h["history_id"], action, key="diff-" + action, body=body).status_code == 200
    r = decide(h["history_id"], action, key="diff-" + action, body=other)
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT", r.text
    assert len(_audit(rows, h["history_id"], action.upper())) == 1


@tc("TC-FR-QUAL-04-04-IT")
@pytest.mark.parametrize("action,_b,body,other", _ACTIONS)
def test_missing_key_is_400_and_nothing_changes(tc, action, _b, body, other, pending, decide, rows):
    _, _q, h = pending
    r = decide(h["history_id"], action, key=None, body=body)
    assert r.status_code == 400, r.text
    assert _h(rows, h["history_id"])["approval_status"] == "PENDING"
    assert _audit(rows, h["history_id"], action.upper()) == []


@tc("TC-FR-QUAL-04-04-IT")
@pytest.mark.parametrize("action,_b,body,other", _ACTIONS)
def test_new_key_retry_after_a_lost_response_does_not_decide_twice(
    tc, action, _b, body, other, pending, decide, rows
):
    _, _q, h = pending
    assert decide(h["history_id"], action, key="lost-1-" + action, body=body).status_code == 200
    again = decide(h["history_id"], action, key="lost-2-" + action, body=body)  # the client never saw the answer
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION", again.text
    assert len(_audit(rows, h["history_id"], action.upper())) == 1


@tc("TC-FR-QUAL-04-04-IT")
@pytest.mark.parametrize("action,_b,body,other", _ACTIONS)
def test_parallel_calls_with_new_keys_decide_once(tc, action, _b, body, other, pending, client, world, rows):
    _, _q, h = pending

    def go(i):
        hdr = dict(world["h"]["FARM_OWNER"])
        hdr["Idempotency-Key"] = f"par-{action}-{i}-{h['history_id']}"
        return client.post(f"/api/v1/quality-grade-changes/{h['history_id']}/{action}", headers=hdr,
                           **({"json": body} if body else {})).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = sorted(pool.map(go, range(4)))
    assert codes == [200, 409, 409, 409]
    assert len(_audit(rows, h["history_id"], action.upper())) == 1


@tc("TC-FR-QUAL-04-04-IT")
@pytest.mark.parametrize("action,body", [("approve", None), ("reject", {"reason": "사유"})])
def test_a_4xx_answer_is_not_stored_so_the_same_key_can_be_resent(tc, action, body, pending, decide):
    _, _q, h = pending
    denied = decide(h["history_id"], action, role="SALES_MANAGER", key="retry-4xx-" + action, body=body)
    assert denied.status_code == 403
    fixed = decide(h["history_id"], action, role="FARM_OWNER", key="retry-4xx-" + action, body=body)
    assert fixed.status_code == 200
