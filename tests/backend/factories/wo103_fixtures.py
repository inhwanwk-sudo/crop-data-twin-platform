"""Shared fixtures of the WO-103 integration tests (signup / OTP / user_admin).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21): farm_db ``public`` is never read or written. The JWT
signing key is generated per run, time is a fake clock injected through ``app.state.auth_clock``, and OTP texts go to
the test sender (``app.state.sms_sender``), so no external call and no secret is involved.
Imported by the two conftest.py files with ``from factories.wo103_fixtures import *``.
"""
from __future__ import annotations

import os
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

START = datetime(2026, 11, 19, 9, 0, 0, tzinfo=UTC)
API = "/api/v1"

__all__ = [
    "API",
    "START",
    "FakeClock",
    "admin",
    "app",
    "auth_schema",
    "client",
    "clock",
    "engine",
    "farm",
    "jwt_key",
    "login",
    "make_user",
    "member",
    "new_phone",
    "rf",
    "rows",
    "settings",
    "sms",
    "tc",
]


class FakeClock:
    def __init__(self, start: datetime = START) -> None:
        self._now = start

    def now(self) -> datetime:
        return self._now

    def advance(self, **kw: float) -> None:
        self._now += timedelta(**kw)


def tc(tc_id: str):
    """Put the TC-ID into the pytest name (``test_x[TC-FR-AUTH-26-01-IT]``) and a trace mark."""

    def deco(fn):
        fn = pytest.mark.parametrize("tc", [tc_id])(fn)
        return pytest.mark.trace(tc_id)(fn)

    return deco


def new_phone() -> str:
    return f"010{uuid.uuid4().int % 10**8:08d}"


def login(client, user: dict) -> dict[str, str]:
    r = client.post(f"{API}/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="session")
def jwt_key() -> str:
    return secrets.token_urlsafe(48)


@pytest.fixture(scope="session")
def auth_schema(schema_factory) -> str:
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
def settings(auth_schema, jwt_key):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=auth_schema, jwt_secret_key=jwt_key)


@pytest.fixture(scope="session")
def engine(settings):
    from app.core.db import build_engine

    eng = build_engine(settings)
    yield eng
    eng.dispose()


@pytest.fixture()
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture()
def app(settings, engine, clock):
    from app.integrations.sms import StubSmsSender
    from app.main import create_app

    application = create_app(settings=settings, engine=engine)
    application.state.auth_clock = clock
    application.state.sms_sender = StubSmsSender()
    return application


@pytest.fixture()
def sms(app):
    return app.state.sms_sender


@pytest.fixture()
def client(app) -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture()
def admin(auth_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(auth_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def rf(admin, auth_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, auth_schema)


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
