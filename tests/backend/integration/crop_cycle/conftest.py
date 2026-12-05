"""Fixtures of the crop-cycle integration tests (WO-201; FR-CYCLE-01~08).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. The world (one farm
with a member per role, a second farm) is built once per session because every login runs Argon2.
"""
from __future__ import annotations

import os
import secrets
import uuid

import pytest
from fastapi.testclient import TestClient

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def cc_schema(schema_factory) -> str:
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
def settings(cc_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=cc_schema, jwt_secret_key=secrets.token_urlsafe(48)
    )


@pytest.fixture(scope="session")
def engine(settings):
    from app.core.db import build_engine

    eng = build_engine(settings)
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def client(settings, engine) -> TestClient:
    from app.main import create_app

    return TestClient(create_app(settings=settings, engine=engine), raise_server_exceptions=False)


@pytest.fixture(scope="session")
def admin(cc_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(cc_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, cc_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, cc_schema)


@pytest.fixture(scope="session")
def rows(admin):
    import psycopg2.extras

    def _q(sql: str, params: tuple = ()) -> list[dict]:
        cur = admin.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        out = [dict(r) for r in cur.fetchall()] if cur.description else []
        cur.close()
        return out

    return _q


@pytest.fixture(scope="session")
def world(client, admin, rf):
    """Farm A with one member per role (owner = FARM_OWNER), farm B with its owner, and an account-less user."""
    from cycle_tcmark import login
    from factories.memberships import add_membership
    from factories.users import create_user

    owner = create_user(admin, role="FARM_OWNER")
    farm = rf.insert("farm_business", representative_user_id=owner["user_id"])
    fid = farm["farm_business_id"]
    add_membership(admin, owner, fid, "FARM_OWNER")
    users = {"FARM_OWNER": owner}
    for r in ROLES:
        if r != "FARM_OWNER":
            u = create_user(admin, role=r)
            add_membership(admin, u, fid, r)
            users[r] = u
    owner_b = create_user(admin, role="FARM_OWNER")
    farm_b = rf.insert("farm_business", representative_user_id=owner_b["user_id"])
    add_membership(admin, owner_b, farm_b["farm_business_id"], "FARM_OWNER")
    lonely = create_user(admin, role="FARM_OWNER")  # a FARM_OWNER role code but no membership anywhere
    return {
        "farm": farm, "fid": fid, "farm_b": farm_b, "fid_b": farm_b["farm_business_id"], "users": users,
        "h": {r: login(client, u) for r, u in users.items()},
        "h_b": login(client, owner_b), "h_lonely": login(client, lonely), "owner_b": owner_b,
    }


@pytest.fixture(scope="session")
def new_field(client, world):
    """new_field(area=10000, farm='A'|'B') -> field JSON created through the real API (server field code)."""
    from cycle_tcmark import field_body

    def _f(area: int = 10000, farm: str = "A"):
        fid, h = (world["fid"], world["h"]["FARM_OWNER"]) if farm == "A" else (world["fid_b"], world["h_b"])
        r = client.post("/api/v1/fields", params={"farm_business_id": str(fid)}, json=field_body(area_m2=area),
                        headers=h)
        assert r.status_code == 201, r.text
        return r.json()

    return _f


@pytest.fixture(scope="session")
def crop(rows):
    """crop(code) -> crop_master row of the DDL 18 seed (RICE, ONION, GARLIC, SWEETPOTATO, PEPPER)."""
    return lambda code="RICE": rows("SELECT * FROM crop_master WHERE crop_code = %s", (code,))[0]


@pytest.fixture(scope="session")
def new_variety(rf, crop):
    """new_variety(crop_code='RICE') -> crop_variety row with a unique code (so every test owns its id prefix)."""

    def _v(crop_code: str = "RICE", **over):
        code = over.pop("variety_code", "T" + uuid.uuid4().hex[:8].upper())
        return rf.insert("crop_variety", crop_id=crop(crop_code)["crop_id"], variety_code=code, **over)

    return _v


@pytest.fixture(scope="session")
def body():
    """body(field, variety, **over): a valid POST /crop-cycles body (2027, TRANSPLANT_GENERAL)."""

    def _b(field: dict, variety: dict, **over) -> dict:
        b = {"season_year": 2027, "field_id": str(field["field_id"]), "crop_id": str(variety["crop_id"]),
             "variety_id": str(variety["variety_id"]), "cultivation_type": "TRANSPLANT_GENERAL"}
        b.update(over)
        return b

    return _b


@pytest.fixture(scope="session")
def post_cycle(client, world):
    """post_cycle(body, role='FARM_OWNER', farm='A', query=True) -> response."""

    def _p(b: dict, role: str = "FARM_OWNER", farm: str = "A", query: bool = True):
        fid = world["fid"] if farm == "A" else world["fid_b"]
        h = world["h"][role] if farm == "A" else world["h_b"]
        return client.post("/api/v1/crop-cycles", params={"farm_business_id": str(fid)} if query else None, json=b,
                           headers=h)

    return _p


@pytest.fixture(scope="session")
def mk_cycle(new_field, new_variety, body, post_cycle):
    """mk_cycle(field=None, variety=None, **over) -> created cycle JSON (201 asserted)."""

    def _c(field=None, variety=None, role: str = "FARM_OWNER", **over):
        field = field or new_field()
        variety = variety or new_variety()
        r = post_cycle(body(field, variety, **over), role=role)
        assert r.status_code == 201, r.text
        return r.json()

    return _c


@pytest.fixture(scope="session")
def assign_fw(client, world):
    """assign_fw(cycle) -> assignment JSON: the world's FIELD_WORKER gets a current assignment on the cycle."""

    def _a(cycle: dict):
        r = client.post(f"/api/v1/fields/{cycle['field_id']}/assignments",
                        json={"user_id": world["users"]["FIELD_WORKER"]["user_id"],
                              "crop_cycle_id": cycle["crop_cycle_id"]},
                        headers=world["h"]["FARM_OWNER"])
        assert r.status_code == 201, r.text
        return r.json()

    return _a
