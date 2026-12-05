"""Fixtures for the authz integration tests (WO-004).

Same approach as the auth tests: real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21), farm_db ``public``
never touched, per-run random JWT key, fake clock. Test-only protected routes use ``require_permission`` so the
real permission layer is exercised end to end.
"""
from __future__ import annotations

import os
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from authz_tcmark import STATE
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient

START = datetime(2026, 11, 19, 9, 0, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self, start: datetime = START) -> None:
        self._now = start

    def now(self) -> datetime:
        return self._now

    def advance(self, **kw: float) -> None:
        self._now += timedelta(**kw)


@pytest.fixture(scope="session")
def jwt_key() -> str:
    return secrets.token_urlsafe(48)


@pytest.fixture(scope="session")
def authz_schema(schema_factory) -> str:
    from app.db.conn import admin_connect
    from app.db.devschema import grant_app_user

    name = schema_factory()
    conn = admin_connect(name)
    try:
        grant_app_user(conn, name)
        conn.commit()
    finally:
        conn.close()
    return name


@pytest.fixture(scope="session")
def settings(authz_schema, jwt_key):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=authz_schema, jwt_secret_key=jwt_key)


@pytest.fixture(scope="session")
def engine(settings):
    from app.core.db import build_engine

    eng = build_engine(settings)
    yield eng
    eng.dispose()


@pytest.fixture()
def clock() -> FakeClock:
    return FakeClock()


def _test_router() -> APIRouter:
    """Test-only protected routes (not part of the product API)."""
    from app.core.errors import INVALID_STATE_TRANSITION, AppError
    from app.core.permissions import (
        AuthzContext,
        accessible_field_ids,
        require_permission,
    )
    from app.core.sensitive import filter_sensitive
    from app.modules.auth.deps import auth_db
    from sqlalchemy import text

    r = APIRouter(prefix="/_test")
    db_dep = Depends(auth_db)

    def state_guard(conn, ctx):
        STATE["calls"] += 1
        if STATE["closed"]:
            raise AppError(INVALID_STATE_TRANSITION, "business state does not allow this")

    view = Depends(require_permission("FIELD_VIEW"))
    field_dep = Depends(require_permission("FIELD_VIEW", field_param="field_id"))
    nav = Depends(require_permission("NAV_MENU_MANAGE"))
    sales = Depends(require_permission("SALES_VIEW"))
    wl = Depends(require_permission("WORK_LOG_VIEW"))
    stateful = Depends(require_permission("FIELD_VIEW", state_check=state_guard))

    @r.get("/farms/{farm_business_id}/data")
    def farm_data(farm_business_id: UUID, ctx: AuthzContext = view) -> dict:
        return {"roles": sorted(ctx.roles), "scopes": sorted(ctx.data_scopes)}

    @r.patch("/nav-menu-items/{item_id}")
    def nav_patch(item_id: UUID, ctx: AuthzContext = nav) -> dict:
        return {"ok": True}

    @r.get("/farms/{farm_business_id}/sales")
    def sales_view(farm_business_id: UUID, ctx: AuthzContext = sales) -> dict:
        return {"roles": sorted(ctx.roles)}

    @r.get("/farms/{farm_business_id}/fields")
    def fields(farm_business_id: UUID, ctx: AuthzContext = view, conn=db_dep) -> dict:
        ids = accessible_field_ids(conn, ctx)
        if ids is None:
            ids = {
                row[0]
                for row in conn.execute(
                    text("SELECT field_id FROM field WHERE farm_business_id = :f"), {"f": farm_business_id}
                )
            }
        return {"field_ids": sorted(str(i) for i in ids)}

    @r.get("/farms/{farm_business_id}/fields/{field_id}")
    def one_field(farm_business_id: UUID, field_id: UUID, ctx: AuthzContext = field_dep) -> dict:
        return {"field_id": str(field_id)}

    @r.get("/farms/{farm_business_id}/worklog-money")
    def money(farm_business_id: UUID, ctx: AuthzContext = wl) -> dict:
        body = {
            "work_log_id": "w1",
            "details": "spray",
            "unit_price_amount": 1200,
            "paid_amount": 50000,
            "net_profit_amount": 777,
            "profit_rate_pct": 12.5,
            "rows": [{"qty": 3, "paid_amount": 1}],
        }
        out: dict = filter_sensitive(ctx.roles, body)
        return out

    @r.get("/farms/{farm_business_id}/stateful")
    def stateful_route(farm_business_id: UUID, ctx: AuthzContext = stateful) -> dict:
        return {"ok": True}

    # WO-004b (QA-D-005/006): routes without a farm_business_id in the path
    from app.core.sensitive import sensitive_response

    by_field = Depends(require_permission("FIELD_VIEW", field_param="field_id"))
    money_by_field = Depends(require_permission("WORK_LOG_VIEW", field_param="field_id"))
    agnostic_money = Depends(require_permission("WORK_LOG_VIEW"))
    agnostic_view = Depends(require_permission("FIELD_VIEW"))
    required = Depends(require_permission("FIELD_VIEW", farm_required=True))
    money_body = {"unit_price_amount": 1200, "paid_amount": 5, "net_profit_amount": 7, "profit_rate_pct": 1.5, "n": 1}

    @r.get("/fields/{field_id}")
    def field_only(field_id: UUID, ctx: AuthzContext = by_field) -> dict:
        return {"roles": sorted(ctx.roles), "farm": str(ctx.farm_business_id)}

    @r.get("/fields/{field_id}/money")
    @sensitive_response()
    def field_money(field_id: UUID, ctx: AuthzContext = money_by_field) -> dict:
        return dict(money_body)

    @r.get("/agnostic/money")
    @sensitive_response()
    def agnostic_money_ep(ctx: AuthzContext = agnostic_money) -> dict:
        return dict(money_body)

    @r.get("/agnostic/fields")
    def agnostic_fields(ctx: AuthzContext = agnostic_view, conn=db_dep) -> dict:
        ids = accessible_field_ids(conn, ctx)
        if ids is None:
            ids = {row[0] for row in conn.execute(text("SELECT field_id FROM field"))}
        return {"field_ids": sorted(str(i) for i in ids)}

    # WO-007b (QA-D-013, ADR-0163): permission codes that are global for SYS_ADMIN, plus one that is not
    otp = Depends(require_permission("OTP_PROVIDER_MANAGE"))
    unlock = Depends(require_permission("ACCOUNT_UNLOCK"))
    reopen = Depends(require_permission("CLOSE_PERIOD_REOPEN"))

    @r.get("/global/otp")
    def global_otp(ctx: AuthzContext = otp) -> dict:
        return {"roles": sorted(ctx.roles), "farms": sorted(str(f) for f in ctx.farm_business_ids)}

    @r.get("/global/unlock")
    def global_unlock(ctx: AuthzContext = unlock) -> dict:
        return {"roles": sorted(ctx.roles)}

    @r.get("/farm-bound/reopen")
    def farm_bound_reopen(ctx: AuthzContext = reopen) -> dict:
        return {"roles": sorted(ctx.roles)}

    @r.get("/required")
    def required_ep(ctx: AuthzContext = required) -> dict:
        return {"ok": True}

    return r


@pytest.fixture()
def app(settings, engine, clock):
    from app.main import create_app

    STATE.update(closed=False, calls=0)
    application = create_app(settings=settings, engine=engine, extra_routers=[_test_router()])
    application.state.auth_clock = clock
    return application


@pytest.fixture()
def client(app) -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture()
def admin(authz_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(authz_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def rf(admin, authz_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, authz_schema)


@pytest.fixture()
def make_user(admin):
    from factories.users import create_user

    def _make(**kw):
        return create_user(admin, **kw)

    return _make


@pytest.fixture()
def farm(rf):
    from factories.memberships import create_farm

    return create_farm(rf)["farm_business_id"]


@pytest.fixture()
def farm_b(rf):
    from factories.memberships import create_farm

    return create_farm(rf)["farm_business_id"]


@pytest.fixture()
def member(admin, make_user):
    """member(role, farm_id, **kw) -> user dict with an active membership and role in that farm."""
    from factories.memberships import add_membership

    def _m(role: str, farm_id, **kw):
        u = make_user(role=role)
        u["user_farm_role_id"] = add_membership(admin, u, farm_id, role, **kw)
        return u

    return _m


@pytest.fixture()
def rows(admin):
    import psycopg2.extras

    def _q(sql: str, params: tuple = ()) -> list[dict]:
        cur = admin.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        out = [dict(r) for r in cur.fetchall()]
        cur.close()
        return out

    return _q
