"""Fixtures for the WO-005 common-mechanism integration tests (audit, cancel, concurrency, close guard).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never read or written.
Core functions take a SQLAlchemy Connection, so the tests use an engine on TEST_DB_ADMIN_URL bound to that schema.
"""
from __future__ import annotations

import os

import pytest


@pytest.fixture(scope="session")
def core_schema(schema_factory) -> str:
    return schema_factory()


@pytest.fixture(scope="session")
def core_engine(core_schema):
    from app.db.conn import guard_schema, load_env
    from sqlalchemy import create_engine

    load_env()
    eng = create_engine(
        os.environ["TEST_DB_ADMIN_URL"],
        connect_args={"options": f"-c search_path={guard_schema(core_schema)},public"},
    )
    yield eng
    eng.dispose()


@pytest.fixture()
def admin(core_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(core_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def rf(admin, core_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, core_schema)


@pytest.fixture()
def actor(admin):
    from factories.users import create_user

    return create_user(admin, role="FARM_OWNER")


@pytest.fixture()
def farm(rf):
    return rf.insert("farm_business")


@pytest.fixture()
def sconn(core_engine):
    """A SQLAlchemy connection whose transaction is rolled back after each test (tests that need a commit open
    their own connection from ``core_engine``)."""
    conn = core_engine.connect()
    trans = conn.begin()
    try:
        yield conn
    finally:
        trans.rollback()
        conn.close()
