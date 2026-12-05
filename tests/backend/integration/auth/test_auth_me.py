"""GET /auth/me (WO-003b; ADR-0162, FR-AUTH-13, ADR-0031/0041).

No TC id exists for this endpoint (the endpoint came from ADR-0162 after the case catalog was approved), so the
tests are traced to the FR only. Permission lists are compared with the Permission mapping v1.12 matrix extract and
with the DDL 18 seed (``role_permission``). Real PostgreSQL in the throwaway ``test_<hex>`` schema (PD-21).
"""
from __future__ import annotations

import json
from pathlib import Path

import jwt
import pytest
from tcmark import bearer, do_login

ROOT = Path(__file__).resolve().parents[4]
MATRIX = ROOT / "docs" / "design" / "tools" / "out" / "matrix_v110.json"  # Permission mapping v1.12 / matrix v1.11
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
SCOPE_OF = {
    "FARM_OWNER": "ALL_FARM", "FARM_MANAGER": "ALL_FARM", "FIELD_WORKER": "ASSIGNED_FIELDS",
    "SALES_MANAGER": "SALES_DATA", "ACCOUNT_MANAGER": "FINANCIAL_DATA", "CONSULTANT": "READ_ONLY",
    "SYS_ADMIN": "ALL_FARM",
}
URL = "/api/v1/auth/me"


@pytest.fixture()
def rf(admin, auth_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, auth_schema)


@pytest.fixture()
def new_farm(rf):
    from factories.memberships import create_farm

    def _f(**kw):
        return create_farm(rf, **kw)

    return _f


@pytest.fixture()
def member(admin, make_user):
    from factories.memberships import add_membership

    def _m(role, farm_id, user=None, **kw):
        u = user or make_user(role=role)
        u["user_farm_role_id"] = add_membership(admin, u, farm_id, role, **kw)
        return u

    return _m


def _login(client, user) -> dict[str, str]:
    r = do_login(client, user["user_id"], user["plain_password"])
    assert r.status_code == 200, r.text
    return bearer(r.json()["access_token"])


def _expected_by_role() -> dict[str, set[str]]:
    m = json.loads(MATRIX.read_text(encoding="utf-8"))
    out = {
        role: {code for code, who in m["assign"].items() if m["short"][role] in who} for role in m["roles"]
    }
    # ADR-0167 / DDL 23: supplement row on top of matrix v1.11 (FIELD_WORKER reads standard codes for selection lists)
    out["FIELD_WORKER"].add("CODE_MASTER_VIEW")
    return out


def _seed_by_role(rows) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for r in rows(
        "SELECT rp.role_code, p.permission_code FROM role_permission rp "
        "JOIN permission p ON p.permission_id = rp.permission_id"
    ):
        out.setdefault(r["role_code"], set()).add(r["permission_code"])
    return out


# @trace FR-AUTH-13
@pytest.mark.parametrize("role", ROLES)
def test_me_returns_own_user_and_role_permissions_for_each_of_seven_roles(
    role, client, member, new_farm, rows
):
    farm = new_farm(business_name="내농가")
    u = member(role, farm["farm_business_id"])
    r = client.get(URL, headers=_login(client, u))
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"user", "memberships", "global_permissions"}
    assert body["user"] == {
        "app_user_id": str(u["app_user_id"]), "user_id": u["user_id"], "display_name": u["username"],
        "status": "ACTIVE",
        "must_change_password": False,
        "primary_role_code": role,  # ADR-0170 #3: display aid only (member() sets primary role = the role)
    }
    assert len(body["memberships"]) == 1
    m = body["memberships"][0]
    assert set(m) == {"farm_business_id", "farm_name", "business_type", "role_code", "data_scope", "permissions"}  # ADR-0179 #2 adds business_type
    assert m["farm_business_id"] == str(farm["farm_business_id"])
    assert m["farm_name"] == "내농가"
    assert m["role_code"] == role and m["data_scope"] == SCOPE_OF[role]
    perms = m["permissions"]
    assert perms == sorted(perms) and len(perms) == len(set(perms))
    # equals Permission mapping v1.12 (matrix) and the DDL 18 seed role_permission
    expected, seed = _expected_by_role()[role], _seed_by_role(rows)[role]
    assert expected == seed  # matrix v1.11 + ADR-0167 supplement == seed (DDL 18 + DDL 23)
    if role == "CONSULTANT":
        # data-scope step of the intersection (ADR-0031/0041): READ_ONLY keeps VIEW actions only, exactly as
        # core.permissions.evaluate() enforces. The only seeded non-VIEW code is ACCOUNT_CREATE (PD-26).
        assert expected - set(perms) == {"ACCOUNT_CREATE"}
        assert set(perms) == expected - {"ACCOUNT_CREATE"}
    else:
        assert set(perms) == expected
    assert perms, "every role holds at least one permission"


# @trace FR-AUTH-13
def test_me_without_membership_returns_empty_memberships(client, make_user):
    u = make_user()
    r = client.get(URL, headers=_login(client, u))
    assert r.status_code == 200
    assert r.json()["memberships"] == []
    assert r.json()["user"]["user_id"] == u["user_id"]


# @trace FR-AUTH-13
def test_me_multi_farm_user_gets_per_farm_roles_and_permissions(client, make_user, member, new_farm, rows):
    fa, fb = new_farm(business_name="가농장"), new_farm(business_name="나농장")
    u = make_user()
    member("FARM_OWNER", fa["farm_business_id"], user=u)
    member("FIELD_WORKER", fb["farm_business_id"], user=u)
    # a farm of someone else must not show up
    member("FARM_OWNER", new_farm()["farm_business_id"])
    body = client.get(URL, headers=_login(client, u)).json()
    by_farm = {m["farm_business_id"]: m for m in body["memberships"]}
    assert set(by_farm) == {str(fa["farm_business_id"]), str(fb["farm_business_id"])}
    a, b = by_farm[str(fa["farm_business_id"])], by_farm[str(fb["farm_business_id"])]
    assert (a["role_code"], a["data_scope"], a["farm_name"]) == ("FARM_OWNER", "ALL_FARM", "가농장")
    assert (b["role_code"], b["data_scope"], b["farm_name"]) == ("FIELD_WORKER", "ASSIGNED_FIELDS", "나농장")
    seed = _seed_by_role(rows)
    assert set(a["permissions"]) == seed["FARM_OWNER"]
    assert set(b["permissions"]) == seed["FIELD_WORKER"]
    assert set(a["permissions"]) != set(b["permissions"])  # no union across farms


# @trace FR-AUTH-13
def test_me_two_roles_in_one_farm_are_listed_separately_never_merged(client, make_user, member, new_farm, rows):
    farm = new_farm()["farm_business_id"]
    u = make_user()
    member("SALES_MANAGER", farm, user=u)
    member("ACCOUNT_MANAGER", farm, user=u)
    ms = client.get(URL, headers=_login(client, u)).json()["memberships"]
    assert sorted(m["role_code"] for m in ms) == ["ACCOUNT_MANAGER", "SALES_MANAGER"]
    seed = _seed_by_role(rows)
    for m in ms:
        assert set(m["permissions"]) == seed[m["role_code"]]


# @trace FR-AUTH-13
def test_me_excludes_removed_and_invited_membership_and_inactive_farm(client, make_user, member, new_farm, admin):
    f_ok, f_removed, f_invited, f_off = (new_farm() for _ in range(4))
    u = make_user()
    member("FARM_OWNER", f_ok["farm_business_id"], user=u)
    member("FARM_MANAGER", f_removed["farm_business_id"], user=u, status="REMOVED")
    member("FARM_MANAGER", f_invited["farm_business_id"], user=u, status="INVITED")
    member("FARM_MANAGER", f_off["farm_business_id"], user=u)
    cur = admin.cursor()
    cur.execute("UPDATE farm_business SET is_active = false WHERE farm_business_id = %s", (f_off["farm_business_id"],))
    ms = client.get(URL, headers=_login(client, u)).json()["memberships"]
    assert [m["farm_business_id"] for m in ms] == [str(f_ok["farm_business_id"])]
    cur.close()


# @trace FR-AUTH-13
def test_me_reflects_status_and_role_changes_immediately_with_the_same_token(client, member, new_farm, admin):
    from factories.memberships import revoke_role

    farm = new_farm()["farm_business_id"]
    u = member("FARM_OWNER", farm)
    h = _login(client, u)
    claims = jwt.decode(h["Authorization"].split()[1], options={"verify_signature": False})
    assert set(claims) == {"sub", "exp", "iat", "jti"}  # the token holds no role (ADR-0041)
    assert len(client.get(URL, headers=h).json()["memberships"]) == 1
    cur = admin.cursor()
    cur.execute("UPDATE user_farm_business SET status='REMOVED' WHERE user_id=%s", (u["app_user_id"],))
    assert client.get(URL, headers=h).json()["memberships"] == []
    cur.execute("UPDATE user_farm_business SET status='ACTIVE' WHERE user_id=%s", (u["app_user_id"],))
    assert len(client.get(URL, headers=h).json()["memberships"]) == 1
    revoke_role(admin, u["user_farm_role_id"])  # role revoked: next call reflects it
    r = client.get(URL, headers=h)
    assert r.status_code == 200 and r.json()["memberships"] == []
    cur.close()


# @trace FR-AUTH-13
def test_me_permissions_change_when_role_permission_changes(client, member, new_farm, admin, rows):
    """Computed from the DB per request: a permission removed from the role disappears at once (then restored)."""
    farm = new_farm()["farm_business_id"]
    u = member("FARM_MANAGER", farm)
    h = _login(client, u)
    before = set(client.get(URL, headers=h).json()["memberships"][0]["permissions"])
    code = min(before)
    cur = admin.cursor()
    cur.execute(
        "DELETE FROM role_permission WHERE role_code='FARM_MANAGER' AND permission_id = "
        "(SELECT permission_id FROM permission WHERE permission_code=%s)", (code,),
    )
    try:
        after = set(client.get(URL, headers=h).json()["memberships"][0]["permissions"])
        assert after == before - {code}
    finally:
        cur.execute(
            "INSERT INTO role_permission (role_code, permission_id) "
            "SELECT 'FARM_MANAGER', permission_id FROM permission WHERE permission_code=%s", (code,),
        )
        cur.close()
    assert set(client.get(URL, headers=h).json()["memberships"][0]["permissions"]) == before


# @trace FR-AUTH-13
def test_me_consultant_read_only_scope_lists_only_view_actions(client, member, new_farm, rows):
    farm = new_farm()["farm_business_id"]
    u = member("CONSULTANT", farm)
    perms = client.get(URL, headers=_login(client, u)).json()["memberships"][0]["permissions"]
    actions = {
        r["permission_code"]: r["action_code"]
        for r in rows("SELECT permission_code, action_code FROM permission")
    }
    assert perms and all(actions[p] == "VIEW" for p in perms)


# @trace FR-AUTH-13
def test_me_body_has_no_secrets_or_sensitive_business_values(client, member, new_farm):
    farm = new_farm()["farm_business_id"]
    u = member("FARM_OWNER", farm)
    resp = client.get(URL, headers=_login(client, u))
    assert resp.status_code == 200
    text = resp.text.replace("must_change_password", "")  # ADR-0165: a boolean flag, not a credential
    for forbidden in (
        "password", "phone", "email", "token", "unit_price", "paid_amount", "net_profit", "profit_rate",
        u["password_hash"],
    ):
        assert forbidden not in text, forbidden


# @trace FR-AUTH-13
def test_me_unauthenticated_is_401_auth_required(client):
    for headers in ({}, {"Authorization": "Bearer not-a-token"}, {"Authorization": "Basic abc"}):
        r = client.get(URL, headers=headers)
        assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED", headers


# @trace FR-AUTH-13
def test_me_expired_access_token_is_401_token_expired(client, make_user, clock):
    h = _login(client, make_user())
    assert client.get(URL, headers=h).status_code == 200
    clock.advance(minutes=15)  # exp == now -> expired
    r = client.get(URL, headers=h)
    assert r.status_code == 401 and r.json()["error_code"] == "TOKEN_EXPIRED"


# @trace FR-AUTH-13
def test_me_inactive_user_is_401(client, make_user, admin):
    u = make_user()
    h = _login(client, u)
    cur = admin.cursor()
    cur.execute("UPDATE app_user SET is_active=false WHERE app_user_id=%s", (u["app_user_id"],))
    cur.close()
    assert client.get(URL, headers=h).status_code == 401


# @trace FR-AUTH-13
def test_me_primary_role_code_is_the_account_attribute_and_never_widens_permissions(client, make_user, member, new_farm):
    """ADR-0170 #3: ``user.primary_role_code`` is shown as stored, but permissions still come from the memberships only:
    a platform SYS_ADMIN without membership has an empty membership list, and a user whose primary role says SYS_ADMIN
    but who holds FIELD_WORKER in a farm gets the FIELD_WORKER permission list."""
    sa = make_user(role="SYS_ADMIN")
    body = client.get(URL, headers=_login(client, sa)).json()
    assert body["user"]["primary_role_code"] == "SYS_ADMIN" and body["memberships"] == []
    farm = new_farm()["farm_business_id"]
    u = member("FIELD_WORKER", farm, user=make_user(role="SYS_ADMIN"))
    b2 = client.get(URL, headers=_login(client, u)).json()
    assert b2["user"]["primary_role_code"] == "SYS_ADMIN"
    assert [m["role_code"] for m in b2["memberships"]] == ["FIELD_WORKER"]
    assert "ACCOUNT_UNLOCK" not in b2["memberships"][0]["permissions"]


# @trace FR-AUTH-13
def test_me_global_permissions_for_sys_admin_with_and_without_membership_and_empty_for_others(
    client, make_user, member, new_farm, rows
):
    """ADR-0171 #1: ``global_permissions`` = ADR-0163 global set ∩ the codes the seed gives SYS_ADMIN, only for an active
    ``primary_role_code = SYS_ADMIN``; every other user gets []. The token stays role-free."""
    from app.core.permissions import SYS_ADMIN_GLOBAL_PERMISSIONS

    granted = _seed_by_role(rows)["SYS_ADMIN"]
    expected = sorted(c for c in SYS_ADMIN_GLOBAL_PERMISSIONS if c in granted)
    assert expected
    lone = make_user(role="SYS_ADMIN")
    b1 = client.get(URL, headers=_login(client, lone)).json()
    assert b1["memberships"] == [] and b1["global_permissions"] == expected
    farm = new_farm()["farm_business_id"]
    b2 = client.get(URL, headers=_login(client, member("SYS_ADMIN", farm))).json()
    assert len(b2["memberships"]) == 1 and b2["global_permissions"] == expected
    for role in ROLES:
        if role == "SYS_ADMIN":
            continue
        b = client.get(URL, headers=_login(client, member(role, farm))).json()
        assert b["global_permissions"] == [], role
    # a SYS_ADMIN *role row* without the account attribute opens nothing
    fake = member("SYS_ADMIN", farm, user=make_user(role="FARM_MANAGER"))
    assert client.get(URL, headers=_login(client, fake)).json()["global_permissions"] == []
    # no membership at all, ordinary user
    assert client.get(URL, headers=_login(client, make_user(role="FARM_OWNER"))).json()["global_permissions"] == []
