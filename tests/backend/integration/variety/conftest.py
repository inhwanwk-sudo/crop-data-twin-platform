"""Fixtures for the variety integration tests (WO-102; FR-MASTER-02/03/04/09).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. The seed (DDL 18:
12 categories, 106 details, 5 crops, 28 work codes) must stay countable, so every row a test creates is removed in
teardown (``track``), together with its audit rows.
"""
from __future__ import annotations

import os
import secrets
import uuid

import pytest
from fastapi.testclient import TestClient

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def var_schema(schema_factory) -> str:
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
def settings(var_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=var_schema, jwt_secret_key=secrets.token_urlsafe(48)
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
def admin(var_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(var_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def rf(admin, var_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, var_schema)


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


@pytest.fixture(scope="module")
def hdr(settings, engine, var_schema):
    """hdr[role] -> auth headers (built once per module: every login costs an Argon2 verification).

    Role members belong to one farm; SYS_ADMIN has NO farm (global resource); OTHER_FARM_FW is a FIELD_WORKER of
    another farm; NO_MEMBERSHIP_FO is a FARM_OWNER account without any membership.
    """
    from app.db.conn import admin_connect
    from app.main import create_app
    from factories.db_rows import RowFactory
    from factories.memberships import add_membership, create_farm
    from factories.users import create_user
    from var_tcmark import login

    conn = admin_connect(var_schema)
    conn.autocommit = True
    rf = RowFactory(conn, var_schema)
    farm = create_farm(rf)["farm_business_id"]
    other = create_farm(rf)["farm_business_id"]

    def member(role, farm_id):
        u = create_user(conn, role=role)
        add_membership(conn, u, farm_id, role)
        return u

    client = TestClient(create_app(settings=settings, engine=engine), raise_server_exceptions=False)
    out = {r: login(client, member(r, farm)) for r in ROLES if r != "SYS_ADMIN"}
    out["SYS_ADMIN"] = login(client, create_user(conn, role="SYS_ADMIN"))
    out["OTHER_FARM_FW"] = login(client, member("FIELD_WORKER", other))
    out["NO_MEMBERSHIP_FO"] = login(client, create_user(conn, role="FARM_OWNER"))
    conn.close()
    return out


@pytest.fixture()
def track(admin):
    """track(table, pk_column, id): remove the row (and audit rows) in reverse order after the test."""
    made: list[tuple[str, str, str]] = []

    def _t(table: str, pk: str, value) -> None:
        made.append((table, pk, str(value)))

    yield _t
    cur = admin.cursor()
    for table, pk, value in reversed(made):
        if table != "crop_cycle":  # string-keyed table: no audit rows by UUID
            cur.execute("DELETE FROM audit_log WHERE entity_id = %s", (value,))
        cur.execute(f'DELETE FROM "{table}" WHERE "{pk}" = %s', (value,))
    cur.close()


@pytest.fixture()
def uniq() -> str:
    return "T" + uuid.uuid4().hex[:8].upper()
