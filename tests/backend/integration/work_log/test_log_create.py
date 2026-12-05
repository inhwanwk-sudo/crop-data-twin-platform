"""POST /work-logs: registration, validation, permissions, plan link and completion (FR-WORK-01/02, FR-PLAN-03;
ADR-0004/0043/0046/0064/0147/0168).

@trace FR-WORK-01, FR-WORK-02, FR-PLAN-03
"""
from __future__ import annotations

import uuid
from datetime import date

import pytest
from log_tcmark import API, NOBODY, field_errors, tc


def _count(rows, cycle_id: str) -> int:
    return rows("SELECT count(*) AS n FROM work_log WHERE crop_cycle_id=%s", (cycle_id,))[0]["n"]


# @trace FR-WORK-01, FR-WORK-02, FR-PLAN-03
@tc("TC-FR-WORK-01-01-IT", "TC-FR-WORK-02-01-IT", "TC-FR-PLAN-03-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"])
@pytest.mark.parametrize("named_farm", [False, True])
def test_register_with_the_full_body(tc, role, named_farm, post_log, world, mk_cycle, assign, good, rows):
    c = mk_cycle()
    me = world["users"][role]
    assign(c, me)
    b = good(c, details="논둑 정리", is_exception_work=False, actual_qty=12.5, actual_unit="kg",
             client_temp_id=str(uuid.uuid4()), category="FIELD_WORK", extra_data={"weather": "SUNNY"})
    r = post_log(b, role=role, farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["crop_cycle_id"] == c["crop_cycle_id"] and j["work_code_id"] == b["work_code_id"]
    assert j["log_date"] == "2027-05-10" and j["details"] == "논둑 정리" and j["is_exception_work"] is False
    assert float(j["actual_qty"]) == 12.5 and j["actual_unit"] == "kg" and j["client_temp_id"] == b["client_temp_id"]
    assert j["extra_data"] == {"weather": "SUNNY"} and j["category"] == "FIELD_WORK"
    assert j["sync_status"] == "SYNCED" and j["user_id"] == str(me["app_user_id"]) and j["out_of_plan"] is True
    assert j["cancelled_at"] is None
    (db,) = rows("SELECT * FROM work_log WHERE work_log_id=%s", (j["work_log_id"],))
    assert str(db["user_id"]) == str(me["app_user_id"]) == str(db["created_by"]) == str(db["updated_by"])
    assert db["sync_status"] == "SYNCED" and db["sync_conflict_data"] is None and db["cancelled_at"] is None
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='work_log' AND entity_id=%s", (j["work_log_id"],))
    assert a["action_type"] == "CREATE" and a["before_value"] is None and a["actor_role"] == role
    assert str(a["performed_by"]) == str(me["app_user_id"])


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-07-IT")
def test_field_worker_registers_with_cycle_work_code_and_date_only(tc, post_log, world, mk_cycle, assign, good, rows):
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    b = good(c)
    assert set(b) == {"crop_cycle_id", "work_code_id", "log_date"}
    r = post_log(b, role="FIELD_WORKER")
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["user_id"] == str(fw["app_user_id"]) and j["is_exception_work"] is False and j["work_plan_id"] is None
    assert j["actual_qty"] is None and j["actual_unit"] is None and j["details"] is None
    for key in ("crop_cycle_id", "work_code_id"):
        bad = good(c)
        del bad[key]
        r = post_log(bad, role="FIELD_WORKER")
        assert r.status_code == 400 and key in field_errors(r), (key, r.text)
    assert _count(rows, c["crop_cycle_id"]) == 1


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-07-IT")
def test_work_code_must_be_a_standard_active_work_code(tc, post_log, mk_cycle, mk_code, good, rows):
    c = mk_cycle()
    for bad in (str(uuid.uuid4()), str(mk_code(is_active=False)["work_code_id"])):
        r = post_log(good(c, work_code_id=bad))
        assert r.status_code == 400 and "work_code_id" in field_errors(r), r.text
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-01, FR-WORK-02, FR-PLAN-03
@tc("TC-FR-WORK-01-02-IT", "TC-FR-WORK-02-02-IT", "TC-FR-PLAN-03-02-IT")
def test_validation_is_400_and_changes_nothing(tc, post_log, mk_cycle, good, rows):
    c = mk_cycle()
    for key in ("crop_cycle_id", "work_code_id", "log_date"):
        b = good(c)
        del b[key]
        r = post_log(b)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED" and key in field_errors(r), (
            key, r.text)
    bad_values = [
        ("crop_cycle_id", "not-a-uuid"), ("crop_cycle_id", ""), ("crop_cycle_id", 7), ("crop_cycle_id", None),
        ("work_code_id", "not-a-uuid"), ("work_code_id", None), ("work_code_id", 5),
        ("log_date", "2027-13-40"), ("log_date", ""), ("log_date", 20270510), ("log_date", None),
        ("log_date", "1999-01-01"), ("log_date", "2101-01-01"),
        ("is_exception_work", "테스트"), ("is_exception_work", 2), ("is_exception_work", None),
        ("complete_plan", "yes"), ("complete_plan", None),
        ("work_plan_id", "not-a-uuid"), ("work_plan_id", 3),
        ("details", ""), ("details", "x" * 2001), ("details", 5),
        ("category", ""), ("category", 4),
        ("client_temp_id", ""), ("client_temp_id", "x" * 129), ("client_temp_id", 9),
        ("extra_data", "text"), ("extra_data", [1]), ("extra_data", {"k": "v" * 20000}),
        ("actual_unit", ""), ("actual_unit", 5),
        ("sync_status", "SYNCED"), ("sync_conflict_data", {}), ("user_id", NOBODY), ("work_log_id", NOBODY),
        ("cancelled_at", "2027-05-10"), ("surprise", 1),
    ]
    for key, value in bad_values:
        r = post_log(good(c, **{key: value}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, value, r.status_code, r.text)
        if key not in ("sync_status", "sync_conflict_data", "user_id", "work_log_id", "cancelled_at", "surprise"):
            assert key in field_errors(r), (key, value, r.text)
    assert post_log(good(c), farm_query="not-a-uuid").status_code == 400
    assert post_log(["x"]).status_code == 400
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-01, FR-WORK-02, FR-PLAN-03
@tc("TC-FR-WORK-01-03-IT", "TC-FR-WORK-02-03-IT", "TC-FR-PLAN-03-03-IT")
def test_roles_without_the_permission_and_other_accounts_get_403(tc, client, world, post_log, mk_cycle, assign, good,
                                                                  rows):
    c = mk_cycle()
    assign(c, world["users"]["FIELD_WORKER"])
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        for q in (None, str(world["fid"])):
            r = post_log(good(c), role=role, farm_query=q)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, q, r.text)
    for hdr in (world["h_b"], world["h_lonely"]):
        for q in (None, str(world["fid"]), str(world["fid_b"])):
            r = client.post(API, params={"farm_business_id": q} if q else None, json=good(c), headers=hdr)
            assert r.status_code == 403, (q, r.text)
    assert post_log(good(c), farm_query=str(world["fid_b"])).status_code == 403
    r = post_log(good(c, crop_cycle_id="2027-NOPE-RICE-X-TRANSPLANT_GENERAL-0001"))
    assert r.status_code == 403
    assert client.post(API, json=good(c)).status_code == 401
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-09-IT")
def test_no_registration_on_another_account_or_on_a_cycle_the_worker_is_not_assigned_to(
        tc, client, world, post_log, mk_cycle, assign, good, rows):
    fw = world["users"]["FIELD_WORKER"]
    own = mk_cycle()
    assign(own, fw)
    not_assigned = mk_cycle()
    assign(not_assigned, world["fw2"])  # somebody else is assigned
    revoked = mk_cycle()
    assign(revoked, fw, revoked=True)
    other_farm = mk_cycle(farm="B")
    for c in (not_assigned, revoked, other_farm):
        r = post_log(good(c), role="FIELD_WORKER")
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (c["crop_cycle_id"], r.text)
        assert _count(rows, c["crop_cycle_id"]) == 0
    # the manager of farm A reaches every cycle of A but never one of B
    assert post_log(good(not_assigned), role="FARM_MANAGER").status_code == 201
    assert post_log(good(other_farm), role="FARM_MANAGER").status_code == 403
    # a worker of farm B cannot write into farm A
    r = client.post(API, json=good(own), headers=world["h_b"])
    assert r.status_code == 403
    assert post_log(good(own), role="FIELD_WORKER").status_code == 201


# @trace FR-WORK-02
@tc("TC-FR-WORK-02-07-IT")
def test_quantity_and_memo_are_stored_and_read_back_in_one_record(tc, client, world, post_log, mk_cycle, assign, good):
    c = mk_cycle()
    assign(c, world["users"]["FIELD_WORKER"])
    r = post_log(good(c, actual_qty=250, actual_unit="m2", details="메모 내용",
                      extra_data={"fertilizer_note": "복합비료 2포"}), role="FIELD_WORKER")
    assert r.status_code == 201, r.text
    got = client.get(f"{API}/{r.json()['work_log_id']}", headers=world["h"]["FIELD_WORKER"])
    assert got.status_code == 200, got.text
    g = got.json()
    assert float(g["actual_qty"]) == 250 and g["actual_unit"] == "m2" and g["details"] == "메모 내용"
    assert g["extra_data"] == {"fertilizer_note": "복합비료 2포"}


# @trace FR-WORK-02
@tc("TC-FR-WORK-02-08-IT")
def test_negative_and_malformed_quantities_are_rejected(tc, post_log, mk_cycle, good, rows):
    c = mk_cycle()
    for bad in (-1, -0.01, "abc", True, False, "", 10 ** 13, "NaN", "Infinity", [1], {"a": 1}):
        r = post_log(good(c, actual_qty=bad, actual_unit="kg"))
        assert r.status_code == 400 and "actual_qty" in field_errors(r), (bad, r.status_code, r.text)
    assert _count(rows, c["crop_cycle_id"]) == 0
    for ok in (0, 0.5, 1234.567, "12.5"):
        assert post_log(good(c, actual_qty=ok, actual_unit="kg")).status_code == 201, ok


# @trace FR-WORK-02
@tc("TC-FR-WORK-02-08-IT")
def test_quantity_and_unit_belong_together(tc, post_log, mk_cycle, mk_plan, good, rows):
    c = mk_cycle()
    r = post_log(good(c, actual_qty=5))  # no plan to take the unit from
    assert r.status_code == 400 and "actual_unit" in field_errors(r), r.text
    r = post_log(good(c, actual_unit="kg"))
    assert r.status_code == 400 and "actual_qty" in field_errors(r), r.text
    plan = mk_plan(c, target_unit="kg")
    r = post_log(good(c, work_plan_id=str(plan["work_plan_id"]), actual_qty=5))  # unit of the plan is taken over
    assert r.status_code == 201 and r.json()["actual_unit"] == "kg", r.text
    r = post_log(good(c, work_plan_id=str(plan["work_plan_id"]), actual_qty=5, actual_unit="ton"))  # explicit wins
    assert r.status_code == 201 and r.json()["actual_unit"] == "ton", r.text
    assert _count(rows, c["crop_cycle_id"]) == 2


# @trace FR-PLAN-03
@tc("TC-FR-PLAN-03-07-IT")
def test_exception_work_without_plan_is_marked_out_of_plan(tc, client, world, post_log, mk_cycle, assign, good, rows):
    c = mk_cycle()
    assign(c, world["users"]["FIELD_WORKER"])
    r = post_log(good(c, is_exception_work=True, details="폭우 후 긴급 배수"), role="FIELD_WORKER")
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["is_exception_work"] is True and j["out_of_plan"] is True and j["work_plan_id"] is None
    assert j["plan_comparison"] is None
    (db,) = rows("SELECT is_exception_work, work_plan_id FROM work_log WHERE work_log_id=%s", (j["work_log_id"],))
    assert db["is_exception_work"] is True and db["work_plan_id"] is None
    lst = client.get(API, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h"]["FIELD_WORKER"]).json()
    (item,) = [i for i in lst["items"] if i["work_log_id"] == j["work_log_id"]]
    assert item["is_exception_work"] is True and item["out_of_plan"] is True


# @trace FR-PLAN-03
@tc("TC-FR-PLAN-03-07-IT")
def test_exception_work_cannot_name_a_plan(tc, post_log, mk_cycle, mk_plan, good, rows):
    c = mk_cycle()
    p = mk_plan(c)
    r = post_log(good(c, is_exception_work=True, work_plan_id=str(p["work_plan_id"])))
    assert r.status_code == 400 and "is_exception_work" in field_errors(r), r.text
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-06-IT")
def test_log_without_complete_plan_keeps_the_plan_state(tc, post_log, mk_cycle, mk_plan, good, rows):
    c = mk_cycle()
    p = mk_plan(c, target_unit="kg")
    r = post_log(good(c, work_plan_id=str(p["work_plan_id"]), actual_qty=10, actual_unit="kg"))
    assert r.status_code == 201, r.text
    assert r.json()["work_plan_id"] == str(p["work_plan_id"]) and r.json()["out_of_plan"] is False
    (pl,) = rows("SELECT status FROM work_plan WHERE work_plan_id=%s", (p["work_plan_id"],))
    assert pl["status"] == "PLANNED"
    assert rows("SELECT 1 FROM work_plan_history WHERE work_plan_id=%s", (p["work_plan_id"],)) == []


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-06-IT")
@pytest.mark.parametrize("start", ["PLANNED", "DELAYED"])
def test_complete_plan_moves_the_plan_to_completed_with_history_and_audit(tc, start, post_log, world, mk_cycle,
                                                                            assign, mk_plan, good, rows):
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    p = mk_plan(c, assignee=fw, status=start)
    r = post_log(good(c, work_plan_id=str(p["work_plan_id"]), complete_plan=True), role="FIELD_WORKER")
    assert r.status_code == 201, r.text
    lid = r.json()["work_log_id"]
    (pl,) = rows("SELECT status FROM work_plan WHERE work_plan_id=%s", (p["work_plan_id"],))
    assert pl["status"] == "COMPLETED"
    (h,) = rows("SELECT * FROM work_plan_history WHERE work_plan_id=%s", (p["work_plan_id"],))
    assert h["changed_field"] == "status" and h["before_value"] == start and h["after_value"] == "COMPLETED"
    assert h["reason"] == f"작업일지 {lid}로 완료 기록" and str(h["changed_by"]) == str(fw["app_user_id"])
    a = rows("SELECT * FROM audit_log WHERE entity_type='work_plan' AND entity_id=%s AND action_type='UPDATE'",
             (p["work_plan_id"],))
    assert len(a) == 1 and a[0]["after_value"]["status"] == "COMPLETED"
    assert r.json()["plan_comparison"]["plan_status"] == "COMPLETED"


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-06-IT")
@pytest.mark.parametrize("state", ["COMPLETED", "CANCELLED"])
def test_complete_plan_from_another_state_is_409_and_nothing_changes(tc, state, post_log, mk_cycle, mk_plan, good, rows):
    c = mk_cycle()
    p = mk_plan(c, status=state)
    r = post_log(good(c, work_plan_id=str(p["work_plan_id"]), complete_plan=True))
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _count(rows, c["crop_cycle_id"]) == 0
    (pl,) = rows("SELECT status FROM work_plan WHERE work_plan_id=%s", (p["work_plan_id"],))
    assert pl["status"] == state
    assert rows("SELECT 1 FROM work_plan_history WHERE work_plan_id=%s", (p["work_plan_id"],)) == []
    (cy,) = rows("SELECT status FROM crop_cycle WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))
    assert cy["status"] == "PLANNED"  # the failed log did not start the cycle either


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-06-IT")
def test_extra_log_on_a_completed_plan_without_complete_plan_is_allowed_but_not_on_a_cancelled_one(
        tc, post_log, mk_cycle, mk_plan, good, rows):
    c = mk_cycle()
    done = mk_plan(c, status="COMPLETED")
    assert post_log(good(c, work_plan_id=str(done["work_plan_id"]))).status_code == 201  # 1:N, ADR-0004
    cancelled = mk_plan(c, status="CANCELLED")
    r = post_log(good(c, work_plan_id=str(cancelled["work_plan_id"])))
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _count(rows, c["crop_cycle_id"]) == 1


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-06-IT")
def test_plan_must_exist_and_belong_to_the_same_cycle(tc, post_log, mk_cycle, mk_plan, good, rows):
    c, other = mk_cycle(), mk_cycle()
    foreign = mk_plan(other)
    for pid in (str(uuid.uuid4()), str(foreign["work_plan_id"]), NOBODY):
        r = post_log(good(c, work_plan_id=pid))
        assert r.status_code == 400 and "work_plan_id" in field_errors(r), (pid, r.text)
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-06-IT")
def test_complete_plan_without_a_plan_is_ignored(tc, post_log, mk_cycle, good):
    r = post_log(good(mk_cycle(), complete_plan=True))
    assert r.status_code == 201 and r.json()["work_plan_id"] is None, r.text


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-07-IT")
def test_first_log_starts_a_planned_cycle_once(tc, post_log, world, mk_cycle, good, rows):
    c = mk_cycle(status="PLANNED")
    r1 = post_log(good(c))
    assert r1.status_code == 201, r1.text
    (cy,) = rows("SELECT status FROM crop_cycle WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))
    assert cy["status"] == "IN_PROGRESS"
    (h,) = rows("SELECT * FROM crop_cycle_history WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))
    assert h["previous_status"] == "PLANNED" and h["new_status"] == "IN_PROGRESS"
    assert str(r1.json()["work_log_id"]) in h["reason"]
    assert str(h["changed_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    assert post_log(good(c)).status_code == 201
    assert len(rows("SELECT 1 FROM crop_cycle_history WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))) == 1


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-07-IT")
@pytest.mark.parametrize("status,ok", [("IN_PROGRESS", True), ("HARVESTED", True), ("SETTLED", True),
                                        ("CLOSED", False), ("CANCELLED", False), ("FAILED", False)])
def test_cycle_status_decides_whether_a_log_can_be_written(tc, status, ok, post_log, mk_cycle, good, rows):
    c = mk_cycle(status=status)
    r = post_log(good(c))
    if ok:
        assert r.status_code == 201, r.text
        (cy,) = rows("SELECT status FROM crop_cycle WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))
        assert cy["status"] == status  # only PLANNED moves
    else:
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
        assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-07-IT")
def test_closed_month_is_409_with_reopen_guidance_and_other_months_stay_open(tc, post_log, world, rf, mk_cycle, good,
                                                                              rows):
    c = mk_cycle(status="IN_PROGRESS")
    cp = rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                   period_year_month="2027-05")
    r = post_log(good(c, log_date="2027-05-31"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert "재오픈" in r.json()["message"]
    assert _count(rows, c["crop_cycle_id"]) == 0
    assert post_log(good(c, log_date="2027-06-01")).status_code == 201
    assert post_log(good(c, log_date="2027-04-30")).status_code == 201
    rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s", (cp["close_period_id"],))
    assert post_log(good(c, log_date="2027-05-31")).status_code == 201  # reopened


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-07-IT")
def test_season_close_of_the_cycle_is_409(tc, post_log, world, rf, mk_cycle, good, rows):
    c = mk_cycle(status="IN_PROGRESS")
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=c["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    r = post_log(good(c))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-02
@tc("TC-FR-WORK-02-07-IT")
def test_client_temp_id_is_accepted_and_a_repeat_of_the_same_key_is_409(tc, post_log, mk_cycle, good, rows):
    c = mk_cycle()
    code = good(c)["work_code_id"]
    tid = str(uuid.uuid4())
    b = good(c, work_code_id=code, client_temp_id=tid)
    assert post_log(b).status_code == 201
    r = post_log(b)
    assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", r.text
    assert _count(rows, c["crop_cycle_id"]) == 1
    assert post_log({**b, "log_date": "2027-05-11"}).status_code == 201


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-01-IT")
def test_unknown_or_other_farm_work_plan_cycle_pairs_never_change_data(tc, post_log, mk_cycle, good, rows):
    c = mk_cycle()
    before = _count(rows, c["crop_cycle_id"])
    r = post_log(good(c, log_date=str(date(2027, 5, 10))), farm_query=str(uuid.uuid4()))
    assert r.status_code == 403
    assert _count(rows, c["crop_cycle_id"]) == before
