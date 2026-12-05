"""Fixtures of the notification integration tests (WO-211; FR-PLAN-06).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. The world is built
once per session (every login runs Argon2). No push service is ever called: the dispatcher gets a stub sender.
"""
from __future__ import annotations

import os
import secrets
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def nt_schema(schema_factory) -> str:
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
def settings(nt_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=nt_schema, jwt_secret_key=secrets.token_urlsafe(48)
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
def admin(nt_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(nt_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, nt_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, nt_schema)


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
    """Farm A with one member per role plus a second FIELD_WORKER, farm B with its owner and a field worker."""
    from factories.memberships import add_membership
    from factories.users import create_user
    from notif_tcmark import login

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
    lonely = create_user(admin, role="FARM_OWNER")  # a role code but no membership anywhere
    return {
        "farm": farm, "fid": fid, "fid_b": farm_b["farm_business_id"], "users": users, "fw2": fw2, "fw_b": fw_b,
        "owner_b": owner_b, "lonely": lonely,
        "h": {r: login(client, u) for r, u in users.items()}, "h_fw2": login(client, fw2),
        "h_b": login(client, owner_b), "h_fw_b": login(client, fw_b), "h_lonely": login(client, lonely),
    }


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    def _c(farm: str = "A") -> dict:
        fid = world["fid"] if farm == "A" else world["fid_b"]
        field = rf.insert("field", farm_business_id=fid)
        return rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status="PLANNED")

    return _c


@pytest.fixture(scope="session")
def mk_code(rf):
    return lambda: rf.insert("work_code")


@pytest.fixture(scope="session")
def assign(admin):
    from factories.memberships import assign_field

    return lambda cycle, user: assign_field(admin, user, cycle["crop_cycle_id"])


@pytest.fixture(scope="session")
def mk_plan(rf, mk_cycle, mk_code):
    """mk_plan(cycle=None, assignee=None, status='PLANNED', days_ago=1, **over) -> work_plan row."""

    def _p(cycle=None, assignee=None, status: str = "PLANNED", days_ago: int | None = 1, **over) -> dict:
        from notif_tcmark import today_seoul

        cycle = cycle or mk_cycle()
        planned = today_seoul() - timedelta(days=days_ago) if days_ago is not None else date(2099, 1, 1)
        vals = {"crop_cycle_id": cycle["crop_cycle_id"], "work_code_id": mk_code()["work_code_id"],
                "planned_date": planned, "target_quantity": 100, "expected_cost_amount": 123456,
                "status": status, "assignee_id": None if assignee is None else assignee["app_user_id"]}
        vals.update(over)
        return rf.insert("work_plan", **vals)

    return _p


@pytest.fixture(scope="session")
def mk_log(rf, rows):
    def _l(plan: dict, user: dict, cancelled: bool = False) -> dict:
        row = rf.insert("work_log", crop_cycle_id=plan["crop_cycle_id"], work_plan_id=plan["work_plan_id"],
                        user_id=user["app_user_id"], log_date=plan["planned_date"])
        if cancelled:
            rows("UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s",
                 (row["work_log_id"],))
        return row

    return _l


@pytest.fixture(scope="session")
def mk_notification(rf):
    """mk_notification(user, message='...', **over) -> notification_log row for the user (a user dict)."""

    def _n(user: dict, message: str = "테스트 알림", **over) -> dict:
        vals = {"recipient_user_id": user["app_user_id"], "trigger_domain": "DOM-04",
                "notification_type": "WORK_PLAN_OVERDUE", "message": message, "channel": "PUSH",
                "delivery_status": "PENDING"}
        vals.update(over)
        return rf.insert("notification_log", **vals)

    return _n


@pytest.fixture(scope="session")
def mk_sub(rf):
    """mk_sub(user, active=True, **over) -> push_subscription row (endpoint and keys are made-up test values)."""

    def _s(user: dict, active: bool = True, **over) -> dict:
        vals = {"user_id": user["app_user_id"], "endpoint": f"https://push.example.test/send/{uuid.uuid4().hex}",
                "p256dh_key": "BTESTKEY" + uuid.uuid4().hex, "auth_key": "AUTH" + uuid.uuid4().hex[:12],
                "is_active": active}
        vals.update(over)
        return rf.insert("push_subscription", **vals)

    return _s
