"""Fixtures of the growth integration tests (WO-401; FR-GROW-01..04).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. Uploaded files go to a
pytest temp folder; images are generated in code. The world (farm A with one member per role plus a second field worker,
farm B, a membership-less owner) is built once per session because every login runs Argon2. Dates are computed when a
test calls (no module-level ``TODAY``, W4 supplement 7).
"""
from __future__ import annotations

import os
import secrets
import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from growth_tcmark import CYCLES, FILES, OBS, ROLES, STAGES, image_bytes


@pytest.fixture(scope="session")
def gr_schema(schema_factory) -> str:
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
def settings(gr_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=gr_schema, jwt_secret_key=secrets.token_urlsafe(48)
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
def admin(gr_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(gr_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, gr_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, gr_schema)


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
    from growth_tcmark import login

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
    fw_b = create_user(admin, role="FIELD_WORKER")
    add_membership(admin, fw_b, farm_b["farm_business_id"], "FIELD_WORKER")
    return {
        "h_fw_b": login(client, fw_b), "farm": farm, "fid": fid, "fid_b": farm_b["farm_business_id"],
        "users": users, "fw2": fw2, "h": {r: login(client, u) for r, u in users.items()},
        "h_fw2": login(client, fw2), "h_b": login(client, owner_b), "h_lonely": login(client, lonely),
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
def stage(rows):
    """stage('HEADING') -> the GROWTH_STAGE code_detail id (text) of ``RICE-STAGE-HEADING``."""

    def _s(suffix: str) -> str:
        r = rows(
            """SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                WHERE c.category_group = 'GROWTH_STAGE' AND d.detail_code = %s""", (f"RICE-STAGE-{suffix}",))
        return str(r[0]["detail_id"])

    return _s


@pytest.fixture(scope="session")
def good(stage):
    """good(cycle, **over) -> the JSON body of a valid POST (a rooting-stage observation with a plant height).
    ``'__omit__'`` removes a key."""

    def _g(cycle: dict, **over) -> dict:
        b: dict = {"crop_cycle_id": cycle["crop_cycle_id"], "growth_stage_detail_id": stage("ROOTING"),
                   "observed_date": "2027-05-10", "plant_height_cm": 75.5}
        b.update(over)
        return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}

    return _g


@pytest.fixture(scope="session")
def post_g(client, world):
    """post_g(body, role='FARM_OWNER', farm_query=None, headers=None) -> response."""

    def _p(body, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(OBS, json=body, params=params,
                           headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture(scope="session")
def patch_g(client, world):
    def _p(obs_id, body, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.patch(f"{OBS}/{obs_id}", json=body, params=params,
                            headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture(scope="session")
def cancel_g(client, world):
    def _p(obs_id, body, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(f"{OBS}/{obs_id}/cancel", json=body, params=params,
                           headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture(scope="session")
def get_g(client, world):
    def _g(path: str = "", params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get(f"{OBS}{path}", params=params,
                          headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def get_stages(client, world):
    def _g(role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get(STAGES, headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def get_summary(client, world):
    def _g(cycle_id: str, role: str = "FARM_OWNER", params: dict | None = None, headers: dict | None = None):
        return client.get(f"{CYCLES}/{cycle_id}/growth-summary", params=params,
                          headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def add_photo(client, world):
    """add_photo(obs_id, role='FARM_OWNER', channel='MOBILE', description='출수 상태', data=None, headers=None,
    file=True, farm_query=None) -> response. ``channel=None`` / ``description=None`` / ``file=False`` leave it out."""

    def _a(obs_id, role: str = "FARM_OWNER", channel: str | None = "MOBILE", description: str | None = "출수 상태",
           data: bytes | None = None, headers: dict | None = None, file: bool = True, farm_query: str | None = None,
           filename: str = "a.jpg", ctype: str = "image/jpeg"):
        form: dict = {}
        if channel is not None:
            form["channel"] = channel
        if description is not None:
            form["description"] = description
        files = {"file": (filename, image_bytes() if data is None else data, ctype)} if file else None
        return client.post(
            f"{OBS}/{obs_id}/photos", data=form, files=files,
            params={"farm_business_id": farm_query} if farm_query else None,
            headers=headers if headers is not None else world["h"][role],
        )

    return _a


@pytest.fixture(scope="session")
def get_file(client, world):
    def _g(file_id, role: str = "FARM_OWNER", headers: dict | None = None):
        # other test folders clear the owner-check registry: put the growth (and pest) checks back before every delivery
        from app.modules.growth.owner_check import register_owner_check
        from app.modules.pest.owner_check import (
            register_owner_check as register_pest_check,
        )

        register_pest_check()  # the table check itself belongs to the pest module (growth hangs on its hook)
        register_owner_check()
        return client.get(f"{FILES}/{file_id}", headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def mk_obs(post_g, good):
    """mk_obs(cycle, role='FARM_OWNER', **over) -> the created observation (JSON) via the API."""

    def _m(cycle: dict, role: str = "FARM_OWNER", **over) -> dict:
        r = post_g(good(cycle, **over), role=role)
        assert r.status_code == 201, r.text
        return r.json()

    return _m


@pytest.fixture(scope="session")
def mk_row(rf, stage, world):
    """mk_row(cycle, stage_code='ROOTING', observed=date(2027,5,10), cancelled=False, creator='FARM_OWNER', **measures)
    -> a growth_observation row inserted directly (read / summary tests)."""
    from factories.wo401_growth import insert_growth_observation

    def _r(cycle: dict, stage_code: str = "ROOTING", observed: date = date(2027, 5, 10), cancelled: bool = False,
           creator: str = "FARM_OWNER", **measures) -> dict:
        return insert_growth_observation(rf, stage, cycle, world["users"][creator]["app_user_id"],
                                         stage_code=stage_code, observed=observed, cancelled=cancelled, **measures)

    return _r


@pytest.fixture(scope="session")
def mk_harvest(rf):
    """mk_harvest(cycle, raw=1000, marketable=None, date='2027-09-30', cancelled=False) -> harvest_log row."""

    def _h(cycle: dict, raw=1000, marketable=None, date="2027-09-30", cancelled=False) -> dict:
        extra = {"cancelled_at": "2027-10-01T00:00:00+00:00", "cancel_reason": "t"} if cancelled else {}
        return rf.insert("harvest_log", crop_cycle_id=cycle["crop_cycle_id"], harvest_date=date, raw_harvest_qty=raw,
                         marketable_qty=marketable, moisture_percent=15, **extra)

    return _h


@pytest.fixture(scope="session")
def mk_quality(rf):
    """mk_quality(cycle, harvest, test_date='2027-10-05', cancelled=False) -> quality_test row."""

    def _q(cycle: dict, harvest: dict, test_date="2027-10-05", cancelled=False) -> dict:
        extra = {"cancelled_at": "2027-10-06T00:00:00+00:00", "cancel_reason": "t"} if cancelled else {}
        return rf.insert("quality_test", crop_cycle_id=cycle["crop_cycle_id"], harvest_log_id=harvest["harvest_log_id"],
                         test_date=test_date, moisture_percent=14, **extra)

    return _q


@pytest.fixture()
def uniq() -> str:
    return "T" + uuid.uuid4().hex[:8].upper()
