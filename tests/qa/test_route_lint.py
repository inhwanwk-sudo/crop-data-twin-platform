"""Route linter over every registered route (WO-019; runs in every wave, NFR-20, ADR-0019/0040/0057/0058).

Also self-tests the linter on synthetic apps, so the rules cannot pass vacuously while no money route exists yet.
"""
from __future__ import annotations

import re

import pytest
import route_lint as L
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def app(offline_settings):
    from app.main import create_app

    return create_app(settings=offline_settings)


@pytest.fixture(scope="module")
def seed():
    return L.read_seed()


@pytest.fixture(scope="module")
def routes(app):
    return L.iter_routes(app)


def test_routes_are_enumerated(routes):
    # guards against the walker silently returning nothing (e.g. after a FastAPI upgrade)
    assert len(routes) >= 12
    assert ("GET", "/api/v1/nav-menu-items") in {(r.method, r.npath) for r in routes}


def test_seed_parse_matches_the_documented_counts(seed):
    # DDL 18 itself asserts 71/189/7 when applied; the parser must see the same numbers
    assert len(seed["permissions"]) == 71
    assert len(seed["role_permission"]) == 189
    assert len(seed["role_data_scope"]) == 7


def test_seed_naming_exceptions_are_exactly_the_documented_ones(seed):
    assert L.seed_naming_exceptions(seed) == set(L.NAMING_EXCEPTIONS)


def test_no_lint_violation_on_registered_routes(routes, seed):
    assert L.lint(routes, seed) == []


def test_every_declared_permission_code_is_seeded_and_well_formed(routes, seed):
    declared = {c for r in routes for c in r.codes}
    assert declared, "no route declares a permission"
    for code in declared:
        assert L.PERMISSION_SHAPE.fullmatch(code), code
        assert code in seed["permissions"], code


def test_allow_list_entries_are_all_real_routes(routes):
    """A stale allow-list entry would hide a future route of the same path."""
    existing = {(r.method, r.npath) for r in routes}
    stale = [k for k in L.NO_PERMISSION_ROUTES if k not in existing]
    assert stale == []


def test_every_write_route_answers_an_unauthenticated_call_with_the_standard_error(db_settings, db_engine, routes):
    """No token: 401 and the standard body (API spec 0.5.2, ADR-0058, ADR-0160). Uses the temporary-schema database:
    some routes open their DB session before they look at the token, so an unreachable DB would give 500, not 401."""
    from app.main import create_app

    client = TestClient(create_app(settings=db_settings, engine=db_engine), raise_server_exceptions=False)
    uid = "00000000-0000-0000-0000-000000000001"
    checked = 0
    for r in routes:
        if not r.has_body_or_write or (r.method, r.npath) in L.PUBLIC_ROUTES:
            continue  # public routes (login, refresh, sign-up flow ...) are pinned by the next test, not by this one
        url = re.sub(r"\{[^}]+\}", uid, r.path)
        resp = client.request(r.method, url, json={})
        assert resp.status_code == 401, (r.method, r.path, resp.status_code, resp.text[:200])
        body = resp.json()
        assert {"error_code", "message", "field_errors", "correlation_id"} <= set(body), (r.method, r.path, body)
        assert isinstance(body["field_errors"], list)
        checked += 1
    assert checked >= 3


def test_public_routes_exist_and_need_no_token_while_every_other_route_needs_one(db_settings, db_engine, routes):
    """PUBLIC_ROUTES is an exact list (NFR-20): a listed route must NOT answer 401 without a token, and every route
    outside it must (reads included). A new route that forgets authentication fails here instead of shipping open."""
    from app.main import create_app

    client = TestClient(create_app(settings=db_settings, engine=db_engine), raise_server_exceptions=False)
    uid = "00000000-0000-0000-0000-000000000001"
    existing = {(r.method, r.npath) for r in routes}
    assert L.PUBLIC_ROUTES <= existing, sorted(L.PUBLIC_ROUTES - existing)
    open_routes: list[str] = []
    for r in routes:
        url = re.sub(r"\{[^}]+\}", uid, r.path)
        resp = client.request(r.method, url, json={} if r.has_body_or_write else None)
        public = (r.method, r.npath) in L.PUBLIC_ROUTES
        if public and resp.status_code == 401 and r.npath not in {"/api/v1/auth/login", "/api/v1/auth/refresh"}:
            open_routes.append(f"public route answered 401: {r.method} {r.path}")
        if not public and resp.status_code != 401:
            open_routes.append(f"route answered {resp.status_code} without a token: {r.method} {r.path}")
    assert open_routes == []


# ---- linter self-tests (synthetic apps) -----------------------------------------------------------------------

def _app_with(router: APIRouter) -> FastAPI:
    app = FastAPI()
    api = APIRouter(prefix="/api/v1")
    api.include_router(router)
    app.include_router(api)
    return app


def _lint(router: APIRouter, seed) -> list[str]:
    return L.lint(L.iter_routes(_app_with(router)), seed)


def test_linter_flags_a_delete_route(seed):
    r = APIRouter()

    @r.delete("/work-logs/{work_log_id}")
    def _del(work_log_id: str) -> dict:
        return {}

    problems = _lint(r, seed)
    assert any(p.startswith("R1") for p in problems), problems


def test_linter_accepts_the_documented_delete_exception(seed):
    r = APIRouter()

    @r.delete("/me/push-subscriptions/{sub_id}")
    def _del(sub_id: str) -> dict:
        return {}

    assert not any(p.startswith("R1") for p in _lint(r, seed))


def test_linter_flags_unseeded_and_malformed_permission_codes(seed):
    from app.core.permissions import require_permission

    r = APIRouter()

    @r.get("/a", dependencies=[Depends(require_permission("FIELD_VIEW"))])
    def _ok() -> dict:
        return {}

    problems = _lint(r, seed)
    assert problems == []

    # unseeded but well-formed
    r2 = APIRouter()

    @r2.get("/b", dependencies=[Depends(require_permission("FIELD_EXPLODE"))])
    def _unseeded() -> dict:
        return {}

    assert any(p.startswith("R2") and "not in the DDL 18 seed" in p for p in _lint(r2, seed))

    # malformed codes are rejected by require_permission itself (programming error at import time)
    with pytest.raises(ValueError):
        require_permission("field-view")


def test_linter_flags_an_unguarded_route(seed):
    r = APIRouter()

    @r.post("/sneaky")
    def _post() -> dict:
        return {}

    assert any(p.startswith("R3") for p in _lint(r, seed))


def test_linter_flags_money_route_without_idempotent_route_class(seed):
    from app.core.idempotency import IdempotentRoute
    from app.core.permissions import require_permission

    bad = APIRouter()

    @bad.post("/sales-logs/{log_id}/confirm", dependencies=[Depends(require_permission("SALES_CONFIRM"))])
    def _confirm(log_id: str) -> dict:
        return {}

    assert any(p.startswith("R4") for p in _lint(bad, seed))

    good = APIRouter(route_class=IdempotentRoute)

    @good.post("/sales-logs/{log_id}/confirm", dependencies=[Depends(require_permission("SALES_CONFIRM"))])
    def _confirm2(log_id: str) -> dict:
        return {}

    assert not any(p.startswith("R4") for p in _lint(good, seed))


def test_every_w3_money_route_is_registered_and_is_idempotent(routes):
    """WO-316: R4 passes vacuously for a route that is not registered, so the W3 money routes are pinned as present
    (14 of API spec 0.5.3 that W3 owns + the five cost routes) and each one must use IdempotentRoute."""
    from app.core.idempotency import IdempotentRoute

    w3 = {
        ("POST", "/api/v1/sales-logs"), ("POST", "/api/v1/sales-logs/{}/confirm"), ("POST", "/api/v1/sales-logs/{}/cancel"),
        ("PATCH", "/api/v1/sales-logs/{}"), ("POST", "/api/v1/sales-logs/{}/settlement"),
        ("POST", "/api/v1/settlements/{}/payments"), ("POST", "/api/v1/settlements/{}/cancel"),
        ("PATCH", "/api/v1/payments/{}"), ("POST", "/api/v1/farm-businesses/{}/close-monthly"),
        ("POST", "/api/v1/crop-cycles/{}/close-season"), ("POST", "/api/v1/close-periods/{}/reopen-requests"),
        ("POST", "/api/v1/close-periods/{}/reopen"), ("POST", "/api/v1/cost-logs/allocations"),
        ("PUT", "/api/v1/cost-logs/allocations/{}"), ("POST", "/api/v1/cost-logs"), ("PATCH", "/api/v1/cost-logs/{}"),
        ("POST", "/api/v1/cost-logs/{}/cancel"), ("POST", "/api/v1/cost-logs/allocations/{}/cancel"),
        ("POST", "/api/v1/cost-logs/subsidies"),
    }
    by_key = {(r.method, r.npath): r for r in routes}
    missing = sorted(w3 - set(by_key))
    assert not missing, missing
    assert w3 <= L.IDEMPOTENT_ROUTES
    assert [k for k in sorted(w3) if not issubclass(by_key[k].route_class, IdempotentRoute)] == []
