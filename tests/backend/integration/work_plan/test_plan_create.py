"""POST /work-plans: registration, validation, permissions, cycle rules (FR-PLAN-01; ADR-0004/0043/0096/0108/0168).

@trace FR-PLAN-01
"""
from __future__ import annotations

import uuid

import pytest
from plan_tcmark import API, NOBODY, field_errors, tc


def _count(rows, cycle_id: str) -> int:
    return rows("SELECT count(*) AS n FROM work_plan WHERE crop_cycle_id=%s", (cycle_id,))[0]["n"]


# @trace FR-PLAN-01
@tc("TC-FR-PLAN-01-01-IT", "TC-FR-PLAN-01-06-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
@pytest.mark.parametrize("named_farm", [False, True])
def test_register_plan_with_the_five_values(tc, role, named_farm, post_plan, world, mk_cycle, assign, good, rows):
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    b = good(c, assignee_id=str(fw["app_user_id"]))
    r = post_plan(b, role=role, farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["status"] == "PLANNED" and j["crop_cycle_id"] == c["crop_cycle_id"]
    assert j["work_code_id"] == b["work_code_id"] and j["planned_date"] == "2027-05-10"
    assert float(j["target_quantity"]) == 100.0 and float(j["expected_cost_amount"]) == 100000
    assert j["assignee_id"] == str(fw["app_user_id"])
    (db,) = rows("SELECT * FROM work_plan WHERE work_plan_id=%s", (j["work_plan_id"],))
    assert db["status"] == "PLANNED" and str(db["assignee_id"]) == str(fw["app_user_id"])
    assert str(db["created_by"]) == str(world["users"][role]["app_user_id"])
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='work_plan' AND entity_id=%s", (j["work_plan_id"],))
    assert a["action_type"] == "CREATE" and a["after_value"]["status"] == "PLANNED" and a["before_value"] is None
    assert str(a["performed_by"]) == str(world["users"][role]["app_user_id"]) and a["actor_role"] == role


# @trace FR-PLAN-01
@tc("TC-FR-PLAN-01-06-IT")
def test_only_target_quantity_work_code_date_are_required_values(tc, post_plan, mk_cycle, good, rows):
    c = mk_cycle()
    b = good(c)
    del b["expected_cost_amount"]
    r = post_plan(b)
    assert r.status_code == 201, r.text
    assert r.json()["assignee_id"] is None and r.json()["expected_cost_amount"] is None


# @trace FR-PLAN-01
@tc("TC-FR-PLAN-01-06-IT")
def test_work_code_must_be_a_standard_active_work_code(tc, post_plan, mk_cycle, mk_code, good, rows):
    c = mk_cycle()
    for bad in (str(uuid.uuid4()), str(mk_code(is_active=False)["work_code_id"])):
        r = post_plan(good(c, work_code_id=bad))
        assert r.status_code == 400 and "work_code_id" in field_errors(r), r.text
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-PLAN-01
@tc("TC-FR-PLAN-01-02-IT")
def test_validation_is_400_and_changes_nothing(tc, post_plan, mk_cycle, good, rows):
    c = mk_cycle()
    cid = c["crop_cycle_id"]
    for key in ("crop_cycle_id", "work_code_id", "planned_date", "target_quantity"):
        b = good(c)
        del b[key]
        r = post_plan(b)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED" and key in field_errors(r), (key, r.text)
    bad_values = [
        ("crop_cycle_id", "not-a-uuid"), ("crop_cycle_id", ""), ("crop_cycle_id", 7), ("crop_cycle_id", None),
        ("work_code_id", "not-a-uuid"), ("work_code_id", None), ("work_code_id", 5),
        ("planned_date", "2027-13-40"), ("planned_date", ""), ("planned_date", 20270510), ("planned_date", None),
        ("planned_date", "1999-01-01"), ("planned_date", "2101-01-01"),
        ("target_quantity", -1), ("target_quantity", 0), ("target_quantity", "abc"), ("target_quantity", True),
        ("target_quantity", None), ("target_quantity", 10 ** 13),
        ("expected_cost_amount", -1), ("expected_cost_amount", "x"), ("expected_cost_amount", False),
        ("assignee_id", "not-a-uuid"), ("assignee_id", 3),
        ("target_unit", ""), ("target_unit", 5),
        ("status", "COMPLETED"), ("work_plan_id", NOBODY), ("surprise", 1),
    ]
    for key, value in bad_values:
        r = post_plan(good(c, **{key: value}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, value, r.status_code, r.text)
        if key not in ("status", "work_plan_id", "surprise"):
            assert key in field_errors(r), (key, value, r.text)
    r = post_plan(good(c), farm_query="not-a-uuid")
    assert r.status_code == 400
    r = post_plan(["x"])
    assert r.status_code == 400
    assert _count(rows, cid) == 0


# @trace FR-PLAN-01
@tc("TC-FR-PLAN-01-03-IT")
def test_roles_without_the_permission_and_other_accounts_get_403(tc, client, world, post_plan, mk_cycle, assign, good,
                                                                  rows):
    c = mk_cycle()
    assign(c, world["users"]["FIELD_WORKER"])
    for role in ("FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        for q in (None, str(world["fid"])):
            r = post_plan(good(c), role=role, farm_query=q)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, q, r.text)
    for hdr in (world["h_b"], world["h_lonely"]):  # owner of another account / owner role without membership
        for q in (None, str(world["fid"]), str(world["fid_b"])):
            r = client.post(API, params={"farm_business_id": q} if q else None, json=good(c), headers=hdr)
            assert r.status_code == 403, (q, r.text)
    # the owner of A naming the OTHER account for a cycle of A, and an unknown cycle
    r = post_plan(good(c), farm_query=str(world["fid_b"]))
    assert r.status_code == 403
    r = post_plan(good(c, crop_cycle_id="2027-NOPE-RICE-X-TRANSPLANT_GENERAL-0001"))
    assert r.status_code == 403
    assert client.post(API, json=good(c)).status_code == 401
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-PLAN-01
@tc("TC-FR-PLAN-01-03-IT")
def test_cycle_of_another_account_is_not_reachable_even_with_own_account_named(tc, client, world, mk_cycle, good):
    cb = mk_cycle(farm="B")
    r = client.post(API, params={"farm_business_id": str(world["fid"])}, json=good(cb), headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 403
    r = client.post(API, json=good(cb), headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 403


# @trace FR-PLAN-01
@tc("TC-FR-PLAN-01-01-IT")
@pytest.mark.parametrize("status", ["CLOSED", "CANCELLED", "FAILED"])
def test_no_plan_on_a_finished_cycle(tc, status, post_plan, mk_cycle, good, rows):
    c = mk_cycle(status=status)
    r = post_plan(good(c))
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-PLAN-01
@tc("TC-FR-PLAN-01-01-IT")
@pytest.mark.parametrize("status", ["PLANNED", "IN_PROGRESS", "HARVESTED", "SETTLED"])
def test_plan_on_an_open_cycle(tc, status, post_plan, mk_cycle, good):
    r = post_plan(good(mk_cycle(status=status)))
    assert r.status_code == 201, r.text


# @trace FR-PLAN-01
@tc("TC-FR-PLAN-01-01-IT")
def test_season_closed_cycle_is_closed_period_with_reopen_guidance(tc, post_plan, mk_cycle, good, rf, world, rows):
    c = mk_cycle()
    cp = rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=c["crop_cycle_id"],
                   close_type="SEASON_CLOSE")
    r = post_plan(good(c))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert "재오픈" in r.json()["message"]
    assert _count(rows, c["crop_cycle_id"]) == 0
    rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id=%s", (cp["close_period_id"],))
    assert post_plan(good(c)).status_code == 201  # a reopened season does not lock


# @trace FR-PLAN-01
@tc("TC-FR-PLAN-01-01-IT")
def test_assignee_candidates_on_register(tc, post_plan, world, mk_cycle, assign, good, rows, admin):
    from factories.memberships import add_membership
    from factories.users import create_user

    c = mk_cycle()
    fw, fm, am = world["users"]["FIELD_WORKER"], world["users"]["FARM_MANAGER"], world["users"]["ACCOUNT_MANAGER"]
    fw_unassigned = world["fw2"]
    assign(c, fw)
    assign(c, fm)
    assign(c, am)  # assigned but not a FIELD_WORKER/FARM_MANAGER
    revoked = create_user(admin, role="FIELD_WORKER")
    add_membership(admin, revoked, world["fid"], "FIELD_WORKER")
    assign(c, revoked, revoked=True)
    ex_member = create_user(admin, role="FIELD_WORKER")
    add_membership(admin, ex_member, world["fid"], "FIELD_WORKER", revoked=True)  # role revoked
    assign(c, ex_member)
    other_farm = world["fw_b"]
    assign(c, other_farm)  # assigned on the row but member of another account only
    for ok in (fw, fm):
        r = post_plan(good(c, assignee_id=str(ok["app_user_id"])))
        assert r.status_code == 201, (ok["user_id"], r.text)
    for bad in (fw_unassigned, am, revoked, ex_member, other_farm):
        r = post_plan(good(c, assignee_id=str(bad["app_user_id"])))
        assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE", r.text
        assert "assignee_id" in field_errors(r)
    r = post_plan(good(c, assignee_id=str(uuid.uuid4())))
    assert r.status_code == 422
    assert _count(rows, c["crop_cycle_id"]) == 2


# @trace FR-PLAN-01
@tc("TC-FR-PLAN-01-01-IT")
def test_assignment_of_another_cycle_does_not_make_a_candidate(tc, post_plan, world, mk_cycle, assign, good):
    c1, c2 = mk_cycle(), mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c1, fw)
    assert post_plan(good(c2, assignee_id=str(fw["app_user_id"]))).status_code == 422
    assert post_plan(good(c1, assignee_id=str(fw["app_user_id"]))).status_code == 201
