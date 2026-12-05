"""NFR gate fixtures (WO-505; SEC and OPS cases of the release gate, ADR-0155).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never read or written. Secrets are
generated per run (never read from or written to .env, never printed). Every case here carries its TC-ID in the test name.
"""
from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "backend", ROOT / "tests" / "backend", ROOT / "tests" / "qa", ROOT / "tests" / "nfr", ROOT / "tests" / "nfr" / "ops"):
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
    return secrets.token_urlsafe(48)


@pytest.fixture(scope="session")
def offline_settings(jwt_key):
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
def db_settings(qa_schema, jwt_key, tmp_path_factory):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=qa_schema, jwt_secret_key=jwt_key,
        upload_root=str(tmp_path_factory.mktemp("nfr_uploads")),
    )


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


@pytest.fixture(scope="session")
def storage(tmp_path_factory):
    from app.integrations.storage import LocalStorage

    return LocalStorage(tmp_path_factory.mktemp("nfr_storage"))


@pytest.fixture(scope="session")
def nfr_world(db_settings, db_engine, admin_conn, qa_schema, storage):
    """The WO-116/216/316/416 permission-matrix world: one farm with a member per role, real rows of every W1~W4 object."""
    from fastapi.testclient import TestClient
    from test_permission_matrix import World

    from app.main import create_app

    app = create_app(settings=db_settings, engine=db_engine)
    app.state.file_storage = storage
    client = TestClient(app, raise_server_exceptions=False)
    return World(app, client, admin_conn, qa_schema)


_TC_IN_NAME = None


def pytest_collection_modifyitems(config, items):
    """A test named ``test_TC_NFR_19_01_SEC_...`` claims ``TC-NFR-19-01(SEC)``: the id goes into the JUnit properties, which
    ``scripts/trace_check.py`` reads next to the test name (CONVENTION section 2). The id is derived from the name, never typed twice."""
    import re

    pat = re.compile(r"TC_(NFR_[A-Z0-9]+(?:_[A-Z0-9]+)*?_\d\d)_(SEC|OPS|UX|E2E)(?:_|$)")
    for item in items:
        m = pat.search(item.originalname or item.name)
        if m:
            item.user_properties.append(("tc", "TC-" + m.group(1).replace("_", "-") + "-" + m.group(2)))
