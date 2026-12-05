"""Fixtures of the material-stock integration tests (WO-206; FR-MATERIAL-03/04/08).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. One farm with a
member per role, a second farm with its owner; cycles and work logs are inserted with the row factory, usage goes
through the real WO-205 API so stock, cost and usage stay consistent.
"""
from __future__ import annotations

import os
import secrets
from datetime import date

import pytest
from fastapi.testclient import TestClient

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def ms_schema(schema_factory) -> str:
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
def settings(ms_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=ms_schema, jwt_secret_key=secrets.token_urlsafe(48)
    )


@pytest.fixture(scope="session")
def engine(settings):
    from app.core.db import build_engine

    eng = build_engine(settings)
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def app(settings, engine):
    from app.main import create_app

    return create_app(settings=settings, engine=engine)


@pytest.fixture(scope="session")
def client(app) -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="session")
def admin(ms_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(ms_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, ms_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, ms_schema)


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


def _farm_world(client, admin, rf):
    from factories.memberships import add_membership
    from factories.users import create_user
    from stk_tcmark import login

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
        "h": {r: login(client, u) for r, u in users.items()}, "h_b": login(client, owner_b),
        "h_lonely": login(client, lonely), "owner_b": owner_b,
    }


@pytest.fixture(scope="session")
def world(client, admin, rf):
    return _farm_world(client, admin, rf)


@pytest.fixture(scope="session")
def _pair(client, admin):
    """One owner and one manager, logged in once (login is rate limited); every test gets its own farm for them."""
    from factories.users import create_user
    from stk_tcmark import login

    owner = create_user(admin, role="FARM_OWNER")
    manager = create_user(admin, role="FARM_MANAGER")
    return {"owner": owner, "manager": manager,
            "h": {"FARM_OWNER": login(client, owner), "FARM_MANAGER": login(client, manager)}}


@pytest.fixture()
def farm(admin, rf, _pair):
    """A fresh farm per test (the shared owner + manager are members) so stock balances never leak between tests."""
    from factories.memberships import add_membership

    row = rf.insert("farm_business", representative_user_id=_pair["owner"]["user_id"])
    fid = row["farm_business_id"]
    add_membership(admin, _pair["owner"], fid, "FARM_OWNER")
    add_membership(admin, _pair["manager"], fid, "FARM_MANAGER")
    return {"fid": fid, "owner": _pair["owner"], "manager": _pair["manager"], "h": _pair["h"]}


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    def _c(farm_id=None, status: str = "IN_PROGRESS") -> dict:
        fid = farm_id or world["fid"]
        field = rf.insert("field", farm_business_id=fid)
        return rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status=status)

    return _c


@pytest.fixture(scope="session")
def mk_log(rf, rows):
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
def stock_body():
    """stock_body(farm_id, **over) -> a valid POST /materials/stock body (a 100 kg purchase)."""

    def _b(farm_id, **over) -> dict:
        b = {"farm_business_id": str(farm_id), "material_type": "FERTILIZER", "material_name": "요소비료 (46%)",
             "txn_type": "PURCHASE", "txn_qty": 100, "unit": "kg", "unit_price_amount": 1000,
             "txn_date": "2027-05-10"}
        b.update(over)
        return b

    return _b


@pytest.fixture(scope="session")
def post_stock(client):
    """post_stock(headers, body, params=None) -> response."""
    from stk_tcmark import STOCK

    return lambda h, body, params=None: client.post(STOCK, json=body, headers=h, params=params)


@pytest.fixture(scope="session")
def get_stock(client):
    from stk_tcmark import STOCK

    return lambda h, params: client.get(STOCK, headers=h, params=params)


@pytest.fixture(scope="session")
def use_material(client, world, mk_cycle, mk_log, rf, admin):
    """use_material(farm, cycle, name, qty, unit, price=None, day=date(2027,5,10)) -> response of the WO-205 API."""
    from stk_tcmark import LOGS

    def _u(farm_h, farm_user, cycle, name, qty, unit="kg", price=1500, day=date(2027, 5, 10),
           material_type="FERTILIZER"):
        log = mk_log(cycle, farm_user, log_date=day)
        body = {"material_type": material_type, "material_name": name, "quantity": qty, "unit": unit,
                "unit_price_type": "ACTUAL"}
        if price is not None:
            body["unit_price_amount"] = price
        return client.post(f"{LOGS}/{log['work_log_id']}/materials", json=body, headers=farm_h)

    return _u
