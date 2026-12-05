"""Fixtures of the quality grade-change integration tests (WO-406; FR-QUAL-04).

Real PostgreSQL in a throwaway schema ``test_<hex>``; farm_db ``public`` is never touched. One world per session (farm A
with one member per role, farm B, a membership-less user, a prep-account farm) because every login runs Argon2. Quality
tests are registered through the quality API of WO-405; sales, cancelled rows and the prep farm use the row factory.
Dates are computed at call time (WO-329 lesson), never as module constants.
"""

from __future__ import annotations

import os
import secrets
import uuid

import pytest
from fastapi.testclient import TestClient
from qc_tcmark import CHANGES, QUALITY_TESTS, login

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def qc_schema(schema_factory) -> str:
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
def settings(qc_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=qc_schema,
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
def admin(qc_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(qc_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, qc_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, qc_schema)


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
    """Farm A (one member per role), farm B (owner), a user without membership, a prep-account farm (owner)."""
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
    lonely = create_user(admin, role="FARM_OWNER")
    prep_owner = create_user(admin, role="FARM_OWNER")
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
    def _c(farm: str = "A", status: str = "IN_PROGRESS") -> dict:
        fid = {"A": world["fid"], "B": world["fid_b"], "PREP": world["prep_farm"]["farm_business_id"]}[farm]
        field = rf.insert("field", farm_business_id=fid)
        return rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status=status)

    return _c


@pytest.fixture(autouse=True)
def _no_close_periods_left_over(rows, world):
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
def buyer_grades(client, world, grades):
    """Two BUYER-system grades created through the Core code API."""
    out = []
    for code in ("QC_BUYER_A", "QC_BUYER_B"):
        r = client.post(
            "/api/v1/code-details",
            json={"category_id": grades["__category__"], "parent_detail_id": grades["BUYER"], "detail_code": code,
                  "detail_name": code},
            headers=world["h"]["FARM_OWNER"],
        )
        assert r.status_code == 201, r.text
        out.append(r.json()["detail_id"])
    return out


@pytest.fixture(scope="session")
def mk_test(client, world, rf, grades):
    """mk_test(cycle=None, test_date='2027-05-10', official='GRADE1', buyer=None) -> (cycle, quality_test dict),
    registered through POST /quality-tests (the harvest row comes from the factory)."""

    def _m(cycle: dict | None = None, test_date: str = "2027-05-10", official: str | None = "GRADE1",
           buyer: str | None = None) -> tuple[dict, dict]:
        if cycle is None:
            fid = world["fid"]
            field = rf.insert("field", farm_business_id=fid)
            cycle = rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status="IN_PROGRESS")
        h = rf.insert("harvest_log", crop_cycle_id=cycle["crop_cycle_id"], harvest_date=test_date,
                      raw_harvest_qty=1000, marketable_qty=900, non_marketable_qty=100, moisture_percent=15)
        body = {"harvest_log_id": str(h["harvest_log_id"]), "crop_cycle_id": cycle["crop_cycle_id"],
                "test_date": test_date, "moisture_percent": 15.0}
        if official:
            body["official_grade_detail_id"] = grades[official]
        if buyer:
            body["buyer_grade_detail_id"] = buyer
        r = client.post(QUALITY_TESTS, json=body, headers=world["h"]["FARM_OWNER"])
        assert r.status_code == 201, r.text
        return cycle, r.json()

    return _m


@pytest.fixture(scope="session")
def request_change(client, world):
    """request_change(test_id, grade_type, new_id, reason='...', role='FARM_MANAGER', headers=None) -> response."""

    def _r(test_id, grade_type, new_id, reason: str | None = "등급 재판정", role: str = "FARM_MANAGER",
           headers: dict | None = None):
        body: dict = {"grade_type": grade_type, "new_grade_detail_id": new_id}
        if reason is not None:
            body["reason"] = reason
        return client.post(f"{QUALITY_TESTS}/{test_id}/grade-changes", json=body,
                           headers=headers if headers is not None else world["h"][role])

    return _r


@pytest.fixture()
def pending(mk_test, request_change, grades):
    """A PENDING OFFICIAL change GRADE1 -> PREMIUM requested by the FARM_MANAGER: (cycle, quality_test, history)."""
    cycle, q = mk_test(official="GRADE1")
    r = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"])
    assert r.status_code == 201, r.text
    return cycle, q, r.json()


def fresh_key() -> str:
    return "k-" + uuid.uuid4().hex


@pytest.fixture(scope="session")
def decide(client, world):
    """decide(history_id, action='approve', role='FARM_OWNER', key=<fresh>, body=None, headers=None, query='').
    ``key=None`` sends no Idempotency-Key header."""

    def _d(hid, action: str = "approve", role: str = "FARM_OWNER", key: str | None = "", body=None,
           headers: dict | None = None, query: str = ""):
        h = dict(headers if headers is not None else world["h"][role])
        if key == "":
            key = fresh_key()
        if key is not None:
            h["Idempotency-Key"] = key
        kw = {} if body is None else {"json": body}
        return client.post(f"{CHANGES}/{hid}/{action}{query}", headers=h, **kw)

    return _d


@pytest.fixture(scope="session")
def get_pending(client, world):
    def _g(query: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get("/api/v1/approvals/pending", params=query or {},
                          headers=headers if headers is not None else world["h"][role])

    return _g
