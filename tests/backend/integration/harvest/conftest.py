"""Fixtures of the harvest integration tests (WO-303; FR-HARV-01~05).

Real PostgreSQL in a throwaway schema ``test_<hex>``; farm_db ``public`` is never touched. The world (one farm with a
member per role plus a second field worker, a second farm) is built once per session because every login runs Argon2.
Cycles, sales and storage rows are inserted with the row factory (the harvest API is the unit under test).
"""

from __future__ import annotations

import os
import secrets
from datetime import date

import pytest
from fastapi.testclient import TestClient

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def harv_schema(schema_factory) -> str:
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
def settings(harv_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=harv_schema,
                    jwt_secret_key=secrets.token_urlsafe(48))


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
def admin(harv_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(harv_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, harv_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, harv_schema)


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
    """Farm A with one member per role and a second FIELD_WORKER, farm B with its owner."""
    from factories.memberships import add_membership
    from factories.users import create_user
    from harv_tcmark import login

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
    fw2 = create_user(admin, role="FIELD_WORKER")
    add_membership(admin, fw2, fid, "FIELD_WORKER")
    owner_b = create_user(admin, role="FARM_OWNER")
    farm_b = rf.insert("farm_business", representative_user_id=owner_b["user_id"])
    add_membership(admin, owner_b, farm_b["farm_business_id"], "FARM_OWNER")
    lonely = create_user(admin, role="FARM_OWNER")  # a FARM_OWNER role code but no membership anywhere
    return {
        "farm": farm, "fid": fid, "farm_b": farm_b, "fid_b": farm_b["farm_business_id"], "users": users, "fw2": fw2,
        "h": {r: login(client, u) for r, u in users.items()}, "h_fw2": login(client, fw2),
        "h_b": login(client, owner_b), "h_lonely": login(client, lonely), "owner_b": owner_b,
    }


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    """mk_cycle(farm='A', status='IN_PROGRESS') -> crop_cycle row on a new field of the farm."""

    def _c(farm: str = "A", status: str = "IN_PROGRESS") -> dict:
        fid = world["fid"] if farm == "A" else world["fid_b"]
        field = rf.insert("field", farm_business_id=fid)
        return rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status=status)

    return _c


@pytest.fixture(scope="session")
def assign(admin):
    """assign(cycle, user, revoked=False): a field_assignment row (ADR-0108/0168)."""
    from factories.memberships import assign_field

    return lambda cycle, user, revoked=False: assign_field(admin, user, cycle["crop_cycle_id"], revoked=revoked)


@pytest.fixture(scope="session")
def scene(world, mk_cycle, assign):
    """scene(status='IN_PROGRESS') -> a cycle the FIELD_WORKER of farm A is assigned to (fw2 is not)."""

    def _s(status: str = "IN_PROGRESS") -> dict:
        c = mk_cycle(status=status)
        assign(c, world["users"]["FIELD_WORKER"])
        return c

    return _s


@pytest.fixture(autouse=True)
def _no_close_periods_left_over(rows, world):
    """Closings are per farm and month: one test's lock must not reach the next test's dates (temporary schema)."""
    rows("DELETE FROM close_period WHERE farm_business_id = %s", (world["fid"],))
    yield
    rows("DELETE FROM close_period WHERE farm_business_id = %s", (world["fid"],))


@pytest.fixture(scope="session")
def lock_month(rf, world):
    """lock_month('2027-05') -> an active MONTHLY_CLOSE row of farm A."""
    return lambda ym: rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                                period_year_month=ym, is_active=True)


@pytest.fixture(scope="session")
def lock_season(rf, world):
    """lock_season(cycle) -> an active SEASON_CLOSE row of farm A for the cycle."""
    return lambda c: rf.insert("close_period", farm_business_id=world["fid"], close_type="SEASON_CLOSE",
                               crop_cycle_id=c["crop_cycle_id"], is_active=True)


@pytest.fixture(scope="session")
def good():
    """good(cycle, **over) -> a valid POST body (the TC-FR-HARV-01-01 example). ``'__omit__'`` removes a key."""

    def _g(cycle: dict, **over) -> dict:
        b = {"crop_cycle_id": cycle["crop_cycle_id"], "harvest_date": "2027-05-10", "raw_harvest_qty": 100.0,
             "moisture_percent": 20.5}
        b.update(over)
        return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}

    return _g


@pytest.fixture(scope="session")
def post_h(client, world):
    """post_h(body, role='FARM_OWNER', farm_query=None, headers=None) -> response."""

    def _p(body, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post("/api/v1/harvest-logs", params=params, json=body,
                           headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture(scope="session")
def patch_h(client, world):
    """patch_h(harvest_log_id, body, role='FARM_OWNER', farm_query=None, headers=None) -> response."""

    def _p(hid, body, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.patch(f"/api/v1/harvest-logs/{hid}", params=params, json=body,
                            headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture(scope="session")
def cancel_h(client, world):
    """cancel_h(harvest_log_id, body, role='FARM_OWNER', farm_query=None, headers=None) -> response."""

    def _p(hid, body, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(f"/api/v1/harvest-logs/{hid}/cancel", params=params, json=body,
                           headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture(scope="session")
def get_h(client, world):
    """get_h(params=None, role='FARM_OWNER', headers=None) -> response of GET /harvest-logs."""

    def _g(params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get("/api/v1/harvest-logs", params=params,
                          headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def mk_harvest(post_h):
    """mk_harvest(cycle, day='2027-05-10', role='FARM_OWNER', **over) -> the created row (JSON) via the API as ``role``
    (WO-436: a FIELD_WORKER corrects / cancels only the harvests he wrote, ADR-0182 decision 2)."""

    def _m(cycle: dict, day: str = "2027-05-10", role: str = "FARM_OWNER", **over) -> dict:
        body = {"crop_cycle_id": cycle["crop_cycle_id"], "harvest_date": day, "raw_harvest_qty": 5000,
                "dried_qty": 4200, "processed_qty": 4000, "marketable_qty": 3800, "non_marketable_qty": 200,
                "moisture_percent": 21.5}
        body.update(over)
        r = post_h(body, role=role)
        assert r.status_code == 201, r.text
        return r.json()

    return _m


@pytest.fixture(scope="session")
def mk_sale(rf):
    """mk_sale(cycle, qty, status='CONFIRMED') -> sales_log row (the sales API is WO-304; only the table is needed)."""

    def _s(cycle: dict, qty, status: str = "CONFIRMED") -> dict:
        return rf.insert("sales_log", crop_cycle_id=cycle["crop_cycle_id"], sold_qty=qty, unit_price_amount=1000,
                         sales_amount=1000 * float(qty), sold_at=date(2027, 6, 1), approval_status=status)

    return _s
