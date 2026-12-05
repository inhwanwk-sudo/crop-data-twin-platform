"""Fixtures of the cost integration tests (WO-301; FR-COST-01/05/06/08, FR-EQUIP-03).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. The world (one farm
with a member per role plus a second field worker, a second farm) is built once per session because every login runs
Argon2. Cycles and work logs are inserted with the row factory; the usage and cost APIs are the units under test.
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
def cst_schema(schema_factory) -> str:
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
def settings(cst_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=cst_schema, jwt_secret_key=secrets.token_urlsafe(48)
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
def admin(cst_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(cst_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, cst_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, cst_schema)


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
    """Farm A with one member per role and a second FIELD_WORKER, farm B with its owner and a field worker."""
    from cost_tcmark import login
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
    prep_owner = create_user(admin, role="FARM_OWNER")  # owner of a still-unconverted prep account (FR-AUTH-06)
    prep_farm = rf.insert("farm_business", representative_user_id=prep_owner["user_id"],
                          business_type="FARM_STARTUP_PREP")
    add_membership(admin, prep_owner, prep_farm["farm_business_id"], "FARM_OWNER")
    return {
        "farm": farm, "fid": fid, "farm_b": farm_b, "fid_b": farm_b["farm_business_id"], "users": users,
        "h": {r: login(client, u) for r, u in users.items()}, "h_b": login(client, owner_b),
        "h_lonely": login(client, lonely), "owner_b": owner_b, "prep_farm": prep_farm,
        "h_prep": login(client, prep_owner),
    }


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    """mk_cycle(farm='A', status='IN_PROGRESS', ownership=None) -> crop_cycle row on a new field of the farm."""

    def _c(farm: str = "A", status: str = "IN_PROGRESS", ownership: str | None = None) -> dict:
        fid = {"A": world["fid"], "B": world["fid_b"], "PREP": world["prep_farm"]["farm_business_id"]}[farm]
        over = {"ownership_type": ownership} if ownership else {}
        field = rf.insert("field", farm_business_id=fid, **over)
        return rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status=status)

    return _c


@pytest.fixture(scope="session")
def assign(admin):
    from factories.memberships import assign_field

    return lambda cycle, user, revoked=False: assign_field(admin, user, cycle["crop_cycle_id"], revoked=revoked)


@pytest.fixture(scope="session")
def mk_log(rf, rows):
    """mk_log(cycle, user, log_date=date(2027,5,10), cancelled=False, **over) -> work_log row."""

    def _l(cycle: dict, user: dict, log_date=date(2027, 5, 10), cancelled: bool = False, **over) -> dict:
        vals = {"crop_cycle_id": cycle["crop_cycle_id"], "user_id": user["app_user_id"], "log_date": log_date}
        vals.update(over)
        row = rf.insert("work_log", **vals)
        if cancelled:
            rows("UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s",
                 (row["work_log_id"],))
        return row

    return _l


@pytest.fixture(scope="session")
def scene(world, mk_cycle, mk_log, assign):
    """scene(author='FARM_OWNER', **log_over) -> (cycle, work_log); FIELD_WORKER is assigned to the cycle."""

    def _s(author: str = "FARM_OWNER", **over):
        c = mk_cycle()
        assign(c, world["users"]["FIELD_WORKER"])
        return c, mk_log(c, world["users"][author], **over)

    return _s


@pytest.fixture(scope="session")
def codes(rows):
    """codes['ETC'] -> detail_id (str) of a COST_CATEGORY code (classes and details); codes['TRACTOR'] -> an
    EQUIPMENT_TYPE detail. ``LAND_RENT_COST`` is added under ETC when the DDL 18 seed lacks it (RESULT-WO-301: design
    gap, FR-COST-06 names the code but the seed does not carry it)."""
    have = rows(
        """SELECT cd.detail_code FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
            WHERE cc.category_group = 'COST_CATEGORY' AND cd.detail_code = 'LAND_RENT_COST'"""
    )
    if not have:
        rows(
            """INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
               SELECT cd.category_id, cd.detail_id, 'LAND_RENT_COST', '임차료(농지)', 'APPROVED'
                 FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
                WHERE cc.category_group = 'COST_CATEGORY' AND cd.detail_code = 'ETC'"""
        )
    out: dict[str, str] = {}
    for r in rows(
        """SELECT cc.category_group, cd.detail_code, cd.detail_id FROM code_detail cd
             JOIN code_category cc ON cc.category_id = cd.category_id
            WHERE cc.category_group IN ('COST_CATEGORY', 'EQUIPMENT_TYPE')"""
    ):
        out[r["detail_code"]] = str(r["detail_id"])
    return out


@pytest.fixture(scope="session")
def good(codes):
    """good(cycle, **over) -> a valid POST /cost-logs body (other cost 100,000 on 2027-05-10); ``"__omit__"`` drops a
    key."""

    def _g(cycle: dict, **over) -> dict:
        b = {"crop_cycle_id": cycle["crop_cycle_id"], "cost_category": "ETC", "cost_detail_code_id": codes["OTHER_COST"],
             "amount": 100000, "incurred_date": "2027-05-10"}
        b.update(over)
        return {k: v for k, v in b.items() if v != "__omit__"}

    return _g


def _keyed(h: dict, key: str | None) -> dict:
    """Add an Idempotency-Key (API spec 0.5.3 treatment of the money endpoints): fresh by default, ``None`` = none."""
    if key is None:
        return h
    return {**h, "Idempotency-Key": uuid.uuid4().hex if key == "auto" else key}


@pytest.fixture(scope="session")
def post_cost(client, world):
    """post_cost(body, role='FARM_OWNER', farm_query=None, headers=None) -> response."""

    def _p(b, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None,
           key: str | None = "auto"):
        from cost_tcmark import COSTS

        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(COSTS, params=params, json=b, headers=_keyed(headers or world["h"][role], key))

    return _p


@pytest.fixture(scope="session")
def patch_cost(client, world):
    def _p(cost_id, b, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None,
           key: str | None = "auto"):
        from cost_tcmark import COSTS

        params = {"farm_business_id": farm_query} if farm_query else None
        return client.patch(f"{COSTS}/{cost_id}", params=params, json=b, headers=_keyed(headers or world["h"][role], key))

    return _p


@pytest.fixture(scope="session")
def cancel_cost(client, world):
    def _p(cost_id, b, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None,
           key: str | None = "auto"):
        from cost_tcmark import COSTS

        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(f"{COSTS}/{cost_id}/cancel", params=params, json=b, headers=_keyed(headers or world["h"][role], key))

    return _p


@pytest.fixture(scope="session")
def get_costs(client, world):
    """get_costs(params, role='FARM_OWNER', headers=None) -> response of GET /cost-logs."""

    def _g(params: dict, role: str = "FARM_OWNER", headers: dict | None = None,
           key: str | None = "auto"):
        from cost_tcmark import COSTS

        return client.get(COSTS, params=params, headers=headers or world["h"][role])

    return _g


@pytest.fixture(scope="session")
def get_sum(client, world):
    """get_sum(params, role='FARM_OWNER') -> response of GET /cost-logs/summary."""

    def _g(params: dict, role: str = "FARM_OWNER"):
        from cost_tcmark import SUMMARY

        return client.get(SUMMARY, params=params, headers=world["h"][role])

    return _g


@pytest.fixture(scope="session")
def manual(post_cost, good):
    """manual(cycle, **over) -> the created manual cost row (asserts 201)."""

    def _m(cycle: dict, role: str = "FARM_OWNER", **over) -> dict:
        r = post_cost(good(cycle, **over), role=role)
        assert r.status_code == 201, r.text
        return r.json()

    return _m
