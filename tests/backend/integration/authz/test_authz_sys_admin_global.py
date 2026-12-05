"""SYS_ADMIN global resources without a farm membership (WO-007b; QA-D-013/QA-D-007, ADR-0163 section 1).

``app_user.primary_role_code = 'SYS_ADMIN'`` reaches the farm-independent permission codes without a farm membership;
farm-bound resources keep requiring one. Real PostgreSQL in a throwaway schema (PD-21).
"""
from __future__ import annotations

from authz_tcmark import login

API = "/api/v1"
GLOBAL_CODES = {
    "NAV_MENU_MANAGE",
    "OTP_PROVIDER_MANAGE",
    "AUTH_ROLE_GRANT",
    "ACCOUNT_UNLOCK",
    "CODE_MASTER_MANAGE",
    "CODE_MASTER_VIEW",
    "DATA_SOURCE_MANAGE",
    "DATA_SOURCE_VIEW",
}


# @trace FR-AUTH-16
def test_global_code_set_is_explicit_and_granted_to_sys_admin_by_the_seed(rows):
    from app.core.permissions import SYS_ADMIN_GLOBAL_PERMISSIONS

    assert set(SYS_ADMIN_GLOBAL_PERMISSIONS) == GLOBAL_CODES
    held = {
        r["permission_code"]
        for r in rows(
            """SELECT p.permission_code FROM role_permission rp JOIN permission p USING (permission_id)
                WHERE rp.role_code = 'SYS_ADMIN'"""
        )
    }
    assert GLOBAL_CODES <= held  # a global code must be one the seed actually gives SYS_ADMIN


# @trace FR-AUTH-18
def test_sys_admin_without_membership_reads_role_lists_and_global_routes(client, make_user):
    h = login(client, make_user(role="SYS_ADMIN"))  # no farm at all
    assert client.get(f"{API}/role-permissions", headers=h).status_code == 200
    assert client.get(f"{API}/role-data-scopes", headers=h).status_code == 200
    r = client.get(f"{API}/_test/global/otp", headers=h)
    assert r.status_code == 200 and r.json() == {"roles": ["SYS_ADMIN"], "farms": []}
    assert client.get(f"{API}/_test/global/unlock", headers=h).status_code == 200
    assert client.patch(f"{API}/_test/nav-menu-items/{'0' * 8}-0000-0000-0000-{'0' * 12}", headers=h).status_code == 200


# @trace FR-AUTH-16
def test_general_roles_without_membership_stay_denied(client, make_user):
    for role in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"):
        h = login(client, make_user(role=role))
        for path in ("/role-permissions", "/role-data-scopes", "/_test/global/otp", "/_test/global/unlock"):
            r = client.get(f"{API}{path}", headers=h)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, path)


# @trace FR-AUTH-16
def test_sys_admin_does_not_reach_farm_bound_resources_without_membership(client, make_user, farm):
    h = login(client, make_user(role="SYS_ADMIN"))
    # farm resource (SYS_ADMIN does not even hold FIELD_VIEW), farm-bound code, and a farm-scoped call to a global code
    assert client.get(f"{API}/_test/farms/{farm}/data", headers=h).status_code == 403
    assert client.get(f"{API}/_test/farm-bound/reopen", headers=h).status_code == 403
    assert client.get(f"{API}/role-permissions?farm_business_id={farm}", headers=h).status_code == 403


# @trace FR-AUTH-16
def test_primary_role_alone_is_not_enough_for_inactive_or_roleless_codes(client, make_user, rows, admin):
    # a SYS_ADMIN whose account was deactivated loses even the global resources (token check comes first)
    u = make_user(role="SYS_ADMIN")
    h = login(client, u)
    admin.cursor().execute("UPDATE app_user SET is_active = FALSE WHERE app_user_id = %s", (u["app_user_id"],))
    assert client.get(f"{API}/role-permissions", headers=h).status_code == 401
    # a code the SYS_ADMIN role does not hold is not opened by the global rule
    h2 = login(client, make_user(role="SYS_ADMIN"))
    assert client.get(f"{API}/_test/sales-nope", headers=h2).status_code == 404
    assert (
        rows("SELECT 1 FROM role_permission rp JOIN permission p USING (permission_id) "
             "WHERE rp.role_code='SYS_ADMIN' AND p.permission_code='FIELD_VIEW'") == []
    )


# @trace FR-AUTH-16
def test_sys_admin_with_membership_still_works_and_farm_owner_membership_is_unchanged(client, member, farm):
    h = login(client, member("SYS_ADMIN", farm))
    assert client.get(f"{API}/role-permissions", headers=h).status_code == 200
    assert client.get(f"{API}/role-permissions?farm_business_id={farm}", headers=h).status_code == 200
    fo = login(client, member("FARM_OWNER", farm))
    assert client.get(f"{API}/role-permissions", headers=fo).status_code == 200
    assert client.get(f"{API}/_test/global/otp", headers=fo).status_code == 403  # SYS_ADMIN-only code
