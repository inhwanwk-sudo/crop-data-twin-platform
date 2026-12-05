"""GET /farm-businesses/{id}/members (WO-112b; ADR-0170 #1, FR-AUTH-01, FR-AUTH-09, ADR-0031/0094/0117).

No TC id exists for this endpoint (it came from ADR-0170 after the case catalog was approved), so the tests are traced to
the FR only. Permission: ``AUTH_ROLE_GRANT`` (FARM_OWNER, SYS_ADMIN in the seed: the members list is the data of the
role-grant screen) in the named account; a platform SYS_ADMIN (``primary_role_code``) reads any account without
membership (read only). Real PostgreSQL in a throwaway schema (PD-21).
"""
from __future__ import annotations

import pytest
from app.core.masking import mask_phone
from factories.memberships import add_membership
from farm_tcmark import login

API = "/api/v1/farm-businesses"
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
ALLOWED = {"FARM_OWNER", "SYS_ADMIN"}  # seed holders of AUTH_ROLE_GRANT (DDL 18)


def _url(fid) -> str:
    return f"{API}/{fid}/members"


def _by_user(items) -> dict:
    return {i["user_id"]: i for i in items}


# @trace FR-AUTH-01, FR-AUTH-09
@pytest.mark.parametrize("role", ROLES)
def test_seven_roles_allowed_and_denied(role, client, farm, owner, member):
    fid = farm["farm_business_id"]
    u = owner if role == "FARM_OWNER" else member(role, fid)
    r = client.get(_url(fid), headers=login(client, u))
    if role in ALLOWED:
        assert r.status_code == 200, r.text
        assert u["user_id"] in _by_user(r.json()["items"])
    else:
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text


# @trace FR-AUTH-01, FR-AUTH-09
def test_body_lists_members_roles_and_status_with_masked_phone(client, farm, owner, member, make_user, admin, rows):
    from factories.memberships import revoke_role

    fid = farm["farm_business_id"]
    fw = member("FIELD_WORKER", fid)
    both = member("SALES_MANAGER", fid)  # a second role for the same user
    rid2 = add_membership(admin, both, fid, "ACCOUNT_MANAGER")
    revoked = member("FARM_MANAGER", fid)
    revoke_role(admin, revoked["user_farm_role_id"])
    removed = member("FARM_MANAGER", fid, status="REMOVED")
    invited = member("FIELD_WORKER", fid, status="INVITED")
    inactive = member("FIELD_WORKER", fid)
    cur = admin.cursor()
    cur.execute("UPDATE app_user SET is_active = false WHERE app_user_id = %s", (inactive["app_user_id"],))
    cur.close()

    r = client.get(_url(fid), headers=login(client, owner))
    assert r.status_code == 200, r.text
    items = _by_user(r.json()["items"])
    assert set(r.json()) == {"items"}
    assert set(items) == {u["user_id"] for u in (owner, fw, both, revoked, removed, invited, inactive)}
    for it in items.values():
        assert set(it) == {"app_user_id", "user_id", "display_name", "phone_number", "status", "roles"}
        for ro in it["roles"]:
            assert {"role_code", "status", "user_farm_role_id"} <= set(ro)
    assert items[owner["user_id"]]["status"] == "ACTIVE"
    assert items[owner["user_id"]]["app_user_id"] == str(owner["app_user_id"])
    assert items[owner["user_id"]]["display_name"] == owner["username"]
    assert [(x["role_code"], x["status"]) for x in items[owner["user_id"]]["roles"]] == [("FARM_OWNER", "ACTIVE")]
    # two roles of one user are two entries of ONE member, never merged into one role
    assert sorted((x["role_code"], x["status"]) for x in items[both["user_id"]]["roles"]) == [
        ("ACCOUNT_MANAGER", "ACTIVE"), ("SALES_MANAGER", "ACTIVE")]
    assert str(rid2) in {x["user_farm_role_id"] for x in items[both["user_id"]]["roles"]}
    assert items[revoked["user_id"]]["status"] == "ACTIVE"
    assert [(x["role_code"], x["status"]) for x in items[revoked["user_id"]]["roles"]] == [("FARM_MANAGER", "REVOKED")]
    assert items[removed["user_id"]]["status"] == "REMOVED"
    assert items[invited["user_id"]]["status"] == "INVITED"
    assert items[inactive["user_id"]]["status"] == "INACTIVE"
    # phone numbers: masked only, in every row and nowhere else in the body
    for u in (owner, fw, both, revoked, removed, invited, inactive):
        assert items[u["user_id"]]["phone_number"] == mask_phone(u["phone_number"])
        assert u["phone_number"] not in r.text
    # a read leaves no audit trail and changes nothing
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s", (fid,))[0]["n"] == 0


# @trace FR-AUTH-01, FR-AUTH-09
def test_other_accounts_members_never_appear_and_cross_farm_access_is_denied(
    client, farm, owner, member, make_user, make_farm
):
    fid = farm["farm_business_id"]
    other_owner = make_user(role="FARM_OWNER")
    other = make_farm(other_owner)["farm_business_id"]
    stranger = member("FIELD_WORKER", other)
    r = client.get(_url(fid), headers=login(client, owner))
    assert stranger["user_id"] not in {i["user_id"] for i in r.json()["items"]}
    # IDOR: the owner of B names A; the owner of A names B
    denied = client.get(_url(fid), headers=login(client, other_owner))
    assert denied.status_code == 403 and denied.json()["error_code"] == "PERMISSION_DENIED"
    assert client.get(_url(other), headers=login(client, owner)).status_code == 403


# @trace FR-AUTH-01, FR-AUTH-09
def test_platform_sys_admin_reads_any_account_without_membership(client, farm, make_user, make_farm):
    sa = make_user(role="SYS_ADMIN")  # no membership anywhere
    h = login(client, sa)
    for f in (farm, make_farm(make_user(role="FARM_OWNER"))):
        r = client.get(_url(f["farm_business_id"]), headers=h)
        assert r.status_code == 200, r.text
        assert any(i["roles"] for i in r.json()["items"])
    # read only: no write verb exists on the path
    assert client.post(_url(farm["farm_business_id"]), json={}, headers=h).status_code in (404, 405)


# @trace FR-AUTH-01, FR-AUTH-09
def test_platform_shortcut_is_decided_by_primary_role_code_not_by_a_membership_role(
    client, farm, make_user, make_farm, admin
):
    """A user who holds a SYS_ADMIN *role row* in some other account, but whose primary role is not SYS_ADMIN, gets no
    platform-wide read of this account (account attribute decides, never a role row)."""
    other = make_farm(make_user(role="FARM_OWNER"))["farm_business_id"]
    u = make_user(role="FARM_MANAGER")
    add_membership(admin, u, other, "SYS_ADMIN")
    r = client.get(_url(farm["farm_business_id"]), headers=login(client, u))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


# @trace FR-AUTH-01, FR-AUTH-09
def test_unknown_account_is_404_for_platform_admin_and_403_for_everyone_else(client, make_user, farm):
    import uuid

    ghost = uuid.uuid4()
    sa = make_user(role="SYS_ADMIN")
    assert client.get(_url(ghost), headers=login(client, sa)).status_code == 404
    fo = make_user(role="FARM_OWNER")
    r = client.get(_url(ghost), headers=login(client, fo))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"  # no existence hint


# @trace FR-AUTH-01, FR-AUTH-09
def test_unauthenticated_and_malformed_calls(client, farm):
    assert client.get(_url(farm["farm_business_id"])).status_code == 401
    assert client.get(f"{API}/not-a-uuid/members").status_code in (400, 401, 422)


# @trace FR-AUTH-01, FR-AUTH-09
def test_inactive_account_members_membership_status_removed_caller_is_denied(client, farm, owner, admin):
    """The caller's own membership counts: a REMOVED owner reads nothing."""
    cur = admin.cursor()
    cur.execute("UPDATE user_farm_business SET status = 'REMOVED' WHERE user_id = %s", (owner["app_user_id"],))
    cur.close()
    assert client.get(_url(farm["farm_business_id"]), headers=login(client, owner)).status_code == 403
