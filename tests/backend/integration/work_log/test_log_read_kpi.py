"""GET /work-logs, GET /work-logs/{id}, GET /work-plans/kpi: scope, filters, plan vs actual, KPI (FR-WORK-05,
FR-PLAN-04, FR-PLAN-03; ADR-0004/0041/0064/0168).

@trace FR-WORK-05, FR-PLAN-04
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from log_tcmark import API, KPI, NOBODY, VIEW_ROLES, field_errors, tc
from psycopg2.extras import Json


def _ids(resp) -> set[str]:
    return {i["work_log_id"] for i in resp.json()["items"]}


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-01-IT")
@pytest.mark.parametrize("role", list(VIEW_ROLES))
def test_view_roles_list_the_logs_of_a_cycle(tc, role, client, world, mk_cycle, assign, mk_log):
    c = mk_cycle()
    assign(c, world["users"]["FIELD_WORKER"])
    log = mk_log(c, world["users"]["FIELD_WORKER"])
    r = client.get(API, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h"][role])
    assert r.status_code == 200, r.text
    assert str(log["work_log_id"]) in _ids(r)
    r2 = client.get(API, params={"farm_business_id": str(world["fid"]), "crop_cycle_id": c["crop_cycle_id"]},
                    headers=world["h"][role])
    assert r2.status_code == 200 and str(log["work_log_id"]) in _ids(r2)


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-02-IT")
def test_roles_without_view_and_outsiders_get_403(tc, client, world, mk_cycle, assign, mk_log):
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    log = mk_log(c, fw)
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "SYS_ADMIN"):
        for params in ({"crop_cycle_id": c["crop_cycle_id"]}, {"farm_business_id": str(world["fid"])}):
            r = client.get(API, params=params, headers=world["h"][role])
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, params, r.text)
        r = client.get(f"{API}/{log['work_log_id']}", headers=world["h"][role])
        assert r.status_code == 403, role
    for hdr in (world["h_b"], world["h_lonely"]):
        for params in ({"crop_cycle_id": c["crop_cycle_id"]}, {"farm_business_id": str(world["fid"])}):
            assert client.get(API, params=params, headers=hdr).status_code == 403, params
        assert client.get(f"{API}/{log['work_log_id']}", headers=hdr).status_code == 403
    r = client.get(API, params={"crop_cycle_id": c["crop_cycle_id"], "farm_business_id": str(world["fid_b"])},
                   headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 403
    assert client.get(API, params={"crop_cycle_id": c["crop_cycle_id"]}).status_code == 401
    assert client.get(f"{API}/{log['work_log_id']}").status_code == 401


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-01-IT")
def test_list_needs_an_account_or_a_cycle(tc, client, world):
    r = client.get(API, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert "farm_business_id" in field_errors(r)


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-01-IT")
def test_field_worker_sees_only_cycles_with_a_current_assignment(tc, client, world, mk_cycle, assign, mk_log):
    fw, fw2, fo = world["users"]["FIELD_WORKER"], world["fw2"], world["users"]["FARM_OWNER"]
    mine, theirs, revoked = mk_cycle(), mk_cycle(), mk_cycle()
    assign(mine, fw)
    assign(theirs, fw2)
    assign(revoked, fw, revoked=True)
    l_mine, l_theirs, l_rev = mk_log(mine, fo), mk_log(theirs, fo), mk_log(revoked, fo)
    h = world["h"]["FIELD_WORKER"]
    r = client.get(API, params={"farm_business_id": str(world["fid"])}, headers=h)
    got = _ids(r)
    assert r.status_code == 200 and str(l_mine["work_log_id"]) in got
    assert str(l_theirs["work_log_id"]) not in got and str(l_rev["work_log_id"]) not in got
    for c in (theirs, revoked):
        assert client.get(API, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=h).status_code == 403
    assert client.get(f"{API}/{l_mine['work_log_id']}", headers=h).status_code == 200
    for lg in (l_theirs, l_rev):
        assert client.get(f"{API}/{lg['work_log_id']}", headers=h).status_code == 403
    owner = client.get(API, params={"farm_business_id": str(world["fid"])}, headers=world["h"]["FARM_OWNER"])
    assert {str(x["work_log_id"]) for x in (l_mine, l_theirs, l_rev)} <= _ids(owner)


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-01-IT")
def test_filters_log_date_sync_status_and_invalid_queries(tc, client, world, mk_cycle, mk_log):
    c = mk_cycle()
    fo = world["users"]["FARM_OWNER"]
    a = mk_log(c, fo, log_date=date(2027, 5, 10))
    b = mk_log(c, fo, log_date=date(2027, 5, 11))
    f = mk_log(c, fo, log_date=date(2027, 5, 11), sync_status="SYNC_FAILED", sync_conflict_data=Json({"details": {"local": "a", "server": "b"}}))
    h = world["h"]["FARM_OWNER"]
    base = {"crop_cycle_id": c["crop_cycle_id"]}
    assert _ids(client.get(API, params={**base, "log_date": "2027-05-10"}, headers=h)) == {str(a["work_log_id"])}
    assert _ids(client.get(API, params={**base, "log_date": "2027-05-11"}, headers=h)) == {
        str(b["work_log_id"]), str(f["work_log_id"])}
    assert _ids(client.get(API, params={**base, "sync_status": "SYNC_FAILED"}, headers=h)) == {str(f["work_log_id"])}
    item = client.get(API, params={**base, "sync_status": "SYNC_FAILED"}, headers=h).json()["items"][0]
    assert item["sync_conflict_data"] == {"details": {"local": "a", "server": "b"}}
    for params in ({"log_date": "2027-13-40"}, {"log_date": "20270510"}, {"sync_status": "WHATEVER"},
                   {"crop_cycle_id": "not-a-cycle"}):
        q = {**base, **params} if "crop_cycle_id" not in params else params
        r = client.get(API, params=q, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY", (params, r.text)
    # newest work date first
    dates = [i["log_date"] for i in client.get(API, params=base, headers=h).json()["items"]]
    assert dates == sorted(dates, reverse=True)


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-01-IT")
def test_cancelled_logs_drop_out_of_the_list_but_can_be_read_by_id(tc, client, world, mk_cycle, mk_log):
    c = mk_cycle()
    fo = world["users"]["FARM_OWNER"]
    live, gone = mk_log(c, fo), mk_log(c, fo, cancelled=True)
    h = world["h"]["FARM_OWNER"]
    assert _ids(client.get(API, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=h)) == {str(live["work_log_id"])}
    r = client.get(f"{API}/{gone['work_log_id']}", headers=h)
    assert r.status_code == 200 and r.json()["cancelled_at"] is not None and r.json()["cancel_reason"] == "t"


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-01-IT")
def test_detail_404_for_a_key_that_is_not_a_uuid_and_403_for_an_unknown_id(tc, client, world):
    h = world["h"]["FARM_OWNER"]
    assert client.get(f"{API}/not-a-uuid", headers=h).status_code == 404
    assert client.get(f"{API}/{NOBODY}", headers=h).status_code == 403  # same as another account's id (QA-D-036)
    assert client.get(f"{API}/{NOBODY}", params={"farm_business_id": "bad"}, headers=h).status_code in (400, 403, 404)


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-06-IT")
def test_one_plan_two_logs_gives_the_plan_versus_actual_link(tc, client, world, mk_cycle, mk_plan, mk_log):
    c = mk_cycle()
    fo = world["users"]["FARM_OWNER"]
    plan = mk_plan(c, target_quantity=100, target_unit="kg", expected_cost_amount=777000)
    l1 = mk_log(c, fo, plan=plan, log_date=date(2027, 5, 10), actual_qty=30, actual_unit="kg",
                work_code_id=plan["work_code_id"])
    l2 = mk_log(c, fo, plan=plan, log_date=date(2027, 5, 11), actual_qty=45.5, actual_unit="kg")
    l3 = mk_log(c, fo, plan=plan, log_date=date(2027, 5, 12), actual_qty=500, actual_unit="kg", cancelled=True)
    free = mk_log(c, fo, log_date=date(2027, 5, 12), is_exception_work=True)
    h = world["h"]["FARM_OWNER"]
    r = client.get(API, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=h)
    assert r.status_code == 200, r.text
    items = {i["work_log_id"]: i for i in r.json()["items"]}
    assert str(l3["work_log_id"]) not in items
    for lg in (l1, l2):
        cmp_ = items[str(lg["work_log_id"])]["plan_comparison"]
        assert items[str(lg["work_log_id"])]["out_of_plan"] is False
        assert cmp_["work_plan_id"] == str(plan["work_plan_id"]) and cmp_["plan_status"] == "PLANNED"
        assert Decimal(str(cmp_["target_quantity"])) == 100 and cmp_["target_unit"] == "kg"
        assert cmp_["actual_log_count"] == 2 and Decimal(str(cmp_["actual_total_qty"])) == Decimal("75.5")
        assert Decimal(str(cmp_["diff_qty"])) == Decimal("-24.5") and Decimal(str(cmp_["achievement_pct"])) == Decimal("75.5")
        assert cmp_["planned_date"] == "2027-05-10"
        assert "expected_cost_amount" not in cmp_
    f_item = items[str(free["work_log_id"])]
    assert f_item["out_of_plan"] is True and f_item["plan_comparison"] is None and f_item["is_exception_work"] is True
    one = client.get(f"{API}/{l1['work_log_id']}", headers=h).json()
    assert one["plan_comparison"]["actual_log_count"] == 2
    assert one["work_code"] and one["work_name"]


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-06-IT")
def test_field_worker_does_not_get_cost_figures_of_the_plan(tc, client, world, mk_cycle, assign, mk_plan, mk_log):
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    plan = mk_plan(c, assignee=fw, expected_cost_amount=123456)
    lg = mk_log(c, fw, plan=plan)
    r = client.get(f"{API}/{lg['work_log_id']}", headers=world["h"]["FIELD_WORKER"])
    assert r.status_code == 200
    assert "123456" not in r.text and "expected_cost_amount" not in r.text
    for key in ("unit_price_amount", "paid_amount", "net_profit_amount", "profit_rate_pct"):
        assert key not in r.text


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-01-IT", "TC-FR-PLAN-04-09-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"])
def test_kpi_returns_three_rates_with_the_counts(tc, role, client, world, mk_cycle, assign, mk_plan, mk_log):
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    mine = {"assignee": fw}
    # 10 plans of the worker: 7 completed (5 on time, 2 late), 3 open; plus 2 cancelled that must not count
    for day in (date(2027, 5, 10), date(2027, 5, 10), date(2027, 5, 9), date(2027, 5, 8), date(2027, 5, 10)):
        p = mk_plan(c, status="COMPLETED", planned_date=date(2027, 5, 10), **mine)
        mk_log(c, fw, plan=p, log_date=day)
    for day in (date(2027, 5, 11), date(2027, 5, 20)):
        p = mk_plan(c, status="COMPLETED", planned_date=date(2027, 5, 10), **mine)
        mk_log(c, fw, plan=p, log_date=day)
    for _ in range(3):  # open plans far in the future: not past due, so they stay out of the delayed count
        mk_plan(c, status="PLANNED", planned_date=date(2099, 1, 1), **mine)
    for _ in range(2):
        mk_plan(c, status="CANCELLED", **mine)
    r = client.get(KPI, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h"][role])
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["crop_cycle_id"] == c["crop_cycle_id"]
    assert (j["total_plans"], j["completed_count"], j["on_time_count"], j["delayed_count"]) == (10, 7, 5, 2)
    assert j["cancelled_excluded"] == 2
    assert Decimal(str(j["completion_rate_pct"])) == 70 and Decimal(str(j["delay_rate_pct"])) == 20
    assert Decimal(str(j["on_time_rate_pct"])) == 50


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-09-IT")
def test_kpi_uses_the_latest_live_log_date_and_ignores_cancelled_logs(tc, client, world, mk_cycle, mk_plan, mk_log):
    c = mk_cycle()
    fo = world["users"]["FARM_OWNER"]
    p = mk_plan(c, status="COMPLETED", planned_date=date(2027, 5, 10))
    mk_log(c, fo, plan=p, log_date=date(2027, 5, 9))
    mk_log(c, fo, plan=p, log_date=date(2027, 5, 12))  # completing log came late
    mk_log(c, fo, plan=p, log_date=date(2027, 7, 1), cancelled=True)
    j = client.get(KPI, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h"]["FARM_OWNER"]).json()
    assert (j["total_plans"], j["completed_count"], j["on_time_count"], j["delayed_count"]) == (1, 1, 0, 1)


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-09-IT")
def test_kpi_of_a_cycle_without_plans_has_null_rates(tc, client, world, mk_cycle):
    c = mk_cycle()
    j = client.get(KPI, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h"]["FARM_OWNER"]).json()
    assert j["total_plans"] == 0 and j["completion_rate_pct"] is None and j["delay_rate_pct"] is None
    assert j["on_time_rate_pct"] is None


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-09-IT")
def test_kpi_counts_delayed_open_plans(tc, client, world, mk_cycle, mk_plan):
    c = mk_cycle()
    mk_plan(c, status="DELAYED")
    mk_plan(c, status="PLANNED", planned_date=date(2099, 1, 1))  # not past due
    j = client.get(KPI, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h"]["FARM_OWNER"]).json()
    assert (j["total_plans"], j["delayed_count"], j["completed_count"]) == (2, 1, 0)
    assert Decimal(str(j["delay_rate_pct"])) == 50


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-09-IT")
def test_kpi_counts_a_past_due_planned_plan_as_delayed_before_the_batch_runs(tc, client, world, mk_cycle, mk_plan):
    """WO-209 (auto-approved): the same judgement as the overdue scan, so the KPI does not wait for the batch."""
    c = mk_cycle()
    mk_plan(c, status="PLANNED", planned_date=date(2020, 1, 1))  # past due, still PLANNED
    mk_plan(c, status="PLANNED", planned_date=date(2099, 1, 1))
    mk_plan(c, status="CANCELLED", planned_date=date(2020, 1, 1))  # cancelled plans never count
    j = client.get(KPI, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h"]["FARM_OWNER"]).json()
    assert (j["total_plans"], j["delayed_count"], j["completed_count"], j["cancelled_excluded"]) == (2, 1, 0, 1)
    assert Decimal(str(j["delay_rate_pct"])) == 50


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-01-IT")
def test_field_worker_kpi_covers_own_plans_only(tc, client, world, mk_cycle, assign, mk_plan):
    c = mk_cycle()
    fw, fw2 = world["users"]["FIELD_WORKER"], world["fw2"]
    assign(c, fw)
    assign(c, fw2)
    mk_plan(c, assignee=fw)
    mk_plan(c, assignee=fw2)
    mk_plan(c, assignee=fw2)
    mk_plan(c, assignee=None)
    mine = client.get(KPI, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h"]["FIELD_WORKER"]).json()
    assert mine["total_plans"] == 1
    owner = client.get(KPI, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h"]["FARM_OWNER"]).json()
    assert owner["total_plans"] == 4


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-02-IT")
def test_kpi_denied_roles_other_accounts_and_unassigned_workers(tc, client, world, mk_cycle, assign):
    c = mk_cycle()
    assign(c, world["fw2"])
    params = {"crop_cycle_id": c["crop_cycle_id"]}
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = client.get(KPI, params=params, headers=world["h"][role])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    for hdr in (world["h_b"], world["h_lonely"]):
        assert client.get(KPI, params=params, headers=hdr).status_code == 403
    assert client.get(KPI, params=params, headers=world["h"]["FIELD_WORKER"]).status_code == 403  # not assigned
    assert client.get(KPI, params={**params, "farm_business_id": str(world["fid_b"])},
                      headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(KPI, params={"crop_cycle_id": "2027-NOPE-RICE-X-TRANSPLANT_GENERAL-0001"},
                      headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(KPI, params=params).status_code == 401


# @trace FR-PLAN-04
@tc("TC-FR-PLAN-04-09-IT")
def test_kpi_query_errors(tc, client, world):
    h = world["h"]["FARM_OWNER"]
    r = client.get(KPI, headers=h)
    assert r.status_code == 400 and "crop_cycle_id" in field_errors(r)
    r = client.get(KPI, params={"crop_cycle_id": "not-a-cycle"}, headers=h)
    assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY"


# @trace FR-WORK-05, FR-PLAN-04
@tc("TC-FR-WORK-05-02-IT", "TC-FR-PLAN-04-02-IT")
def test_permission_matrix_of_every_work_log_route(tc, client, world, mk_cycle, assign, mk_log):
    """The shape tests/qa/test_permission_matrix.py applies to every route."""
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    lg = mk_log(c, fw)
    lid, fid = lg["work_log_id"], str(world["fid"])
    create = {"FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"}
    routes = [
        ("POST", API, {}, create), ("GET", API, None, set(VIEW_ROLES)), ("GET", f"{API}/{lid}", None, set(VIEW_ROLES)),
        ("GET", KPI, None, create),
    ]
    for method, url, js, allowed in routes:
        for role, h in world["h"].items():
            r = client.request(method, url, params={"farm_business_id": fid}, json=js, headers=h)
            if role in allowed:
                assert r.status_code not in (401, 403, 404, 500), (method, url, role, r.status_code, r.text[:200])
            else:
                assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (method, url, role)
        r = client.request(method, url, params={"farm_business_id": fid}, json=js, headers=world["h_b"])
        assert r.status_code == 403, (method, url)
        assert client.request(method, url, params={"farm_business_id": fid}, json=js).status_code == 401, (method, url)
