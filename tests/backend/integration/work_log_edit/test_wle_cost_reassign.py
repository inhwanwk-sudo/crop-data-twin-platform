"""Usage -> direct cost attribution end to end (FR-COST-02) and reassignment vs authorship (ADR-0051, ADR-0045).

The usage endpoints belong to WO-205 (material), WO-207 (labor) and WO-208 (equipment); this file checks their result
from the cost side: every usage creates one ``cost_log`` row with ``cost_origin='DIRECT'`` attributed to the work log's
crop cycle, and a correction or a cancel moves cost and stock with it.
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from wle_tcmark import LOGS, tc

API = "/api/v1"

MATERIAL = {"material_type": "PESTICIDE", "material_name": "살충제 A", "quantity": 4, "unit": "L",
            "unit_price_type": "ACTUAL", "unit_price_amount": 2500}
LABOR = {"labor_type": "HIRED", "paid_yn": True, "work_days": 2, "unit_rate_amount": 80000}


def _eq(eq_ids):
    return {"equipment_code_id": eq_ids["TRACTOR"], "ownership_type": "RENTED", "usage_hours": 2, "rate_basis": "HOUR",
            "unit_rate_amount": 25000}


def _usage_cost(rows, table, usage_id):
    return rows("SELECT * FROM cost_log WHERE source_table=%s AND source_id=%s", (table, usage_id))


def _post(api, log, kind, body):
    return api("POST", f"{LOGS}/{log['work_log_id']}/{kind}", body)


KINDS = (("materials", "input_usage", "input_usage_id", Decimal(10000)),
         ("labor", "labor_usage", "labor_usage_id", Decimal(160000)),
         ("equipment", "equipment_usage", "equipment_usage_id", Decimal(50000)))


def _body(kind, eq_ids):
    return {"materials": MATERIAL, "labor": LABOR, "equipment": _eq(eq_ids)}[kind]


# @trace FR-COST-02
@tc("TC-FR-COST-02-01-IT")
@pytest.mark.parametrize("kind,table,key,amount", KINDS)
def test_each_usage_creates_one_direct_cost_row_for_the_cycle(tc, kind, table, key, amount, api, scene, eq_ids, rows):
    c, log = scene()
    rejected = _post(api, log, kind, {})  # a violating request is refused with the documented code, no cost row
    assert rejected.status_code in (400, 422)
    assert rows("SELECT count(*) AS n FROM cost_log WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"] == 0
    r = _post(api, log, kind, _body(kind, eq_ids))
    assert r.status_code == 201, r.text
    (cost,) = _usage_cost(rows, table, r.json()[key])
    assert cost["cost_origin"] == "DIRECT" and cost["crop_cycle_id"] == c["crop_cycle_id"]
    assert cost["amount"] == amount and cost["cancelled_at"] is None
    assert cost["source_table"] == table and str(cost["source_id"]) == r.json()[key]


# @trace FR-COST-02
@tc("TC-FR-COST-02-04-IT")
def test_cost_goes_to_the_cycle_of_the_work_log_and_to_no_other(tc, api, scene, eq_ids, rows):
    c1, log1 = scene()
    c2, log2 = scene()
    for kind, table, key, amount in KINDS:
        assert _post(api, log1, kind, _body(kind, eq_ids)).status_code == 201
    assert _post(api, log2, "materials", MATERIAL).status_code == 201
    one = rows("SELECT cost_origin, sum(amount) AS s, count(*) AS n FROM cost_log WHERE crop_cycle_id=%s "
               "GROUP BY cost_origin", (c1["crop_cycle_id"],))
    assert one == [{"cost_origin": "DIRECT", "s": Decimal(220000), "n": 3}]
    two = rows("SELECT cost_origin, sum(amount) AS s, count(*) AS n FROM cost_log WHERE crop_cycle_id=%s "
               "GROUP BY cost_origin", (c2["crop_cycle_id"],))
    assert two == [{"cost_origin": "DIRECT", "s": Decimal(10000), "n": 1}]


# @trace FR-COST-02, FR-WORK-06
@pytest.mark.trace("FR-COST-02", "FR-WORK-06")
def test_corrections_and_cancel_move_cost_and_stock_end_to_end(api, scene, eq_ids, rows):
    c, log = scene()
    m = _post(api, log, "materials", MATERIAL).json()
    lab = _post(api, log, "labor", LABOR).json()
    eq = _post(api, log, "equipment", _eq(eq_ids)).json()

    def live_total():
        return rows("SELECT COALESCE(sum(amount), 0) AS s FROM cost_log WHERE crop_cycle_id=%s AND cancelled_at IS NULL",
                    (c["crop_cycle_id"],))[0]["s"]

    def deduction():
        return rows("SELECT txn_qty FROM material_stock_txn WHERE related_input_usage_id=%s AND "
                    "txn_type='USAGE_DEDUCTION'", (m["input_usage_id"],))[0]["txn_qty"]

    assert live_total() == Decimal(220000) and deduction() == Decimal(-4)
    assert api("PATCH", f"/api/v1/material-usages/{m['input_usage_id']}", {"quantity": 2, "reason": "수량 정정"}
               ).status_code == 200
    assert api("PATCH", f"/api/v1/labor-usages/{lab['labor_usage_id']}", {"work_days": 1, "reason": "일수 정정"}
               ).status_code == 200
    assert api("PATCH", f"/api/v1/equipment-usages/{eq['equipment_usage_id']}", {"usage_hours": 1, "reason": "시간 정정"}
               ).status_code == 200
    assert live_total() == Decimal(5000 + 80000 + 25000) and deduction() == Decimal(-2)
    # the work log cancel then clears what is left, in the same way
    assert api("POST", f"{LOGS}/{log['work_log_id']}/cancel", {"reason": "일지 취소"}).status_code == 200
    assert live_total() == 0 and deduction() == 0
    assert rows("SELECT count(*) AS n FROM cost_log WHERE crop_cycle_id=%s AND cancelled_at IS NOT NULL",
                (c["crop_cycle_id"],))[0]["n"] == 3


# @trace FR-COST-02, FR-AUTH-04
@pytest.mark.trace("FR-COST-02", "FR-AUTH-04")
def test_a_field_worker_registers_usage_without_money_and_the_server_prices_it(api, world, rf, scene, eq_ids, rows):
    """ADR-0176 section 2: the worker sends no price; the cost row still exists (DIRECT, the log's cycle) and the server
    prices from the standard day rate where there is one (labor); a material or equipment line without a rate costs 0
    and says so."""
    import datetime as dt

    c, log = scene(author="FIELD_WORKER")
    rf.insert("labor_rate_standard", farm_business_id=world["fid"], labor_type="HIRED", standard_daily_rate=120000,
              effective_start_date=dt.date(2020, 1, 1))
    base = f"{LOGS}/{log['work_log_id']}"
    mat_body = {k: v for k, v in MATERIAL.items() if k != "unit_price_amount"}
    lab_body = {k: v for k, v in LABOR.items() if k != "unit_rate_amount"}
    eq_body = {k: v for k, v in _eq(eq_ids).items() if k not in ("unit_rate_amount", "rate_basis")}
    m = api("POST", f"{base}/materials", mat_body, role="FIELD_WORKER")
    lab = api("POST", f"{base}/labor", lab_body, role="FIELD_WORKER")
    eq = api("POST", f"{base}/equipment", eq_body, role="FIELD_WORKER")
    assert (m.status_code, lab.status_code, eq.status_code) == (201, 201, 201), (m.text, lab.text, eq.text)
    for resp in (m, lab, eq):
        for key in ("unit_price_amount", "unit_rate_amount", "total_cost_amount", "cost_amount", "amount",
                    "cash_cost_amount", "management_cost_amount"):
            assert key not in resp.json(), key
    got = {r["source_table"]: r for r in rows(
        "SELECT * FROM cost_log WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))}
    assert set(got) == {"input_usage", "labor_usage", "equipment_usage"}
    assert all(r["cost_origin"] == "DIRECT" and r["crop_cycle_id"] == c["crop_cycle_id"] for r in got.values())
    assert got["labor_usage"]["amount"] == Decimal(240000)  # 2 days x the standard rate the server read
    assert got["input_usage"]["amount"] == 0 and got["equipment_usage"]["amount"] == 0
    assert [w["code"] for w in m.json()["warnings"]] == ["UNIT_PRICE_MISSING"]
    for table, resp, key in (("input_usage", m, "input_usage_id"), ("labor_usage", lab, "labor_usage_id"),
                             ("equipment_usage", eq, "equipment_usage_id")):
        (a,) = rows("SELECT * FROM audit_log WHERE entity_type=%s AND entity_id=%s", (table, resp.json()[key]))
        assert a["actor_role"] == "FIELD_WORKER" and a["action_type"] == "CREATE"
    # the worker corrects a quantity of his own log: allowed, the response still carries no money
    r = api("PATCH", f"{API}/material-usages/{m.json()['input_usage_id']}", {"quantity": 3, "reason": "수량 정정"},
            role="FIELD_WORKER")
    assert r.status_code == 200 and "total_cost_amount" not in r.text and "unit_price_amount" not in r.text
    r = api("PATCH", f"{API}/labor-usages/{lab.json()['labor_usage_id']}", {"work_days": 1, "reason": "일수 정정"},
            role="FIELD_WORKER")
    assert r.status_code == 200 and "unit_rate_amount" not in r.text and "cost_amount" not in r.text
    assert rows("SELECT amount FROM cost_log WHERE source_id=%s", (lab.json()["labor_usage_id"],))[0]["amount"] == 120000


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
def test_reassigning_a_plan_never_changes_who_wrote_the_work_log(api, world, scene, mk_plan, mk_log, assign, rows):
    """ADR-0051: reassignment only touches work_plan.assignee; the log author is ADR-0045's own correction flow."""
    c, _seed = scene()
    fw, fm, fw2 = world["users"]["FIELD_WORKER"], world["users"]["FARM_MANAGER"], world["fw2"]
    assign(c, fm)
    assign(c, fw2)
    # (1) a log written by the worker without a plan keeps its author when the plan of that day is reassigned
    plan = mk_plan(c, assignee=fw)
    free_log = mk_log(c, fw)
    r = api("POST", f"/api/v1/work-plans/{plan['work_plan_id']}/reassign",
            {"new_assignee_id": str(fw2["app_user_id"]), "reason": "담당 변경"})
    assert r.status_code == 200, r.text
    assert rows("SELECT user_id, created_by, updated_by FROM work_log WHERE work_log_id=%s",
                (free_log["work_log_id"],))[0]["user_id"] == fw["app_user_id"]
    # (2) once a live log is linked the plan is "executed": the reassignment is refused and the author is unchanged
    linked = mk_log(c, fw, work_plan_id=plan["work_plan_id"])
    refused = api("POST", f"/api/v1/work-plans/{plan['work_plan_id']}/reassign",
                  {"new_assignee_id": str(fm["app_user_id"]), "reason": "다시 변경"})
    assert refused.status_code == 409, refused.text
    assert rows("SELECT user_id FROM work_log WHERE work_log_id=%s", (linked["work_log_id"],))[0]["user_id"] == fw[
        "app_user_id"]
    # (3) after the log is cancelled the plan can be reassigned; the cancelled log still names its writer
    assert api("POST", f"{LOGS}/{linked['work_log_id']}/cancel", {"reason": "잘못 입력"}).status_code == 200
    ok = api("POST", f"/api/v1/work-plans/{plan['work_plan_id']}/reassign",
             {"new_assignee_id": str(fm["app_user_id"]), "reason": "다시 변경"})
    assert ok.status_code == 200, ok.text
    row = rows("SELECT user_id, cancelled_by FROM work_log WHERE work_log_id=%s", (linked["work_log_id"],))[0]
    assert row["user_id"] == fw["app_user_id"] and str(row["cancelled_by"]) == str(
        world["users"]["FARM_OWNER"]["app_user_id"])
    # no work_log_history row was written by any reassignment
    assert rows("SELECT count(*) AS n FROM work_log_history WHERE work_log_id = ANY(%s::uuid[])",
                ([str(free_log["work_log_id"]), str(linked["work_log_id"])],))[0]["n"] == 0
