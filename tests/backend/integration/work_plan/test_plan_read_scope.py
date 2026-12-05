"""GET /work-plans (list, filters) and GET /work-plans/{id}/history: permissions, scope, sensitive fields
(FR-PLAN-02, FR-PLAN-05; ADR-0041/0168, FR-AUTH-04, API spec Core v1.26 section 4).

@trace FR-PLAN-02, FR-PLAN-05
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest
from plan_tcmark import API, NOBODY, tc

VIEW_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")


@pytest.fixture()
def scene(world, mk_cycle, assign, mk_plan):
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    return {"cycle": c, "fw": fw, "plan": mk_plan(c, assignee=fw)}


def _hist(client, plan, headers, params=None):
    return client.get(f"{API}/{plan['work_plan_id']}/history", params=params, headers=headers)


# @trace FR-PLAN-02, FR-PLAN-05
@tc("TC-FR-PLAN-02-01-IT", "TC-FR-PLAN-05-01-IT")
@pytest.mark.parametrize("role", VIEW_ROLES)
def test_history_for_roles_with_the_permission(tc, role, client, world, scene, rows):
    p = scene["plan"]
    for who, body in (("FARM_OWNER", {"planned_date": "2027-06-01", "reason": "일정"}),):
        assert client.patch(f"{API}/{p['work_plan_id']}", json=body, headers=world["h"][who]).status_code == 200
    r = _hist(client, p, world["h"][role], {"farm_business_id": str(world["fid"])})
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert [x["changed_field"] for x in items] == ["planned_date"]
    assert set(items[0]) >= {"history_id", "work_plan_id", "changed_field", "before_value", "after_value", "reason",
                             "changed_by", "changed_at"}


# @trace FR-PLAN-02, FR-PLAN-05
@tc("TC-FR-PLAN-02-01-IT", "TC-FR-PLAN-05-01-IT")
def test_history_is_in_change_order_and_covers_reassignments(tc, client, world, scene, mk_plan, assign, rows):
    p, c = scene["plan"], scene["cycle"]
    fm = world["users"]["FARM_MANAGER"]
    assign(c, fm)
    assert client.patch(f"{API}/{p['work_plan_id']}", json={"planned_date": "2027-06-01", "reason": "정정 사유"},
                        headers=world["h"]["FARM_OWNER"]).status_code == 200
    assert client.post(f"{API}/{p['work_plan_id']}/reassign",
                       json={"new_assignee_id": str(fm["app_user_id"]), "reason": "교체"},
                       headers=world["h"]["FARM_OWNER"]).status_code == 200
    assert client.post(f"{API}/{p['work_plan_id']}/cancel", json={"reason": "중단"},
                       headers=world["h"]["FARM_OWNER"]).status_code == 200
    items = _hist(client, p, world["h"]["FARM_OWNER"]).json()["items"]
    assert [x["changed_field"] for x in items] == ["planned_date", "assignee_id", "status"]
    assert items[1]["reason"] == "교체" and items[2]["after_value"] == "CANCELLED"


# @trace FR-PLAN-02, FR-PLAN-05
@tc("TC-FR-PLAN-02-08-IT", "TC-FR-PLAN-05-05-IT")
def test_history_permission_denied_roles_and_other_accounts(tc, client, world, scene):
    p = scene["plan"]
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = _hist(client, p, world["h"][role])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    for hdr in (world["h_b"], world["h_lonely"]):
        for q in (None, {"farm_business_id": str(world["fid"])}, {"farm_business_id": str(world["fid_b"])}):
            assert _hist(client, p, hdr, q).status_code == 403, q
    assert _hist(client, p, world["h"]["FARM_OWNER"], {"farm_business_id": str(world["fid_b"])}).status_code == 403
    assert _hist(client, {"work_plan_id": NOBODY}, world["h"]["FARM_OWNER"]).status_code == 403  # unknown = foreign
    assert client.get(f"{API}/not-a-uuid/history", headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert client.get(f"{API}/{p['work_plan_id']}/history").status_code == 401


# @trace FR-PLAN-02, FR-PLAN-05
@tc("TC-FR-PLAN-02-08-IT", "TC-FR-PLAN-05-05-IT")
def test_field_worker_reads_only_own_plan_of_an_assigned_cycle(tc, client, world, scene, mk_plan, mk_cycle, assign):
    fw, c = scene["fw"], scene["cycle"]
    own = scene["plan"]
    assert _hist(client, own, world["h"]["FIELD_WORKER"]).status_code == 200
    other_plan = mk_plan(c, assignee=world["users"]["FARM_MANAGER"])  # same cycle, somebody else's plan
    assert _hist(client, other_plan, world["h"]["FIELD_WORKER"]).status_code == 403
    unassigned_cycle = mk_cycle()
    mine_elsewhere = mk_plan(unassigned_cycle, assignee=fw)  # own plan but no assignment on its cycle
    assert _hist(client, mine_elsewhere, world["h"]["FIELD_WORKER"]).status_code == 403
    assert _hist(client, other_plan, world["h"]["FARM_MANAGER"]).status_code == 200


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-01-IT")
def test_field_worker_does_not_see_the_cost_figures(tc, client, world, scene, rows):
    p = scene["plan"]
    assert client.patch(f"{API}/{p['work_plan_id']}", json={"expected_cost_amount": 777, "planned_date": "2027-06-02", "reason": "정정 사유"},
                        headers=world["h"]["FARM_OWNER"]).status_code == 200
    fw_items = _hist(client, p, world["h"]["FIELD_WORKER"]).json()["items"]
    assert [x["changed_field"] for x in fw_items] == ["planned_date"]
    owner_items = _hist(client, p, world["h"]["FARM_OWNER"]).json()["items"]
    assert {x["changed_field"] for x in owner_items} == {"planned_date", "expected_cost_amount"}
    q = {"farm_business_id": str(world["fid"]), "crop_cycle_id": p["crop_cycle_id"]}
    fw_row = client.get(API, params=q, headers=world["h"]["FIELD_WORKER"]).json()["items"][0]
    assert "expected_cost_amount" not in fw_row and "target_quantity" in fw_row
    fo_row = client.get(API, params=q, headers=world["h"]["FARM_OWNER"]).json()["items"][0]
    assert float(fo_row["expected_cost_amount"]) == 777


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-01-IT")
def test_list_scope_field_worker_sees_only_own_plans(tc, client, world, scene, mk_plan, mk_cycle, assign):
    c, fw = scene["cycle"], scene["fw"]
    q = {"farm_business_id": str(world["fid"])}
    other = mk_plan(c, assignee=world["users"]["FARM_MANAGER"])
    nobody = mk_plan(c)
    elsewhere_cycle = mk_cycle()
    elsewhere = mk_plan(elsewhere_cycle, assignee=fw)  # own plan, cycle not assigned
    fw_h = world["h"]["FIELD_WORKER"]
    ids = {x["work_plan_id"] for x in client.get(API, params=q, headers=fw_h).json()["items"]}
    others = {str(other["work_plan_id"]), str(nobody["work_plan_id"]), str(elsewhere["work_plan_id"])}
    assert str(scene["plan"]["work_plan_id"]) in ids and not ids & others  # omitted assignee = own, assigned cycles
    rows_ = client.get(API, params=q, headers=fw_h).json()["items"]
    assert all(x["assignee_id"] == str(fw["app_user_id"]) for x in rows_)  # nothing else of the account is visible
    r = client.get(API, params={**q, "assignee_id": str(fw["app_user_id"])}, headers=fw_h)
    assert r.status_code == 200 and {x["work_plan_id"] for x in r.json()["items"]} == ids
    r = client.get(API, params={**q, "assignee_id": str(world["users"]["FARM_MANAGER"]["app_user_id"])}, headers=fw_h)
    assert r.status_code == 403
    assert client.get(API, params={**q, "crop_cycle_id": elsewhere["crop_cycle_id"]}, headers=fw_h).status_code == 403
    mgr_ids = {x["work_plan_id"] for x in client.get(API, params=q, headers=world["h"]["FARM_MANAGER"]).json()["items"]}
    assert {str(other["work_plan_id"]), str(nobody["work_plan_id"]), str(elsewhere["work_plan_id"]),
            str(scene["plan"]["work_plan_id"])} <= mgr_ids


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-01-IT")
def test_list_filters(tc, client, world, mk_cycle, mk_plan, assign):
    c = mk_cycle()
    fm = world["users"]["FARM_MANAGER"]
    d = date(2031, 3, 10)
    a = mk_plan(c, assignee=fm, planned_date=d)
    b = mk_plan(c, planned_date=d + timedelta(days=5), status="DELAYED")
    x = mk_plan(c, planned_date=d + timedelta(days=20), status="COMPLETED")
    h = world["h"]["FARM_OWNER"]
    base = {"farm_business_id": str(world["fid"]), "crop_cycle_id": c["crop_cycle_id"]}

    def ids(**extra):
        r = client.get(API, params={**base, **extra}, headers=h)
        assert r.status_code == 200, r.text
        return [i["work_plan_id"] for i in r.json()["items"]]

    sid = lambda p: str(p["work_plan_id"])
    assert ids() == [sid(a), sid(b), sid(x)]  # ordered by planned date
    assert ids(planned_date=d.isoformat()) == [sid(a)]
    assert ids(**{"from": (d + timedelta(days=5)).isoformat(), "to": (d + timedelta(days=20)).isoformat()}) == [sid(b), sid(x)]
    assert ids(**{"from": (d + timedelta(days=6)).isoformat()}) == [sid(x)]
    assert ids(to=d.isoformat()) == [sid(a)]
    assert ids(status="DELAYED") == [sid(b)]
    assert ids(assignee_id=str(fm["app_user_id"])) == [sid(a)]
    # no crop_cycle_id: everything in the account's scope, still filtered
    r = client.get(API, params={"farm_business_id": str(world["fid"]), "planned_date": d.isoformat()}, headers=h)
    assert sid(a) in {i["work_plan_id"] for i in r.json()["items"]}
    # the account is named by the cycle alone
    r = client.get(API, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=h)
    assert r.status_code == 200 and len(r.json()["items"]) == 3


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-01-IT")
def test_list_invalid_query_is_400_invalid_query(tc, client, world, mk_cycle):
    h = world["h"]["FARM_OWNER"]
    q = {"farm_business_id": str(world["fid"])}
    for extra in ({"planned_date": "2027-13-40"}, {"from": "x"}, {"to": "2027-02-30"}, {"status": "FLYING"},
                  {"assignee_id": "not-a-uuid"}, {"crop_cycle_id": "not-a-uuid"},
                  {"from": "2027-02-01", "to": "2027-01-01"}, {"planned_date": "2027-01-01", "from": "2027-01-01"}):
        r = client.get(API, params={**q, **extra}, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY", (extra, r.status_code, r.text)
    r = client.get(API, headers=h)  # neither an account nor a cycle named
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert client.get(API, params={"farm_business_id": "x"}, headers=h).status_code == 400


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-01-IT")
def test_list_account_scope(tc, client, world, mk_cycle, mk_plan):
    ca, cb = mk_cycle(), mk_cycle(farm="B")
    pa, pb = mk_plan(ca), mk_plan(cb)
    ids_a = {i["work_plan_id"] for i in client.get(API, params={"farm_business_id": str(world["fid"])},
                                                    headers=world["h"]["FARM_OWNER"]).json()["items"]}
    assert str(pa["work_plan_id"]) in ids_a and str(pb["work_plan_id"]) not in ids_a
    assert client.get(API, params={"farm_business_id": str(world["fid"]), "crop_cycle_id": cb["crop_cycle_id"]},
                      headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(API, params={"crop_cycle_id": cb["crop_cycle_id"]}, headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(API, params={"farm_business_id": str(world["fid"])}, headers=world["h_b"]).status_code == 403
    ids_b = {i["work_plan_id"] for i in client.get(API, params={"farm_business_id": str(world["fid_b"])},
                                                    headers=world["h_b"]).json()["items"]}
    assert str(pb["work_plan_id"]) in ids_b and str(pa["work_plan_id"]) not in ids_b
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = client.get(API, params={"farm_business_id": str(world["fid"])}, headers=world["h"][role])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    assert client.get(API, params={"farm_business_id": str(world["fid"])}).status_code == 401


# @trace FR-PLAN-01, FR-PLAN-02, FR-PLAN-05
@tc("TC-FR-PLAN-01-03-IT", "TC-FR-PLAN-02-08-IT", "TC-FR-PLAN-05-05-IT")
def test_permission_matrix_of_every_work_plan_route(tc, client, world, mk_cycle, mk_plan, assign):
    """The shape tests/qa/test_permission_matrix.py applies to every route: allowed roles pass the permission layer,
    every other role gets 403 PERMISSION_DENIED, an outsider is refused, ``?farm_business_id=`` is accepted."""
    c = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(c, fw)
    p = mk_plan(c, assignee=fw)
    pid, fid = p["work_plan_id"], str(world["fid"])
    fo_fm = {"FARM_OWNER", "FARM_MANAGER"}
    routes = [
        ("POST", API, {}, fo_fm), ("GET", API, None, set(VIEW_ROLES)),
        ("PATCH", f"{API}/{pid}", {}, fo_fm), ("POST", f"{API}/{pid}/cancel", {}, fo_fm),
        ("POST", f"{API}/{pid}/reassign", {}, fo_fm), ("GET", f"{API}/{pid}/history", None, set(VIEW_ROLES)),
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
