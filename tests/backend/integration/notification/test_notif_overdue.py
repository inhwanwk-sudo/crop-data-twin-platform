"""GET /work-plans/overdue (FR-PLAN-06; API spec Core v1.26 section 4, ADR-0052).

Overdue = planned_date before today (Asia/Seoul) AND status not COMPLETED/CANCELLED AND no live (non-cancelled)
work log for the plan. The response has the days overdue and no money field (FR-AUTH-04).

@trace FR-PLAN-06
"""
from __future__ import annotations

import pytest
from notif_tcmark import API, tc

URL = f"{API}/work-plans/overdue"


def _ids(resp) -> set[str]:
    return {i["work_plan_id"] for i in resp.json()["items"]}


@pytest.fixture()
def scene(world, mk_cycle, assign, mk_plan):
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    return {"cycle": c, "fw": fw, "plan": mk_plan(c, assignee=fw, days_ago=3)}


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-03-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"])
def test_overdue_for_roles_with_work_plan_view(tc, role, client, world, scene):
    r = client.get(URL, params={"farm_business_id": str(world["fid"])}, headers=world["h"][role])
    assert r.status_code == 200, r.text
    row = next(i for i in r.json()["items"] if i["work_plan_id"] == str(scene["plan"]["work_plan_id"]))
    assert set(row) >= {"work_plan_id", "crop_cycle_id", "work_code", "work_name", "planned_date", "assignee_id",
                        "status", "overdue_days"}
    assert row["overdue_days"] == 3


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-03-IT", "TC-FR-PLAN-06-05-IT")
@pytest.mark.parametrize("role", ["SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_overdue_denied_for_roles_without_work_plan_view(tc, role, client, world, scene):
    r = client.get(URL, params={"farm_business_id": str(world["fid"])}, headers=world["h"][role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-03-IT", "TC-FR-PLAN-06-05-IT")
def test_overdue_of_another_farm_is_403_and_unauthenticated_is_401(tc, client, world, scene):
    assert client.get(URL, params={"farm_business_id": str(world["fid"])}, headers=world["h_b"]).status_code == 403
    assert client.get(URL, params={"farm_business_id": str(world["fid_b"])}, headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(URL, headers=world["h_lonely"]).status_code == 403
    assert client.get(URL).status_code == 401


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-09-IT")
def test_only_plans_past_due_without_a_live_work_log_are_overdue(tc, client, world, mk_cycle, mk_plan, mk_log, assign):
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    late = mk_plan(c, assignee=fw, days_ago=1)
    delayed = mk_plan(c, assignee=fw, days_ago=2, status="DELAYED")
    with_log = mk_plan(c, assignee=fw, days_ago=1)
    mk_log(with_log, fw)
    cancelled_log = mk_plan(c, assignee=fw, days_ago=1)
    mk_log(cancelled_log, fw, cancelled=True)  # a cancelled log is not an execution (ADR-0064)
    today_plan = mk_plan(c, assignee=fw, days_ago=0)
    future = mk_plan(c, assignee=fw, days_ago=None)
    done = mk_plan(c, assignee=fw, days_ago=5, status="COMPLETED")
    cancelled = mk_plan(c, assignee=fw, days_ago=5, status="CANCELLED")
    r = client.get(URL, params={"farm_business_id": str(world["fid"])}, headers=world["h"]["FARM_OWNER"])
    got = _ids(r)
    want = {str(p["work_plan_id"]) for p in (late, delayed, cancelled_log)}
    unwanted = {str(p["work_plan_id"]) for p in (with_log, today_plan, future, done, cancelled)}
    assert want <= got and not (unwanted & got)
    days = {i["work_plan_id"]: i["overdue_days"] for i in r.json()["items"]}
    assert days[str(late["work_plan_id"])] == 1 and days[str(delayed["work_plan_id"])] == 2


# @trace FR-PLAN-06
def test_overdue_has_no_money_fields(client, world, scene):
    r = client.get(URL, params={"farm_business_id": str(world["fid"])}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200 and r.json()["items"]
    assert "123456" not in r.text and "expected_cost_amount" not in r.text


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-09-IT")
def test_field_worker_sees_only_own_plans_of_assigned_cycles(tc, client, world, scene, mk_plan, assign, mk_cycle):
    fw2 = world["fw2"]
    other_cycle = mk_cycle()
    assign(other_cycle, fw2)
    others = mk_plan(other_cycle, assignee=fw2, days_ago=2)
    unassigned_cycle = mk_plan(mk_cycle(), assignee=world["users"]["FIELD_WORKER"], days_ago=2)  # no field_assignment
    r = client.get(URL, params={"farm_business_id": str(world["fid"])}, headers=world["h"]["FIELD_WORKER"])
    got = _ids(r)
    assert str(scene["plan"]["work_plan_id"]) in got
    assert str(others["work_plan_id"]) not in got and str(unassigned_cycle["work_plan_id"]) not in got
    assert all(i["assignee_id"] == str(world["users"]["FIELD_WORKER"]["app_user_id"]) for i in r.json()["items"])
    owner = _ids(client.get(URL, params={"farm_business_id": str(world["fid"])}, headers=world["h"]["FARM_OWNER"]))
    assert str(others["work_plan_id"]) in owner  # the manager side sees the whole account


# @trace FR-PLAN-06
def test_overdue_can_be_narrowed_to_a_cycle_and_works_without_a_named_account(client, world, scene, mk_plan, mk_cycle):
    other = mk_plan(mk_cycle(), assignee=None, days_ago=4)
    h = world["h"]["FARM_OWNER"]
    one = client.get(URL, params={"crop_cycle_id": scene["cycle"]["crop_cycle_id"]}, headers=h)
    assert one.status_code == 200 and _ids(one) == {str(scene["plan"]["work_plan_id"])}
    allf = client.get(URL, headers=h)  # no farm named: every account the caller may view
    assert allf.status_code == 200 and {str(scene["plan"]["work_plan_id"]), str(other["work_plan_id"])} <= _ids(allf)
    foreign = client.get(URL, params={"crop_cycle_id": "2026-FNOPE-RICE-VNOPE-TRANSPLANT_GENERAL-0001"}, headers=h)
    assert foreign.status_code == 403


# @trace FR-PLAN-06
def test_overdue_is_ordered_most_overdue_first(client, world, mk_cycle, mk_plan):
    c = mk_cycle()
    a, b = mk_plan(c, days_ago=2), mk_plan(c, days_ago=9)
    r = client.get(URL, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h"]["FARM_OWNER"])
    assert [i["work_plan_id"] for i in r.json()["items"]] == [str(b["work_plan_id"]), str(a["work_plan_id"])]
