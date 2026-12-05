"""Fixtures of the subsidy integration tests (WO-302; FR-COST-04, FR-COST-07).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. One farm with a member
per role, a second farm, a prep (FARM_STARTUP_PREP) farm. Cycles are inserted with the row factory; the subsidy API is
the unit under test.
"""
from __future__ import annotations

import os
import secrets
import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def sb_schema(schema_factory) -> str:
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
def settings(sb_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=sb_schema, jwt_secret_key=secrets.token_urlsafe(48)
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
def admin(sb_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(sb_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, sb_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, sb_schema)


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
    from factories.memberships import add_membership
    from factories.users import create_user
    from sub_tcmark import login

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
    prep_owner = create_user(admin, role="FARM_OWNER")
    prep_farm = rf.insert("farm_business", representative_user_id=prep_owner["user_id"],
                          business_type="FARM_STARTUP_PREP")
    add_membership(admin, prep_owner, prep_farm["farm_business_id"], "FARM_OWNER")
    return {
        "farm": farm, "fid": fid, "fid_b": farm_b["farm_business_id"], "users": users,
        "h": {r: login(client, u) for r, u in users.items()}, "h_b": login(client, owner_b),
        "prep_fid": prep_farm["farm_business_id"], "h_prep": login(client, prep_owner),
    }


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    """mk_cycle(farm='A', status='IN_PROGRESS', area=None, ownership=None, start=None, end=None) -> crop_cycle row."""

    def _c(farm: str = "A", status: str = "IN_PROGRESS", area=None, ownership: str | None = None,
           start: date | None = None, end: date | None = None) -> dict:
        fid = {"A": world["fid"], "B": world["fid_b"], "PREP": world["prep_fid"]}[farm]
        over = {"ownership_type": ownership} if ownership else {}
        field = rf.insert("field", farm_business_id=fid, **over)
        cyc: dict = {"farm_business_id": fid, "field_id": field["field_id"], "status": status}
        if area is not None:
            cyc["cultivation_area_m2"] = area
        if start is not None:
            cyc["actual_start_date"] = start
        if end is not None:
            cyc["end_date"] = end
        return rf.insert("crop_cycle", **cyc)

    return _c


@pytest.fixture(scope="session")
def codes(rows):
    out: dict[str, str] = {}
    for r in rows(
        """SELECT cd.detail_code, cd.detail_id FROM code_detail cd
             JOIN code_category cc ON cc.category_id = cd.category_id
            WHERE cc.category_group IN ('COST_CATEGORY', 'EQUIPMENT_TYPE')"""
    ):
        out[r["detail_code"]] = str(r["detail_id"])
    return out


def _keyed(h: dict, key: str | None) -> dict:
    if key is None:
        return h
    return {**h, "Idempotency-Key": uuid.uuid4().hex if key == "auto" else key}


@pytest.fixture(scope="session")
def good(codes):
    """good(cycle, **over) -> a valid POST /cost-logs/subsidies body (operating offset 300,000 on 2027-05-10);
    ``"__omit__"`` drops a key."""

    def _g(cycle: dict, **over) -> dict:
        b = {"crop_cycle_id": cycle["crop_cycle_id"], "subsidy_type_code": "OPERATING_OFFSET",
             "subsidy_name": "2027 친환경 직불", "amount": 300000, "incurred_date": "2027-05-10"}
        b.update(over)
        return {k: v for k, v in b.items() if v != "__omit__"}

    return _g


@pytest.fixture(scope="session")
def post_sub(client, world):
    """post_sub(body, role='FARM_OWNER', farm_query=None, headers=None, key='auto') -> response."""

    def _p(b, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None,
           key: str | None = "auto"):
        from sub_tcmark import SUBSIDIES

        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(SUBSIDIES, params=params, json=b, headers=_keyed(headers or world["h"][role], key))

    return _p


@pytest.fixture(scope="session")
def cancel_cost(client, world):
    def _p(cost_id, b, role: str = "FARM_OWNER", key: str | None = "auto"):
        from sub_tcmark import COSTS

        return client.post(f"{COSTS}/{cost_id}/cancel", json=b, headers=_keyed(world["h"][role], key))

    return _p


@pytest.fixture(scope="session")
def patch_cost(client, world):
    def _p(cost_id, b, role: str = "FARM_OWNER", key: str | None = "auto"):
        from sub_tcmark import COSTS

        return client.patch(f"{COSTS}/{cost_id}", json=b, headers=_keyed(world["h"][role], key))

    return _p


@pytest.fixture(scope="session")
def get_sum(client, world):
    def _g(params: dict, role: str = "FARM_OWNER"):
        from sub_tcmark import SUMMARY

        return client.get(SUMMARY, params=params, headers=world["h"][role])

    return _g
