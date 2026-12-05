"""Fixtures for the field integration tests (WO-107; FR-FIELD-01~05, FR-AUTH-02).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched.
"""
from __future__ import annotations

import os
import secrets

import pytest
from fastapi.testclient import TestClient

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def fld_schema(schema_factory) -> str:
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
def settings(fld_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=fld_schema, jwt_secret_key=secrets.token_urlsafe(48)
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
def admin(fld_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(fld_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def rf(admin, fld_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, fld_schema)


@pytest.fixture()
def make_user(admin):
    from factories.users import create_user

    return lambda **kw: create_user(admin, **kw)


@pytest.fixture()
def rows(admin):
    import psycopg2.extras

    def _q(sql: str, params: tuple = ()) -> list[dict]:
        cur = admin.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        out = [dict(r) for r in cur.fetchall()] if cur.description else []
        cur.close()
        return out

    return _q


@pytest.fixture()
def make_farm(admin, rf):
    from factories.memberships import add_membership

    def _f(owner: dict, **over):
        farm = rf.insert("farm_business", representative_user_id=owner["user_id"], **over)
        add_membership(admin, owner, farm["farm_business_id"], "FARM_OWNER")
        return farm

    return _f


@pytest.fixture()
def member(admin, make_user):
    from factories.memberships import add_membership

    def _m(role: str, farm_id, **kw):
        u = make_user(role=role)
        u["user_farm_role_id"] = add_membership(admin, u, farm_id, role, **kw)
        return u

    return _m


@pytest.fixture()
def owner(make_user):
    return make_user(role="FARM_OWNER")


@pytest.fixture()
def farm(make_farm, owner):
    return make_farm(owner)


@pytest.fixture()
def farm_b(make_farm, make_user):
    return make_farm(make_user(role="FARM_OWNER"))


@pytest.fixture()
def world(client, member, farm, owner, farm_b, make_user):
    """Farm A with one member per role (owner = FARM_OWNER), farm B owner, and an account-less user. Headers per role."""
    from field_tcmark import login

    fid = farm["farm_business_id"]
    users = {"FARM_OWNER": owner}
    for r in ROLES:
        if r != "FARM_OWNER":
            users[r] = member(r, fid)
    return {
        "farm": farm, "fid": fid, "farm_b": farm_b, "fid_b": farm_b["farm_business_id"], "users": users,
        "h": {r: login(client, u) for r, u in users.items()},
        "h_b": login(client, make_user(role="FARM_OWNER")),  # FARM_OWNER role code but no membership anywhere
    }


@pytest.fixture()
def mk_field(rf):
    """mk_field(farm_id, **over): insert a field row directly (code F0000n style)."""

    def _f(farm_id, owner_login: str, **over):
        base = {"farm_business_id": farm_id, "owner_id": owner_login, "area_m2": 10000, "ownership_type": "OWNED"}
        base.update(over)
        return rf.insert("field", **base)

    return _f


@pytest.fixture()
def mk_cycle(rf):
    def _c(farm_id, field_id, **over):
        return rf.insert("crop_cycle", farm_business_id=farm_id, field_id=field_id, **over)

    return _c
