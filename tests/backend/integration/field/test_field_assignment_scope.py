"""Field assignment (PD-11 helper) and the ASSIGNED_FIELDS data scope (FR-AUTH-02, ADR-0041/0108).

Helper endpoints exist only in the API change log (section 0.0.15-C): @trace FR-FIELD-01, FR-AUTH-02.
Regression of QA-D-004 / QA-D-005 against real routes (no TC-ID: those cases belong to FR-AUTH-13/18).

@trace FR-FIELD-01, FR-AUTH-02
"""
from __future__ import annotations

import pytest
from field_tcmark import field_body, login, tc

API = "/api/v1/fields"


def _field(client, w, farm="fid"):
    r = client.post(API, params={"farm_business_id": str(w[farm])}, json=field_body(), headers=w["h"]["FARM_OWNER"])
    assert r.status_code == 201, r.text
    return r.json()


def _assign(client, w, field_id, user, cycle_id, role="FARM_OWNER", **extra):
    return client.post(f"{API}/{field_id}/assignments", json={"user_id": user["user_id"], "crop_cycle_id": cycle_id, **extra},
                       headers=w["h"][role])


def _ids(client, w, role, fid=None):
    r = client.get(API, params={"farm_business_id": str(fid or w["fid"])}, headers=w["h"][role])
    assert r.status_code == 200, r.text
    return {i["field_id"] for i in r.json()["items"]}


# @trace FR-AUTH-02
@tc("TC-FR-AUTH-02-04-IT", "TC-FR-AUTH-02-01-IT")
def test_field_worker_sees_only_assigned_fields(tc, client, world, mk_cycle, rf):
    fa, fb = _field(client, world), _field(client, world)
    cyc = mk_cycle(world["fid"], fa["field_id"], status="IN_PROGRESS")
    mk_cycle(world["fid"], fb["field_id"], status="IN_PROGRESS")
    fw_user = world["users"]["FIELD_WORKER"]
    assert _ids(client, world, "FIELD_WORKER") == set()
    assert _assign(client, world, fa["field_id"], fw_user, cyc["crop_cycle_id"]).status_code == 201
    assert _ids(client, world, "FIELD_WORKER") == {fa["field_id"]}  # assigned only: 200, the other one is absent
    assert _ids(client, world, "FARM_OWNER") >= {fa["field_id"], fb["field_id"]}
    assert _ids(client, world, "FARM_MANAGER") >= {fa["field_id"], fb["field_id"]}
    fw = world["h"]["FIELD_WORKER"]
    assert client.get(f"{API}/{fa['field_id']}/plots", headers=fw).status_code == 200
    assert client.get(f"{API}/{fb['field_id']}/plots", headers=fw).status_code == 403  # not assigned
    # another account's data: 403
    assert client.get(API, params={"farm_business_id": str(world["fid_b"])}, headers=fw).status_code == 403
    # FIELD_WORKER holds FIELD_VIEW only: no write on the assigned field either
    assert client.patch(f"{API}/{fa['field_id']}", json={"name": "x"}, headers=fw).status_code == 403


# @trace FR-AUTH-02
@tc("TC-FR-AUTH-02-01-IT")
def test_effective_permission_is_the_intersection(tc, client, world, member, make_user, mk_cycle, admin):
    """role x account scope x data scope: a read-only role never writes, a worker of A has no power in B."""
    from factories.memberships import add_membership

    f = _field(client, world)
    # CONSULTANT reads (READ_ONLY allows VIEW) but its READ_ONLY scope blocks every write
    assert client.get(API, params={"farm_business_id": str(world["fid"])}, headers=world["h"]["CONSULTANT"]).status_code == 200
    assert client.post(API, params={"farm_business_id": str(world["fid"])}, json=field_body(),
                       headers=world["h"]["CONSULTANT"]).status_code == 403
    # one user: FIELD_WORKER in A, FARM_OWNER in B -> owner power never leaks into A
    both = make_user(role="FIELD_WORKER")
    add_membership(admin, both, world["fid"], "FIELD_WORKER")
    add_membership(admin, both, world["fid_b"], "FARM_OWNER")
    w = {**world, "h": {**world["h"], "BOTH": login(client, both)}}
    assert _ids(client, w, "BOTH", world["fid"]) == set()
    assert client.patch(f"{API}/{f['field_id']}", json={"name": "x"}, headers=w["h"]["BOTH"]).status_code == 403
    assert client.post(API, params={"farm_business_id": str(world["fid_b"])}, json=field_body(),
                       headers=w["h"]["BOTH"]).status_code == 201
    # QA-D-005: no farm parameter at all, only the field in the path -> the field's own farm decides (403)
    assert client.get(f"{API}/{f['field_id']}/plots", headers=w["h"]["BOTH"]).status_code == 403
    mk_cycle(world["fid"], f["field_id"], status="PLANNED")


# @trace FR-AUTH-02
def test_qa_d_004_regression_on_real_field_routes(client, world):
    q = {"farm_business_id": str(world["fid"])}
    assert client.get(API, params=q, headers=world["h_b"]).status_code == 403  # logged in, no membership
    assert client.post(API, params=q, json=field_body(), headers=world["h"]["FIELD_WORKER"]).status_code == 403  # role lacks it
    assert client.get(API, params=q, headers=world["h"]["FARM_OWNER"]).status_code == 200
    assert client.get(API, params={"farm_business_id": str(world["fid_b"])}, headers=world["h"]["FIELD_WORKER"]).status_code == 403
    r = client.get(API, params=q)
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"
    assert client.post(API, params=q, json=field_body()).status_code == 401


# @trace FR-AUTH-02
def test_qa_d_005_regression_farm_agnostic_field_route(client, world, make_user, admin, mk_cycle):
    """FIELD_WORKER of A + FARM_OWNER of B: a route that names only the field must not lift A's row restriction."""
    from factories.memberships import add_membership

    f = _field(client, world)
    user = make_user(role="FIELD_WORKER")
    add_membership(admin, user, world["fid"], "FIELD_WORKER")
    add_membership(admin, user, world["fid_b"], "FARM_OWNER")
    h = login(client, user)
    assert client.get(f"{API}/{f['field_id']}/plots", headers=h).status_code == 403
    assert client.get(API, params={"farm_business_id": str(world["fid"])}, headers=h).json()["items"] == []
    assert client.get(f"{API}/{f['field_id']}/lease-contracts", headers=h).status_code == 403


# @trace FR-FIELD-01, FR-AUTH-02
def test_assignment_create_list_end(client, world, mk_cycle, rows):
    f = _field(client, world)
    c1 = mk_cycle(world["fid"], f["field_id"], status="IN_PROGRESS")
    c2 = mk_cycle(world["fid"], f["field_id"], status="PLANNED")
    fw = world["users"]["FIELD_WORKER"]
    r = _assign(client, world, f["field_id"], fw, c1["crop_cycle_id"], role="FARM_MANAGER")
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["crop_cycle_id"] == c1["crop_cycle_id"] and a["ended_at"] is None and a["is_current"] is True
    # same user + same field while a current row exists -> 409 (also for another cycle of the field)
    for cyc in (c1, c2):
        d = _assign(client, world, f["field_id"], fw, cyc["crop_cycle_id"])
        assert d.status_code == 409 and d.json()["error_code"] == "CONFLICT"
    lst = client.get(f"{API}/{f['field_id']}/assignments", headers=world["h"]["FARM_OWNER"]).json()["items"]
    assert [i["field_assignment_id"] for i in lst] == [a["field_assignment_id"]]
    end = f"/api/v1/field-assignments/{a['field_assignment_id']}/end"
    assert client.post(end, json={}, headers=world["h"]["FARM_OWNER"]).status_code == 400
    r = client.post(end, json={"reason": "담당 변경"}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200 and r.json()["ended_at"] and r.json()["is_current"] is False
    assert client.post(end, json={"reason": "again"}, headers=world["h"]["FARM_OWNER"]).status_code == 409
    assert rows("SELECT 1 FROM field_assignment WHERE field_assignment_id=%s", (a["field_assignment_id"],))  # row stays
    assert _ids(client, world, "FIELD_WORKER") == set()  # ended assignment no longer opens the field
    # history keeps the ended row and a re-assignment is a new row
    assert _assign(client, world, f["field_id"], fw, c2["crop_cycle_id"]).status_code == 201
    lst = client.get(f"{API}/{f['field_id']}/assignments", headers=world["h"]["FARM_OWNER"]).json()["items"]
    assert len(lst) == 2 and sum(1 for i in lst if i["is_current"]) == 1
    aud = rows("SELECT action_type FROM audit_log WHERE entity_type='field_assignment' ORDER BY performed_at")
    assert {x["action_type"] for x in aud} >= {"CREATE", "REVOKE"}


# @trace FR-FIELD-01, FR-AUTH-02
@pytest.mark.parametrize("role", ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_assignment_permission_denied(client, world, mk_cycle, role):
    f = _field(client, world)
    c = mk_cycle(world["fid"], f["field_id"], status="PLANNED")
    fw = world["users"]["FIELD_WORKER"]
    assert _assign(client, world, f["field_id"], fw, c["crop_cycle_id"], role=role).status_code == 403
    assert client.get(f"{API}/{f['field_id']}/assignments", headers=world["h"][role]).status_code == 403
    a = _assign(client, world, f["field_id"], fw, c["crop_cycle_id"]).json()
    r = client.post(f"/api/v1/field-assignments/{a['field_assignment_id']}/end", json={"reason": "x"}, headers=world["h"][role])
    assert r.status_code == 403
    assert client.get(f"{API}/{f['field_id']}/assignments", headers=world["h_b"]).status_code == 403


# @trace FR-FIELD-01, FR-AUTH-02
def test_assignment_target_rules(client, world, member, make_user, mk_cycle, rf):
    f = _field(client, world)
    other = _field(client, world)
    c = mk_cycle(world["fid"], f["field_id"], status="PLANNED")
    co = mk_cycle(world["fid"], other["field_id"], status="PLANNED")
    stranger = make_user(role="FIELD_WORKER")
    assert _assign(client, world, f["field_id"], stranger, c["crop_cycle_id"]).status_code == 422
    outsider = member("FIELD_WORKER", world["fid_b"])
    assert _assign(client, world, f["field_id"], outsider, c["crop_cycle_id"]).status_code == 422
    removed = member("FIELD_WORKER", world["fid"], status="REMOVED")
    assert _assign(client, world, f["field_id"], removed, c["crop_cycle_id"]).status_code == 422
    fw = world["users"]["FIELD_WORKER"]
    assert _assign(client, world, f["field_id"], fw, co["crop_cycle_id"]).status_code == 422  # cycle of another field
    assert _assign(client, world, f["field_id"], fw, "2026-X-Y-Z-W-0001").status_code == 422  # unknown cycle
    # exactly one way to name the user
    r = client.post(f"{API}/{f['field_id']}/assignments", json={"crop_cycle_id": c["crop_cycle_id"]},
                    headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400
    r = client.post(f"{API}/{f['field_id']}/assignments",
                    json={"app_user_id": str(fw["app_user_id"]), "crop_cycle_id": c["crop_cycle_id"]},
                    headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 201
    # a cancelled field takes no new assignment
    g = _field(client, world)
    gc = mk_cycle(world["fid"], g["field_id"], status="CLOSED")
    client.post(f"{API}/{g['field_id']}/cancel", json={"reason": "x"}, headers=world["h"]["FARM_OWNER"])
    assert _assign(client, world, g["field_id"], member("FIELD_WORKER", world["fid"]), gc["crop_cycle_id"]).status_code == 409
