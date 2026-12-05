"""Fixtures for the farm_business integration tests (WO-104; FR-AUTH-06/07/09/15/23).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. The app is built with
two test-only routes (an operational-only route guarded by ``require_operational_account`` and an open one) so the
FARM_STARTUP_PREP restriction (FR-AUTH-06) can be exercised before the W3 sales/settlement endpoints exist.
"""
from __future__ import annotations

import os
import secrets
import uuid

import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def fb_schema(schema_factory) -> str:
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
def settings(fb_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=fb_schema, jwt_secret_key=secrets.token_urlsafe(48)
    )


@pytest.fixture(scope="session")
def engine(settings):
    from app.core.db import build_engine

    eng = build_engine(settings)
    yield eng
    eng.dispose()


def _test_router() -> APIRouter:
    from app.core.permissions import AuthzContext, require_permission
    from app.core.state_check import require_operational_account

    r = APIRouter(prefix="/_test")
    sales = Depends(require_permission("SALES_VIEW", state_check=require_operational_account))
    plan = Depends(require_permission("FIELD_VIEW"))

    @r.get("/farms/{farm_business_id}/operational")
    def operational(farm_business_id: uuid.UUID, ctx: AuthzContext = sales) -> dict:
        return {"ok": True}

    @r.get("/farms/{farm_business_id}/planning")
    def planning(farm_business_id: uuid.UUID, ctx: AuthzContext = plan) -> dict:
        return {"ok": True}

    return r


@pytest.fixture()
def client(settings, engine) -> TestClient:
    from app.main import create_app

    return TestClient(
        create_app(settings=settings, engine=engine, extra_routers=[_test_router()]), raise_server_exceptions=False
    )


@pytest.fixture()
def admin(fb_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(fb_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def rf(admin, fb_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, fb_schema)


@pytest.fixture()
def make_user(admin):
    from factories.users import create_user

    return lambda **kw: create_user(admin, **kw)


@pytest.fixture()
def rows(admin):
    import psycopg2.extras

    def _q(sql: str, params: tuple = ()) -> list[dict]:
        cur = admin.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        out = [dict(r) for r in cur.fetchall()] if cur.description else []
        cur.close()
        return out

    return _q


@pytest.fixture()
def make_farm(admin, rf):
    """make_farm(owner, **over): a farm whose representative is ``owner`` (ACTIVE membership + FARM_OWNER role)."""
    from factories.memberships import add_membership

    def _f(owner: dict, **over):
        farm = rf.insert("farm_business", representative_user_id=owner["user_id"], **over)
        add_membership(admin, owner, farm["farm_business_id"], "FARM_OWNER")
        return farm

    return _f


@pytest.fixture()
def member(admin, make_user):
    """member(role, farm_id, **kw): a user holding ``role`` in the farm (primary role = role)."""
    from factories.memberships import add_membership

    def _m(role: str, farm_id, **kw):
        u = make_user(role=role)
        u["user_farm_role_id"] = add_membership(admin, u, farm_id, role, **kw)
        return u

    return _m


@pytest.fixture()
def owner(make_user):
    return make_user(role="FARM_OWNER")


@pytest.fixture()
def farm(make_farm, owner):
    return make_farm(owner)


@pytest.fixture()
def farm_b(make_farm, make_user):
    return make_farm(make_user(role="FARM_OWNER"))
