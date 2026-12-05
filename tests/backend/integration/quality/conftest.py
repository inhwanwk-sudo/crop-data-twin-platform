"""Fixtures of the quality integration tests (WO-405; FR-QUAL-01/02/03/05/06).

Real PostgreSQL in a throwaway schema ``test_<hex>``; farm_db ``public`` is never touched. The world (farm A with one
member per role, a second FARM_OWNER on farm B) is built once per session because every login runs Argon2. Cycles and
harvest rows are inserted with the row factory (the quality API is the unit under test). Dates are computed at call
time (WO-329 lesson), never as module constants.
"""

from __future__ import annotations

import os
import secrets

import pytest
from fastapi.testclient import TestClient

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def q_schema(schema_factory) -> str:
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
def settings(q_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=q_schema,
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
def admin(q_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(q_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, q_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, q_schema)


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
    """Farm A with one member per role, farm B with its owner, and an owner without any membership."""
    from factories.memberships import add_membership
    from factories.users import create_user
    from qual_tcmark import login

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
    lonely = create_user(admin, role="FARM_OWNER")
    return {
        "farm": farm, "fid": fid, "farm_b": farm_b, "fid_b": farm_b["farm_business_id"], "users": users,
        "h": {r: login(client, u) for r, u in users.items()}, "h_b": login(client, owner_b),
        "h_lonely": login(client, lonely), "owner_b": owner_b,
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
def mk_harvest(rf):
    """mk_harvest(cycle, raw=1000, marketable=None, non_marketable=None, date='2027-05-10', cancelled=False)."""

    def _h(cycle: dict, raw=1000, marketable=None, non_marketable=None, date="2027-05-10", cancelled=False) -> dict:
        extra = {}
        if cancelled:
            extra = {"cancelled_at": "2027-06-01T00:00:00+00:00", "cancel_reason": "test"}
        return rf.insert("harvest_log", crop_cycle_id=cycle["crop_cycle_id"], harvest_date=date, raw_harvest_qty=raw,
                         marketable_qty=marketable, non_marketable_qty=non_marketable, moisture_percent=15, **extra)

    return _h


@pytest.fixture(autouse=True)
def _no_close_periods_left_over(rows, world):
    """Closings are per farm and month: one test's lock must not reach the next test's dates (temporary schema)."""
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


@pytest.fixture(scope="session")
def scene(mk_cycle, mk_harvest):
    """scene(**harvest_kw) -> (cycle, harvest) on farm A."""

    def _s(**kw):
        c = mk_cycle()
        return c, mk_harvest(c, **kw)

    return _s


@pytest.fixture(scope="session")
def grades(rows):
    """Detail ids of the QUALITY_GRADE_SYSTEM seed (DDL 18): the two systems and the four official grades."""
    out: dict[str, str] = {}
    for r in rows(
        """SELECT d.detail_id, d.detail_code, d.category_id
             FROM code_detail d JOIN code_category c USING (category_id)
            WHERE c.category_group = 'QUALITY_GRADE_SYSTEM'"""
    ):
        out[r["detail_code"]] = str(r["detail_id"])
        out["__category__"] = str(r["category_id"])
    return out


@pytest.fixture(scope="session")
def buyer_grade(client, world, grades):
    """A BUYER-system grade (a child of the BUYER detail) created through the Core code API, like an operator would."""
    r = client.post(
        "/api/v1/code-details",
        json={"category_id": grades["__category__"], "parent_detail_id": grades["BUYER"], "detail_code": "BUYER_A",
              "detail_name": "거래처 A등급"},
        headers=world["h"]["FARM_OWNER"],
    )
    assert r.status_code == 201, r.text
    return r.json()["detail_id"]


@pytest.fixture(scope="session")
def good():
    """good(cycle, harvest, **over) -> a valid POST body (the TC-FR-QUAL-01-01 example). '__omit__' removes a key."""

    def _g(cycle: dict, harvest: dict, **over) -> dict:
        b = {"harvest_log_id": str(harvest["harvest_log_id"]), "crop_cycle_id": cycle["crop_cycle_id"],
             "test_date": "2027-05-10", "moisture_percent": 20.5, "defect_rate": 3.5, "marketable_rate": 90.0,
             "whole_grain_rate": 85.5}
        b.update(over)
        return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}

    return _g


@pytest.fixture(scope="session")
def post_q(client, world):
    """post_q(body, role='FARM_OWNER', headers=None) -> response."""

    def _p(body, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.post("/api/v1/quality-tests", json=body,
                           headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture(scope="session")
def make_test(post_q, good):
    """make_test(cycle, harvest, **over) -> the created quality_test (201 asserted)."""

    def _m(cycle: dict, harvest: dict, **over) -> dict:
        r = post_q(good(cycle, harvest, **over))
        assert r.status_code == 201, r.text
        return r.json()

    return _m
