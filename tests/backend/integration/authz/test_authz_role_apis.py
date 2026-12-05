"""GET /role-permissions and GET /role-data-scopes (WO-004; FR-AUTH-18, ADR-0031/0041, NFR-20)."""
from __future__ import annotations

import json
from pathlib import Path

import jwt
from authz_tcmark import login, tc

ROOT = Path(__file__).resolve().parents[4]
MATRIX = ROOT / "docs" / "design" / "tools" / "out" / "matrix_v110.json"  # v1.11 matrix extract (71 codes)

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
ALLOWED = ["FARM_OWNER", "SYS_ADMIN"]
DENIED = [r for r in ROLES if r not in ALLOWED]
ADR_0041_MAP = {
    "FARM_OWNER": "ALL_FARM", "FARM_MANAGER": "ALL_FARM", "FIELD_WORKER": "ASSIGNED_FIELDS",
    "SALES_MANAGER": "SALES_DATA", "ACCOUNT_MANAGER": "FINANCIAL_DATA", "CONSULTANT": "READ_ONLY",
    "SYS_ADMIN": "ALL_FARM",
}


def _counts(rows):
    return (
        rows("SELECT count(*) AS n FROM role_permission")[0]["n"],
        rows("SELECT count(*) AS n FROM role_data_scope")[0]["n"],
        rows("SELECT count(*) AS n FROM permission")[0]["n"],
    )


# @trace FR-AUTH-18
@tc("TC-FR-AUTH-18-01-IT")
def test_roles_holding_auth_role_grant_get_role_permissions(tc, client, member, farm):
    for role in ALLOWED:
        h = login(client, member(role, farm))
        r = client.get("/api/v1/role-permissions", headers=h)
        assert r.status_code == 200, (role, r.text)
        items = r.json()["items"]
        assert items and {"role_code", "permission_code", "permission_id", "role_permission_id"} <= set(items[0])
        r2 = client.get("/api/v1/role-data-scopes", headers=h)
        assert r2.status_code == 200 and r2.json()["items"]
        # with the caller's own farm as context the answer is the same
        assert client.get(f"/api/v1/role-permissions?farm_business_id={farm}", headers=h).status_code == 200


# @trace FR-AUTH-18
@tc("TC-FR-AUTH-18-02-IT")
def test_other_roles_and_out_of_scope_accounts_get_403_and_nothing_changes(
    tc, client, member, farm, farm_b, make_user, rows
):
    before = _counts(rows)
    for role in DENIED:
        h = login(client, member(role, farm))
        for path in ("/api/v1/role-permissions", "/api/v1/role-data-scopes"):
            r = client.get(path, headers=h)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, path)
    # a FARM_OWNER of another farm asking in the scope of this farm: account scope fails first
    outsider = member("FARM_OWNER", farm_b)
    h = login(client, outsider)
    r = client.get(f"/api/v1/role-permissions?farm_business_id={farm}", headers=h)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    # a user with no membership at all
    h2 = login(client, make_user())
    assert client.get("/api/v1/role-permissions", headers=h2).status_code == 403
    assert _counts(rows) == before


# @trace FR-AUTH-18
@tc("TC-FR-AUTH-18-05-IT")
def test_five_data_scopes_and_role_mapping_match_adr_0041_and_matrix(tc, client, member, farm, rows):
    h = login(client, member("FARM_OWNER", farm))
    scopes = client.get("/api/v1/role-data-scopes", headers=h).json()["items"]
    assert {s["data_scope_code"] for s in scopes} == {
        "ALL_FARM", "ASSIGNED_FIELDS", "SALES_DATA", "FINANCIAL_DATA", "READ_ONLY"
    }
    assert {s["role_code"]: s["data_scope_code"] for s in scopes} == ADR_0041_MAP
    perms = client.get("/api/v1/role-permissions", headers=h).json()["items"]
    got: dict[str, set[str]] = {}
    for p in perms:
        got.setdefault(p["permission_code"], set()).add(p["role_code"])
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    short = matrix["short"]
    expected = {code: {role for role in matrix["roles"] if short[role] in who} for code, who in matrix["assign"].items()}
    # ADR-0167 / DDL 23: supplement row on top of matrix v1.11 (FIELD_WORKER x CODE_MASTER_VIEW) -> 189 + 1 rows
    expected.setdefault("CODE_MASTER_VIEW", set()).add("FIELD_WORKER")
    expected = {c: r for c, r in expected.items() if r}
    assert got == expected
    assert len(perms) == 190


# @trace FR-AUTH-18
@tc("TC-FR-AUTH-18-02-IT")
def test_unauthenticated_is_401_not_403(tc, client):
    r = client.get("/api/v1/role-permissions")
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"
    r = client.get("/api/v1/role-data-scopes", headers={"Authorization": "Bearer not-a-token"})
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"


# @trace FR-AUTH-18
@tc("TC-FR-AUTH-18-02-IT")
def test_token_carries_no_role_and_every_request_is_re_evaluated_in_db(tc, client, member, farm, admin):
    from factories.memberships import revoke_role

    owner = member("FARM_OWNER", farm)
    h = login(client, owner)
    claims = jwt.decode(h["Authorization"].split()[1], options={"verify_signature": False})
    assert set(claims) == {"sub", "exp", "iat", "jti"}  # no role, no farm
    assert client.get("/api/v1/role-permissions", headers=h).status_code == 200
    revoke_role(admin, owner["user_farm_role_id"])  # same token, role revoked in the DB
    r = client.get("/api/v1/role-permissions", headers=h)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


# @trace FR-AUTH-18
@tc("TC-FR-AUTH-18-02-IT")
def test_removed_membership_or_inactive_farm_denies_immediately(tc, client, member, farm, farm_b, admin):
    u = member("FARM_OWNER", farm)
    h = login(client, u)
    cur = admin.cursor()
    cur.execute("UPDATE user_farm_business SET status='REMOVED' WHERE user_id=%s", (u["app_user_id"],))
    assert client.get("/api/v1/role-permissions", headers=h).status_code == 403
    cur.execute("UPDATE user_farm_business SET status='ACTIVE' WHERE user_id=%s", (u["app_user_id"],))
    assert client.get("/api/v1/role-permissions", headers=h).status_code == 200
    cur.execute("UPDATE farm_business SET is_active=false WHERE farm_business_id=%s", (farm,))
    assert client.get("/api/v1/role-permissions", headers=h).status_code == 403
    cur.execute("UPDATE farm_business SET is_active=true WHERE farm_business_id=%s", (farm,))
    cur.execute("UPDATE app_user SET is_active=false WHERE app_user_id=%s", (u["app_user_id"],))
    r = client.get("/api/v1/role-permissions", headers=h)
    assert r.status_code == 401  # authentication problem, not authorization
    cur.close()
