"""POST /work-plans/{id}/reassign and the assignee candidate rule (FR-PLAN-05, FR-PLAN-02; ADR-0051/0096/0108/0168).

Reassignment changes ``work_plan.assignee_id`` and nothing else; ``work_log`` authorship is never touched (ADR-0051).

TC-FR-PLAN-02-12 note: the case text says 400 for a non-candidate, the approved API spec Core v1.26 section 0.0.15 C
says 422 (PD-07: the spec is the reference). These tests assert the spec (422 UNPROCESSABLE) and RESULT-WO-202 asks qa
to correct the case.

@trace FR-PLAN-05, FR-PLAN-02
"""
from __future__ import annotations

import uuid

import pytest
from plan_tcmark import API, NOBODY, field_errors, tc


def _re(client, world, plan, body, role="FARM_OWNER", params=None):
    return client.post(f"{API}/{plan['work_plan_id']}/reassign", params=params, json=body, headers=world["h"][role])


def _db(rows, plan):
    return rows("SELECT * FROM work_plan WHERE work_plan_id=%s", (plan["work_plan_id"],))[0]


def _hist(rows, plan):
    return rows("SELECT * FROM work_plan_history WHERE work_plan_id=%s ORDER BY changed_at", (plan["work_plan_id"],))


@pytest.fixture()
def scene(world, mk_cycle, assign, mk_plan):
    """A cycle with the field worker and the farm manager assigned, and a plan assigned to the field worker."""
    c = mk_cycle()
    fw, fm = world["users"]["FIELD_WORKER"], world["users"]["FARM_MANAGER"]
    assign(c, fw)
    assign(c, fm)
    return {"cycle": c, "fw": fw, "fm": fm, "plan": mk_plan(c, assignee=fw)}


# @trace FR-PLAN-05
@tc("TC-FR-PLAN-05-02-IT", "TC-FR-PLAN-05-08-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_reassign_before_execution(tc, role, client, world, scene, rows):
    p, fm = scene["plan"], scene["fm"]
    r = _re(client, world, p, {"new_assignee_id": str(fm["app_user_id"]), "reason": "담당자 휴가"}, role=role,
            params={"farm_business_id": str(world["fid"])})
    assert r.status_code == 200, r.text
    assert r.json()["assignee_id"] == str(fm["app_user_id"]) and r.json()["status"] == "PLANNED"
    db = _db(rows, p)
    assert str(db["assignee_id"]) == str(fm["app_user_id"])
    (h,) = _hist(rows, p)
    assert h["changed_field"] == "assignee_id" and h["reason"] == "담당자 휴가"
    assert h["before_value"] == str(scene["fw"]["app_user_id"]) and h["after_value"] == str(fm["app_user_id"])
    assert str(h["changed_by"]) == str(world["users"][role]["app_user_id"]) and h["changed_at"] is not None
    for k in ("planned_date", "target_quantity", "expected_cost_amount", "work_code_id", "status", "crop_cycle_id"):
        assert db[k] == p[k], k  # nothing but the assignee moved


# @trace FR-PLAN-05
@tc("TC-FR-PLAN-05-08-IT")
def test_reassign_a_delayed_plan_and_a_plan_without_assignee(tc, client, world, scene, mk_plan, rows):
    fm = scene["fm"]
    d = mk_plan(scene["cycle"], assignee=scene["fw"], status="DELAYED")
    assert _re(client, world, d, {"new_assignee_id": str(fm["app_user_id"]), "reason": "지연"}).status_code == 200
    n = mk_plan(scene["cycle"])
    assert _re(client, world, n, {"new_assignee_id": str(fm["app_user_id"]), "reason": "첫 지정"}).status_code == 200
    (h,) = _hist(rows, n)
    assert h["before_value"] is None and h["after_value"] == str(fm["app_user_id"])


# @trace FR-PLAN-05
@tc("TC-FR-PLAN-05-03-IT")
def test_reassign_validation_is_400(tc, client, world, scene, rows):
    p, fm = scene["plan"], scene["fm"]
    good = {"new_assignee_id": str(fm["app_user_id"]), "reason": "사유"}
    for key in ("new_assignee_id", "reason"):
        r = _re(client, world, p, {k: v for k, v in good.items() if k != key})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED" and key in field_errors(r), r.text
    for b in ({"new_assignee_id": "not-a-uuid", "reason": "x"}, {"new_assignee_id": None, "reason": "x"},
              {"new_assignee_id": 5, "reason": "x"}, {"new_assignee_id": str(fm["app_user_id"]), "reason": ""},
              {"new_assignee_id": str(fm["app_user_id"]), "reason": "  "},
              {"new_assignee_id": str(fm["app_user_id"]), "reason": None},
              {"new_assignee_id": str(fm["app_user_id"]), "reason": 7},
              {**good, "planned_date": "2027-06-01"}, {**good, "status": "COMPLETED"}, {}):
        r = _re(client, world, p, b)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (b, r.status_code, r.text)
    r = _re(client, world, p, {"new_assignee_id": str(scene["fw"]["app_user_id"]), "reason": "same"})  # same person
    assert r.status_code == 400 and "new_assignee_id" in field_errors(r), r.text
    assert str(_db(rows, p)["assignee_id"]) == str(scene["fw"]["app_user_id"]) and _hist(rows, p) == []


# @trace FR-PLAN-05
@tc("TC-FR-PLAN-05-04-IT")
def test_reassign_reason_mandatory_and_audit_before_after(tc, client, world, scene, rows):
    p, fm = scene["plan"], scene["fm"]
    assert _re(client, world, p, {"new_assignee_id": str(fm["app_user_id"])}).status_code == 400
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='work_plan' AND entity_id=%s",
                (p["work_plan_id"],))[0]["n"] == 0
    r = _re(client, world, p, {"new_assignee_id": str(fm["app_user_id"]), "reason": "배정 변경"}, role="FARM_MANAGER")
    assert r.status_code == 200, r.text
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='work_plan' AND entity_id=%s", (p["work_plan_id"],))
    assert a["action_type"] == "UPDATE" and a["reason"] == "배정 변경" and a["actor_role"] == "FARM_MANAGER"
    assert a["before_value"]["assignee_id"] == str(scene["fw"]["app_user_id"])
    assert a["after_value"]["assignee_id"] == str(fm["app_user_id"])
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])


# @trace FR-PLAN-05
@tc("TC-FR-PLAN-05-09-IT")
def test_executed_plan_is_409_and_work_log_author_is_unchanged(tc, client, world, scene, mk_log, rows):
    p, fm, fw = scene["plan"], scene["fm"], scene["fw"]
    log = mk_log(p, fw)  # a work log is linked: the plan has been executed (even if still PLANNED, partial record)
    r = _re(client, world, p, {"new_assignee_id": str(fm["app_user_id"]), "reason": "변경"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert str(_db(rows, p)["assignee_id"]) == str(fw["app_user_id"]) and _hist(rows, p) == []
    assert str(rows("SELECT user_id FROM work_log WHERE work_log_id=%s", (log["work_log_id"],))[0]["user_id"]) == str(
        fw["app_user_id"])
    done = p  # now a COMPLETED plan with its log
    done_plan = rows("UPDATE work_plan SET status='COMPLETED' WHERE work_plan_id=%s RETURNING *", (p["work_plan_id"],))
    assert done_plan[0]["status"] == "COMPLETED"
    r = _re(client, world, done, {"new_assignee_id": str(fm["app_user_id"]), "reason": "변경"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert str(rows("SELECT user_id FROM work_log WHERE work_log_id=%s", (log["work_log_id"],))[0]["user_id"]) == str(
        fw["app_user_id"])


# @trace FR-PLAN-05
@tc("TC-FR-PLAN-05-09-IT")
def test_reassigning_another_plan_never_touches_any_work_log(tc, client, world, scene, mk_plan, mk_log, rows):
    fm, fw = scene["fm"], scene["fw"]
    other = mk_plan(scene["cycle"], assignee=fw)
    executed = mk_plan(scene["cycle"], assignee=fw)
    log = mk_log(executed, fw)
    before = rows("SELECT * FROM work_log WHERE work_log_id=%s", (log["work_log_id"],))[0]
    assert _re(client, world, other, {"new_assignee_id": str(fm["app_user_id"]), "reason": "x"}).status_code == 200
    assert rows("SELECT * FROM work_log WHERE work_log_id=%s", (log["work_log_id"],))[0] == before
    assert rows("SELECT count(*) AS n FROM work_log_history WHERE work_log_id=%s", (log["work_log_id"],))[0]["n"] == 0  # the correction flow is not used
    # a cancelled log does not count as execution
    cancelled = mk_plan(scene["cycle"], assignee=fw)
    mk_log(cancelled, fw, cancelled=True)
    assert _re(client, world, cancelled, {"new_assignee_id": str(fm["app_user_id"]), "reason": "x"}).status_code == 200


# @trace FR-PLAN-05
@tc("TC-FR-PLAN-05-09-IT")
def test_cancelled_plan_cannot_be_reassigned(tc, client, world, scene, mk_plan):
    q = mk_plan(scene["cycle"], assignee=scene["fw"], status="CANCELLED")
    r = _re(client, world, q, {"new_assignee_id": str(scene["fm"]["app_user_id"]), "reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"


# @trace FR-PLAN-05
@tc("TC-FR-PLAN-05-02-IT")
def test_reassign_permissions(tc, client, world, scene, rows):
    p, fm = scene["plan"], scene["fm"]
    body = {"new_assignee_id": str(fm["app_user_id"]), "reason": "x"}
    for role in ("FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = _re(client, world, p, body, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    assert client.post(f"{API}/{p['work_plan_id']}/reassign", json=body, headers=world["h_b"]).status_code == 403
    assert _re(client, world, p, body, params={"farm_business_id": str(world["fid_b"])}).status_code == 403
    assert client.post(f"{API}/{p['work_plan_id']}/reassign", json=body).status_code == 401
    assert client.post(f"{API}/{NOBODY}/reassign", json=body, headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert str(_db(rows, p)["assignee_id"]) == str(scene["fw"]["app_user_id"])


# @trace FR-PLAN-05
@tc("TC-FR-PLAN-05-02-IT")
def test_reassign_in_a_season_closed_cycle_is_closed_period(tc, client, world, scene, rf):
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=scene["cycle"]["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    r = _re(client, world, scene["plan"], {"new_assignee_id": str(scene["fm"]["app_user_id"]), "reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-12-IT")
def test_assignee_candidates_are_assigned_field_workers_and_managers_only(tc, client, world, scene, mk_plan, assign,
                                                                          rows, admin):
    """TC-FR-PLAN-02-12: not assigned / ACCOUNT_MANAGER -> not a candidate (spec 422; the case text says 400);
    an assigned FIELD_WORKER -> 200."""
    from factories.memberships import add_membership
    from factories.users import create_user

    p, c = scene["plan"], scene["cycle"]
    am, unassigned = world["users"]["ACCOUNT_MANAGER"], world["fw2"]
    assign(c, am)
    revoked = create_user(admin, role="FIELD_WORKER")
    add_membership(admin, revoked, world["fid"], "FIELD_WORKER")
    assign(c, revoked, revoked=True)
    for bad in (unassigned, am, revoked, world["fw_b"], world["users"]["FARM_OWNER"], world["users"]["SALES_MANAGER"]):
        r = _re(client, world, p, {"new_assignee_id": str(bad["app_user_id"]), "reason": "x"})
        assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE", (bad["user_id"], r.status_code, r.text)
        assert "new_assignee_id" in field_errors(r)
    r = _re(client, world, p, {"new_assignee_id": str(uuid.uuid4()), "reason": "x"})
    assert r.status_code == 422
    assert str(_db(rows, p)["assignee_id"]) == str(scene["fw"]["app_user_id"]) and _hist(rows, p) == []
    assign(c, unassigned)  # now assigned: 200
    r = _re(client, world, p, {"new_assignee_id": str(unassigned["app_user_id"]), "reason": "x"})
    assert r.status_code == 200 and r.json()["assignee_id"] == str(unassigned["app_user_id"])
    # PATCH never changes the assignee (reassignment has its own endpoint and rules)
    r = client.patch(f"{API}/{p['work_plan_id']}", json={"assignee_id": str(scene["fm"]["app_user_id"])},
                     headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400 and "assignee_id" in field_errors(r)
