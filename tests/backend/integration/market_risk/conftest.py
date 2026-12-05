"""Fixtures of the market-risk integration tests (WO-411; FR-RISK-01, FR-RISK-02, FR-RISK-04).

Real PostgreSQL in a throwaway schema ``test_<hex>``; farm_db ``public`` is never touched. One world per session (every
login costs an Argon2 verification): farm A with one member per role, farm B with its owner and a sales manager, a
SYS_ADMIN without a membership, a FARM_OWNER without any membership and a FARM_OWNER who belongs to both farms. Cycles,
harvests, costs and data sources are inserted with the row factory (the market-risk API is the unit under test); every
date is a fixed business date of a row (``observed_date`` is part of the request, no clock is involved).
"""
from __future__ import annotations

import os
import secrets
import uuid

import pytest
from fastapi.testclient import TestClient

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]
API = "/api/v1"


@pytest.fixture(scope="session")
def mr_schema(schema_factory) -> str:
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
def settings(mr_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=mr_schema,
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
def admin(mr_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(mr_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, mr_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, mr_schema)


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
    from mr_tcmark import login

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
    sm_b = create_user(admin, role="SALES_MANAGER")
    add_membership(admin, sm_b, farm_b["farm_business_id"], "SALES_MANAGER")
    both = create_user(admin, role="FARM_OWNER")  # an owner of both farms
    add_membership(admin, both, fid, "FARM_OWNER")
    add_membership(admin, both, farm_b["farm_business_id"], "FARM_OWNER")
    lonely = create_user(admin, role="FARM_OWNER")  # FARM_OWNER role code, no membership anywhere
    users["SYS_ADMIN"] = create_user(admin, role="SYS_ADMIN")  # platform account: no membership, codes not granted
    h = {r: login(client, u) for r, u in users.items()}
    h["OTHER_FO"] = login(client, owner_b)
    h["OTHER_SM"] = login(client, sm_b)
    h["BOTH_FO"] = login(client, both)
    h["LONELY_FO"] = login(client, lonely)
    return {"farm": farm, "fid": fid, "farm_b": farm_b, "fid_b": farm_b["farm_business_id"], "users": users,
            "h": h, "owner_b": owner_b, "sm_b": sm_b, "both": both, "lonely": lonely}


@pytest.fixture(autouse=True)
def _no_close_periods_left_over(request):
    """Closings are per farm and month: one test's lock must not reach the next test's dates (temporary schema).
    Pure unit tests (no ``world``) never build the database."""
    if "world" not in request.fixturenames and "api" not in request.fixturenames:
        yield
        return
    world = request.getfixturevalue("world")
    rows = request.getfixturevalue("rows")
    ids = (world["fid"], world["fid_b"])
    rows("DELETE FROM close_period WHERE farm_business_id IN (%s, %s)", ids)
    yield
    rows("DELETE FROM close_period WHERE farm_business_id IN (%s, %s)", ids)


@pytest.fixture(scope="session")
def lock_month(rf, world):
    return lambda ym: rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                                period_year_month=ym, is_active=True)


@pytest.fixture(scope="session")
def lock_season(rf, world):
    return lambda c: rf.insert("close_period", farm_business_id=world["fid"], close_type="SEASON_CLOSE",
                               crop_cycle_id=c["crop_cycle_id"], is_active=True)


@pytest.fixture(scope="session")
def mk_crop(rf):
    """mk_crop() -> a new crop_master row (isolates crop-level aggregates from every other test)."""
    return lambda: rf.insert("crop_master")


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    """mk_cycle(farm='A', status='IN_PROGRESS', crop=None) -> crop_cycle row on a new field of the farm."""

    def _c(farm: str = "A", status: str = "IN_PROGRESS", crop: dict | None = None) -> dict:
        fid = world["fid"] if farm == "A" else world["fid_b"]
        field = rf.insert("field", farm_business_id=fid)
        extra = {} if crop is None else {"crop_id": crop["crop_id"]}
        return rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status=status, **extra)

    return _c


@pytest.fixture(scope="session")
def mk_money(rf):
    """mk_money(cycle, cost, marketable) -> (cost_log row, harvest_log row or None): the sources of the unit cost."""

    def _m(cycle: dict, cost, marketable=None):
        c = rf.insert("cost_log", crop_cycle_id=cycle["crop_cycle_id"], cost_category="ETC", cost_origin="DIRECT",
                      amount=cost, recognition_basis="MANAGEMENT", incurred_date="2027-05-10")
        h = None
        if marketable is not None:
            h = rf.insert("harvest_log", crop_cycle_id=cycle["crop_cycle_id"], harvest_date="2027-05-10",
                          raw_harvest_qty=float(marketable) + 200, marketable_qty=marketable, moisture_percent=20)
        return c, h

    return _m


@pytest.fixture(scope="session")
def mk_source(rf):
    """mk_source(status='APPROVED') -> data_source_registry row (the registry API is WO-410)."""

    def _s(status: str = "APPROVED") -> dict:
        return rf.insert("data_source_registry", review_status=status, source_name="시세 출처 " + uuid.uuid4().hex[:6])

    return _s


@pytest.fixture()
def src(mk_source):
    return mk_source("APPROVED")


@pytest.fixture(scope="session")
def good(mk_crop):
    """good(source, crop=None, **over) -> a valid POST /market-risks body. ``'__omit__'`` removes a key."""

    def _g(source: dict, crop: dict | None = None, **over) -> dict:
        crop = crop or mk_crop()
        b = {"crop_id": str(crop["crop_id"]), "observed_date": "2027-05-10", "market_price": 2100,
             "price_source": "수기 입력(시장 조사)", "price_source_id": str(source["source_id"]),
             "internal_cost_per_kg": 1800, "target_price": 2500, "risk_type": "PRICE_DROP", "risk_level": "MEDIUM",
             "note": "도매시장 가격 하락"}
        b.update(over)
        return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}

    return _g


@pytest.fixture(scope="session")
def api(client, world):
    """api(method, path, role='FARM_OWNER', json=None, params=None, headers=None) -> response."""

    def _a(method: str, path: str, role: str = "FARM_OWNER", json=None, params=None, headers=None):
        kw = {} if json is None else {"json": json}
        return client.request(method, API + path, params=params, **kw,
                              headers=headers if headers is not None else world["h"][role])

    return _a


@pytest.fixture(scope="session")
def mk_risk(api, good, mk_source):
    """mk_risk(role='FARM_OWNER', source=None, farm_query=None, **over) -> the created row (JSON)."""

    def _m(role: str = "FARM_OWNER", source: dict | None = None, farm_query: str | None = None, **over) -> dict:
        body = good(source or mk_source(), **over)
        params = {"farm_business_id": farm_query} if farm_query else None
        r = api("POST", "/market-risks", role, json=body, params=params)
        assert r.status_code == 201, r.text
        return r.json()

    return _m


@pytest.fixture(scope="session")
def audits(rows):
    """audits(risk_id, action=None) -> audit_log rows of the record, oldest first."""

    def _a(risk_id, action: str | None = None) -> list[dict]:
        q = "SELECT * FROM audit_log WHERE entity_type = 'market_risk_log' AND entity_id = %s"
        p: tuple = (str(risk_id),)
        if action:
            q += " AND action_type = %s"
            p += (action,)
        return rows(q + " ORDER BY performed_at, audit_log_id", p)

    return _a


@pytest.fixture(scope="session")
def inbox(api):
    """inbox(role, risk_id=None) -> the MARKET_RISK_ALERT rows of one role's inbox (optionally of one record)."""

    def _i(role: str, risk_id=None, headers=None) -> list[dict]:
        r = api("GET", "/me/notifications", role, headers=headers, params={"limit": 200})
        assert r.status_code == 200, r.text
        return [n for n in r.json()["items"]
                if n.get("notification_type") == "MARKET_RISK_ALERT"
                and (risk_id is None or str(n.get("related_entity_id")) == str(risk_id))]

    return _i
