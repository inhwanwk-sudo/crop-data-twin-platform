"""Fixtures for the WO-006 Idempotency-Key tests.

Real PostgreSQL in a throwaway schema ``test_<hex>`` built from DDL 001 + 004..021 (PD-21); farm_db ``public`` is never
read or written. The application engine uses the app account (DML only) bound to that schema, like production.
Test-only routes (``/_idem/...``) use ``IdempotentRoute``; they are not part of the product API.
"""
from __future__ import annotations

import os
import secrets
import threading
import time
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import APIRouter, HTTPException
from fastapi.testclient import TestClient

START = datetime(2026, 11, 19, 9, 0, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self, start: datetime = START) -> None:
        self._now = start

    def now(self) -> datetime:
        return self._now

    def advance(self, **kw: float) -> None:
        self._now += timedelta(**kw)


# Shared mutable state of the dummy handlers (reset per test by the ``app`` fixture).
STATE: dict = {}


def reset_state() -> None:
    STATE.clear()
    STATE.update(calls=0, lock=threading.Lock(), entered=threading.Event(), release=threading.Event())


def _bump() -> int:
    with STATE["lock"]:
        STATE["calls"] += 1
        return int(STATE["calls"])


def _router() -> APIRouter:
    from app.core.errors import (
        CLOSED_PERIOD,
        INVALID_STATE_TRANSITION,
        NOT_FOUND,
        PERMISSION_DENIED,
        VALIDATION_FAILED,
        AppError,
    )
    from app.core.idempotency import IdempotentRoute

    r = APIRouter(prefix="/_idem", route_class=IdempotentRoute)

    @r.post("/echo")
    def echo(body: dict) -> dict:
        return {"n": _bump(), "echo": body}

    @r.patch("/echo")
    def echo_patch(body: dict) -> dict:
        return {"n": _bump(), "echo": body, "method": "PATCH"}

    @r.put("/echo")
    def echo_put(body: dict) -> dict:
        return {"n": _bump(), "echo": body, "method": "PUT"}

    @r.post("/other")
    def other(body: dict) -> dict:
        return {"n": _bump(), "path": "other"}

    @r.post("/create", status_code=201)
    def create(body: dict) -> dict:
        return {"n": _bump(), "created": True}

    @r.post("/fixable")
    def fixable(body: dict) -> dict:
        n = _bump()
        if not body.get("fixed"):
            raise AppError(VALIDATION_FAILED, "needs fixing")
        return {"n": n, "ok": True}

    @r.post("/fail/{kind}")
    def fail(kind: str, body: dict) -> dict:
        _bump()
        if kind == "400":
            raise AppError(VALIDATION_FAILED, "bad input")
        if kind == "403":
            raise AppError(PERMISSION_DENIED, "no")
        if kind == "404":
            raise AppError(NOT_FOUND, "missing")
        if kind == "422":
            raise HTTPException(status_code=422, detail="unprocessable")
        if kind == "state409":
            raise AppError(INVALID_STATE_TRANSITION, "wrong state")
        if kind == "closed":
            raise AppError(CLOSED_PERIOD, "month closed; request reopen (FR-WORK-09)")
        if kind == "500":
            raise RuntimeError("boom")
        return {"kind": kind}

    @r.post("/slow")
    def slow(body: dict) -> dict:
        n = _bump()
        if body.get("hold"):
            STATE["entered"].set()
            assert STATE["release"].wait(10), "test did not release the in-flight handler"
        else:
            time.sleep(0.3)
        return {"n": n}

    return r


@pytest.fixture(scope="session")
def idem_schema(schema_factory) -> str:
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
def jwt_key() -> str:
    return secrets.token_urlsafe(48)


@pytest.fixture(scope="session")
def settings(idem_schema, jwt_key):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=idem_schema, jwt_secret_key=jwt_key)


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
    from app.main import create_app

    reset_state()
    application = create_app(settings=settings, engine=engine, extra_routers=[_router()])
    application.state.auth_clock = clock
    return application


@pytest.fixture()
def state() -> dict:
    return STATE


@pytest.fixture()
def client(app) -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture()
def admin(idem_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(idem_schema)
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
def auth(settings, clock):
    """auth(user_row) -> Authorization header dict for that user."""
    from app.modules.auth.security import issue_access_token

    def _auth(user: dict) -> dict:
        tok = issue_access_token(settings.jwt_secret_key, user["app_user_id"], clock.now())
        return {"Authorization": f"Bearer {tok.token}"}

    return _auth


@pytest.fixture()
def user(make_user):
    return make_user(role="FARM_OWNER")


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
