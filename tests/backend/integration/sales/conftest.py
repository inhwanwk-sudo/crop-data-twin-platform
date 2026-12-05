"""Fixtures of the sales integration tests (WO-304; FR-SALE-01, 02, 06, 07).

Real PostgreSQL in a throwaway schema ``test_<hex>``; farm_db ``public`` is never touched. The world (one farm with a
member per role plus a second FARM_MANAGER, a second farm, a prep account) is built once per session because every
login runs Argon2. Harvests, confirmed sales and settlements are inserted with the row factory (the sales API under
test is the only writer of the sales rows it checks); no storage lot or inventory row exists unless a test adds one
(NULL-safe, FR-SALE-06).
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
def sale_schema(schema_factory) -> str:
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
def settings(sale_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=sale_schema,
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
def admin(sale_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(sale_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, sale_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, sale_schema)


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
    """Farm A: one member per role + a second FARM_MANAGER; farm B with its owner; a prep account (FR-AUTH-06)."""
    from factories.memberships import add_membership
    from factories.users import create_user
    from sale_tcmark import login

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
    fm2 = create_user(admin, role="FARM_MANAGER")
    add_membership(admin, fm2, fid, "FARM_MANAGER")
    owner_b = create_user(admin, role="FARM_OWNER")
    farm_b = rf.insert("farm_business", representative_user_id=owner_b["user_id"])
    add_membership(admin, owner_b, farm_b["farm_business_id"], "FARM_OWNER")
    lonely = create_user(admin, role="FARM_OWNER")  # a FARM_OWNER role code but no membership anywhere
    prep_owner = create_user(admin, role="FARM_OWNER")
    prep_farm = rf.insert("farm_business", representative_user_id=prep_owner["user_id"],
                          business_type="FARM_STARTUP_PREP")
    add_membership(admin, prep_owner, prep_farm["farm_business_id"], "FARM_OWNER")
    return {
        "farm": farm, "fid": fid, "farm_b": farm_b, "fid_b": farm_b["farm_business_id"], "users": users, "fm2": fm2,
        "h": {r: login(client, u) for r, u in users.items()}, "h_fm2": login(client, fm2),
        "h_b": login(client, owner_b), "h_lonely": login(client, lonely), "owner_b": owner_b,
        "prep_farm": prep_farm, "h_prep": login(client, prep_owner),
    }


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    """mk_cycle(farm='A', status='IN_PROGRESS') -> crop_cycle row on a new field of the farm."""

    def _c(farm: str = "A", status: str = "IN_PROGRESS") -> dict:
        fid = {"A": world["fid"], "B": world["fid_b"], "PREP": world["prep_farm"]["farm_business_id"]}[farm]
        field = rf.insert("field", farm_business_id=fid)
        return rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status=status)

    return _c


@pytest.fixture(scope="session")
def mk_harvest(rf):
    """mk_harvest(cycle, marketable=3800, day=date(2027, 5, 10)) -> a live harvest_log row (no harvest API needed)."""

    def _h(cycle: dict, marketable=3800, day: date = date(2027, 5, 10), **over) -> dict:
        return rf.insert("harvest_log", crop_cycle_id=cycle["crop_cycle_id"], harvest_date=day,
                         raw_harvest_qty=float(marketable) + 200, marketable_qty=marketable, moisture_percent=20,
                         **over)

    return _h


@pytest.fixture(scope="session")
def stocked(mk_cycle, mk_harvest):
    """stocked(marketable=3800, status='IN_PROGRESS', farm='A') -> a cycle with that sellable quantity."""

    def _s(marketable=3800, status: str = "IN_PROGRESS", farm: str = "A") -> dict:
        c = mk_cycle(farm=farm, status=status)
        mk_harvest(c, marketable=marketable)
        return c

    return _s


@pytest.fixture(autouse=True)
def _no_close_periods_left_over(rows, world):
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
    return lambda c: rf.insert("close_period", farm_business_id=world["fid"], close_type="SEASON_CLOSE",
                               crop_cycle_id=c["crop_cycle_id"], is_active=True)


@pytest.fixture(scope="session")
def good():
    """good(cycle, **over) -> a valid POST /sales-logs body (TC-FR-SALE-01-07 example). ``'__omit__'`` removes a key."""

    def _g(cycle: dict, **over) -> dict:
        b = {"crop_cycle_id": cycle["crop_cycle_id"], "buyer_name": "무안농협", "sold_qty": 1000,
             "unit_price_amount": 2500, "sold_at": "2027-11-02", "sales_channel": "AUCTION_MARKET"}
        b.update(over)
        return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}

    return _g


def _key() -> str:
    return "k-" + uuid.uuid4().hex


@pytest.fixture(scope="session")
def post_sale(client, world):
    """post_sale(body, role='FARM_OWNER', key=<fresh>, farm_query=None, headers=None) -> response.
    ``key=None`` sends no Idempotency-Key."""

    def _p(body, role: str = "FARM_OWNER", key: str | None = "", farm_query: str | None = None,
           headers: dict | None = None):
        h = dict(headers if headers is not None else world["h"][role])
        if key == "":
            key = _key()
        if key is not None:
            h["Idempotency-Key"] = key
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post("/api/v1/sales-logs", params=params, json=body, headers=h)

    return _p


@pytest.fixture(scope="session")
def patch_sale(client, world):
    def _p(sid, body, role: str = "FARM_OWNER", key: str | None = "", farm_query: str | None = None,
           headers: dict | None = None):
        h = dict(headers if headers is not None else world["h"][role])
        if key == "":
            key = _key()
        if key is not None:
            h["Idempotency-Key"] = key
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.patch(f"/api/v1/sales-logs/{sid}", params=params, json=body, headers=h)

    return _p


@pytest.fixture(scope="session")
def cancel_sale(client, world):
    def _p(sid, body, role: str = "FARM_OWNER", key: str | None = "", farm_query: str | None = None,
           headers: dict | None = None):
        h = dict(headers if headers is not None else world["h"][role])
        if key == "":
            key = _key()
        if key is not None:
            h["Idempotency-Key"] = key
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(f"/api/v1/sales-logs/{sid}/cancel", params=params, json=body, headers=h)

    return _p


@pytest.fixture(scope="session")
def get_sales(client, world):
    def _g(params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get("/api/v1/sales-logs", params=params,
                          headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def post_order(client, world):
    def _p(body, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post("/api/v1/sales-orders", params=params, json=body,
                           headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture(scope="session")
def mk_sale(post_sale, good):
    """mk_sale(cycle, role='FARM_OWNER', **over) -> the created sales_log (JSON) via the API (a PENDING sale)."""

    def _m(cycle: dict, role: str = "FARM_OWNER", **over) -> dict:
        r = post_sale(good(cycle, **over), role=role)
        assert r.status_code == 201, r.text
        return r.json()

    return _m


@pytest.fixture(scope="session")
def confirm_row(rows, world):
    """confirm_row(sales_log_id) -> mark the sale CONFIRMED directly (the confirm endpoint is WO-305)."""

    def _c(sid: str) -> None:
        rows("UPDATE sales_log SET approval_status = 'CONFIRMED', approved_by = %s, updated_at = now() "
             "WHERE sales_log_id = %s", (world["users"]["FARM_OWNER"]["app_user_id"], sid))

    return _c


@pytest.fixture(scope="session")
def mk_settlement(rf):
    """mk_settlement(sales_log_id, status='CONFIRMED') -> settlement_log row."""
    return lambda sid, status="CONFIRMED": rf.insert("settlement_log", sales_log_id=sid, settlement_amount=1000,
                                                      approval_status=status)
