"""Fixtures of the stock disposal integration tests (WO-408; FR-STORE-04).

Real PostgreSQL in a throwaway schema ``test_<hex>``; farm_db ``public`` is never touched. One world per session (farm A
with one member per role plus a second field worker, farm B, a membership-less owner, a prep-account farm) because every
login runs Argon2. Harvests, cycles and the prep-farm rows come from the row factory; lots and disposals come from the
API (WO-407 / WO-408). Dates are fixed business dates of the test data or computed at call time, never "today" constants.
"""
from __future__ import annotations

import os
import secrets
import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sd_tcmark import FILES, LOTS, PENDING, ROLES, TXNS, image_bytes, login


@pytest.fixture(scope="session")
def sd_schema(schema_factory) -> str:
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
def settings(sd_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=sd_schema, jwt_secret_key=secrets.token_urlsafe(48)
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
def admin(sd_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(sd_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, sd_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, sd_schema)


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
    fw2 = create_user(admin, role="FIELD_WORKER")
    add_membership(admin, fw2, fid, "FIELD_WORKER")
    owner_b = create_user(admin, role="FARM_OWNER")
    farm_b = rf.insert("farm_business", representative_user_id=owner_b["user_id"])
    add_membership(admin, owner_b, farm_b["farm_business_id"], "FARM_OWNER")
    lonely = create_user(admin, role="FARM_OWNER")  # a FARM_OWNER role code but no membership anywhere
    prep_owner = create_user(admin, role="FARM_OWNER")
    prep_farm = rf.insert("farm_business", representative_user_id=prep_owner["user_id"],
                          business_type="FARM_STARTUP_PREP")
    add_membership(admin, prep_owner, prep_farm["farm_business_id"], "FARM_OWNER")
    return {
        "farm": farm, "fid": fid, "fid_b": farm_b["farm_business_id"], "users": users, "fw2": fw2,
        "prep_fid": prep_farm["farm_business_id"], "prep_owner": prep_owner,
        "h": {r: login(client, u) for r, u in users.items()}, "h_fw2": login(client, fw2),
        "h_b": login(client, owner_b), "h_lonely": login(client, lonely), "h_prep": login(client, prep_owner),
    }


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    """mk_cycle(farm='A', status='IN_PROGRESS') -> crop_cycle row on a new field of the farm."""

    def _c(farm: str = "A", status: str = "IN_PROGRESS") -> dict:
        fid = {"A": world["fid"], "B": world["fid_b"], "PREP": world["prep_fid"]}[farm]
        field = rf.insert("field", farm_business_id=fid)
        return rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status=status)

    return _c


@pytest.fixture(scope="session")
def assign(admin):
    from factories.memberships import assign_field

    return lambda cycle, user, revoked=False: assign_field(admin, user, cycle["crop_cycle_id"], revoked=revoked)


@pytest.fixture(scope="session")
def harvest(rf, world):
    def _h(cycle: dict, qty) -> dict:
        return rf.insert("harvest_log", crop_cycle_id=cycle["crop_cycle_id"], harvest_date=date(2027, 5, 1),
                         raw_harvest_qty=qty, marketable_qty=qty, created_by=world["users"]["FARM_OWNER"]["app_user_id"])

    return _h


@pytest.fixture(scope="session")
def scene(world, mk_cycle, assign, harvest):
    """scene(status='IN_PROGRESS', harvest_qty=10000) -> a cycle the FIELD_WORKER of farm A is assigned to (fw2 is not)."""

    def _s(status: str = "IN_PROGRESS", harvest_qty=10000) -> dict:
        c = mk_cycle(status=status)
        assign(c, world["users"]["FIELD_WORKER"])
        if harvest_qty is not None:
            harvest(c, harvest_qty)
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


def _hdr(world, role, headers):
    return headers if headers is not None else world["h"][role]


@pytest.fixture(scope="session")
def mk_lot(client, world):
    """mk_lot(cycle, qty=1000, **over) -> the lot (JSON) created through POST /storage-lots (WO-407)."""

    def _m(cycle: dict, qty=1000, role: str = "FARM_OWNER", **over) -> dict:
        body = {"crop_cycle_id": cycle["crop_cycle_id"], "lot_code": "L-" + uuid.uuid4().hex[:8], "location": "창고 A",
                "initial_qty": qty, "unit": "kg", "stored_at": "2027-05-10", **over}
        r = client.post(LOTS, json=body, headers=world["h"][role])
        assert r.status_code == 201, r.text
        return r.json()

    return _m


def _files(photos) -> list[tuple[str, tuple[str, bytes, str]]]:
    """``photos`` is a count (distinct tiny JPEGs) or a list of image bytes; 0 sends no file."""
    from sd_tcmark import distinct_image

    items = [distinct_image(i + 1) for i in range(photos)] if isinstance(photos, int) else list(photos)
    return [("evidence_photos", (f"p{i}.jpg", data, "image/jpeg")) for i, data in enumerate(items)]


@pytest.fixture(scope="session")
def good():
    """good(**over) -> the form fields of a valid POST /storage-lots/{id}/disposals. ``'__omit__'`` removes a key."""

    def _g(**over) -> dict:
        b = {"txn_qty": "100", "txn_date": "2027-05-11", "reason": "변질로 폐기", "channel": "MOBILE"}
        b.update(over)
        return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}

    return _g


@pytest.fixture(scope="session")
def post_disposal(client, world, good):
    """post_disposal(lot_id, fields=None, role='FIELD_WORKER', photos=1, headers=None, farm_query=None) -> response."""

    def _p(lot_id, fields: dict | None = None, role: str = "FIELD_WORKER", photos=1, headers: dict | None = None,
           farm_query: str | None = None):
        return client.post(
            f"{LOTS}/{lot_id}/disposals", data=good() if fields is None else fields, files=_files(photos) or None,
            params={"farm_business_id": farm_query} if farm_query else None, headers=_hdr(world, role, headers),
        )

    return _p


@pytest.fixture(scope="session")
def mk_disposal(post_disposal):
    """mk_disposal(lot, qty=100, role='FIELD_WORKER', photos=1, **fields) -> the PENDING disposal (JSON)."""

    def _m(lot: dict, qty=100, role: str = "FIELD_WORKER", photos=1, **fields) -> dict:
        body = {"txn_qty": str(qty), "txn_date": "2027-05-11", "reason": "변질로 폐기", "channel": "MOBILE", **fields}
        r = post_disposal(lot["storage_lot_id"], body, role=role, photos=photos)
        assert r.status_code == 201, r.text
        return r.json()

    return _m


@pytest.fixture(scope="session")
def add_photo(client, world):
    """add_photo(txn_id, role='FARM_OWNER', channel='MOBILE', description='폐기 현장', data=None, headers=None, file=True,
    farm_query=None). ``channel=None`` / ``description=None`` / ``file=False`` leave that field out."""

    def _a(txn_id, role: str = "FARM_OWNER", channel: str | None = "MOBILE", description: str | None = "폐기 현장",
           data: bytes | None = None, headers: dict | None = None, file: bool = True, farm_query: str | None = None,
           filename: str = "a.jpg", ctype: str = "image/jpeg"):
        form: dict = {}
        if channel is not None:
            form["channel"] = channel
        if description is not None:
            form["description"] = description
        files = {"file": (filename, image_bytes() if data is None else data, ctype)} if file else None
        return client.post(
            f"{TXNS}/{txn_id}/evidence-photos", data=form, files=files,
            params={"farm_business_id": farm_query} if farm_query else None, headers=_hdr(world, role, headers),
        )

    return _a


def fresh_key() -> str:
    return "k-" + uuid.uuid4().hex


@pytest.fixture(scope="session")
def decide(client, world):
    """decide(txn_id, action='approve', role='FARM_OWNER', key=<fresh>, body=None, headers=None, query='').
    ``key=None`` sends no Idempotency-Key header."""

    def _d(txn_id, action: str = "approve", role: str = "FARM_OWNER", key: str | None = "", body=None,
           headers: dict | None = None, query: str = ""):
        h = dict(_hdr(world, role, headers))
        if key == "":
            key = fresh_key()
        if key is not None:
            h["Idempotency-Key"] = key
        kw = {} if body is None else {"json": body}
        return client.post(f"{TXNS}/{txn_id}/{action}{query}", headers=h, **kw)

    return _d


@pytest.fixture(scope="session")
def get_pending(client, world):
    def _g(query: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get(PENDING, params=query or {}, headers=_hdr(world, role, headers))

    return _g


@pytest.fixture(scope="session")
def get_txns(client, world):
    def _g(lot_id, params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get(f"{LOTS}/{lot_id}/transactions", params=params, headers=_hdr(world, role, headers))

    return _g


@pytest.fixture(scope="session")
def get_lots(client, world):
    def _g(params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get(LOTS, params=params, headers=_hdr(world, role, headers))

    return _g


@pytest.fixture(scope="session")
def get_file(client, world):
    def _g(file_id, role: str = "FARM_OWNER", headers: dict | None = None):
        # other test folders clear the file owner-check registry: put the disaster check back before every delivery
        from app.modules.disaster.owner_check import register_owner_check
        from app.modules.storage import register_stock_evidence_check

        register_owner_check()
        register_stock_evidence_check()  # the storage tests of WO-407 pop it; idempotent
        return client.get(f"{FILES}/{file_id}", headers=_hdr(world, role, headers))

    return _g


@pytest.fixture(scope="session")
def txn_row(rows):
    def _t(txn_id) -> dict:
        (r,) = rows("SELECT * FROM inventory_txn WHERE inventory_txn_id = %s", (str(txn_id),))
        return r

    return _t


@pytest.fixture(scope="session")
def txn_rows(rows):
    def _t(lot_id) -> list[dict]:
        return rows("SELECT * FROM inventory_txn WHERE storage_lot_id = %s ORDER BY created_at, inventory_txn_id",
                    (str(lot_id),))

    return _t


@pytest.fixture(scope="session")
def photo_rows(rows):
    def _p(txn_id) -> list[dict]:
        return rows("""SELECT * FROM evidence_photo WHERE inventory_txn_id = %s AND cancelled_at IS NULL
                        ORDER BY created_at, evidence_photo_id""", (str(txn_id),))

    return _p


@pytest.fixture(scope="session")
def audits(rows):
    def _a(entity_type: str, entity_id, action: str | None = None) -> list[dict]:
        sql = "SELECT * FROM audit_log WHERE entity_type = %s AND entity_id = %s"
        params: tuple = (entity_type, str(entity_id))
        if action is not None:
            sql += " AND action_type = %s"
            params += (action,)
        return rows(sql + " ORDER BY performed_at", params)

    return _a


@pytest.fixture(scope="session")
def balance(rows):
    """balance(lot_id) -> the stock of a lot computed independently of the service (an oracle)."""

    def _b(lot_id) -> float:
        total = 0.0
        for t in rows("SELECT txn_type, txn_qty, approval_status FROM inventory_txn WHERE storage_lot_id = %s",
                      (str(lot_id),)):
            q, kind = float(t["txn_qty"]), t["txn_type"]
            if kind in ("INBOUND", "ADJUSTMENT", "TRANSFER"):
                total += q
            elif kind in ("OUTBOUND", "LOSS") or kind == "DISPOSAL" and t["approval_status"] == "APPROVED":
                total -= q
        return total

    return _b


@pytest.fixture()
def pending_case(scene, mk_lot, mk_disposal):
    """A lot of 1000 kg with one PENDING disposal of 100 kg requested by the FIELD_WORKER: (cycle, lot, disposal)."""
    cycle = scene()
    lot = mk_lot(cycle, 1000)
    d = mk_disposal(lot, 100)
    return cycle, lot, d


@pytest.fixture(scope="session")
def ctx_of(world):
    """ctx_of(role='FARM_OWNER') -> an AuthzContext for the public service functions (callers authorize before)."""
    from app.core.permissions import AuthzContext

    def _c(role: str = "FARM_OWNER") -> AuthzContext:
        return AuthzContext(
            user_id=uuid.UUID(str(world["users"][role]["app_user_id"])), permission_code="STORAGE_CREATE",
            farm_business_id=uuid.UUID(str(world["fid"])), roles=frozenset({role}), data_scopes=frozenset({"ALL_FARM"}),
            farm_business_ids=frozenset({uuid.UUID(str(world["fid"]))}),
        )

    return _c
