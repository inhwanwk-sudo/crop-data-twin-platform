"""Fixtures for the user_role integration tests (WO-104; FR-AUTH-01/14).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched.
"""
from __future__ import annotations

import os
import secrets

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def role_schema(schema_factory) -> str:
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
def settings(role_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=role_schema, jwt_secret_key=secrets.token_urlsafe(48)
    )


@pytest.fixture(scope="session")
def engine(settings):
    from app.core.db import build_engine

    eng = build_engine(settings)
    yield eng
    eng.dispose()


@pytest.fixture()
def client(settings, engine) -> TestClient:
    from app.main import create_app

    return TestClient(
        create_app(settings=settings, engine=engine), raise_server_exceptions=False
    )


@pytest.fixture()
def admin(role_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(role_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def rf(admin, role_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, role_schema)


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
