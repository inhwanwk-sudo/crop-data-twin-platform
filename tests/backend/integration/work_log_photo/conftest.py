"""Fixtures of the work-log photo integration tests (WO-210; FR-WORK-10).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. Uploaded files go to
a pytest temp folder. Images are generated in code. The world mirrors the work-log tests (farm A with one member per
role and a second field worker, farm B), built once per session because every login runs Argon2.
"""
from __future__ import annotations

import os
import secrets
from datetime import date

import pytest
from fastapi.testclient import TestClient

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


@pytest.fixture(scope="session")
def wp_schema(schema_factory) -> str:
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
def settings(wp_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=wp_schema, jwt_secret_key=secrets.token_urlsafe(48)
    )


@pytest.fixture(scope="session")
def engine(settings):
    from app.core.db import build_engine

    eng = build_engine(settings)
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def storage(tmp_path_factory):
    from app.integrations.storage import LocalStorage

    return LocalStorage(tmp_path_factory.mktemp("uploads"))


@pytest.fixture(scope="session")
def app(settings, engine, storage):
    from app.main import create_app

    application = create_app(settings=settings, engine=engine)
    application.state.file_storage = storage
    return application


@pytest.fixture(scope="session")
def client(app) -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def _owner_check_registered(app):
    """The check is registered when the router module is imported (app start). Other test folders clear the registry;
    put it back so every test here sees the real registration (the fail-closed test clears it on purpose)."""
    from app.core import files
    from app.modules.work_log_photo import router

    if "work_log_photo" not in files._checks:
        router.register_owner_check()
    yield
    if "work_log_photo" not in files._checks:
        router.register_owner_check()


@pytest.fixture(scope="session")
def admin(wp_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(wp_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, wp_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, wp_schema)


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
    from photo_tcmark import login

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
        "farm": farm, "fid": fid, "fid_b": farm_b["farm_business_id"], "users": users, "fw2": fw2,
        "h": {r: login(client, u) for r, u in users.items()}, "h_fw2": login(client, fw2),
        "h_b": login(client, owner_b), "h_lonely": login(client, lonely),
    }


@pytest.fixture(scope="session")
def assign(admin):
    from factories.memberships import assign_field

    return lambda cycle, user, revoked=False: assign_field(admin, user, cycle["crop_cycle_id"], revoked=revoked)


@pytest.fixture()
def mk_log(rf, rows, world, assign):
    """mk_log(author_role='FIELD_WORKER', log_date=..., cancelled=False, farm='A', assign_fw2=True) -> work_log row.

    The cycle is new; the FIELD_WORKER (and the second field worker, unless ``assign_fw2`` is False) is assigned."""

    def _l(author_role: str = "FIELD_WORKER", log_date=date(2027, 5, 10), cancelled: bool = False, farm: str = "A",
           assign_fw2: bool = True) -> dict:
        fid = world["fid"] if farm == "A" else world["fid_b"]
        field = rf.insert("field", farm_business_id=fid)
        cycle = rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status="IN_PROGRESS")
        author = world["users"][author_role]
        assign(cycle, world["users"]["FIELD_WORKER"])
        if assign_fw2:
            assign(cycle, world["fw2"])
        row = rf.insert("work_log", crop_cycle_id=cycle["crop_cycle_id"], user_id=author["app_user_id"],
                        log_date=log_date)
        if cancelled:
            rows("UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s",
                 (row["work_log_id"],))
        row["cycle"] = cycle
        return row

    return _l


@pytest.fixture()
def upload(client, world):
    """upload(log_id, role='FARM_OWNER', channel='MOBILE', data=None, description='x', farm_query=None, headers=None,
    file=True) -> response. ``channel=None`` / ``description=None`` / ``file=False`` leave that form field out."""
    from photo_tcmark import API, image_bytes

    def _u(log_id, role: str = "FARM_OWNER", channel: str | None = "MOBILE", data: bytes | None = None,
           description: str | None = "논둑", farm_query: str | None = None, headers=None, filename="a.jpg",
           ctype="image/jpeg", file: bool = True):
        form: dict = {}
        if channel is not None:
            form["channel"] = channel
        if description is not None:
            form["description"] = description
        files = {"file": (filename, image_bytes() if data is None else data, ctype)} if file else None
        return client.post(
            f"{API}/{log_id}/photos", data=form, files=files,
            params={"farm_business_id": farm_query} if farm_query else None,
            headers=headers if headers is not None else world["h"][role],
        )

    return _u


@pytest.fixture()
def mk_photo(rf, storage, world):
    """mk_photo(log, channel='MOBILE', cancelled=False, creator_role=None) -> work_log_photo row with a stored file."""
    from photo_tcmark import image_bytes

    def _p(log: dict, channel: str = "MOBILE", cancelled: bool = False, creator_role: str | None = None) -> dict:
        key = f"2027/05/{secrets.token_hex(8)}.jpg"
        storage.write(key, image_bytes())
        extra: dict = {}
        if creator_role:
            extra["created_by"] = world["users"][creator_role]["app_user_id"]
        if cancelled:
            extra.update(cancelled_at="2027-05-11T00:00:00+00:00", cancel_reason="x")
        return rf.insert("work_log_photo", work_log_id=log["work_log_id"], file_url=key, upload_channel=channel,
                         **extra)

    return _p
