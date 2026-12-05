"""Request-scoped transaction semantics, verified on an in-memory SQLite engine (no PostgreSQL, no farm_db).

WO-002 foundation tests; no TC ids. PostgreSQL behaviour is covered by later integration tests.
"""
from __future__ import annotations

import pytest
from app.core import errors
from app.core.db import db_conn
from app.core.errors import AppError
from fastapi import APIRouter, Depends
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection
from sqlalchemy.pool import StaticPool


@pytest.fixture()
def engine():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with eng.begin() as c:
        c.execute(text("CREATE TABLE t (v TEXT)"))
    yield eng
    eng.dispose()


def _count(engine) -> int:
    with engine.connect() as c:
        return int(c.execute(text("SELECT count(*) FROM t")).scalar_one())


def _router() -> APIRouter:
    r = APIRouter()
    conn_dep = Depends(db_conn)

    @r.post("/ok")
    def ok(conn: Connection = conn_dep):
        conn.execute(text("INSERT INTO t VALUES ('a')"))
        return {"ok": True}

    @r.post("/app-error")
    def app_error(conn: Connection = conn_dep):
        conn.execute(text("INSERT INTO t VALUES ('b')"))
        raise AppError(errors.CLOSED_PERIOD, "closed")

    @r.post("/crash")
    def crash(conn: Connection = conn_dep):
        conn.execute(text("INSERT INTO t VALUES ('c')"))
        raise RuntimeError("x")

    return r


def test_commit_on_success_rollback_on_app_error_and_crash(make_client, engine):
    c = make_client(extra_routers=[_router()], engine=engine, raise_server_exceptions=False)
    assert c.post("/api/v1/ok").status_code == 200
    assert _count(engine) == 1
    assert c.post("/api/v1/app-error").status_code == 409
    assert _count(engine) == 1
    assert c.post("/api/v1/crash").status_code == 500
    assert _count(engine) == 1
