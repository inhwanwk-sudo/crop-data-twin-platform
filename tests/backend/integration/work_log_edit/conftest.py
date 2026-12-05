"""Fixtures of the work-log correction tests (WO-209; FR-WORK-06/07/08, FR-COST-02).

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

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def wle_schema(schema_factory) -> str:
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
def settings(wle_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=wle_schema, jwt_secret_key=secrets.token_urlsafe(48)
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
def admin(wle_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(wle_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, wle_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, wle_schema)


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
    from wle_tcmark import login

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
    lonely = create_user(admin, role="FARM_OWNER")  # a FARM_OWNER role code but no membership anywhere
    return {
        "farm": farm, "fid": fid, "farm_b": farm_b, "fid_b": farm_b["farm_business_id"], "users": users, "fw2": fw2,
        "fw_b": fw_b, "h": {r: login(client, u) for r, u in users.items()}, "h_fw2": login(client, fw2),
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
def mk_log(rf, rows):
    """mk_log(cycle, user, log_date=date(2027,5,10), cancelled=False, **over) -> work_log row."""

    def _l(cycle: dict, user: dict, log_date=date(2027, 5, 10), cancelled: bool = False, **over) -> dict:
        vals = {"crop_cycle_id": cycle["crop_cycle_id"], "user_id": user["app_user_id"], "log_date": log_date}
        vals.update(over)
        if isinstance(vals.get("extra_data"), dict):
            import psycopg2.extras

            vals["extra_data"] = psycopg2.extras.Json(vals["extra_data"])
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
def mk_code(rf):
    """mk_code() -> work_code row."""
    return lambda: rf.insert("work_code")


@pytest.fixture(scope="session")
def mk_plan(rf, mk_code):
    """mk_plan(cycle, assignee=None, status='PLANNED', **over) -> work_plan row (assignee is a user dict)."""

    def _p(cycle: dict, assignee=None, status: str = "PLANNED", **over) -> dict:
        vals = {"crop_cycle_id": cycle["crop_cycle_id"], "work_code_id": mk_code()["work_code_id"],
                "planned_date": date(2027, 5, 10), "status": status,
                "assignee_id": None if assignee is None else assignee["app_user_id"]}
        vals.update(over)
        return rf.insert("work_plan", **vals)

    return _p


@pytest.fixture(scope="session")
def eq_ids(rows):
    found = rows(
        """SELECT cd.detail_code, cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id=cd.category_id
            WHERE cc.category_group='EQUIPMENT_TYPE'"""
    )
    return {r["detail_code"]: str(r["detail_id"]) for r in found}


@pytest.fixture(scope="session")
def api(client, world):
    """api(method, path, body=None, role='FARM_OWNER', farm_query=None) -> response."""

    def _a(method: str, path: str, body=None, role: str = "FARM_OWNER", farm_query: str | None = None,
           headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.request(method, path, params=params, json=body, headers=headers if headers is not None else world["h"][role])

    return _a


@pytest.fixture(scope="session")
def close_month(rf, world, rows):
    """close_month(ym) -> reopen callable; locks the month of farm A (MONTHLY_CLOSE)."""

    def _c(ym: str):
        cp = rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                       period_year_month=ym)
        return lambda: rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s",
                            (cp["close_period_id"],))

    return _c
