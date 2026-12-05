"""Shared fixtures of the sales-confirm and approvals integration tests (WO-305; FR-SALE-04, FR-SALE-05).

Real PostgreSQL in a throwaway schema ``test_<hex>``; farm_db ``public`` is never touched. One world per session
(farm A with a member per role plus a second FARM_MANAGER, farm B, a membership-less user, a prep account), because
every login runs Argon2. Sales are registered through the sales API of WO-304; harvests, settlements and cancelled
rows are inserted with the row factory. Both conftest files import this module.
"""

from __future__ import annotations

import os
import secrets
import uuid
from datetime import date

import pytest
from confirm_tcmark import login
from fastapi.testclient import TestClient

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def conf_schema(schema_factory) -> str:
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
def settings(conf_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=conf_schema,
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
def admin(conf_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(conf_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, conf_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, conf_schema)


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
    lonely = create_user(admin, role="FARM_OWNER")
    prep_owner = create_user(admin, role="FARM_OWNER")
    prep_farm = rf.insert("farm_business", representative_user_id=prep_owner["user_id"],
                          business_type="FARM_STARTUP_PREP")
    add_membership(admin, prep_owner, prep_farm["farm_business_id"], "FARM_OWNER")
    return {
        "farm": farm, "fid": fid, "farm_b": farm_b, "fid_b": farm_b["farm_business_id"], "users": users, "fm2": fm2,
        "h": {r: login(client, u) for r, u in users.items()}, "h_fm2": login(client, fm2),
        "h_b": login(client, owner_b), "h_lonely": login(client, lonely),
        "owner_b": owner_b, "prep_farm": prep_farm, "h_prep": login(client, prep_owner),
    }


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    def _c(farm: str = "A", status: str = "IN_PROGRESS") -> dict:
        fid = {"A": world["fid"], "B": world["fid_b"], "PREP": world["prep_farm"]["farm_business_id"]}[farm]
        field = rf.insert("field", farm_business_id=fid)
        return rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status=status)

    return _c


@pytest.fixture(scope="session")
def stocked(mk_cycle, rf):
    """stocked(marketable=100000, status='IN_PROGRESS', farm='A') -> a cycle with a live harvest of that quantity."""

    def _s(marketable=100000, status: str = "IN_PROGRESS", farm: str = "A") -> dict:
        c = mk_cycle(farm=farm, status=status)
        rf.insert("harvest_log", crop_cycle_id=c["crop_cycle_id"], harvest_date=date(2027, 5, 10),
                  raw_harvest_qty=float(marketable) + 200, marketable_qty=marketable, moisture_percent=20)
        return c

    return _s


@pytest.fixture(autouse=True)
def no_close_periods_left_over(rows, world):
    rows("DELETE FROM close_period WHERE farm_business_id = %s", (world["fid"],))
    yield
    rows("DELETE FROM close_period WHERE farm_business_id = %s", (world["fid"],))


@pytest.fixture(scope="session")
def lock_month(rf, world):
    return lambda ym: rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                                period_year_month=ym, is_active=True)


@pytest.fixture(scope="session")
def lock_season(rf, world):
    return lambda c: rf.insert("close_period", farm_business_id=world["fid"], close_type="SEASON_CLOSE",
                               crop_cycle_id=c["crop_cycle_id"], is_active=True)


def _key() -> str:
    return "k-" + uuid.uuid4().hex


@pytest.fixture(scope="session")
def mk_sale(client, world):
    """mk_sale(cycle, role='FARM_OWNER', **over) -> a PENDING sale registered through POST /sales-logs (JSON)."""
    counter = iter(range(1, 10**9))

    def _m(cycle: dict, role: str = "FARM_OWNER", **over) -> dict:
        body = {"crop_cycle_id": cycle["crop_cycle_id"], "buyer_name": f"구매처{next(counter)}", "sold_qty": 100,
                "unit_price_amount": 2500, "sold_at": "2027-11-02", "sales_channel": "AUCTION_MARKET"}
        body.update(over)
        h = dict(world["h"][role])
        h["Idempotency-Key"] = _key()
        r = client.post("/api/v1/sales-logs", json=body, headers=h)
        assert r.status_code == 201, r.text
        return r.json()

    return _m


@pytest.fixture(scope="session")
def confirm(client, world):
    """confirm(sid, role='FARM_OWNER', key=<fresh>, body=None, farm_query=None, headers=None) -> response.
    ``key=None`` sends no Idempotency-Key."""

    def _c(sid, role: str = "FARM_OWNER", key: str | None = "", body=None, farm_query: str | None = None,
           headers: dict | None = None):
        h = dict(headers if headers is not None else world["h"][role])
        if key == "":
            key = _key()
        if key is not None:
            h["Idempotency-Key"] = key
        params = {"farm_business_id": farm_query} if farm_query else None
        kw = {} if body is None else {"json": body}
        return client.post(f"/api/v1/sales-logs/{sid}/confirm", params=params, headers=h, **kw)

    return _c


@pytest.fixture(scope="session")
def cancel_sale(client, world):
    def _c(sid, reason: str = "취소", role: str = "FARM_OWNER"):
        h = dict(world["h"][role])
        h["Idempotency-Key"] = _key()
        return client.post(f"/api/v1/sales-logs/{sid}/cancel", json={"reason": reason}, headers=h)

    return _c


@pytest.fixture(scope="session")
def get_pending(client, world):
    def _g(params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get("/api/v1/approvals/pending", params=params,
                          headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def get_channels(client, world):
    def _g(params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get("/api/v1/sales-logs/channel-summary", params=params,
                          headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def mk_settlement(rf):
    """mk_settlement(sales_log_id, status='CONFIRMED', commission=0, transport=0, other=0)."""

    def _s(sid, status="CONFIRMED", commission=0, transport=0, other=0, amount=1000):
        return rf.insert("settlement_log", sales_log_id=sid, settlement_amount=amount, approval_status=status,
                         commission_amount=commission, transport_cost_amount=transport,
                         other_deduction_amount=other)

    return _s
