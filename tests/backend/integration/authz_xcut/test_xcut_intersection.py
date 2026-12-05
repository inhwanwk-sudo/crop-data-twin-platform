"""Effective permission = role AND account scope AND data scope AND business state, never a union (FR-AUTH-12, ADR-0031,
ADR-0041, NFR-20). Every guarded route of the W3 modules x 7 roles x account states, generated from the DDL 18 seed.

@trace FR-AUTH-12
@trace FR-AUTH-03
"""
from __future__ import annotations

import pytest
import route_lint as L
from confirm_tcmark import login, tc
from xcut_fixtures import (
    W3_MODULES,
    body_of,
    call,
    expected_allowed,
    fill_path,
    is_denied,
    key,
    module_name,
    money_paths,
    routes_with_module,
)

MEMBERSHIP_ONLY_ROUTE = ("GET", "/api/v1/approvals/pending")  # QA-D-080 (WO-414)

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="module")
def w3_routes(client):
    app = client.app
    out = [(ri, mod) for ri, mod in routes_with_module(app) if module_name(mod) in W3_MODULES]
    return out


def _guarded(w3_routes):
    return [ri for ri, _m in w3_routes if ri.codes]


# @trace FR-AUTH-12
@tc("TC-FR-AUTH-12-01-IT", "TC-FR-AUTH-12-04-IT")
def test_every_w3_route_allows_exactly_the_roles_the_seed_grants(tc, client, world, seed, resources, w3_routes):
    routes = _guarded(w3_routes)
    assert len(routes) >= 35, f"expected the W3 guarded routes, found {len(routes)}"
    failures: list[str] = []
    unresolved: list[str] = []
    for ri in routes:
        ids = resources.with_cp("A")
        path = fill_path(ri.path, ids)
        if path is None:
            unresolved.append(f"{ri.method} {ri.path}")
            continue
        allowed = expected_allowed(seed, ri.codes)
        assert allowed, f"{ri.method} {ri.path}: no role may call it"
        for role in ROLES:
            r = call(client, ri.method, path, world["h"][role], farm=world["fid"])
            where = f"{role} {ri.method} {ri.path}"
            if role in allowed:
                if r.status_code == 401 or is_denied(r):
                    failures.append(f"{where}: allowed by the seed, got {r.status_code} {body_of(r)}")
                elif r.status_code >= 500:
                    failures.append(f"{where}: server error {r.status_code}")
            elif (ri.method, ri.npath) == MEMBERSHIP_ONLY_ROUTE:
                # QA-D-080 (WO-414). Was: every role outside the seed's SALES_VIEW holders must get 403. WO-413 (ADR-0063
                # item 4, ADR-0180 section 3) made GET /approvals/pending membership-only: a member without an approval
                # right gets 200 and an empty list. Still asserted: 200, no item, no money key.
                b = body_of(r)
                if r.status_code != 200 or b.get("items") != [] or money_paths(b):
                    failures.append(f"{where}: expected 200 and an empty list, got {r.status_code} {b}")
            else:
                b = body_of(r)
                if not is_denied(r):
                    failures.append(f"{where}: expected 403 PERMISSION_DENIED, got {r.status_code}")
                elif not {"message", "field_errors", "correlation_id"} <= set(b):
                    failures.append(f"{where}: 403 body is not the standard error body {sorted(b)}")
                elif money_paths(b):
                    failures.append(f"{where}: the 403 body names a money key {money_paths(b)}")
    assert not unresolved, f"routes without a resolver in resources(): {unresolved}"
    assert not failures, "\n".join(failures)


# @trace FR-AUTH-12
@tc("TC-FR-AUTH-12-01-IT", "TC-FR-AUTH-12-04-IT")
def test_a_member_of_another_account_is_refused_on_every_w3_route(tc, client, world, resources, w3_routes):
    """Account scope comes first: the FARM_OWNER of farm B, naming farm B (his own) or farm A, never reaches farm A's rows."""
    refused: list[str] = []
    for ri in _guarded(w3_routes):
        ids = resources.with_cp("A")
        path = fill_path(ri.path, ids)
        bound = "{" in ri.path  # a path parameter names an object of farm A; a plain list of B's own rows is legitimate
        for named in (world["fid"], world["fid_b"], None) if bound else (world["fid"],):
            r = call(client, ri.method, path, world["h_b"], farm=named)
            if r.status_code < 400 or r.status_code >= 500:
                refused.append(f"{ri.method} {ri.path} farm={named}: {r.status_code}")
            if named == world["fid"] and not is_denied(r):
                refused.append(f"{ri.method} {ri.path} (naming farm A): {r.status_code} is not 403 PERMISSION_DENIED")
    assert not refused, "\n".join(refused)


PREP_BLOCKED_MODULES = ("sales", "sales_confirm", "settlement", "payment", "close_period")
PREP_READS = {("GET", "/api/v1/sales-logs"), ("GET", "/api/v1/settlements/{}")}
PREP_NOT_BLOCKED = {  # (method, path): why the prep owner may still call it
    ("GET", "/api/v1/farm-businesses/{}/close-status"): "read of the close state is allowed (RESULT-WO-310 5-7)",
    ("GET", "/api/v1/close-periods/reopen-requests"): "list of requests, no act",
    ("GET", "/api/v1/sales-logs/channel-summary"): "analysis read, SALES_VIEW only",
}


def _prep_probe(ri, ids, cost_code):
    """(path, params, json) of a probe that reaches the service: a route that learns the account from the BODY needs a
    valid body naming the prep cycle (FastAPI validates the body before a service-level check can run)."""
    cid = ids["crop_cycle_id"]
    path = fill_path(ri.path, ids)
    body: dict = {}
    params: dict = {"farm_business_id": str(ids["farm"])}
    key_ = (ri.method, ri.npath)
    if key_ == ("POST", "/api/v1/sales-logs"):
        body = {"crop_cycle_id": cid, "buyer_name": "x", "sold_qty": 1, "unit_price_amount": 1, "sold_at": "2027-11-02",
                "sales_channel": "AUCTION_MARKET"}
    elif key_ == ("POST", "/api/v1/sales-orders"):
        body = {"crop_cycle_id": cid, "buyer_name": "x", "ordered_qty": 1, "order_price_amount": 1}
    elif key_ == ("POST", "/api/v1/cost-logs"):
        body = {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": cost_code, "amount": 1,
                "incurred_date": "2027-05-10"}
    elif key_ == ("POST", "/api/v1/cost-logs/allocations"):
        body = {"cost_category": "ETC", "cost_detail_code_id": cost_code, "amount": 10, "allocation_basis": "AREA",
                "target_crop_cycle_ids": [cid, ids["cycle2"]["crop_cycle_id"]], "incurred_date": "2027-05-10"}
    elif key_ == ("POST", "/api/v1/cost-logs/subsidies"):
        body = {"crop_cycle_id": cid, "subsidy_type_code": "OPERATING_OFFSET", "subsidy_name": "s", "amount": 1,
                "incurred_date": "2027-05-10"}
    elif ri.method == "GET" and ri.npath == "/api/v1/sales-logs":
        params["crop_cycle_id"] = cid
    return path, params, body


# @trace FR-AUTH-12
@tc("TC-FR-AUTH-12-01-IT", "TC-FR-AUTH-12-04-IT")
def test_prep_account_is_refused_on_every_money_and_approval_route(tc, client, world, resources, w3_routes, mk_cycle,
                                                                    other_cost_code):
    """Business state last (FR-AUTH-06, core README): the owner of a FARM_STARTUP_PREP account holds the roles and the
    scope, and is still refused on every sales, settlement, payment, close and money-cost write route; the same call in
    an operating account is not refused for that reason."""
    registered = {(ri.method, ri.npath): ri for ri in _guarded(w3_routes)}
    mods = {(ri.method, ri.npath): module_name(m) for ri, m in w3_routes}
    must = {k for k in L.IDEMPOTENT_ROUTES if k in registered and k[1] not in (
        "/api/v1/quality-grade-changes/{}/approve", "/api/v1/inventory-txns/{}/approve")}
    must |= {k for k, ri in registered.items() if mods[k] in PREP_BLOCKED_MODULES and (ri.has_body_or_write)
             and k not in PREP_NOT_BLOCKED}
    must |= PREP_READS | {("POST", "/api/v1/cost-logs/subsidies"), ("POST", "/api/v1/sales-orders")}
    must = {k for k in must if k in registered}
    assert len(must) >= 19, sorted(must)
    prep = resources.with_cp("PREP")
    prep["cycle2"] = mk_cycle(farm="PREP")
    a = resources.with_cp("A")
    a["cycle2"] = a["cycle"]
    problems: list[str] = []
    for key_ in sorted(must):
        ri = registered[key_]
        path, params, body = _prep_probe(ri, prep, other_cost_code)
        h = {**world["h_prep"], "Idempotency-Key": key()}
        r = client.request(ri.method, path, params=params, headers=h, json=None if ri.method == "GET" else body)
        if not is_denied(r):
            problems.append(f"{ri.method} {ri.path}: prep owner got {r.status_code} {body_of(r)}")
        apath, aparams, abody = _prep_probe(ri, a, other_cost_code)
        ok = client.request(ri.method, apath, params=aparams, headers={**world["h"]["FARM_OWNER"], "Idempotency-Key": key()},
                            json=None if ri.method == "GET" else abody)
        if ok.status_code == 401 or is_denied(ok):
            problems.append(f"{ri.method} {ri.path}: the operating owner was refused too ({ok.status_code})")
    assert not problems, chr(10).join(problems)


def _member(admin, rf, world, client, role: str, *, status: str = "ACTIVE", revoked: bool = False):
    from factories.memberships import add_membership
    from factories.users import create_user

    u = create_user(admin, role=role)
    add_membership(admin, u, world["fid"], role, status=status, revoked=revoked)
    return u, login(client, u)


# @trace FR-AUTH-12
@tc("TC-FR-AUTH-12-01-IT", "TC-FR-AUTH-12-04-IT")
@pytest.mark.parametrize("state", ["membership_removed", "role_revoked", "user_deactivated"])
def test_a_suspended_account_state_removes_every_w3_permission(tc, state, client, world, admin, rf, resources, w3_routes):
    """The role is FARM_OWNER (the strongest) in the right account; the person's state still removes the access."""
    u, h = _member(admin, rf, world, client, "FARM_OWNER", status="REMOVED" if state == "membership_removed" else "ACTIVE",
                   revoked=state == "role_revoked")
    if state == "user_deactivated":
        cur = admin.cursor()
        cur.execute("UPDATE app_user SET is_active = FALSE WHERE app_user_id = %s", (u["app_user_id"],))
        cur.close()
    want = 401 if state == "user_deactivated" else 403
    bad: list[str] = []
    for ri in _guarded(w3_routes):
        ids = resources.with_cp("A")
        r = call(client, ri.method, fill_path(ri.path, ids), h, farm=world["fid"])
        if r.status_code != want:
            bad.append(f"{ri.method} {ri.path}: {r.status_code} (expected {want})")
    assert not bad, "\n".join(bad)


# @trace FR-AUTH-12
@tc("TC-FR-AUTH-12-04-IT")
def test_a_strong_role_in_another_account_never_lifts_a_weak_role_here(tc, client, world, admin, rf, resources):
    """Not a union: FIELD_WORKER here + FARM_OWNER of farm B. In farm A he is a field worker, in farm B an owner."""
    from factories.memberships import add_membership
    from factories.users import create_user

    u = create_user(admin, role="FIELD_WORKER")
    add_membership(admin, u, world["fid"], "FIELD_WORKER")
    add_membership(admin, u, world["fid_b"], "FARM_OWNER")
    h = login(client, u)
    a, b = resources.with_cp("A"), resources.with_cp("B")
    # farm A: every owner-only approval is refused, with the farm named or implied by the object
    for method, path in (
        ("POST", f"/api/v1/farm-businesses/{a['farm']}/close-monthly"),
        ("POST", f"/api/v1/crop-cycles/{a['crop_cycle_id']}/close-season"),
        ("POST", f"/api/v1/sales-logs/{a['sales_log_id']}/confirm"),
        ("POST", f"/api/v1/sales-logs/{a['sales_log_id']}/settlement"),
        ("POST", f"/api/v1/close-periods/{a['close_period_id']}/reopen"),
    ):
        for named in (a["farm"], None):
            assert is_denied(call(client, method, path, h, farm=named)), (method, path, named)
    # farm B: the same person IS the owner (so the refusal above is not a broken account)
    for method, path in (
        ("POST", f"/api/v1/sales-logs/{b['sales_log_id']}/confirm"),
        ("POST", f"/api/v1/crop-cycles/{b['crop_cycle_id']}/close-season"),
    ):
        r = call(client, method, path, h, farm=b["farm"])
        assert not is_denied(r) and r.status_code != 401, (method, path, r.status_code, body_of(r))


# @trace FR-AUTH-12
@tc("TC-FR-AUTH-12-04-IT")
def test_data_scope_narrows_a_role_that_the_seed_allows(tc, client, world, resources, rf, admin):
    """ASSIGNED_FIELDS: FIELD_WORKER holds CROP_CYCLE_VIEW, but only a cycle he is assigned to."""
    from factories.memberships import assign_field

    fw = world["users"]["FIELD_WORKER"]
    h = world["h"]["FIELD_WORKER"]
    mine = rf.insert("crop_cycle", farm_business_id=world["fid"], field_id=rf.insert(
        "field", farm_business_id=world["fid"])["field_id"])
    other = rf.insert("crop_cycle", farm_business_id=world["fid"], field_id=rf.insert(
        "field", farm_business_id=world["fid"])["field_id"])
    assign_field(admin, fw, mine["crop_cycle_id"])
    ok = client.get(f"/api/v1/crop-cycles/{mine['crop_cycle_id']}", params={"farm_business_id": str(world["fid"])},
                    headers=h)
    no = client.get(f"/api/v1/crop-cycles/{other['crop_cycle_id']}", params={"farm_business_id": str(world["fid"])},
                    headers=h)
    owner = client.get(f"/api/v1/crop-cycles/{other['crop_cycle_id']}", params={"farm_business_id": str(world["fid"])},
                       headers=world["h"]["FARM_OWNER"])
    assert ok.status_code == 200 and is_denied(no) and owner.status_code == 200, (ok.status_code, no.status_code)


# @trace FR-AUTH-12
@tc("TC-FR-AUTH-12-04-IT")
@pytest.mark.parametrize("role", ["SALES_MANAGER", "FARM_OWNER"])
def test_business_state_wins_over_a_role_that_the_seed_allows(
    tc, role, client, world, stocked, mk_sale, confirm, lock_month, rows,
):
    """The role may confirm; the closed period still refuses (409 CLOSED_PERIOD, not 2xx). The permission layer comes first:
    a role without the code gets 403 on the very same closed month."""
    cycle = stocked()
    sale = mk_sale(cycle, role="FARM_MANAGER")
    lock_month("2027-11")
    denied = confirm(sale["sales_log_id"], role="FIELD_WORKER")
    assert is_denied(denied)
    r = confirm(sale["sales_log_id"], role=role)
    assert r.status_code == 409 and body_of(r)["error_code"] == "CLOSED_PERIOD", (r.status_code, body_of(r))
    assert rows("SELECT approval_status FROM sales_log WHERE sales_log_id = %s", (sale["sales_log_id"],))[0][
        "approval_status"] == "PENDING"


# @trace FR-AUTH-12
@tc("TC-FR-AUTH-12-04-IT")
def test_object_of_another_account_is_refused_even_for_the_owner_of_the_named_account(
    tc, client, world, resources, mk_cycle, rows,
):
    """IDOR: farm B's owner names farm B but the sale belongs to farm A. 403, nothing changes."""
    a = resources.with_cp("A")
    before = rows("SELECT approval_status FROM sales_log WHERE sales_log_id = %s", (a["sales_log_id"],))
    for path in (f"/api/v1/sales-logs/{a['sales_log_id']}/confirm", f"/api/v1/sales-logs/{a['sales_log_id']}/cancel",
                 f"/api/v1/settlements/{a['settlement_log_id']}/cancel", f"/api/v1/payments/{a['payment_log_id']}/cancel"):
        r = call(client, "POST", path, world["h_b"], farm=world["fid_b"], json={"reason": "x"})
        assert is_denied(r), (path, r.status_code, body_of(r))
    assert rows("SELECT approval_status FROM sales_log WHERE sales_log_id = %s", (a["sales_log_id"],)) == before
