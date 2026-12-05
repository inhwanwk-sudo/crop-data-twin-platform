"""POST /users/{id}/password-reset and POST /admin/users/{id}/unlock (FR-AUTH-28; ADR-0091, ADR-0081).

@trace FR-AUTH-28
"""
from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from factories.wo103_fixtures import API, login, tc

DENIED_ROLES = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]
TEMP_KEYS = ("temporary_password",)


def reset(client, headers, target) -> object:
    return client.post(f"{API}/users/{target['app_user_id']}/password-reset", headers=headers)


def unlock(client, headers, target) -> object:
    return client.post(f"{API}/admin/users/{target['app_user_id']}/unlock", headers=headers)


def hash_of(rows, user) -> str:
    return rows("SELECT password_hash FROM app_user WHERE app_user_id = %s", (user["app_user_id"],))[0]["password_hash"]


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-01-IT")
def test_owner_issues_a_temporary_password_to_a_member(tc, client, member, farm, rows):
    owner = member("FARM_OWNER", farm)
    worker = member("FIELD_WORKER", farm)
    before = hash_of(rows, worker)
    r = reset(client, login(client, owner), worker)
    assert r.status_code == 200, r.text
    temp = r.json()["temporary_password"]
    assert len(temp) >= 12 and temp != worker["plain_password"]
    assert r.headers["cache-control"] == "no-store"
    after = hash_of(rows, worker)
    assert after != before and after.startswith("$argon2id$") and temp not in after
    ok = client.post(f"{API}/auth/login", json={"user_id": worker["user_id"], "password": temp})
    assert ok.status_code == 200
    assert client.post(f"{API}/auth/login", json={"user_id": worker["user_id"], "password": worker["plain_password"]}).status_code == 401


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-02-IT")
def test_sys_admin_unlocks_a_locked_user(tc, client, make_user, rows, clock):
    locked = make_user(failed_login_count=5, locked_until=clock.now() + timedelta(minutes=10))
    assert client.post(f"{API}/auth/login", json={"user_id": locked["user_id"], "password": locked["plain_password"]}).status_code == 423
    sa = login(client, make_user(role="SYS_ADMIN"))  # no farm membership: ACCOUNT_UNLOCK is a global code
    r = unlock(client, sa, locked)
    assert r.status_code == 200, r.text
    row = rows("SELECT failed_login_count, locked_until FROM app_user WHERE app_user_id = %s", (locked["app_user_id"],))[0]
    assert row["failed_login_count"] == 0 and row["locked_until"] is None
    assert client.post(f"{API}/auth/login", json={"user_id": locked["user_id"], "password": locked["plain_password"]}).status_code == 200


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-03-IT")
@pytest.mark.parametrize("role", DENIED_ROLES)
def test_roles_without_the_code_are_403_and_nothing_changes(tc, client, member, farm, rows, role):
    caller = member(role, farm)
    target = member("FIELD_WORKER", farm)
    before = hash_of(rows, target)
    r = reset(client, login(client, caller), target)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert hash_of(rows, target) == before
    assert rows("SELECT 1 FROM audit_log WHERE entity_type = 'app_user' AND entity_id = %s", (target["app_user_id"],)) == []


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-03-IT")
def test_an_owner_of_another_farm_is_403(tc, client, member, farm, rf, rows):
    from factories.memberships import create_farm

    other_farm = create_farm(rf)["farm_business_id"]
    outsider_owner = member("FARM_OWNER", other_farm)
    target = member("FIELD_WORKER", farm)
    before = hash_of(rows, target)
    r = reset(client, login(client, outsider_owner), target)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert hash_of(rows, target) == before


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-03-IT")
def test_password_reset_needs_login_and_unknown_targets_are_404(tc, client, member, farm):
    assert client.post(f"{API}/users/{uuid.uuid4()}/password-reset").status_code == 401
    owner = login(client, member("FARM_OWNER", farm))
    r = client.post(f"{API}/users/{uuid.uuid4()}/password-reset", headers=owner)
    assert r.status_code == 404 and r.json()["error_code"] == "NOT_FOUND"
    assert client.post(f"{API}/users/not-a-uuid/password-reset", headers=owner).status_code == 400


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-06-IT")
def test_only_the_owner_resets_a_member_never_oneself_and_there_is_no_self_service_path(
    tc, client, member, farm, rf, rows
):
    from factories.memberships import create_farm

    owner = member("FARM_OWNER", farm)
    h = login(client, owner)
    manager = member("FARM_MANAGER", farm)
    first = reset(client, h, manager)
    second = reset(client, h, manager)
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["temporary_password"] != second.json()["temporary_password"]  # fresh one each time
    # shown once: nothing in any read path returns it again
    users = client.get(f"{API}/users?user_id={manager['user_id']}", headers=h)
    assert users.status_code == 403 and first.json()["temporary_password"] not in users.text
    # a member of another farm
    other = member("FIELD_WORKER", create_farm(rf)["farm_business_id"])
    assert reset(client, h, other).status_code == 403
    # not oneself
    me = reset(client, h, owner)
    assert me.status_code == 403 and me.json()["error_code"] == "PERMISSION_DENIED"
    # no self-service reset endpoint
    for path in ("/auth/password-reset", "/auth/password/reset", "/auth/forgot-password", "/auth/password/forgot"):
        assert client.post(f"{API}{path}", json={"user_id": owner["user_id"]}).status_code in (404, 405), path
    # a removed (non-active) member is not a member any more
    gone = member("FIELD_WORKER", farm, status="REMOVED")
    assert reset(client, h, gone).status_code == 403


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-06-IT")
def test_the_owner_can_not_reset_a_sys_admin_and_sys_admin_resets_a_representative(tc, client, member, farm, make_user, rows, admin):
    owner = member("FARM_OWNER", farm)
    sa_user = make_user(role="SYS_ADMIN")
    from factories.memberships import add_membership

    add_membership(admin, sa_user, farm, "FARM_MANAGER")  # a platform operator who also sits in the farm
    assert reset(client, login(client, owner), sa_user).status_code == 403
    # ADR-0091 #3: SYS_ADMIN issues the representative's temporary password (owner forgot it)
    admin.cursor().execute("UPDATE farm_business SET representative_user_id = %s WHERE farm_business_id = %s",
                           (owner["user_id"], farm))
    r = reset(client, login(client, make_user(role="SYS_ADMIN")), owner)
    assert r.status_code == 200, r.text
    # SYS_ADMIN may not reset an ordinary member who is not a representative
    worker = member("FIELD_WORKER", farm)
    assert reset(client, login(client, make_user(role="SYS_ADMIN")), worker).status_code == 403


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-07-IT")
def test_issuing_revokes_every_refresh_token_of_the_member(tc, client, member, farm, rows):
    owner = member("FARM_OWNER", farm)
    worker = member("FIELD_WORKER", farm)
    creds = {"user_id": worker["user_id"], "password": worker["plain_password"]}
    s1 = client.post(f"{API}/auth/login", json=creds).json()
    s2 = client.post(f"{API}/auth/login", json=creds).json()  # a second device
    assert reset(client, login(client, owner), worker).status_code == 200
    for s in (s1, s2):
        r = client.post(f"{API}/auth/refresh", json={"refresh_token": s["refresh_token"]})
        assert r.status_code == 401, r.text
    live = rows("SELECT count(*) AS n FROM auth_refresh_token WHERE user_id = %s AND revoked_at IS NULL", (worker["app_user_id"],))
    assert live[0]["n"] == 0
    acc = rows("SELECT action_code, detail FROM access_log WHERE action_code = 'PASSWORD_TEMP_ISSUED' AND user_id = %s", (worker["app_user_id"],))
    assert len(acc) == 1
    aud = rows("SELECT * FROM audit_log WHERE entity_type = 'app_user' AND entity_id = %s", (worker["app_user_id"],))
    assert [a["action_type"] for a in aud] == ["PASSWORD_RESET"] and aud[0]["performed_by"] == owner["app_user_id"]
    assert "password" not in str(aud[0]["after_value"]).lower().replace("password_reset", "")  # no hash/plain in audit


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-07-IT")
def test_first_login_with_a_temporary_password_forces_a_change_before_other_apis(tc, client, member, farm):
    """Second half of the case (ADR-0165): after the temporary-password login every other API is 403
    PASSWORD_CHANGE_REQUIRED until the password is changed; afterwards the APIs work again."""
    owner = member("FARM_OWNER", farm)
    worker = member("FIELD_WORKER", farm)
    temp = reset(client, login(client, owner), worker).json()["temporary_password"]
    tok = client.post(f"{API}/auth/login", json={"user_id": worker["user_id"], "password": temp}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    r = client.get(f"{API}/users", headers=h)
    assert r.status_code == 403 and r.json()["error_code"] == "PASSWORD_CHANGE_REQUIRED"
    me = client.get(f"{API}/auth/me", headers=h)  # exempt, shows the flag
    assert me.status_code == 200 and me.json()["user"]["must_change_password"] is True
    ch = client.post(f"{API}/auth/password/change", headers=h,
                     json={"current_password": temp, "new_password": "Brand-New-Passw0rd"})
    assert ch.status_code == 204
    fresh = client.post(f"{API}/auth/login", json={"user_id": worker["user_id"], "password": "Brand-New-Passw0rd"})
    assert fresh.status_code == 200 and fresh.json()["must_change_password"] is False
    h2 = {"Authorization": "Bearer " + fresh.json()["access_token"]}
    assert client.get(f"{API}/users", headers=h2).status_code == 403  # now a plain permission error
    assert client.get(f"{API}/users", headers=h2).json()["error_code"] == "PERMISSION_DENIED"
    assert client.get(f"{API}/auth/me", headers=h2).json()["user"]["must_change_password"] is False


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-08-IT")
def test_only_sys_admin_unlocks_and_the_unlock_is_recorded(tc, client, make_user, member, farm, rows, clock, admin):
    locked = make_user(failed_login_count=5, locked_until=clock.now() + timedelta(minutes=15))
    for role in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"):
        h = login(client, member(role, farm))
        r = unlock(client, h, locked)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    assert rows("SELECT locked_until FROM app_user WHERE app_user_id = %s", (locked["app_user_id"],))[0]["locked_until"] is not None
    # a farm owner of the locked user's own farm still can not unlock (ADR-0091 #5)
    from factories.memberships import add_membership

    add_membership(admin, locked, farm, "FIELD_WORKER")
    ownr = member("FARM_OWNER", farm)
    assert unlock(client, login(client, ownr), locked).status_code == 403
    sa = make_user(role="SYS_ADMIN")
    r = unlock(client, login(client, sa), locked)
    assert r.status_code == 200
    assert r.json()["locked_until"] is None
    acc = rows("SELECT * FROM access_log WHERE action_code = 'ACCOUNT_UNLOCKED' AND user_id = %s", (locked["app_user_id"],))
    assert len(acc) == 1
    aud = rows("SELECT * FROM audit_log WHERE entity_type = 'app_user' AND entity_id = %s", (locked["app_user_id"],))
    assert [a["action_type"] for a in aud] == ["UNLOCK"] and aud[0]["performed_by"] == sa["app_user_id"]
    assert unlock(client, login(client, sa), {"app_user_id": uuid.uuid4()}).status_code == 404
    assert client.post(f"{API}/admin/users/{locked['app_user_id']}/unlock").status_code == 401


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-06-IT")
def test_a_user_with_a_membership_in_another_farm_can_not_be_reset_by_this_farms_owner(
    tc, client, member, farm, rf, rows, admin, make_user
):
    """QA-D-022 / ADR-0169 #1: farm A's owner must not take over the owner of farm B who is only a consultant in A."""
    from factories.memberships import add_membership, create_farm

    farm_b = create_farm(rf)["farm_business_id"]
    owner_a = member("FARM_OWNER", farm)
    x = member("FARM_OWNER", farm_b)  # owner of B ...
    add_membership(admin, x, farm, "CONSULTANT")  # ... and a consultant member of A
    before = hash_of(rows, x)
    r = reset(client, login(client, owner_a), x)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert hash_of(rows, x) == before
    assert rows("SELECT 1 FROM audit_log WHERE entity_type = 'app_user' AND entity_id = %s", (x["app_user_id"],)) == []
    assert client.post(f"{API}/auth/login", json={"user_id": x["user_id"], "password": x["plain_password"]}).status_code == 200
    # a member who only belongs to A is still resettable; a removed membership in B does not block
    only_a = member("FIELD_WORKER", farm)
    assert reset(client, login(client, owner_a), only_a).status_code == 200
    formerly = member("FIELD_WORKER", farm)
    add_membership(admin, formerly, farm_b, "FIELD_WORKER", status="REMOVED")
    assert reset(client, login(client, owner_a), formerly).status_code == 200
    # an owner of two farms may reset someone who belongs to both of them
    owner_ab = member("FARM_OWNER", farm)
    add_membership(admin, owner_ab, farm_b, "FARM_OWNER")
    both = member("FIELD_WORKER", farm)
    add_membership(admin, both, farm_b, "FIELD_WORKER")
    assert reset(client, login(client, owner_ab), both).status_code == 200
    assert reset(client, login(client, owner_a), both).status_code == 403  # owner of A only: not all of both's farms


# @trace FR-AUTH-28
def test_sys_admin_with_a_farm_membership_uses_the_sys_admin_path_for_another_farms_representative(
    client, member, make_user, rf, admin, rows
):
    """ADR-0171 #2 regression: a SYS_ADMIN who ALSO belongs to a farm (membership with the SYS_ADMIN role) used to be
    judged by the owner path (target's farms must all be the caller's) and got 403 for another farm's representative."""
    from factories.memberships import add_membership, create_farm

    own_farm = create_farm(rf)["farm_business_id"]
    sa = make_user(role="SYS_ADMIN")
    add_membership(admin, sa, own_farm, "SYS_ADMIN")
    other = create_farm(rf)["farm_business_id"]
    rep = member("FARM_OWNER", other)
    ordinary = member("FIELD_WORKER", other)
    cur = admin.cursor()
    cur.execute("UPDATE farm_business SET representative_user_id = %s WHERE farm_business_id = %s",
                (rep["user_id"], other))
    cur.close()
    h = login(client, sa)
    r = reset(client, h, rep)
    assert r.status_code == 200 and r.headers.get("cache-control") == "no-store", r.text
    assert rows("SELECT actor_role FROM audit_log WHERE entity_id = %s AND action_type = 'PASSWORD_RESET' "
                "ORDER BY performed_at DESC", (rep["app_user_id"],))[0]["actor_role"] == "SYS_ADMIN"
    # a non-representative target stays refused, and so does a platform administrator and oneself
    assert reset(client, h, ordinary).status_code == 403
    assert reset(client, h, make_user(role="SYS_ADMIN")).status_code == 403
    assert reset(client, h, sa).status_code == 403


# @trace FR-AUTH-28
def test_owner_path_keeps_the_target_restriction_for_non_sys_admin_callers(client, member, rf, make_user, admin):
    from factories.memberships import add_membership, create_farm

    farm_a = create_farm(rf)["farm_business_id"]
    farm_b = create_farm(rf)["farm_business_id"]
    owner = member("FARM_OWNER", farm_a)
    both = member("FIELD_WORKER", farm_a)
    add_membership(admin, both, farm_b, "FIELD_WORKER")
    assert reset(client, login(client, owner), both).status_code == 403  # also in another farm (ADR-0169 #1)


# @trace FR-AUTH-28
def test_an_owner_can_not_issue_a_temporary_password_to_another_owner(client, member, rf, make_user, admin, rows):
    """QA-D-038 / ADR-0172 #1: FARM_OWNER -> FARM_OWNER (representative or co-owner) is 403 and changes nothing."""
    from factories.memberships import add_membership, create_farm

    farm_a = create_farm(rf)["farm_business_id"]
    rep = member("FARM_OWNER", farm_a)
    co = member("FARM_OWNER", farm_a)
    cur = admin.cursor()
    cur.execute("UPDATE farm_business SET representative_user_id = %s WHERE farm_business_id = %s",
                (rep["user_id"], farm_a))
    cur.close()
    # same farm, both directions (representative <-> co-owner)
    for caller, target in ((rep, co), (co, rep)):
        before = hash_of(rows, target)
        r = reset(client, login(client, caller), target)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
        assert hash_of(rows, target) == before
        assert rows("SELECT 1 FROM audit_log WHERE entity_type = 'app_user' AND entity_id = %s "
                    "AND action_type = 'PASSWORD_RESET'", (target["app_user_id"],)) == []
    # a member who is a FARM_OWNER of this farm and also holds a plain role in it is still an owner
    # an owner of ANOTHER farm who also holds a non-owner role in the caller's farm: still an owner (also ADR-0169 #1)
    farm_b = create_farm(rf)["farm_business_id"]
    dual = member("FARM_OWNER", farm_b)
    add_membership(admin, dual, farm_a, "FIELD_WORKER")
    assert reset(client, login(client, rep), dual).status_code == 403
    # an owner who is the target only through a REVOKED owner role is an ordinary member again
    ex_owner = member("FIELD_WORKER", farm_a)
    rid = add_membership(admin, ex_owner, farm_a, "FARM_OWNER", revoked=True)
    assert rid is not None
    assert reset(client, login(client, rep), ex_owner).status_code == 200
    # general members stay allowed, and SYS_ADMIN -> representative stays allowed
    assert reset(client, login(client, rep), member("FARM_MANAGER", farm_a)).status_code == 200
    r = reset(client, login(client, make_user(role="SYS_ADMIN")), rep)
    assert r.status_code == 200 and "temporary_password" in r.json()
