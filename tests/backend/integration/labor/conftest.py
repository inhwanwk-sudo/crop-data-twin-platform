"""Fixtures of the labor integration tests (WO-207; FR-LABOR-01~07).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. The world (one farm
with a member per role plus a second field worker, a second farm) is built once per session because every login runs
Argon2. Cycles and work logs are inserted with the row factory (the usage API is the unit under test).
"""

from __future__ import annotations

import os
import secrets
from datetime import date

import pytest
from fastapi.testclient import TestClient

ROLES = [
    "FARM_OWNER",
    "FARM_MANAGER",
    "FIELD_WORKER",
    "SALES_MANAGER",
    "ACCOUNT_MANAGER",
    "CONSULTANT",
    "SYS_ADMIN",
]


@pytest.fixture(scope="session")
def lab_schema(schema_factory) -> str:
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
def settings(lab_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"],
        dev_schema=lab_schema,
        jwt_secret_key=secrets.token_urlsafe(48),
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

    return TestClient(
        create_app(settings=settings, engine=engine), raise_server_exceptions=False
    )


@pytest.fixture(scope="session")
def admin(lab_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(lab_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, lab_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, lab_schema)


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
    from factories.memberships import add_membership
    from factories.users import create_user
    from lab_tcmark import login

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
    fw_b = create_user(admin, role="FIELD_WORKER")
    add_membership(admin, fw_b, farm_b["farm_business_id"], "FIELD_WORKER")
    lonely = create_user(
        admin, role="FARM_OWNER"
    )  # a FARM_OWNER role code but no membership anywhere
    return {
        "farm": farm,
        "fid": fid,
        "farm_b": farm_b,
        "fid_b": farm_b["farm_business_id"],
        "users": users,
        "fw2": fw2,
        "fw_b": fw_b,
        "h": {r: login(client, u) for r, u in users.items()},
        "h_fw2": login(client, fw2),
        "h_b": login(client, owner_b),
        "h_lonely": login(client, lonely),
        "owner_b": owner_b,
    }


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    """mk_cycle(farm='A', status='IN_PROGRESS') -> crop_cycle row on a new field of the farm."""

    def _c(farm: str = "A", status: str = "IN_PROGRESS") -> dict:
        fid = world["fid"] if farm == "A" else world["fid_b"]
        field = rf.insert("field", farm_business_id=fid)
        return rf.insert(
            "crop_cycle",
            farm_business_id=fid,
            field_id=field["field_id"],
            status=status,
        )

    return _c


@pytest.fixture(scope="session")
def assign(admin):
    """assign(cycle, user, revoked=False): a field_assignment row (ADR-0108/0168)."""
    from factories.memberships import assign_field

    return lambda cycle, user, revoked=False: assign_field(
        admin, user, cycle["crop_cycle_id"], revoked=revoked
    )


@pytest.fixture(scope="session")
def mk_log(rf, rows):
    """mk_log(cycle, user, log_date=date(2027,5,10), cancelled=False, **over) -> work_log row."""

    def _l(
        cycle: dict,
        user: dict,
        log_date=date(2027, 5, 10),
        cancelled: bool = False,
        **over,
    ) -> dict:
        vals = {
            "crop_cycle_id": cycle["crop_cycle_id"],
            "user_id": user["app_user_id"],
            "log_date": log_date,
        }
        vals.update(over)
        row = rf.insert("work_log", **vals)
        if cancelled:
            rows(
                "UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s",
                (row["work_log_id"],),
            )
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


@pytest.fixture(autouse=True)
def _no_standard_rates_left_over(rows, world):
    """Every test starts with no standard daily rate of farm A (rates are versioned per farm and type, so a rate left
    behind by one test would apply to the next test's work dates). Temporary schema only."""
    rows("DELETE FROM labor_rate_standard WHERE farm_business_id = %s", (world["fid"],))
    yield


@pytest.fixture(scope="session")
def good():
    """good(**over) -> a valid POST body (hired, 2 days, 150,000 a day)."""

    def _g(**over) -> dict:
        b = {
            "labor_type": "HIRED",
            "paid_yn": True,
            "work_days": 2,
            "unit_rate_amount": 150000,
        }
        b.update(over)
        return {k: v for k, v in b.items() if v != "__omit__"}

    return _g


@pytest.fixture(scope="session")
def post_lab(client, world):
    """post_lab(log, body, role='FARM_OWNER', farm_query=None) -> response."""

    def _p(log, b, role: str = "FARM_OWNER", farm_query: str | None = None):
        from lab_tcmark import LOGS

        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(
            f"{LOGS}/{log['work_log_id']}/labor",
            params=params,
            json=b,
            headers=world["h"][role],
        )

    return _p


@pytest.fixture(scope="session")
def patch_lab(client, world):
    """patch_lab(usage_id, body, role='FARM_OWNER', farm_query=None) -> response."""

    def _p(usage_id, b, role: str = "FARM_OWNER", farm_query: str | None = None):
        from lab_tcmark import USAGES

        params = {"farm_business_id": farm_query} if farm_query else None
        return client.patch(
            f"{USAGES}/{usage_id}", params=params, json=b, headers=world["h"][role]
        )

    return _p


@pytest.fixture(scope="session")
def post_rate(client, world):
    """post_rate(body, role='FARM_OWNER', farm_query=None, farm_in_body=True) -> response (farm A unless body says so)."""

    def _p(
        b,
        role: str = "FARM_OWNER",
        farm_query: str | None = None,
        farm_in_body: bool = True,
    ):
        from lab_tcmark import RATES

        body = dict(b)
        if farm_in_body:
            body.setdefault("farm_business_id", str(world["fid"]))
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(RATES, params=params, json=body, headers=world["h"][role])

    return _p


@pytest.fixture(scope="session")
def rate_rows(rows, world):
    """rate_rows(labor_type=None) -> labor_rate_standard rows of farm A, oldest start first."""

    def _r(labor_type: str | None = None) -> list[dict]:
        sql = "SELECT * FROM labor_rate_standard WHERE farm_business_id = %s"
        args: tuple = (world["fid"],)
        if labor_type:
            sql += " AND labor_type = %s"
            args += (labor_type,)
        return rows(sql + " ORDER BY labor_type, effective_start_date", args)

    return _r
