"""Fixtures of the pest integration tests (WO-402; FR-PEST-01, FR-PEST-04).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. Uploaded files go to a
pytest temp folder; images are generated in code. The world (farm A with one member per role plus a second field worker,
farm B, a membership-less owner) is built once per session because every login runs Argon2.
"""
from __future__ import annotations

import os
import secrets

import pytest
from fastapi.testclient import TestClient
from pest_tcmark import LOGS, ROLES, image_bytes


@pytest.fixture(scope="session")
def pest_schema(schema_factory) -> str:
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
def settings(pest_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=pest_schema, jwt_secret_key=secrets.token_urlsafe(48)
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


@pytest.fixture(scope="session")
def admin(pest_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(pest_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, pest_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, pest_schema)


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
    from pest_tcmark import login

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
    sa_global = create_user(admin, role="SYS_ADMIN")  # platform administrator without any farm
    fw_b = create_user(admin, role="FIELD_WORKER")
    add_membership(admin, fw_b, farm_b["farm_business_id"], "FIELD_WORKER")
    return {
        "h_sa": login(client, sa_global), "h_fw_b": login(client, fw_b),
        "farm": farm, "fid": fid, "fid_b": farm_b["farm_business_id"], "users": users, "fw2": fw2,
        "h": {r: login(client, u) for r, u in users.items()}, "h_fw2": login(client, fw2),
        "h_b": login(client, owner_b), "h_lonely": login(client, lonely),
    }


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    """mk_cycle(farm='A', status='IN_PROGRESS') -> crop_cycle row on a new field of the farm."""

    def _c(farm: str = "A", status: str = "IN_PROGRESS") -> dict:
        fid = world["fid"] if farm == "A" else world["fid_b"]
        field = rf.insert("field", farm_business_id=fid)
        row = rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status=status)
        row["field"] = field
        return row

    return _c


@pytest.fixture(scope="session")
def assign(admin):
    from factories.memberships import assign_field

    return lambda cycle, user, revoked=False: assign_field(admin, user, cycle["crop_cycle_id"], revoked=revoked)


@pytest.fixture(scope="session")
def scene(world, mk_cycle, assign):
    """scene() -> a cycle the FIELD_WORKER of farm A is assigned to (fw2 is not)."""

    def _s(status: str = "IN_PROGRESS") -> dict:
        c = mk_cycle(status=status)
        assign(c, world["users"]["FIELD_WORKER"])
        return c

    return _s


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
def code(rows):
    """code('BLAST') -> the PEST_TYPE code_detail id (text); code('DISEASE') is the major class."""

    def _c(detail_code: str) -> str:
        r = rows(
            """SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                WHERE c.category_group = 'PEST_TYPE' AND d.detail_code = %s""", (detail_code,))
        return str(r[0]["detail_id"])

    return _c


@pytest.fixture(scope="session")
def good(code):
    """good(cycle, **over) -> the JSON body of a valid POST. ``'__omit__'`` removes a key."""

    def _g(cycle: dict, **over) -> dict:
        b = {"crop_cycle_id": cycle["crop_cycle_id"], "pest_detail_id": code("BLAST"), "occurred_date": "2027-05-10",
             "severity_level": "MEDIUM", "damaged_area_m2": 500, "action_taken": "약제 살포"}
        b.update(over)
        return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}

    return _g


@pytest.fixture(scope="session")
def post_p(client, world):
    """post_p(body, role='FARM_OWNER', farm_query=None, headers=None) -> response."""

    def _p(body: dict, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(LOGS, json=body, params=params,
                           headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture(scope="session")
def patch_p(client, world):
    def _p(log_id, body, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.patch(f"{LOGS}/{log_id}", json=body, params=params,
                            headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture(scope="session")
def cancel_p(client, world):
    def _p(log_id, body, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(f"{LOGS}/{log_id}/cancel", json=body, params=params,
                           headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture(scope="session")
def get_p(client, world):
    def _g(path: str = "", params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get(f"{LOGS}{path}", params=params,
                          headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def add_photo(client, world):
    """add_photo(log_id, role='FARM_OWNER', channel='MOBILE', description='잎 병반', data=None, headers=None,
    file=True, farm_query=None) -> response. ``channel=None`` / ``description=None`` / ``file=False`` leave it out."""

    def _a(log_id, role: str = "FARM_OWNER", channel: str | None = "MOBILE", description: str | None = "잎 병반",
           data: bytes | None = None, headers: dict | None = None, file: bool = True, farm_query: str | None = None,
           filename: str = "a.jpg", ctype: str = "image/jpeg"):
        form: dict = {}
        if channel is not None:
            form["channel"] = channel
        if description is not None:
            form["description"] = description
        files = {"file": (filename, image_bytes() if data is None else data, ctype)} if file else None
        return client.post(
            f"{LOGS}/{log_id}/photos", data=form, files=files,
            params={"farm_business_id": farm_query} if farm_query else None,
            headers=headers if headers is not None else world["h"][role],
        )

    return _a


@pytest.fixture(scope="session")
def get_file(client, world):
    def _g(file_id, role: str = "FARM_OWNER", headers: dict | None = None):
        # other test folders clear the owner-check registry: put the pest check back before every delivery
        from app.modules.pest.owner_check import register_owner_check

        register_owner_check()
        return client.get(f"/api/v1/files/{file_id}", headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def mk_log(post_p, good):
    """mk_log(cycle, role='FARM_OWNER', **over) -> the created log (JSON) via the API."""

    def _m(cycle: dict, role: str = "FARM_OWNER", **over) -> dict:
        r = post_p(good(cycle, **over), role=role)
        assert r.status_code == 201, r.text
        return r.json()

    return _m
