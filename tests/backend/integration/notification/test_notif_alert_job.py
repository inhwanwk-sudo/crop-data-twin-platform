"""The ``overdue_plan_alert`` job and the work-plan hooks it uses (FR-PLAN-06; ADR-0052, ADR-0064, ADR-0083, ADR-0086,
ADR-0173).

One notification per overdue plan and assignee (DB unique index), only business text in the body (FR-AUTH-04).

@trace FR-PLAN-06
"""
from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

import pytest
from notif_tcmark import API, tc, today_seoul

FORBIDDEN = re.compile(r"원가|금액|단가|가격|비용|손익|매출|수익|\d\s*원|123456|expected_cost")


class Clock:
    def __init__(self, now: datetime):
        self._now = now

    def now(self) -> datetime:
        return self._now


def run_scan(engine, now: datetime | None = None):
    from app.modules.notification import scan_overdue_plans

    with engine.begin() as conn:
        return scan_overdue_plans(conn, now or datetime.now(UTC))


def notes_of(rows, plan):
    return rows("SELECT * FROM notification_log WHERE related_entity_id = %s AND notification_type = 'WORK_PLAN_OVERDUE'",
                (plan["work_plan_id"],))


@pytest.fixture()
def scene(world, mk_cycle, assign, mk_plan):
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    return {"cycle": c, "fw": fw, "plan": mk_plan(c, assignee=fw, days_ago=2)}


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-10-IT")
def test_the_assignee_gets_exactly_one_notification_and_can_read_it(tc, client, engine, world, scene, rows):
    plan, fw = scene["plan"], scene["fw"]
    run_scan(engine)
    got = notes_of(rows, plan)
    assert len(got) == 1
    n = got[0]
    assert n["recipient_user_id"] == fw["app_user_id"] and n["delivery_status"] == "PENDING"
    assert n["trigger_domain"] == "DOM-04" and n["related_entity_type"] == "work_plan" and n["channel"] == "PUSH"
    assert n["attempt_count"] == 0 and n["next_attempt_at"] is None
    # the assignee sees it in the inbox, nobody else of the account does
    mine = client.get(f"{API}/me/notifications", headers=world["h"]["FIELD_WORKER"]).json()["items"]
    assert str(n["notification_id"]) in {i["notification_id"] for i in mine}
    for other in ("FARM_OWNER", "FARM_MANAGER"):
        theirs = client.get(f"{API}/me/notifications", headers=world["h"][other]).json()["items"]
        assert str(n["notification_id"]) not in {i["notification_id"] for i in theirs}
    assert str(plan["work_plan_id"]) in {i["related_entity_id"] for i in mine}
    r = client.patch(f"{API}/me/notifications/{n['notification_id']}/read", headers=world["h"]["FIELD_WORKER"])
    assert r.status_code == 200 and r.json()["delivery_status"] == "READ"


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-10-IT")
def test_running_twice_the_same_day_or_the_next_day_creates_one_notification(tc, engine, scene, rows):
    plan = scene["plan"]
    now = datetime.now(UTC)
    first = run_scan(engine, now)
    second = run_scan(engine, now + timedelta(hours=1))
    third = run_scan(engine, now + timedelta(days=1))
    assert len(notes_of(rows, plan)) == 1
    assert first.notified >= 1 and second.notified == 0 and third.notified == 0


# @trace FR-PLAN-06
def test_two_concurrent_inserts_cannot_double_notify(engine, scene, rows):
    """The unique index (ADR-0173), not the scan's own check, is the guarantee."""
    from app.modules.notification import create_notification

    plan, fw = scene["plan"], scene["fw"]
    run_scan(engine)
    with engine.begin() as conn:
        again = create_notification(
            conn, recipient_user_id=fw["app_user_id"], trigger_domain="DOM-04", notification_type="WORK_PLAN_OVERDUE",
            related_entity_type="work_plan", related_entity_id=plan["work_plan_id"], message="중복", dedupe=True,
        )
    assert again is None and len(notes_of(rows, plan)) == 1


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-10-IT")
def test_body_has_business_summary_only_no_money(tc, engine, scene, rows):
    plan = scene["plan"]
    run_scan(engine)
    n = notes_of(rows, plan)[0]
    blob = " ".join([n["message"] or "", str(n["related_data"] or ""), str(n["type"] or ""), str(n["level"] or "")])
    assert n["message"] and not FORBIDDEN.search(blob)
    assert plan["planned_date"].isoformat() in n["message"] or "예정" in n["message"]


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-10-IT")
def test_plan_becomes_delayed_with_history_and_audit(tc, engine, scene, rows):
    plan = scene["plan"]
    run_scan(engine)
    assert rows("SELECT status FROM work_plan WHERE work_plan_id = %s", (plan["work_plan_id"],))[0]["status"] == "DELAYED"
    h = rows("SELECT * FROM work_plan_history WHERE work_plan_id = %s AND changed_field = 'status'", (plan["work_plan_id"],))
    assert len(h) == 1 and h[0]["before_value"] == "PLANNED" and h[0]["after_value"] == "DELAYED"
    a = rows("SELECT * FROM audit_log WHERE entity_type = 'work_plan' AND entity_id = %s AND action_type = 'UPDATE'",
             (plan["work_plan_id"],))
    assert len(a) == 1 and a[0]["after_value"]["status"] == "DELAYED"
    run_scan(engine)  # already DELAYED: no second history row
    assert len(rows("SELECT 1 FROM work_plan_history WHERE work_plan_id = %s AND changed_field = 'status'",
                    (plan["work_plan_id"],))) == 1


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-10-IT")
def test_nothing_for_plans_that_are_not_overdue(tc, engine, world, mk_cycle, assign, mk_plan, mk_log, rows):
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    logged = mk_plan(c, assignee=fw, days_ago=2)
    mk_log(logged, fw)
    others = [mk_plan(c, assignee=fw, days_ago=0), mk_plan(c, assignee=fw, days_ago=None),
              mk_plan(c, assignee=fw, days_ago=3, status="COMPLETED"), mk_plan(c, assignee=fw, days_ago=3, status="CANCELLED")]
    run_scan(engine)
    for p in (logged, *others):
        assert notes_of(rows, p) == []
    assert rows("SELECT status FROM work_plan WHERE work_plan_id = %s", (logged["work_plan_id"],))[0]["status"] == "PLANNED"


# @trace FR-PLAN-06
def test_unassigned_plan_is_marked_delayed_but_nobody_is_notified(engine, mk_cycle, mk_plan, rows):
    p = mk_plan(mk_cycle(), assignee=None, days_ago=2)
    run_scan(engine)
    assert notes_of(rows, p) == []
    assert rows("SELECT status FROM work_plan WHERE work_plan_id = %s", (p["work_plan_id"],))[0]["status"] == "DELAYED"


# @trace FR-PLAN-06
def test_inactive_assignee_is_not_notified(engine, admin, mk_cycle, mk_plan, rows):
    from factories.users import create_user

    u = create_user(admin, role="FIELD_WORKER", is_active=False)
    p = mk_plan(mk_cycle(), assignee=u, days_ago=2)
    run_scan(engine)
    assert notes_of(rows, p) == []


# @trace FR-PLAN-06
def test_reassigned_plan_notifies_the_new_assignee_once(engine, world, scene, assign, rows, client):
    plan = scene["plan"]
    run_scan(engine)
    fm = world["users"]["FARM_MANAGER"]
    assign(scene["cycle"], fm)
    r = client.post(f"{API}/work-plans/{plan['work_plan_id']}/reassign",
                    json={"new_assignee_id": str(fm["app_user_id"]), "reason": "교체"}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200, r.text
    run_scan(engine)
    run_scan(engine)
    got = notes_of(rows, plan)
    assert sorted(str(n["recipient_user_id"]) for n in got) == sorted([str(scene["fw"]["app_user_id"]), str(fm["app_user_id"])])


# @trace FR-PLAN-06
def test_closed_season_plan_is_skipped_not_failed(engine, world, scene, rows, rf):
    """A plan whose cycle is season-closed cannot change status (ADR-0043): the scan skips it and goes on."""
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=scene["cycle"]["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    res = run_scan(engine)
    assert res.skipped >= 1
    assert notes_of(rows, scene["plan"]) == []
    assert rows("SELECT status FROM work_plan WHERE work_plan_id = %s", (scene["plan"]["work_plan_id"],))[0]["status"] == "PLANNED"


# @trace FR-PLAN-06
def test_job_runs_under_the_advisory_lock_and_registers_at_0600(engine, scene, rows):
    from app.worker import jobs
    from app.worker.locking import run_locked

    reg = jobs.build_registry()
    job = reg.get("overdue_plan_alert")
    assert (job.hour, job.minute) == (6, 0)
    assert run_locked(engine, job.name, job.func) is True
    assert len(notes_of(rows, scene["plan"])) == 1


# ---- work_plan hooks (WO-211 minimal addition) ------------------------------------------------------------------------

# @trace FR-PLAN-06
def test_mark_delayed_service_is_planned_only_and_audited(engine, world, scene, rows):
    from app.core.errors import AppError
    from app.modules.work_plan import mark_delayed

    plan = scene["plan"]
    actor = world["users"]["FARM_OWNER"]["app_user_id"]
    with engine.begin() as conn:
        out = mark_delayed(conn, work_plan_id=plan["work_plan_id"], actor_user=actor, actor_role="FARM_OWNER")
    assert out["status"] == "DELAYED"
    h = rows("SELECT * FROM work_plan_history WHERE work_plan_id = %s AND changed_field = 'status'", (plan["work_plan_id"],))
    assert len(h) == 1 and h[0]["changed_by"] == actor
    with pytest.raises(AppError) as e, engine.begin() as conn:
        mark_delayed(conn, work_plan_id=plan["work_plan_id"], actor_user=actor)
    assert e.value.error_code == "INVALID_STATE_TRANSITION"


# @trace FR-PLAN-06
def test_moving_a_delayed_plan_to_today_or_later_returns_it_to_planned(client, engine, world, scene, rows):
    """RESULT-WO-202 open item 8: auto-approved rule."""
    plan = scene["plan"]
    run_scan(engine)
    h = world["h"]["FARM_OWNER"]
    # still in the past: stays DELAYED
    past = (today_seoul() - timedelta(days=1)).isoformat()
    r = client.patch(f"{API}/work-plans/{plan['work_plan_id']}", json={"planned_date": past, "reason": "일정 조정"}, headers=h)
    assert r.status_code == 200 and r.json()["status"] == "DELAYED"
    new = today_seoul().isoformat()
    r = client.patch(f"{API}/work-plans/{plan['work_plan_id']}", json={"planned_date": new, "reason": "일정 조정"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "PLANNED" and r.json()["planned_date"] == new
    hist = rows("SELECT before_value, after_value FROM work_plan_history WHERE work_plan_id = %s AND changed_field = 'status' "
                "ORDER BY changed_at", (plan["work_plan_id"],))
    assert [(x["before_value"], x["after_value"]) for x in hist] == [("PLANNED", "DELAYED"), ("DELAYED", "PLANNED")]
    # editing a PLANNED plan's date or a DELAYED plan's other fields never flips status
    r2 = client.patch(f"{API}/work-plans/{plan['work_plan_id']}", json={"target_quantity": 5, "reason": "일정 조정"}, headers=h)
    assert r2.json()["status"] == "PLANNED"


# @trace FR-PLAN-06
def test_delayed_plan_other_edits_keep_it_delayed(client, engine, world, scene):
    plan = scene["plan"]
    run_scan(engine)
    r = client.patch(f"{API}/work-plans/{plan['work_plan_id']}", json={"target_quantity": 7, "reason": "수량 조정"},
                     headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200 and r.json()["status"] == "DELAYED"
