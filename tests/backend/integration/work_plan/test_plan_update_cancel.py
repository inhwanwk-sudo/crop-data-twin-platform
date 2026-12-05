"""PATCH /work-plans/{id} and POST /work-plans/{id}/cancel (FR-PLAN-02; ADR-0019/0043/0051/0064).

@trace FR-PLAN-02
"""
from __future__ import annotations

import pytest
from plan_tcmark import API, NOBODY, field_errors, tc


def _patch(client, world, plan, body, role="FARM_OWNER", params=None):
    # ADR-0182 decision 1: a correction carries its reason (a body that names its own ``reason`` keeps it)
    return client.patch(f"{API}/{plan['work_plan_id']}", params=params, json={"reason": "정정 사유", **body},
                        headers=world["h"][role])


def _cancel(client, world, plan, body, role="FARM_OWNER"):
    return client.post(f"{API}/{plan['work_plan_id']}/cancel", json=body, headers=world["h"][role])


def _hist(rows, plan):
    return rows("SELECT * FROM work_plan_history WHERE work_plan_id=%s ORDER BY changed_at, changed_field",
                (plan["work_plan_id"],))


def _db(rows, plan):
    return rows("SELECT * FROM work_plan WHERE work_plan_id=%s", (plan["work_plan_id"],))[0]


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-02-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_patch_by_roles_with_the_permission(tc, role, client, world, mk_plan, rows):
    p = mk_plan()
    body = {"planned_date": "2027-06-01", "target_quantity": 120.5, "expected_cost_amount": 150000}
    r = _patch(client, world, p, body, role=role, params={"farm_business_id": str(world["fid"])})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["planned_date"] == "2027-06-01" and float(j["target_quantity"]) == 120.5
    assert float(j["expected_cost_amount"]) == 150000 and j["status"] == "PLANNED"
    db = _db(rows, p)
    assert str(db["planned_date"]) == "2027-06-01" and float(db["target_quantity"]) == 120.5
    assert str(db["updated_by"]) == str(world["users"][role]["app_user_id"])
    h = {x["changed_field"]: x for x in _hist(rows, p)}
    assert set(h) == {"planned_date", "target_quantity", "expected_cost_amount"}
    assert h["planned_date"]["before_value"] == "2027-05-10" and h["planned_date"]["after_value"] == "2027-06-01"
    assert float(h["target_quantity"]["before_value"]) == 100 and float(h["target_quantity"]["after_value"]) == 120.5
    assert float(h["expected_cost_amount"]["before_value"]) == 100000
    assert all(str(x["changed_by"]) == str(world["users"][role]["app_user_id"]) for x in h.values())
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='work_plan' AND entity_id=%s AND action_type='UPDATE'",
                (p["work_plan_id"],))
    assert a["before_value"]["planned_date"] == "2027-05-10" and a["after_value"]["planned_date"] == "2027-06-01"
    assert a["actor_role"] == role


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-11-IT")
def test_history_keeps_changed_field_before_after_reason_and_user(tc, client, world, mk_plan, rows):
    p = mk_plan()
    r = _patch(client, world, p, {"planned_date": "2027-07-07", "reason": "우천으로 일정 변경"}, role="FARM_MANAGER")
    assert r.status_code == 200, r.text
    r = client.get(f"{API}/{p['work_plan_id']}/history", headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200, r.text
    (item,) = r.json()["items"]
    assert item["changed_field"] == "planned_date" and item["before_value"] == "2027-05-10"
    assert item["after_value"] == "2027-07-07" and item["reason"] == "우천으로 일정 변경"
    assert item["changed_by"] == str(world["users"]["FARM_MANAGER"]["app_user_id"]) and item["changed_at"]
    assert r.json()["work_plan_id"] == str(p["work_plan_id"])
    (a,) = rows("SELECT reason FROM audit_log WHERE entity_type='work_plan' AND entity_id=%s", (p["work_plan_id"],))
    assert a["reason"] == "우천으로 일정 변경"


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-11-IT")
def test_every_changed_field_has_its_history_row_and_unchanged_values_have_none(tc, client, world, mk_plan, rows):
    p = mk_plan()
    r = _patch(client, world, p, {"planned_date": "2027-05-10", "target_quantity": 100, "expected_cost_amount": 1,
                                  "target_unit": "kg", "reason": "일부만 변경"})
    assert r.status_code == 200, r.text
    assert {x["changed_field"] for x in _hist(rows, p)} == {"expected_cost_amount", "target_unit"}
    assert all(x["reason"] == "일부만 변경" for x in _hist(rows, p))
    r = _patch(client, world, p, {"expected_cost_amount": 1})  # same value again: no row, no audit
    assert r.status_code == 200
    assert len(_hist(rows, p)) == 2
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='work_plan' AND entity_id=%s",
                (p["work_plan_id"],))[0]["n"] == 1
    r = _patch(client, world, p, {"expected_cost_amount": None, "target_unit": None})  # explicit null clears
    assert r.status_code == 200 and r.json()["expected_cost_amount"] is None and r.json()["target_unit"] is None
    assert len(_hist(rows, p)) == 4


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-03-IT")
def test_patch_validation_is_400_and_changes_nothing(tc, client, world, mk_plan, rows):
    p = mk_plan()
    before = _db(rows, p)
    bad = [
        {"planned_date": "2027-13-40"}, {"planned_date": ""}, {"planned_date": 20270510}, {"planned_date": None},
        {"planned_date": "1999-12-31"}, {"target_quantity": -1}, {"target_quantity": 0}, {"target_quantity": "abc"},
        {"target_quantity": True}, {"target_quantity": None}, {"expected_cost_amount": -1},
        {"expected_cost_amount": "x"}, {"expected_cost_amount": True}, {"target_unit": ""}, {"target_unit": 3},
        {"reason": ""}, {"reason": "   "}, {"reason": 5},
        {"assignee_id": NOBODY}, {"status": "CANCELLED"}, {"work_code_id": NOBODY}, {"crop_cycle_id": "x"},
        {"surprise": 1},
    ]
    for b in bad:
        r = _patch(client, world, p, b)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (b, r.status_code, r.text)
        for k in b:
            if k in ("planned_date", "target_quantity", "expected_cost_amount", "target_unit", "reason", "assignee_id"):
                assert k in field_errors(r), (b, r.text)
    r = _patch(client, world, p, {"planned_date": "2027-06-01", "reason": ""})  # a valid value + an empty reason
    assert r.status_code == 400 and "reason" in field_errors(r)
    assert _patch(client, world, p, {}).status_code == 400  # nothing to change
    assert _patch(client, world, p, {"reason": "사유만"}).status_code == 400
    r = client.patch(f"{API}/{p['work_plan_id']}", content="not json", headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400
    assert _db(rows, p) == before and _hist(rows, p) == []


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-03-IT")
def test_patch_is_partial_an_omitted_field_is_not_an_error(tc, client, world, mk_plan, rows):
    p = mk_plan()
    for key, value in (("planned_date", "2027-08-01"), ("target_quantity", 7), ("expected_cost_amount", 9)):
        r = _patch(client, world, p, {key: value})
        assert r.status_code == 200, (key, r.text)
    db = _db(rows, p)
    assert str(db["planned_date"]) == "2027-08-01" and float(db["target_quantity"]) == 7
    assert str(db["work_code_id"]) == str(p["work_code_id"]) and str(db["crop_cycle_id"]) == p["crop_cycle_id"]


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-02-IT")
def test_patch_permissions_and_states(tc, client, world, mk_plan, mk_cycle, assign, rf, rows):
    fw = world["users"]["FIELD_WORKER"]
    c = mk_cycle()
    assign(c, fw)
    p = mk_plan(c, assignee=fw)
    for role in ("FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = _patch(client, world, p, {"target_quantity": 5}, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    r = client.patch(f"{API}/{p['work_plan_id']}", json={"target_quantity": 5}, headers=world["h_b"])
    assert r.status_code == 403
    r = client.patch(f"{API}/{p['work_plan_id']}", params={"farm_business_id": str(world["fid_b"])},
                     json={"target_quantity": 5}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 403
    assert client.patch(f"{API}/{p['work_plan_id']}", json={"target_quantity": 5}).status_code == 401
    assert _patch(client, world, {"work_plan_id": NOBODY}, {"target_quantity": 5}).status_code == 403
    assert client.patch(f"{API}/not-a-uuid", json={"target_quantity": 5}, headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert float(_db(rows, p)["target_quantity"]) == 100
    for status in ("COMPLETED", "CANCELLED"):
        q = mk_plan(status=status)
        r = _patch(client, world, q, {"target_quantity": 5})
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", (status, r.text)
    d = mk_plan(status="DELAYED")
    assert _patch(client, world, d, {"planned_date": "2027-09-09"}).status_code == 200  # a delayed plan can be moved
    sc = mk_cycle()
    q = mk_plan(sc)
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=sc["crop_cycle_id"], close_type="SEASON_CLOSE")
    r = _patch(client, world, q, {"target_quantity": 5})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-04-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_cancel_by_roles_with_the_permission(tc, role, client, world, mk_plan, rows):
    p = mk_plan()
    r = _cancel(client, world, p, {"reason": "테스트 사유"}, role=role)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "CANCELLED" and r.json()["work_plan_id"] == str(p["work_plan_id"])
    assert _db(rows, p)["status"] == "CANCELLED"
    (h,) = _hist(rows, p)
    assert (h["changed_field"], h["before_value"], h["after_value"], h["reason"]) == (
        "status", "PLANNED", "CANCELLED", "테스트 사유")
    assert str(h["changed_by"]) == str(world["users"][role]["app_user_id"])


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-05-IT")
def test_cancel_validation_is_400(tc, client, world, mk_plan, rows):
    p = mk_plan()
    for b in ({}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5}, {"reason": ["x"]},
              {"reason": "x" * 1001}, {"reason": "ok", "surprise": 1}):
        r = _cancel(client, world, p, b)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (b, r.status_code, r.text)
        if "surprise" not in b:
            assert "reason" in field_errors(r), (b, r.text)
    assert _db(rows, p)["status"] == "PLANNED" and _hist(rows, p) == []
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id=%s", (p["work_plan_id"],))[0]["n"] == 0


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-06-IT")
@pytest.mark.parametrize("status", ["CANCELLED", "COMPLETED"])
def test_cancel_in_a_disallowed_state_is_409(tc, status, client, world, mk_plan, rows):
    p = mk_plan(status=status)
    r = _cancel(client, world, p, {"reason": "again"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _db(rows, p)["status"] == status and _hist(rows, p) == []


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-06-IT")
def test_second_cancel_is_409_and_delayed_can_be_cancelled(tc, client, world, mk_plan, rows):
    p = mk_plan()
    assert _cancel(client, world, p, {"reason": "one"}).status_code == 200
    r = _cancel(client, world, p, {"reason": "two"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert len(_hist(rows, p)) == 1
    d = mk_plan(status="DELAYED")
    assert _cancel(client, world, d, {"reason": "late"}).status_code == 200


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-07-IT")
def test_cancel_reason_is_mandatory_and_audit_keeps_before_after(tc, client, world, mk_plan, rows):
    p = mk_plan()
    r = _cancel(client, world, p, {})
    assert r.status_code == 400
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='work_plan' AND entity_id=%s",
                (p["work_plan_id"],))[0]["n"] == 0
    assert _cancel(client, world, p, {"reason": "작형 변경으로 취소"}, role="FARM_MANAGER").status_code == 200
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='work_plan' AND entity_id=%s", (p["work_plan_id"],))
    assert a["action_type"] == "CANCEL" and a["reason"] == "작형 변경으로 취소" and a["actor_role"] == "FARM_MANAGER"
    assert a["before_value"]["status"] == "PLANNED" and a["after_value"]["status"] == "CANCELLED"
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-13-IT")
def test_cancel_is_not_a_delete(tc, client, world, mk_plan, rows):
    p = mk_plan()
    fid = str(world["fid"])
    assert _cancel(client, world, p, {"reason": "취소"}).status_code == 200
    assert len(rows("SELECT 1 FROM work_plan WHERE work_plan_id=%s", (p["work_plan_id"],))) == 1
    assert _db(rows, p)["status"] == "CANCELLED"
    lst = client.get(API, params={"farm_business_id": fid, "crop_cycle_id": p["crop_cycle_id"]},
                     headers=world["h"]["FARM_OWNER"])
    assert lst.status_code == 200 and str(p["work_plan_id"]) not in {x["work_plan_id"] for x in lst.json()["items"]}
    lst = client.get(API, params={"farm_business_id": fid, "crop_cycle_id": p["crop_cycle_id"], "status": "CANCELLED"},
                     headers=world["h"]["FARM_OWNER"])
    assert str(p["work_plan_id"]) in {x["work_plan_id"] for x in lst.json()["items"]}
    assert _cancel(client, world, mk_plan(), {}).status_code == 400  # no reason -> 400


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-04-IT")
def test_cancel_permissions(tc, client, world, mk_plan, mk_cycle, assign):
    fw = world["users"]["FIELD_WORKER"]
    c = mk_cycle()
    assign(c, fw)
    p = mk_plan(c, assignee=fw)
    for role in ("FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = _cancel(client, world, p, {"reason": "x"}, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    assert client.post(f"{API}/{p['work_plan_id']}/cancel", json={"reason": "x"}, headers=world["h_b"]).status_code == 403
    assert client.post(f"{API}/{p['work_plan_id']}/cancel", json={"reason": "x"}).status_code == 401
    assert client.post(f"{API}/{NOBODY}/cancel", json={"reason": "x"}, headers=world["h"]["FARM_OWNER"]).status_code == 403


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-04-IT")
def test_cancel_in_a_season_closed_cycle_is_closed_period(tc, client, world, mk_plan, mk_cycle, rf, rows):
    c = mk_cycle()
    p = mk_plan(c)
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=c["crop_cycle_id"], close_type="SEASON_CLOSE")
    r = _cancel(client, world, p, {"reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert _db(rows, p)["status"] == "PLANNED"
