"""Fixtures for the nav_menu integration tests (WO-009; FR-MENU-01).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. Each test that
changes nav_menu cleans up what it created, because the seed rows (7 groups, 26 children) must stay countable.
"""
from __future__ import annotations

import os
import secrets

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def nav_schema(schema_factory) -> str:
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
def settings(nav_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=nav_schema, jwt_secret_key=secrets.token_urlsafe(48)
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

    return TestClient(create_app(settings=settings, engine=engine), raise_server_exceptions=False)


@pytest.fixture()
def admin(nav_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(nav_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def rf(admin, nav_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, nav_schema)


@pytest.fixture()
def make_user(admin):
    from factories.users import create_user

    return lambda **kw: create_user(admin, **kw)


@pytest.fixture()
def farm(rf):
    from factories.memberships import create_farm

    return create_farm(rf)["farm_business_id"]


@pytest.fixture()
def member(admin, make_user):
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


@pytest.fixture()
def cleanup(admin):
    """Remove nav_menu rows (and their audit rows) a test created, so seed counts stay stable."""
    created: list[str] = []
    yield created
    cur = admin.cursor()
    for i in created:
        cur.execute("DELETE FROM audit_log WHERE entity_type = 'nav_menu' AND entity_id = %s", (i,))
        cur.execute("DELETE FROM nav_menu WHERE nav_menu_id = %s", (i,))
    cur.close()
