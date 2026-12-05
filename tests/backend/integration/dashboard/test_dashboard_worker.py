"""GET /dashboard/worker: the money-free field-worker dashboard (FR-PROFIT-05; ADR-0176 section 2, ADR-0168; WO-309).

@trace FR-PROFIT-05
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from confirm_tcmark import tc
from dashboard_fixtures import all_keys, money_keys
from factories.memberships import assign_field

URL = "/api/v1/dashboard/worker"
TODAY = lambda: datetime.now(ZoneInfo("Asia/Seoul")).date()


@pytest.fixture()
def get_worker(client, world):
    def _g(params=None, role="FIELD_WORKER", farm=None, headers=None):
        q = dict(params or {})
        q["farm_business_id"] = str(world["fid"]) if farm is None else farm
        if farm == "":
            q.pop("farm_business_id")
        return client.get(URL, params=q, headers=headers if headers is not None else world["h"][role])

    return _g


@tc("TC-FR-PROFIT-05-05-IT")
def test_a_field_worker_sees_assigned_cycles_own_plans_and_no_money(
    tc, build_scene, get_worker, world, rf, admin
):
    s = build_scene()
    fw, fm = world["users"]["FIELD_WORKER"], world["users"]["FARM_MANAGER"]
    assign_field(admin, fw, s.a["crop_cycle_id"])
    code = rf.insert("work_code")["work_code_id"]
    today = TODAY()
    mine = rf.insert("work_plan", crop_cycle_id=s.a["crop_cycle_id"], work_code_id=code, planned_date=today,
                     status="PLANNED", assignee_id=fw["app_user_id"], expected_cost_amount=90000)
    rf.insert("work_plan", crop_cycle_id=s.a["crop_cycle_id"], work_code_id=code, planned_date=today,
              status="PLANNED", assignee_id=fm["app_user_id"])
    rf.insert("work_plan", crop_cycle_id=s.b["crop_cycle_id"], work_code_id=code, planned_date=today,
              status="PLANNED", assignee_id=fw["app_user_id"])  # not assigned to him
    rf.insert("work_log", crop_cycle_id=s.a["crop_cycle_id"], log_date=date(2027, 5, 1), user_id=fw["app_user_id"])
    r = get_worker({"period": str(s.year)})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["role_view"] == "WORKER"
    assert [c["crop_cycle_id"] for c in j["cycles"]] == [s.a["crop_cycle_id"]]
    assert [p["work_plan_id"] for p in j["today_plans"]] == [str(mine["work_plan_id"])]
    assert j["today_plan_count"] == 1 and j["my_work_log_count"] == 1
    assert not money_keys(j) and "expected_cost_amount" not in all_keys(j)


@tc("TC-FR-PROFIT-05-05-IT")
def test_an_unassigned_worker_sees_nothing_and_managers_see_only_their_own_plans(tc, build_scene, get_worker):
    s = build_scene()
    j = get_worker({"period": str(s.year)}).json()
    assert j["cycles"] == [] and j["today_plan_count"] == 0 and j["my_work_log_count"] == 0
    for role in ("FARM_OWNER", "FARM_MANAGER"):
        r = get_worker({"period": str(s.year)}, role=role)
        assert r.status_code == 200 and not money_keys(r.json()), role
        assert r.json()["plans"] == []  # nobody planned work for them


@tc("TC-FR-PROFIT-05-02-IT")
def test_other_accounts_and_bad_queries_are_refused(tc, build_scene, get_worker, world):
    s = build_scene()
    q = {"period": str(s.year)}
    assert get_worker(q, headers=world["h_b"]).status_code == 403  # owner of another account, naming account A
    assert get_worker(q, headers=world["h_lonely"]).status_code == 403
    assert get_worker(q, farm=str(world["fid_b"])).status_code == 403  # a worker of A naming account B
    assert get_worker(q, farm=str(uuid.uuid4())).status_code == 403
    assert get_worker(q, farm="").status_code == 400  # the account is mandatory
    assert get_worker(q, farm="not-a-uuid").status_code == 400
    for bad in ("27", "abcd", ""):
        r = get_worker({"period": bad})
        assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY", bad
    assert get_worker(q, headers={}).status_code == 401


@tc("TC-FR-PROFIT-05-05-IT")
def test_the_worker_dashboard_is_read_only_and_never_adds_money_even_when_asked(tc, client, world, get_worker):
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        assert client.request(method, URL, headers=world["h"]["FIELD_WORKER"]).status_code in (404, 405)
    r = get_worker({"net_profit_amount": "1", "unit_price_amount": "2"})
    assert r.status_code == 200 and not money_keys(r.json())
