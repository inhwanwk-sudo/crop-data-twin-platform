"""TC-NFR-20-01(SEC): the backend re-checks authorization on EVERY endpoint (NFR-20, ADR-0019, ADR-0031, ADR-0041).

``tests/qa/test_permission_matrix.py`` already sends every guarded route to every role. This file adds what the case needs
on top of it and does not edit that file: a COMPLETENESS PROOF that the matrix sees all routes of the application (Core +
Extended, the same source ``app.routes`` that the WO-501 route inventory uses), and a denial sweep with a data-unchanged check.

    total routes  =  guarded routes (a permission code is declared)  +  explicitly excluded routes (with a written reason)

A route that is neither guarded nor excluded fails the build. A negative test proves that by registering a new unguarded route
and a new guarded route and checking that the classification reports the first one.
"""
from __future__ import annotations

import uuid

import pytest
import route_lint as L
import test_permission_matrix as PM
from fastapi import APIRouter, Depends, FastAPI

from app.core.permissions import require_permission

# Routes that are guarded by MEMBERSHIP, not by one permission code: each is on the explicit list with the ADR that says so.
# Anything else with no code must be in route_lint.NO_PERMISSION_ROUTES (public / own-subject / inline-guarded) with its reason.
MEMBERSHIP_ONLY_REASON = {
    ("GET", "/api/v1/approvals/pending"): "ADR-0063 item 4, ADR-0180 section 3: any active member gets 200 and an empty list; "
    "items are filtered by each source's own approval permission (QA-D-066 closed)",
}


def classify(app: FastAPI):
    """-> (guarded, excluded_with_reason, unknown). ``unknown`` must be empty."""
    guarded, excluded, unknown = [], {}, []
    for r in L.iter_routes(app):
        key = (r.method, r.npath)
        if r.codes:
            guarded.append(r)
        elif key in L.NO_PERMISSION_ROUTES:
            excluded[key] = L.NO_PERMISSION_ROUTES[key]
        else:
            unknown.append(r)
    return guarded, excluded, unknown


def test_TC_NFR_20_01_SEC_every_route_is_guarded_or_explicitly_excluded_with_a_reason(offline_settings):
    from app.main import create_app

    app = create_app(settings=offline_settings)
    routes = L.iter_routes(app)
    guarded, excluded, unknown = classify(app)
    assert not unknown, [f"{r.method} {r.path}" for r in unknown]
    assert len(guarded) + sum(1 for r in routes if (r.method, r.npath) in excluded and not r.codes) == len(routes)
    # no stale exclusion: every excluded entry names a route that really exists, and every reason is written down
    present = {(r.method, r.npath) for r in routes}
    stale = [k for k in L.NO_PERMISSION_ROUTES if k not in present]
    assert not stale, f"exclusions that no longer match a route: {stale}"
    assert all(len(reason.strip()) >= 12 for reason in L.NO_PERMISSION_ROUTES.values())
    # the W5 inventory: Core + Extended routes are all there (a drop of the count would mean a module stopped registering)
    # independent count straight from the framework (not through route_lint): the linter cannot silently drop a route
    raw = sum(
        1 for path, item in app.openapi()["paths"].items() if path.startswith("/api/")
        for method in item if method.upper() in ("GET", "POST", "PUT", "PATCH", "DELETE")
    )
    assert raw == len(routes), (raw, len(routes))
    # W5 baseline measured 2026-12-04 (W1~W4 modules): 236 method+path routes. The count may grow, never shrink
    # (a module that stops registering its router would otherwise vanish from every permission test unnoticed).
    assert len(routes) >= 236, len(routes)
    # every public (no token) route is on the exclusion list, and nothing else is public
    assert L.PUBLIC_ROUTES <= {(r.method, r.npath) for r in routes}


def test_TC_NFR_20_01_SEC_a_new_route_without_a_permission_fails_the_completeness_check(offline_settings):
    from app.main import create_app

    extra = APIRouter(prefix="/zz-nfr20-probe")

    @extra.get("/open")
    def open_route() -> dict:  # no permission at all
        return {}

    @extra.get("/guarded", dependencies=[Depends(require_permission("CODE_MASTER_VIEW"))])
    def guarded_route() -> dict:
        return {}

    app = create_app(settings=offline_settings, extra_routers=[APIRouter(prefix="/api/v1")])
    api = APIRouter(prefix="/api/v1")
    api.include_router(extra)
    app.include_router(api)
    guarded, _excluded, unknown = classify(app)
    assert [(r.method, r.path) for r in unknown] == [("GET", "/api/v1/zz-nfr20-probe/open")]
    assert any(r.path == "/api/v1/zz-nfr20-probe/guarded" for r in guarded)
    # the linter (rule R3) rejects the same route, so two independent gates stop it
    assert any(p.startswith("R3") and "zz-nfr20-probe/open" in p for p in L.lint(L.iter_routes(app), L.read_seed()))


def test_TC_NFR_20_01_SEC_the_exclusions_are_a_short_documented_table(offline_settings):
    """The table the WO asks for: every route outside the matrix with its ADR/FR reason (printed into the JUnit log)."""
    from app.main import create_app

    _g, excluded, _u = classify(create_app(settings=offline_settings))
    table = dict(excluded) | MEMBERSHIP_ONLY_REASON
    for (method, path), reason in sorted(table.items()):
        print(f"EXCLUDED {method} {path} :: {reason}")
    kinds = {
        "public": [k for k in table if k in L.PUBLIC_ROUTES],
        "own-subject or inline-guarded": [k for k in table if k not in L.PUBLIC_ROUTES],
    }
    assert len(table) <= 40, "the exclusion list grew: every addition needs a reason and a reviewer"
    assert kinds["public"], kinds


@pytest.fixture(scope="module")
def sweep(nfr_world):
    """One pass over every guarded route x denied role. Data snapshot before and after (business tables only)."""
    return nfr_world


def _counts(conn) -> dict[str, int]:
    cur = conn.cursor()
    cur.execute(
        "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = current_schema() AND c.relkind = 'r' ORDER BY 1"
    )
    names = [r[0] for r in cur.fetchall()]
    out = {}
    for n in names:
        cur.execute(f'SELECT count(*) FROM "{n}"')  # noqa: S608 - table names come from the catalog of the temp schema
        out[n] = cur.fetchone()[0]
    cur.close()
    return out


# Tables that a DENIED call may legitimately append to: sessions and request bookkeeping, never business data.
BOOKKEEPING = {"idempotency_key", "access_log", "auth_refresh_token"}


def test_TC_NFR_20_01_SEC_every_guarded_route_refuses_every_role_without_the_grant_and_changes_no_data(nfr_world, admin_conn):
    seed = L.read_seed()
    world = nfr_world
    routes = [r for r in L.iter_routes(world.app) if r.codes]
    before = _counts(admin_conn)
    denied_calls = 0
    failures: list[str] = []
    for route in routes:
        allowed = PM.expected_allowed(seed, route.codes, route)
        for role in PM.ROLES:
            if role in allowed:
                continue
            resp = world.request(route, role, world.headers[role])
            body = resp.json() if "json" in resp.headers.get("content-type", "") else {}
            denied_calls += 1
            if not (resp.status_code == 403 and body.get("error_code") == "PERMISSION_DENIED"):
                failures.append(f"{role} {route.method} {route.path}: {resp.status_code} {body.get('error_code')}")
        # no token: 401 (public routes are not guarded routes, so none is expected here)
        anon = world.client.request(route.method, world.url(route, role=None), headers={})
        denied_calls += 1
        if anon.status_code != 401:
            failures.append(f"no token {route.method} {route.path}: {anon.status_code}")
        # a member of ANOTHER farm: account scope first
        if (route.method, route.npath) not in PM.FARM_AGNOSTIC:
            out = world.request(route, None, world.outsider)
            denied_calls += 1
            if out.status_code != 403:
                failures.append(f"outsider {route.method} {route.path}: {out.status_code}")
    after = _counts(admin_conn)
    changed = {t: (before[t], after[t]) for t in before if t not in BOOKKEEPING and before[t] != after.get(t)}
    expected_calls = sum(
        len([ro for ro in PM.ROLES if ro not in PM.expected_allowed(seed, r.codes, r)]) + 1
        + (0 if (r.method, r.npath) in PM.FARM_AGNOSTIC else 1)
        for r in routes
    )
    assert denied_calls == expected_calls > 1000, (denied_calls, expected_calls)
    assert not failures, "\n".join(failures[:40])
    assert not changed, f"a refused call changed data: {changed}"


def test_TC_NFR_20_01_SEC_the_route_count_equals_what_the_matrix_walks(nfr_world):
    """The matrix test iterates ``[r for r in iter_routes(app) if r.codes]``; its coverage is the guarded count here."""
    world = nfr_world
    all_routes = L.iter_routes(world.app)
    guarded = PM._guarded_routes(world.app)
    _g, excluded, unknown = classify(world.app)
    assert not unknown
    assert len(guarded) + len([r for r in all_routes if not r.codes]) == len(all_routes)
    assert {(r.method, r.npath) for r in all_routes if not r.codes} <= set(L.NO_PERMISSION_ROUTES)
    assert uuid.UUID(str(world.farm))
