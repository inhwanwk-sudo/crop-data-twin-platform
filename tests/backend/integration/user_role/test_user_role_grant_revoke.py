"""POST /users/{id}/roles and /users/{id}/roles/{user_farm_role_id}/revoke (FR-AUTH-01; ADR-0007/0031/0054/0094).

Permission AUTH_ROLE_GRANT (FARM_OWNER; SYS_ADMIN as a role of the account). ``{id}`` is the target's ``app_user_id``.
Grant needs an active member; revoke keeps the row (no physical delete) with reason + audit. Real PostgreSQL (PD-21).
"""
from __future__ import annotations

import threading
import uuid

import pytest
from role_tcmark import login, tc

ALL_ROLES = ["SYS_ADMIN", "FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]
DENIED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]  # case: denied FM FW SM AM CO


def _grant(client, h, target, farm_id, role="FARM_MANAGER", **extra):
    return client.post(f"/api/v1/users/{target['app_user_id']}/roles",
                       json={"role_code": role, "farm_business_id": str(farm_id), **extra}, headers=h)


def _revoke(client, h, target, role_row_id, body=None):
    return client.post(f"/api/v1/users/{target['app_user_id']}/roles/{role_row_id}/revoke",
                       json={"reason": "테스트 사유"} if body is None else body, headers=h)


def _role_rows(rows, user, farm_id):
    return rows("SELECT * FROM user_farm_role WHERE user_id = %s AND farm_business_id = %s ORDER BY granted_at",
                (user["app_user_id"], farm_id))


@pytest.fixture()
def staff(make_user, admin):
    """A user who is an ACTIVE member of the farm without any role yet (e.g. just accepted an invitation)."""

    def _s(farm_id):
        u = make_user(role="FIELD_WORKER")
        cur = admin.cursor()
        cur.execute("INSERT INTO user_farm_business (user_id, farm_business_id, status) VALUES (%s, %s, 'ACTIVE')",
                    (u["app_user_id"], farm_id))
        cur.close()
        return u

    return _s


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-01-IT")
@pytest.mark.parametrize("actor_role", ["FARM_OWNER", "SYS_ADMIN"])
def test_permitted_roles_grant_a_role(tc, client, farm, owner, member, staff, rows, actor_role):
    fid = farm["farm_business_id"]
    actor = owner if actor_role == "FARM_OWNER" else member("SYS_ADMIN", fid)
    target = staff(fid)
    r = _grant(client, login(client, actor), target, fid)
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["role_code"] == "FARM_MANAGER" and b["farm_business_id"] == str(fid)
    assert b["app_user_id"] == str(target["app_user_id"]) and b["revoked_at"] is None
    got = _role_rows(rows, target, fid)
    assert [(x["role_code"], x["granted_by"], x["revoked_at"]) for x in got] == [
        ("FARM_MANAGER", actor["app_user_id"], None)]
    aud = rows("SELECT * FROM audit_log WHERE entity_type = 'user_farm_role' AND entity_id = %s", (got[0]["user_farm_role_id"],))
    assert len(aud) == 1 and aud[0]["performed_by"] == actor["app_user_id"] and aud[0]["after_value"]["role_code"] == "FARM_MANAGER"


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-02-IT")
@pytest.mark.parametrize(
    "mutate, field",
    [
        (lambda b: b.pop("role_code"), "role_code"),
        (lambda b: b.pop("farm_business_id"), "farm_business_id"),
        (lambda b: b.update(role_code=""), "role_code"),
        (lambda b: b.update(role_code="테스트"), "role_code"),
        (lambda b: b.update(role_code="ROOT"), "role_code"),
        (lambda b: b.update(role_code=None), "role_code"),
        (lambda b: b.update(farm_business_id="not-a-uuid"), "farm_business_id"),
        (lambda b: b.update(farm_business_id=""), "farm_business_id"),
        (lambda b: b.update(data_scope_code="EVERYTHING"), "data_scope_code"),
        (lambda b: b.update(primary_role_code="SYS_ADMIN"), "primary_role_code"),
    ],
)
def test_grant_validation_is_400_and_changes_nothing(tc, client, farm, owner, staff, rows, mutate, field):
    fid = farm["farm_business_id"]
    target = staff(fid)
    body = {"role_code": "FARM_MANAGER", "farm_business_id": str(fid)}
    mutate(body)
    n_aud = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = client.post(f"/api/v1/users/{target['app_user_id']}/roles", json=body, headers=login(client, owner))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in {fe["field"].split(".")[0] for fe in r.json()["field_errors"]}
    assert _role_rows(rows, target, fid) == [] and rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n_aud


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-02-IT")
def test_grant_path_id_must_be_a_uuid_and_the_target_must_exist_and_be_a_member(
    tc, client, farm, owner, staff, make_user, rows
):
    fid = farm["farm_business_id"]
    h = login(client, owner)
    body = {"role_code": "FARM_MANAGER", "farm_business_id": str(fid)}
    assert client.post("/api/v1/users/not-a-uuid/roles", json=body, headers=h).status_code == 400
    r = client.post(f"/api/v1/users/{uuid.uuid4()}/roles", json=body, headers=h)
    assert r.status_code == 404 and r.json()["error_code"] == "NOT_FOUND"
    stranger = make_user(role="FARM_MANAGER")  # exists but does not belong to the account
    r = _grant(client, h, stranger, fid)
    assert r.status_code == 400 and r.json()["field_errors"][0]["field"] == "app_user_id"
    assert _role_rows(rows, stranger, fid) == []
    # a removed member cannot get a role either
    gone = staff(fid)
    rows("UPDATE user_farm_business SET status = 'REMOVED' WHERE user_id = %s", (gone["app_user_id"],))
    assert _grant(client, h, gone, fid).status_code == 400


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-03-IT")
@pytest.mark.parametrize("actor_role", ["FARM_OWNER", "SYS_ADMIN"])
def test_permitted_roles_revoke_a_role(tc, client, farm, owner, member, rows, actor_role):
    fid = farm["farm_business_id"]
    actor = owner if actor_role == "FARM_OWNER" else member("SYS_ADMIN", fid)
    target = member("FARM_MANAGER", fid)
    r = _revoke(client, login(client, actor), target, target["user_farm_role_id"])
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["user_farm_role_id"] == str(target["user_farm_role_id"]) and b["revoked_at"] is not None
    assert b["revoked_by"] == str(actor["app_user_id"])
    row = _role_rows(rows, target, fid)[0]
    assert row["revoked_at"] is not None and row["revoked_by"] == actor["app_user_id"]


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-04-IT")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 7}, {"memo": "x"}])
def test_revoke_validation_is_400_and_changes_nothing(tc, client, farm, owner, member, rows, body):
    fid = farm["farm_business_id"]
    target = member("FARM_MANAGER", fid)
    n = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = _revoke(client, login(client, owner), target, target["user_farm_role_id"], body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert any(fe["field"] == "reason" or fe["field"] == "memo" for fe in r.json()["field_errors"])
    assert _role_rows(rows, target, fid)[0]["revoked_at"] is None
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-05-IT")
def test_revoke_audit_row_has_actor_role_reason_and_before_after(tc, client, farm, owner, member, rows):
    fid = farm["farm_business_id"]
    target = member("FARM_MANAGER", fid)
    rid = target["user_farm_role_id"]
    n0 = rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s", (rid,))[0]["n"]
    assert _revoke(client, login(client, owner), target, rid, {}).status_code == 400  # without reason: nothing written
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s", (rid,))[0]["n"] == n0
    assert _revoke(client, login(client, owner), target, rid, {"reason": "담당 변경"}).status_code == 200
    aud = rows("SELECT * FROM audit_log WHERE entity_type = 'user_farm_role' AND entity_id = %s", (rid,))
    assert len(aud) == n0 + 1
    a = aud[-1]
    assert a["performed_by"] == owner["app_user_id"] and a["actor_role"] == "FARM_OWNER" and a["reason"] == "담당 변경"
    assert a["before_value"]["revoked_at"] is None and a["after_value"]["revoked_at"] is not None
    assert a["after_value"]["revoked_by"] == str(owner["app_user_id"]) and a["action_type"] == "REVOKE"


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-06-IT")
def test_other_roles_and_outside_accounts_cannot_grant_or_revoke(tc, client, farm, farm_b, owner, member, staff, rows):
    fid = farm["farm_business_id"]
    target = staff(fid)
    victim = member("FIELD_WORKER", fid)
    n_aud = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    actors = [member(r, fid) for r in DENIED] + [member("FARM_OWNER", farm_b["farm_business_id"])]  # last: other account
    for actor in actors:
        h = login(client, actor)
        r = _grant(client, h, target, fid)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", actor["primary_role_code"]
        r = _revoke(client, h, victim, victim["user_farm_role_id"])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", actor["primary_role_code"]
    assert _role_rows(rows, target, fid) == [] and _role_rows(rows, victim, fid)[0]["revoked_at"] is None
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n_aud
    assert client.post(f"/api/v1/users/{target['app_user_id']}/roles",
                       json={"role_code": "FARM_MANAGER", "farm_business_id": str(fid)}).status_code == 401
    # a FARM_OWNER of another account cannot grant in this one, even when the request names this farm in the body
    assert _grant(client, login(client, owner), target, farm_b["farm_business_id"]).status_code == 403


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-06-IT")
def test_platform_sys_admin_without_membership_cannot_grant_in_an_account(tc, client, farm, staff, make_user, rows):
    # ADR-0163 section 1: SYS_ADMIN is global for farm-independent codes only; a role grant names a farm
    platform = make_user(role="SYS_ADMIN")
    target = staff(farm["farm_business_id"])
    assert _grant(client, login(client, platform), target, farm["farm_business_id"]).status_code == 403
    assert _role_rows(rows, target, farm["farm_business_id"]) == []


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-09-IT")
def test_one_or_more_of_the_seven_roles_can_be_granted_and_other_values_are_400(
    tc, client, farm, member, staff, rows, make_user
):
    fid = farm["farm_business_id"]
    sa = member("SYS_ADMIN", fid)  # SYS_ADMIN inside the account may hand out any of the 7 roles
    h = login(client, sa)
    target = staff(fid)
    for role in ALL_ROLES:
        r = _grant(client, h, target, fid, role)
        assert r.status_code == 201, (role, r.text)
    assert [x["role_code"] for x in _role_rows(rows, target, fid)] == ALL_ROLES  # 7 roles on one user: no union logic
    assert _grant(client, h, staff(fid), fid, "AUDITOR").status_code == 400
    # two roles for two members, as in the case ({role_code: FARM_MANAGER} twice)
    assert _grant(client, h, staff(fid), fid).status_code == 201
    assert _grant(client, h, staff(fid), fid).status_code == 201


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-09-IT")
def test_same_role_twice_in_one_account_is_409_but_another_account_is_fine(
    tc, client, farm, farm_b, owner, staff, make_user, admin, member, rows
):
    fid = farm["farm_business_id"]
    h = login(client, owner)
    target = staff(fid)
    assert _grant(client, h, target, fid).status_code == 201
    r = _grant(client, h, target, fid)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert len(_role_rows(rows, target, fid)) == 1
    # the same user in a second account gets the same role there (N:M, FR-AUTH-09)
    owner_b = member("FARM_OWNER", farm_b["farm_business_id"])
    cur = admin.cursor()
    cur.execute("INSERT INTO user_farm_business (user_id, farm_business_id, status) VALUES (%s, %s, 'ACTIVE')",
                (target["app_user_id"], farm_b["farm_business_id"]))
    cur.close()
    assert _grant(client, login(client, owner_b), target, farm_b["farm_business_id"]).status_code == 201


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-09-IT")
def test_sys_admin_role_can_only_be_handed_out_by_sys_admin(tc, client, farm, owner, member, staff, rows):
    fid = farm["farm_business_id"]
    target = staff(fid)
    r = _grant(client, login(client, owner), target, fid, "SYS_ADMIN")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _role_rows(rows, target, fid) == []
    assert _grant(client, login(client, member("SYS_ADMIN", fid)), target, fid, "SYS_ADMIN").status_code == 201


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-09-IT")
def test_data_scope_code_is_checked_against_the_role_when_given(tc, client, farm, owner, staff, rows):
    fid = farm["farm_business_id"]
    h = login(client, owner)
    target = staff(fid)
    # ADR-0041: a role carries its seeded scope; naming another scope for it is a 400 (nothing is stored per grant)
    r = _grant(client, h, target, fid, "FIELD_WORKER", data_scope_code="ALL_FARM")
    assert r.status_code == 400 and r.json()["field_errors"][0]["field"] == "data_scope_code"
    assert _grant(client, h, target, fid, "FIELD_WORKER", data_scope_code="ASSIGNED_FIELDS").status_code == 201


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-09-IT")
def test_granting_roles_never_changes_the_display_role_nor_crosses_accounts(
    tc, client, farm, farm_b, owner, member, staff, rows
):
    """PD-27 #4 and the intersection rule: a SYS_ADMIN role in account A is not SYS_ADMIN anywhere else."""
    fid = farm["farm_business_id"]
    target = staff(fid)
    assert target["primary_role_code"] == "FIELD_WORKER"
    assert _grant(client, login(client, member("SYS_ADMIN", fid)), target, fid, "SYS_ADMIN").status_code == 201
    assert _grant(client, login(client, owner), target, fid, "FARM_OWNER").status_code == 201
    assert rows("SELECT primary_role_code FROM app_user WHERE app_user_id = %s", (target["app_user_id"],))[0][
        "primary_role_code"] == "FIELD_WORKER"
    h = login(client, target)
    # in account B the user has no scope: a farm-scoped call there is 403 although roles exist in account A
    assert client.get(f"/api/v1/farm-businesses/{farm_b['farm_business_id']}", headers=h).status_code == 403
    assert client.get(f"/api/v1/farm-businesses/{fid}", headers=h).status_code == 200  # FARM_OWNER there


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-10-IT")
def test_revoke_keeps_the_row_and_removes_the_effect(tc, client, farm, owner, member, rows):
    fid = farm["farm_business_id"]
    am = member("ACCOUNT_MANAGER", fid)
    h = login(client, am)
    assert client.get(f"/api/v1/farm-businesses/{fid}", headers=h).status_code == 200
    n_rows = rows("SELECT count(*) AS n FROM user_farm_role")[0]["n"]
    assert _revoke(client, login(client, owner), am, am["user_farm_role_id"]).status_code == 200
    assert rows("SELECT count(*) AS n FROM user_farm_role")[0]["n"] == n_rows  # not deleted
    assert client.get(f"/api/v1/farm-businesses/{fid}", headers=h).status_code == 403  # no longer effective
    # the second revoke of the same row is a state conflict, nothing changes again
    n_aud = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = _revoke(client, login(client, owner), am, am["user_farm_role_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n_aud


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-10-IT")
def test_regrant_after_revoke_reactivates_the_row_and_keeps_history(tc, client, farm, owner, member, rows):
    fid = farm["farm_business_id"]
    am = member("ACCOUNT_MANAGER", fid)
    h = login(client, owner)
    rid = am["user_farm_role_id"]
    assert _revoke(client, h, am, rid).status_code == 200
    r = _grant(client, h, am, fid, "ACCOUNT_MANAGER")
    assert r.status_code == 201 and r.json()["user_farm_role_id"] == str(rid)  # UNIQUE(user, farm, role): same row
    row = _role_rows(rows, am, fid)[0]
    assert row["revoked_at"] is None and row["revoked_by"] is None
    actions = [a["action_type"] for a in rows(
        "SELECT action_type FROM audit_log WHERE entity_id = %s ORDER BY performed_at", (rid,))]
    assert actions == ["REVOKE", "GRANT"]  # history survives in the audit trail


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-10-IT")
def test_wrong_user_or_unknown_role_row_is_404_for_an_authorised_caller_only(tc, client, farm, owner, member):
    fid = farm["farm_business_id"]
    a, b = member("FARM_MANAGER", fid), member("FIELD_WORKER", fid)
    h = login(client, owner)
    r = _revoke(client, h, a, b["user_farm_role_id"])  # row belongs to another user than the path says
    assert r.status_code == 404 and r.json()["error_code"] == "NOT_FOUND"
    assert _revoke(client, h, a, uuid.uuid4()).status_code == 404
    assert client.post(f"/api/v1/users/{a['app_user_id']}/roles/not-a-uuid/revoke", json={"reason": "r"},
                       headers=h).status_code == 400
    # a caller without the permission learns nothing about which row exists: 403 either way, before any 404
    fw = login(client, member("FIELD_WORKER", fid))
    for row_id in (b["user_farm_role_id"], uuid.uuid4()):
        r = _revoke(client, fw, a, row_id)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-03-IT")
def test_the_last_farm_owner_and_the_representative_cannot_lose_the_owner_role(
    tc, client, make_user, make_farm, member, rows
):
    owner = make_user(role="FARM_OWNER")
    farm = make_farm(owner)
    fid = farm["farm_business_id"]
    owner_role = rows("SELECT user_farm_role_id FROM user_farm_role WHERE user_id = %s AND farm_business_id = %s",
                      (owner["app_user_id"], fid))[0]["user_farm_role_id"]
    co = member("FARM_OWNER", fid)
    sa = login(client, member("SYS_ADMIN", fid))
    # the representative keeps FARM_OWNER while representative, even though a co-owner exists (ADR-0094 #2, #4)
    r = _revoke(client, sa, owner, owner_role)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _role_rows(rows, owner, fid)[0]["revoked_at"] is None
    # a co-owner who is not the representative can be revoked while the representative remains
    assert _revoke(client, login(client, owner), co, co["user_farm_role_id"]).status_code == 200


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-03-IT")
def test_last_active_farm_owner_who_is_not_representative_cannot_be_revoked(tc, client, make_user, make_farm, member, admin, rows):
    """The representative attribute may point at a user whose role is already gone only through direct SQL; the
    separate 'last FARM_OWNER' rule still protects the account (API spec 14: 계정의 마지막 FARM_OWNER는 회수 불가)."""
    owner = make_user(role="FARM_OWNER")
    farm = make_farm(owner)
    fid = farm["farm_business_id"]
    co = member("FARM_OWNER", fid)
    cur = admin.cursor()  # test-only manipulation: another user is the representative, `owner` becomes plain co-owner
    cur.execute("UPDATE farm_business SET representative_user_id = %s WHERE farm_business_id = %s", (co["user_id"], fid))
    cur.close()
    h = login(client, co)
    owner_role = rows("SELECT user_farm_role_id FROM user_farm_role WHERE user_id = %s AND farm_business_id = %s",
                      (owner["app_user_id"], fid))[0]["user_farm_role_id"]
    assert _revoke(client, h, owner, owner_role).status_code == 200  # co remains: allowed
    r = _revoke(client, h, co, co["user_farm_role_id"])  # co is the last one (and representative): 409
    assert r.status_code == 409
    cur = admin.cursor()
    cur.execute("UPDATE farm_business SET representative_user_id = %s WHERE farm_business_id = %s", (owner["user_id"], fid))
    cur.close()
    r = _revoke(client, h, co, co["user_farm_role_id"])  # not representative any more, but the last active FARM_OWNER
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _role_rows(rows, co, fid)[0]["revoked_at"] is None


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-03-IT")
def test_only_sys_admin_may_revoke_a_sys_admin_role(tc, client, farm, owner, member, rows):
    fid = farm["farm_business_id"]
    sa = member("SYS_ADMIN", fid)
    r = _revoke(client, login(client, owner), sa, sa["user_farm_role_id"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _role_rows(rows, sa, fid)[0]["revoked_at"] is None
    assert _revoke(client, login(client, member("SYS_ADMIN", fid)), sa, sa["user_farm_role_id"]).status_code == 200


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-03-IT")
def test_concurrent_revokes_of_one_role_row_give_one_200_and_one_409(tc, settings, engine, farm, owner, member, rows):
    """The role row and the farm row are locked, so a double click or two admins cannot both succeed."""
    from app.main import create_app
    from fastapi.testclient import TestClient

    fid = farm["farm_business_id"]
    target = member("FARM_MANAGER", fid)
    c1 = TestClient(create_app(settings=settings, engine=engine), raise_server_exceptions=False)
    c2 = TestClient(create_app(settings=settings, engine=engine), raise_server_exceptions=False)
    h1, h2 = login(c1, owner), login(c2, owner)
    results: list[int] = []

    def go(client, h):
        results.append(_revoke(client, h, target, target["user_farm_role_id"]).status_code)

    ts = [threading.Thread(target=go, args=(c1, h1)), threading.Thread(target=go, args=(c2, h2))]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(results) == [200, 409], results
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s AND action_type = 'REVOKE'",
                (target["user_farm_role_id"],))[0]["n"] == 1


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-06-IT")
def test_permission_is_checked_before_the_body_is_validated(tc, client, farm, farm_b, member, staff, rows):
    fid = farm["farm_business_id"]
    target = staff(fid)
    fw = login(client, member("FIELD_WORKER", fid))
    outsider = login(client, member("FARM_OWNER", farm_b["farm_business_id"]))
    for bad in ({}, {"role_code": "ROOT", "farm_business_id": str(fid)}, {"role_code": "FARM_MANAGER"}):
        for h in (fw, outsider):
            r = client.post(f"/api/v1/users/{target['app_user_id']}/roles", json=bad,
                            params={"farm_business_id": str(fid)}, headers=h)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (bad, r.text)
    # an unauthenticated call is 401 whatever the body looks like
    assert client.post(f"/api/v1/users/{target['app_user_id']}/roles", json={}).status_code == 401
    assert client.post(f"/api/v1/users/{target['app_user_id']}/roles/{uuid.uuid4()}/revoke", json={}).status_code == 401
    assert _role_rows(rows, target, fid) == []


# @trace FR-AUTH-01
@tc("TC-FR-AUTH-01-06-IT")
def test_the_account_of_a_grant_is_the_one_in_the_body_not_a_query_value(tc, client, farm, farm_b, owner, member, staff):
    """An owner of account A must not grant in account B by sending A in the query and B in the body."""
    owner_a = login(client, owner)
    target_b = staff(farm_b["farm_business_id"])
    r = client.post(f"/api/v1/users/{target_b['app_user_id']}/roles",
                    json={"role_code": "FARM_MANAGER", "farm_business_id": str(farm_b["farm_business_id"])},
                    params={"farm_business_id": str(farm["farm_business_id"])}, headers=owner_a)
    assert r.status_code == 403
