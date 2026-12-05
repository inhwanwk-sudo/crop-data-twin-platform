"""QA gate fixtures (WO-019). Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never
read or written. No test in this directory claims an FR/TC, so no test name carries a TC-ID.
"""
from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "backend", ROOT / "tests" / "backend", ROOT / "tests" / "qa"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    """QA-D-072: release connections of the previous folder group (shared helper with tests/backend)."""
    from factories import conn_release

    conn_release.install()
    conn_release.enter(Path(str(item.path)))


def pytest_configure(config):
    config.addinivalue_line("markers", "trace(*ids): TC / FR ids a test claims (CONVENTION section 2)")


@pytest.fixture(scope="session")
def jwt_key() -> str:
    return secrets.token_urlsafe(48)  # per-run random key, never read from or written to .env


@pytest.fixture(scope="session")
def offline_settings(jwt_key):
    """Settings for tests that enumerate routes only: no database is reachable with this URL, and none is used."""
    from app.core.config import Settings

    return Settings(database_url="postgresql://nobody@127.0.0.1:1/none", jwt_secret_key=jwt_key)


@pytest.fixture(scope="session")
def qa_schema():
    from app.db import migrate
    from app.db.conn import admin_connect, drop_schema
    from app.db.devschema import grant_app_user

    name = migrate.new_schema_name()
    try:
        migrate.create_schema(name)
        migrate.apply_all(name)
        conn = admin_connect(name)
        try:
            grant_app_user(conn, name)
            conn.commit()
        finally:
            conn.close()
        yield name
    finally:
        drop_schema(name)


@pytest.fixture(scope="session")
def db_settings(qa_schema, jwt_key):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=qa_schema, jwt_secret_key=jwt_key)


@pytest.fixture(scope="session")
def db_engine(db_settings):
    from app.core.db import build_engine

    eng = build_engine(db_settings)
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def admin_conn(qa_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(qa_schema)
    conn.autocommit = True
    yield conn
    conn.close()
