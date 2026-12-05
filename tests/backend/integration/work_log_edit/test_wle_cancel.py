"""POST /work-logs/{id}/cancel and the one-transaction cascade (FR-WORK-06, FR-WORK-07; ADR-0054, ADR-0057, ADR-0064 5).

A cancelled log takes its material, labor and equipment usage, their direct ``cost_log`` rows and the stock deduction
with it; a plan that was completed by it goes back to PLANNED when no live log is left. Any failure in the middle rolls
everything back (failure injection below).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from wle_tcmark import DENY_EDIT, EDIT_ROLES, LOGS, NOBODY, field_errors, tc

MATERIAL = {"material_type": "FERTILIZER", "material_name": "요소비료 (46%)", "quantity": 20, "unit": "kg",
            "unit_price_type": "ACTUAL", "unit_price_amount": 1500}
LABOR = {"labor_type": "HIRED", "paid_yn": True, "work_days": 1, "unit_rate_amount": 100000}


def _equipment(eq_ids):
    return {"equipment_code_id": eq_ids["TRACTOR"], "ownership_type": "RENTED", "usage_hours": 3, "rate_basis": "HOUR",
            "unit_rate_amount": 30000}


def _log(rows, log):
    return rows("SELECT * FROM work_log WHERE work_log_id = %s", (log["work_log_id"],))[0]


def _audits(rows, log, action="CANCEL"):
    return rows("SELECT * FROM audit_log WHERE entity_type='work_log' AND entity_id=%s AND action_type=%s",
                (log["work_log_id"], action))


def _cancel(api, log, body=None, role="FARM_OWNER", **kw):
    return api("POST", f"{LOGS}/{log['work_log_id']}/cancel", {"reason": "잘못 입력"} if body is None else body,
               role=role, **kw)


def _fill(api, log, eq_ids):
    """One material, one labor and one equipment usage through the API; returns the three response bodies."""
    base = f"{LOGS}/{log['work_log_id']}"
    m = api("POST", f"{base}/materials", MATERIAL)
    lab = api("POST", f"{base}/labor", LABOR)
    eq = api("POST", f"{base}/equipment", _equipment(eq_ids))
    assert (m.status_code, lab.status_code, eq.status_code) == (201, 201, 201), (m.text, lab.text, eq.text)
    return m.json(), lab.json(), eq.json()


def _state(rows, log, m, lab, eq):
    """Everything the cascade touches, in one comparable structure."""
    ids = {"input_usage": m["input_usage_id"], "labor_usage": lab["labor_usage_id"],
           "equipment_usage": eq["equipment_usage_id"]}
    costs = rows(
        """SELECT source_table, amount, cancelled_at IS NOT NULL AS cancelled FROM cost_log
            WHERE source_id = ANY(%s::uuid[]) ORDER BY source_table""", (list(ids.values()),))
    usage = {
        "input": rows("SELECT quantity, total_cost_amount FROM input_usage WHERE input_usage_id=%s",
                      (ids["input_usage"],))[0],
        "labor": rows("SELECT work_days, management_cost_amount FROM labor_usage WHERE labor_usage_id=%s",
                      (ids["labor_usage"],))[0],
        "equip": rows("SELECT usage_hours, total_cost_amount FROM equipment_usage WHERE equipment_usage_id=%s",
                      (ids["equipment_usage"],))[0],
    }
    stock = rows("SELECT txn_qty FROM material_stock_txn WHERE related_input_usage_id=%s AND "
                 "txn_type='USAGE_DEDUCTION'", (ids["input_usage"],))
    audits = rows(
        """SELECT count(*) AS n FROM audit_log WHERE action_type='CANCEL' AND
                  (entity_id = ANY(%s::uuid[]) OR entity_id=%s
                   OR entity_id IN (SELECT cost_log_id FROM cost_log WHERE source_id = ANY(%s::uuid[])))""",
        (list(ids.values()), log["work_log_id"], list(ids.values())))[0]["n"]
    return {"costs": costs, "usage": usage, "stock": stock, "cancel_audits": audits, "log": _log(rows, log)}


# @trace FR-WORK-06, FR-WORK-07
@tc("TC-FR-WORK-06-05-IT", "TC-FR-WORK-07-05-IT")
@pytest.mark.parametrize("role", EDIT_ROLES)
def test_cancel_by_each_allowed_role(tc, role, api, world, scene, rows):
    _c, log = scene(author=role, details="잘못 입력한 일지")
    r = _cancel(api, log, {"reason": "중복 입력"}, role=role, farm_query=str(world["fid"]))
    assert r.status_code == 200, r.text
    assert r.json()["cancelled_at"] and r.json()["cancel_reason"] == "중복 입력"
    db = _log(rows, log)
    assert db["cancelled_at"] is not None and db["cancel_reason"] == "중복 입력"
    assert str(db["cancelled_by"]) == str(world["users"][role]["app_user_id"])
    assert db["details"] == "잘못 입력한 일지" and db["user_id"] == log["user_id"]  # nothing else is rewritten


# @trace FR-WORK-06, FR-WORK-07
@tc("TC-FR-WORK-06-06-IT", "TC-FR-WORK-07-06-IT")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5},
                                  {"reason": ["a"]}])
def test_cancel_reason_is_required_and_changes_nothing(tc, body, api, scene, rows):
    _c, log = scene()
    r = _cancel(api, log, body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert "reason" in field_errors(r)
    db = _log(rows, log)
    assert db["cancelled_at"] is None and db["cancel_reason"] is None and _audits(rows, log) == []


# @trace FR-WORK-06
@tc("TC-FR-WORK-06-06-IT")
def test_cancel_rejects_unknown_fields(tc, api, scene, rows):
    _c, log = scene()
    r = _cancel(api, log, {"reason": "r", "cancelled_by": NOBODY})
    assert r.status_code == 400 and "cancelled_by" in field_errors(r)
    assert _log(rows, log)["cancelled_at"] is None


# @trace FR-WORK-06, FR-WORK-07
@tc("TC-FR-WORK-06-07-IT", "TC-FR-WORK-07-07-IT")
def test_a_second_cancel_is_409_invalid_state_transition(tc, api, scene, rows):
    _c, log = scene()
    assert _cancel(api, log, {"reason": "처음"}).status_code == 200
    first = _log(rows, log)
    r = _cancel(api, log, {"reason": "다시"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _log(rows, log) == first and len(_audits(rows, log)) == 1  # state and audit trail unchanged


# @trace FR-WORK-06, FR-WORK-07
@tc("TC-FR-WORK-06-08-IT", "TC-FR-WORK-07-08-IT")
def test_cancel_audit_row_has_actor_role_reason_before_and_after(tc, api, world, scene, rows):
    _c, log = scene(details="내용")
    assert _cancel(api, log, {"reason": ""}).status_code == 400 and _audits(rows, log) == []
    assert _cancel(api, log, {"reason": "현장 확인 결과 취소"}, role="FARM_MANAGER").status_code == 200
    (a,) = _audits(rows, log)
    assert a["reason"] == "현장 확인 결과 취소" and a["actor_role"] == "FARM_MANAGER"
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"]) and a["performed_at"]
    assert a["before_value"]["cancelled_at"] is None and a["after_value"]["cancelled_at"] is not None
    assert a["after_value"]["cancel_reason"] == "현장 확인 결과 취소"


# @trace FR-WORK-06, FR-WORK-07
@tc("TC-FR-WORK-06-12-IT", "TC-FR-WORK-07-09-IT")
def test_cancel_permission_scope(tc, api, world, scene, mk_log, rows):
    c, own = scene(author="FIELD_WORKER")
    owners = mk_log(c, world["users"]["FARM_OWNER"])
    for role in DENY_EDIT:
        assert _cancel(api, own, role=role).status_code == 403, role
    for hdr in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert _cancel(api, own, headers=hdr).status_code == 403
    assert _cancel(api, own, farm_query=str(world["fid_b"])).status_code == 403
    assert _cancel(api, owners, role="FIELD_WORKER").status_code == 403  # not the author
    assert api("POST", f"{LOGS}/{NOBODY}/cancel", {"reason": "r"}).status_code == 403
    assert api("POST", f"{LOGS}/not-a-uuid/cancel", {"reason": "r"}).status_code == 404
    assert api("POST", f"{LOGS}/{own['work_log_id']}/cancel", {"reason": "r"}, headers={}).status_code == 401
    assert _log(rows, own)["cancelled_at"] is None and _log(rows, owners)["cancelled_at"] is None
    assert _cancel(api, own, role="FIELD_WORKER").status_code == 200  # the author may


# @trace FR-WORK-06, FR-WORK-07
@pytest.mark.trace("FR-WORK-06", "FR-WORK-07")
def test_cancel_in_a_closed_month_or_season_is_409_with_reopen_guidance(api, world, rf, scene, rows, close_month):
    _c, log = scene(log_date=date(2027, 11, 5))
    reopen = close_month("2027-11")
    r = _cancel(api, log)
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    assert _log(rows, log)["cancelled_at"] is None and _audits(rows, log) == []
    reopen()
    c2, log2 = scene(log_date=date(2027, 11, 6))
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=c2["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    assert _cancel(api, log2).json()["error_code"] == "CLOSED_PERIOD"
    assert _cancel(api, log).status_code == 200


# @trace FR-WORK-06, FR-COST-02
@pytest.mark.trace("FR-WORK-06", "FR-COST-02")
def test_cancel_cascades_usage_cost_and_stock_in_one_transaction(api, scene, eq_ids, rows):
    c, log = scene()
    m, lab, eq = _fill(api, log, eq_ids)
    before = _state(rows, log, m, lab, eq)
    assert [x["amount"] for x in before["costs"]] == [Decimal(90000), Decimal(30000), Decimal(100000)]
    assert not any(x["cancelled"] for x in before["costs"]) and before["stock"] == [{"txn_qty": Decimal(-20)}]
    r = _cancel(api, log, {"reason": "다른 필지 기록"})
    assert r.status_code == 200, r.text
    after = _state(rows, log, m, lab, eq)
    assert all(x["cancelled"] and x["amount"] == 0 for x in after["costs"]) and len(after["costs"]) == 3
    assert after["usage"]["input"]["quantity"] == 0 and after["usage"]["labor"]["work_days"] == 0
    assert after["usage"]["equip"]["usage_hours"] == 0
    assert after["stock"] == [{"txn_qty": Decimal(0)}]  # the stock the usage took is back
    assert after["log"]["cancelled_at"] is not None
    live = rows("SELECT count(*) AS n FROM cost_log WHERE crop_cycle_id=%s AND cancelled_at IS NULL",
                (c["crop_cycle_id"],))[0]["n"]
    assert live == 0  # nothing of this log stays in the cycle's cost
    assert len(_audits(rows, log)) == 1
    assert after["cancel_audits"] == 1 + 3 + 3  # log + three usages + three cost rows


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06", "FR-MATERIAL-03")
def test_cancel_restores_the_stock_balance_of_the_item(api, world, scene, rows):
    _c, log = scene()
    base = f"{LOGS}/{log['work_log_id']}/materials"
    name = "취소복구비료"
    body = {**MATERIAL, "material_name": name, "quantity": 7}
    assert api("POST", "/api/v1/materials/stock",
               {"farm_business_id": str(world["fid"]), "txn_type": "PURCHASE", "material_type": "FERTILIZER",
                "material_name": name, "txn_qty": 50, "unit": "kg", "txn_date": "2027-05-01"}, farm_query=str(world["fid"])).status_code == 201
    assert api("POST", base, body).status_code == 201

    def balance():
        return rows("""SELECT COALESCE(sum(txn_qty), 0) AS q FROM material_stock_txn
                        WHERE farm_business_id=%s AND material_name=%s""", (world["fid"], name))[0]["q"]

    assert balance() == Decimal(43)
    assert _cancel(api, log).status_code == 200
    assert balance() == Decimal(50)


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
@pytest.mark.parametrize("fail_at", ["cancel_labor_for_work_log", "cancel_equipment_for_work_log",
                                     "revert_plan_completion"])
def test_a_failure_in_the_middle_rolls_everything_back(fail_at, api, scene, eq_ids, rows, monkeypatch, mk_plan):
    from app.modules.work_log_edit import service

    c, log = scene()
    plan = mk_plan(c, status="COMPLETED")
    rows("UPDATE work_log SET work_plan_id = %s WHERE work_log_id = %s", (plan["work_plan_id"], log["work_log_id"]))
    m, lab, eq = _fill(api, log, eq_ids)
    before = _state(rows, log, m, lab, eq)
    plan_before = rows("SELECT status FROM work_plan WHERE work_plan_id=%s", (plan["work_plan_id"],))[0]

    def boom(*a, **k):
        raise RuntimeError(f"injected failure at {fail_at}")

    monkeypatch.setattr(service, fail_at, boom)
    r = _cancel(api, log, {"reason": "실패 주입"})
    assert r.status_code == 500, r.text
    assert _state(rows, log, m, lab, eq) == before
    assert rows("SELECT status FROM work_plan WHERE work_plan_id=%s", (plan["work_plan_id"],))[0] == plan_before
    assert rows("SELECT count(*) AS n FROM work_plan_history WHERE work_plan_id=%s",
                (plan["work_plan_id"],))[0]["n"] == 0
    monkeypatch.undo()
    assert _cancel(api, log, {"reason": "재시도"}).status_code == 200  # the same request works once the fault is gone
    assert _state(rows, log, m, lab, eq)["cancel_audits"] == 1 + 3 + 3


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
def test_completed_plan_goes_back_to_planned_when_the_last_live_log_is_cancelled(api, world, scene, mk_plan, mk_code,
                                                                                rows):
    c, _seed = scene()
    plan = mk_plan(c)
    pid = str(plan["work_plan_id"])
    body = {"crop_cycle_id": c["crop_cycle_id"], "work_code_id": str(mk_code()["work_code_id"]),
            "log_date": "2027-05-10", "work_plan_id": pid, "complete_plan": True}
    first = api("POST", LOGS, body)
    assert first.status_code == 201, first.text
    assert rows("SELECT status FROM work_plan WHERE work_plan_id=%s", (pid,))[0]["status"] == "COMPLETED"
    second = api("POST", LOGS, {**body, "complete_plan": False, "details": "추가 실적"})
    assert second.status_code == 201, second.text
    # one live log is left -> the plan stays completed
    assert api("POST", f"{LOGS}/{first.json()['work_log_id']}/cancel", {"reason": "첫째 취소"}).status_code == 200
    assert rows("SELECT status FROM work_plan WHERE work_plan_id=%s", (pid,))[0]["status"] == "COMPLETED"
    assert rows("SELECT count(*) AS n FROM work_plan_history WHERE work_plan_id=%s AND after_value='PLANNED'",
                (pid,))[0]["n"] == 0
    # the last live log is cancelled -> back to PLANNED, with history and audit
    last_id = second.json()["work_log_id"]
    assert api("POST", f"{LOGS}/{last_id}/cancel", {"reason": "둘째 취소"}).status_code == 200
    assert rows("SELECT status FROM work_plan WHERE work_plan_id=%s", (pid,))[0]["status"] == "PLANNED"
    (h,) = rows("SELECT * FROM work_plan_history WHERE work_plan_id=%s AND after_value='PLANNED'", (pid,))
    assert h["changed_field"] == "status" and h["before_value"] == "COMPLETED" and last_id in h["reason"]
    assert str(h["changed_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    a = rows("SELECT * FROM audit_log WHERE entity_type='work_plan' AND entity_id=%s AND action_type='UPDATE' "
             "AND after_value->>'status'='PLANNED'", (pid,))
    assert len(a) == 1 and a[0]["before_value"]["status"] == "COMPLETED"


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
def test_a_plan_that_was_not_completed_by_the_log_is_left_alone(api, scene, mk_plan, mk_log, world, rows):
    c, _log0 = scene()
    planned = mk_plan(c, status="PLANNED")
    delayed = mk_plan(c, status="DELAYED")
    la = mk_log(c, world["users"]["FARM_OWNER"], work_plan_id=planned["work_plan_id"])
    lb = mk_log(c, world["users"]["FARM_OWNER"], work_plan_id=delayed["work_plan_id"])
    assert _cancel(api, la).status_code == 200 and _cancel(api, lb).status_code == 200
    got = {str(r["work_plan_id"]): r["status"] for r in rows(
        "SELECT work_plan_id, status FROM work_plan WHERE work_plan_id = ANY(%s::uuid[])",
        ([str(planned["work_plan_id"]), str(delayed["work_plan_id"])],))}
    assert got == {str(planned["work_plan_id"]): "PLANNED", str(delayed["work_plan_id"]): "DELAYED"}
    assert rows("SELECT count(*) AS n FROM work_plan_history WHERE work_plan_id = ANY(%s::uuid[])",
                ([str(planned["work_plan_id"]), str(delayed["work_plan_id"])],))[0]["n"] == 0


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06", "FR-WORK-05")
def test_a_cancelled_log_leaves_the_lists_and_takes_no_more_usage(api, scene, eq_ids, rows):
    c, log = scene()
    assert _cancel(api, log).status_code == 200
    r = api("GET", f"{LOGS}?crop_cycle_id={c['crop_cycle_id']}")
    assert r.status_code == 200 and r.json()["items"] == []
    assert api("GET", f"{LOGS}/{log['work_log_id']}").json()["cancelled_at"]  # still readable by id
    base = f"{LOGS}/{log['work_log_id']}"
    for path, body in (("materials", MATERIAL), ("labor", LABOR), ("equipment", _equipment(eq_ids))):
        assert api("POST", f"{base}/{path}", body).status_code == 409, path
    assert api("PATCH", base, {"details": "취소 뒤", "reason": "r"}).status_code == 409


# @trace FR-WORK-06
@pytest.mark.trace("FR-WORK-06")
def test_stale_expected_updated_at_on_cancel_is_409(api, scene, rows):
    _c, log = scene()
    url = f"{LOGS}/{log['work_log_id']}"
    first = api("GET", url).json()
    assert api("PATCH", url, {"details": "먼저", "reason": "r"}).status_code == 200
    r = _cancel(api, log, {"reason": "늦게", "expected_updated_at": first["updated_at"]})
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE", r.text
    assert _log(rows, log)["cancelled_at"] is None
