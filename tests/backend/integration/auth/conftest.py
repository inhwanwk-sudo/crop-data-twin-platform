"""Fixtures for the auth integration tests (WO-003).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21): the schema is built from the DDL files, the
application account ``farm_app_user`` gets the dev grants on that schema only, and everything is dropped at the
end. farm_db ``public`` is never read or written. The JWT signing key is generated per run (never read from or
written to .env). Time is a fake clock injected through ``app.state.auth_clock``.
"""
from __future__ import annotations

import os
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient
from sqlalchemy import text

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
    return secrets.token_urlsafe(48)  # test-only random key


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


def _test_router() -> APIRouter:
    """Test-only protected routes (not part of the product API)."""
    from app.core.errors import PERMISSION_DENIED, AppError
    from app.modules.auth.deps import AuthUser, auth_db, current_user

    r = APIRouter(prefix="/_test")
    user_dep = Depends(current_user)
    db_dep = Depends(auth_db)

    @r.get("/whoami")
    def whoami(user: AuthUser = user_dep) -> dict:
        return {"sub": str(user.app_user_id)}

    @r.get("/farms/{farm_id}/data")
    def farm_data(farm_id: UUID, user: AuthUser = user_dep, conn=db_dep) -> dict:
        row = conn.execute(
            text(
                "SELECT 1 FROM user_farm_role WHERE user_id = :u AND farm_business_id = :f AND revoked_at IS NULL"
            ),
            {"u": user.app_user_id, "f": farm_id},
        ).first()
        if row is None:
            raise AppError(PERMISSION_DENIED, "no membership in this farm business")
        return {"ok": True}

    return r


@pytest.fixture()
def app(settings, engine, clock):
    from app.main import create_app

    application = create_app(settings=settings, engine=engine, extra_routers=[_test_router()])
    application.state.auth_clock = clock
    return application


@pytest.fixture()
def client(app) -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture()
def admin(auth_schema):
    """Autocommit admin connection on the temp schema for arranging/inspecting data."""
    from app.db.conn import admin_connect

    conn = admin_connect(auth_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def make_user(admin):
    from factories.users import create_user

    def _make(**kw):
        return create_user(admin, **kw)

    return _make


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

