"""Shared backend test fixtures (WO-001: DB fixtures only).

DB rules (PD-21): farm_db `public` is never read or written by tests. Every test that needs a
database builds a throwaway schema `test_<8 hex>` through TEST_DB_ADMIN_URL, applies the DDL
files with app.db.migrate, and drops the schema (CASCADE) at the end, even on failure.
Connections use search_path=<temp schema>,public so extension functions resolve from public.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    """QA-D-072: release the previous test folder's engines/admin connections (see factories/conn_release.py)."""
    from factories import conn_release

    conn_release.install()
    conn_release.enter(Path(str(item.path)))


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "trace(*ids): FR/TC trace tags (docs/traceability/CONVENTION.md)")


@pytest.fixture(scope="session")
def schema_factory():
    """Create (and always clean up) temporary schemas. `make(upto=None)` returns the schema name."""
    from app.db import migrate
    from app.db.conn import drop_schema

    created: list[str] = []

    def make(upto: int | None = None, build: bool = True) -> str:
        name = migrate.new_schema_name()
        created.append(name)
        migrate.create_schema(name)
        if build:
            migrate.apply_all(name, upto=upto)
        return name

    yield make

    errors = []
    for name in created:
        try:
            drop_schema(name)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name}: {type(e).__name__}")
    assert not errors, f"temporary schema cleanup failed: {errors}"


@pytest.fixture(scope="session")
def db_schema(schema_factory) -> str:
    """Shared read/rollback-only schema built from 001 + 004..019."""
    return schema_factory()


@pytest.fixture()
def db(db_schema):
    """Admin connection with search_path=<db_schema>,public. Rolled back after each test."""
    from app.db.conn import admin_connect

    conn = admin_connect(db_schema)
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()
