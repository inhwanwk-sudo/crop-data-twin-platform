"""Permission dependency end to end on test routes (WO-004; FR-AUTH-18, TC-FR-AUTH-13-06 redefined, -09).

Test routes use the real ``require_permission`` against the real DB. The NAV_MENU_MANAGE steps of TC-FR-AUTH-13-06 call
the real ``PATCH /api/v1/nav-menu-items/{id}`` (WO-009b, QA-D-004). The farm data API (fields) does not exist yet, so
the FIELD_VIEW steps still use the ``/_test`` route.
"""
from __future__ import annotations

import uuid

from authz_tcmark import STATE, login, tc


# @trace FR-AUTH-13, FR-AUTH-18
@tc("TC-FR-AUTH-13-06-IT")
def test_login_is_not_access_redefined_steps_1_to_5(tc, client, make_user, member, farm, farm_b, rows):
    """Redefined TC-06 (PD-24, QA-WO-003): login is 200 for all; data access is decided per request."""
    nobody = make_user()                      # (a) no membership
    worker_a = member("FIELD_WORKER", farm)   # (b) FIELD_WORKER of farm A
    owner_a = member("FARM_OWNER", farm)      # (c) FARM_OWNER of farm A
    h_a, h_b, h_c = login(client, nobody), login(client, worker_a), login(client, owner_a)  # login 200 for all
    farm_b_worker = member("FIELD_WORKER", farm_b)  # member of another farm only
    h_d = login(client, farm_b_worker)
    seed = rows("SELECT nav_menu_id FROM nav_menu WHERE deactivated_at IS NULL ORDER BY sort_order, menu_key")[0]
    item = seed["nav_menu_id"]
    nav_url = f"/api/v1/nav-menu-items/{item}"
    snap = rows("SELECT * FROM nav_menu ORDER BY nav_menu_id")
    audit_before = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]

    # 1. no membership -> farm A data API 403 PERMISSION_DENIED
    r = client.get(f"/api/v1/_test/farms/{farm}/data", headers=h_a)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    # 2. FIELD_WORKER -> FO/SA-only API (NAV_MENU_MANAGE) 403
    r = client.patch(nav_url, json={"sort_order": 999}, headers=h_b)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    #    no membership at all, and a member of another farm only: also 403 on the same real API
    for h in (h_a, h_d):
        r = client.patch(nav_url, json={"sort_order": 999}, headers=h)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    # 3. FARM_OWNER allowed (both the farm API and the NAV_MENU_MANAGE API)
    assert client.get(f"/api/v1/_test/farms/{farm}/data", headers=h_c).status_code == 200
    r = client.patch(nav_url, json={}, headers=h_c)  # empty body = no-op, keeps the seed data untouched
    assert r.status_code == 200 and r.json()["nav_menu_id"] == str(item)
    # 4. other farm's data: 403 (account scope), even though the user is a member somewhere
    r = client.get(f"/api/v1/_test/farms/{farm_b}/data", headers=h_b)
    assert r.status_code in (403, 404) and r.json()["error_code"] in ("PERMISSION_DENIED", "NOT_FOUND")
    r = client.get(f"/api/v1/_test/farms/{farm_b}/data", headers=h_c)
    assert r.status_code == 403
    # 5. no token -> 401 AUTH_REQUIRED for 1 and 2
    for call in (
        lambda: client.get(f"/api/v1/_test/farms/{farm}/data"),
        lambda: client.patch(nav_url, json={}),
    ):
        r = call()
        assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"
    # no data changed by any 403
    assert rows("SELECT * FROM nav_menu ORDER BY nav_menu_id") == snap
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == audit_before


# @trace FR-AUTH-13, FR-AUTH-18
@tc("TC-FR-AUTH-13-09-IT")
def test_login_200_but_business_route_403_without_membership_db_decides(tc, client, make_user, member, farm, admin):
    """Reinforces -09 with the permission layer (per-request DB membership and role lookup)."""
    outsider = make_user()
    h = login(client, outsider)
    r = client.get(f"/api/v1/_test/farms/{farm}/data", headers=h)
    assert r.status_code == 403
    # joining afterwards takes effect on the very next request with the same token
    from factories.memberships import add_membership

    add_membership(admin, outsider, farm, "FARM_MANAGER")
    r = client.get(f"/api/v1/_test/farms/{farm}/data", headers=h)
    assert r.status_code == 200 and r.json()["roles"] == ["FARM_MANAGER"]


# @trace FR-AUTH-18
@tc("TC-FR-AUTH-18-02-IT")
def test_multi_role_is_intersection_not_union(tc, client, make_user, member, admin, farm, farm_b):
    from factories.memberships import add_membership

    # FIELD_WORKER + SALES_MANAGER in the same farm: SALES_VIEW comes from SALES_MANAGER only
    u = make_user(role="FIELD_WORKER")
    add_membership(admin, u, farm, "FIELD_WORKER")
    add_membership(admin, u, farm, "SALES_MANAGER")
    h = login(client, u)
    r = client.get(f"/api/v1/_test/farms/{farm}/sales", headers=h)
    assert r.status_code == 200 and r.json()["roles"] == ["SALES_MANAGER"]
    # FARM_OWNER only in farm B, FIELD_WORKER in farm A: owner rights never leak into farm A
    v = make_user(role="FIELD_WORKER")
    add_membership(admin, v, farm, "FIELD_WORKER")
    add_membership(admin, v, farm_b, "FARM_OWNER")
    hv = login(client, v)
    assert client.get(f"/api/v1/_test/farms/{farm}/sales", headers=hv).status_code == 403
    assert client.get(f"/api/v1/_test/farms/{farm_b}/sales", headers=hv).status_code == 200
    # the scope reported is the scope of the granting role only
    r = client.get(f"/api/v1/_test/farms/{farm}/data", headers=h)
    # FIELD_VIEW is granted to FW only (SM lacks it): scope of FW alone
    assert r.json()["roles"] == ["FIELD_WORKER"] and r.json()["scopes"] == ["ASSIGNED_FIELDS"]


# @trace FR-AUTH-18
@tc("TC-FR-AUTH-18-02-IT")
def test_business_state_is_checked_last_and_gives_409(tc, client, member, farm):
    owner, worker = member("FARM_OWNER", farm), member("SALES_MANAGER", farm)  # SM lacks FIELD_VIEW
    ho, hw = login(client, owner), login(client, worker)
    assert client.get(f"/api/v1/_test/farms/{farm}/stateful", headers=ho).status_code == 200
    STATE["closed"] = True
    STATE["calls"] = 0
    r = client.get(f"/api/v1/_test/farms/{farm}/stateful", headers=ho)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert STATE["calls"] == 1
    # role not permitted: 403, and the state check is never reached
    STATE["calls"] = 0
    r = client.get(f"/api/v1/_test/farms/{farm}/stateful", headers=hw)
    assert r.status_code == 403 and STATE["calls"] == 0


# @trace FR-AUTH-04, FR-AUTH-18
@tc("TC-FR-AUTH-04-04-IT")
def test_field_worker_response_body_has_no_price_payment_or_profit_fields(tc, client, member, farm, make_user, admin):
    from factories.memberships import add_membership

    fw = login(client, member("FIELD_WORKER", farm))
    body = client.get(f"/api/v1/_test/farms/{farm}/worklog-money", headers=fw).json()
    assert body == {"work_log_id": "w1", "details": "spray", "rows": [{"qty": 3}]}
    text = client.get(f"/api/v1/_test/farms/{farm}/worklog-money", headers=fw).text
    for name in ("unit_price_amount", "paid_amount", "net_profit_amount", "profit_rate_pct"):
        assert name not in text
    fo = login(client, member("FARM_OWNER", farm))
    full = client.get(f"/api/v1/_test/farms/{farm}/worklog-money", headers=fo).json()
    assert full["unit_price_amount"] == 1200 and full["paid_amount"] == 50000 and "net_profit_amount" in full
    # a user who is also FARM_OWNER keeps the fields (FIELD_WORKER is not the only granting role)
    both = make_user(role="FIELD_WORKER")
    add_membership(admin, both, farm, "FIELD_WORKER")
    add_membership(admin, both, farm, "FARM_OWNER")
    assert "paid_amount" in client.get(f"/api/v1/_test/farms/{farm}/worklog-money", headers=login(client, both)).json()


# @trace FR-AUTH-13, FR-AUTH-18
@tc("TC-FR-AUTH-13-06-IT")
def test_auth_endpoints_have_no_permission_dependency_and_401_differs_from_403(tc, app, client, member, farm):
    from app.core.permissions import collect_route_permissions

    routes = collect_route_permissions(app)
    auth_paths = [p for p in routes if p.startswith("/api/v1/auth/")]
    assert auth_paths == [], f"permission dependency found on /auth/*: {auth_paths}"
    # login works without any membership or role (checked against the real route, not a test route)
    # 401 = authentication problem, 403 = authorization problem
    assert client.get(f"/api/v1/_test/farms/{farm}/data").status_code == 401
    assert client.get(f"/api/v1/_test/farms/{farm}/data", headers={"Authorization": "Bearer x.y.z"}).status_code == 401
    h = login(client, member("CONSULTANT", farm))
    assert client.get(f"/api/v1/_test/farms/{farm}/data", headers=h).status_code == 200  # READ_ONLY may view
    assert client.patch(f"/api/v1/nav-menu-items/{uuid.uuid4()}", json={}, headers=h).status_code == 403
