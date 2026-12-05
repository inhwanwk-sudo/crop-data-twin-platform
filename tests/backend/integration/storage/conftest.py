"""Fixtures of the storage integration tests (WO-407; FR-STORE-01, 02, 03).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. The world (farm A with
one member per role plus a second field worker, farm B, a membership-less owner) is built once per session because every
login runs Argon2. Harvest, sales, cost and disposal rows are inserted with the row factory (the modules under test only
read them); lots and stock events come from the API.
"""
from __future__ import annotations

import os
import secrets
import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from storage_tcmark import CYCLES, LOTS, ROLES, login


@pytest.fixture(scope="session")
def st_schema(schema_factory) -> str:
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
def settings(st_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=st_schema, jwt_secret_key=secrets.token_urlsafe(48)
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
def admin(st_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(st_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, st_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, st_schema)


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
    return {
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
def harvest(rf, world):
    """harvest(cycle, qty, cancelled=False) -> a harvest_log row with ``marketable_qty`` = qty."""

    def _h(cycle: dict, qty, cancelled: bool = False) -> dict:
        extra = {"cancelled_at": "2027-06-01T00:00:00+00:00", "cancel_reason": "t"} if cancelled else {}
        return rf.insert("harvest_log", crop_cycle_id=cycle["crop_cycle_id"], harvest_date=date(2027, 5, 1),
                         raw_harvest_qty=qty, marketable_qty=qty, created_by=world["users"]["FARM_OWNER"]["app_user_id"],
                         **extra)

    return _h


@pytest.fixture(scope="session")
def scene(world, mk_cycle, assign, harvest):
    """scene(status='IN_PROGRESS', harvest_qty=10000) -> a cycle the FIELD_WORKER of farm A is assigned to (fw2 is not),
    with one harvest row (``None`` = no harvest at all)."""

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
def good():
    """good(cycle, **over) -> the JSON of a valid POST /storage-lots. ``'__omit__'`` removes a key."""

    def _g(cycle: dict, **over) -> dict:
        b = {"crop_cycle_id": cycle["crop_cycle_id"], "lot_code": "L-" + uuid.uuid4().hex[:8], "location": "창고 A",
             "initial_qty": 100, "unit": "kg", "stored_at": "2027-05-10"}
        b.update(over)
        return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}

    return _g


@pytest.fixture(scope="session")
def post_lot(client, world):
    def _p(body, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None):
        return client.post(LOTS, json=body, params={"farm_business_id": farm_query} if farm_query else None,
                           headers=_hdr(world, role, headers))

    return _p


@pytest.fixture(scope="session")
def patch_lot(client, world):
    def _p(lot_id, body, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.patch(f"{LOTS}/{lot_id}", json=body, headers=_hdr(world, role, headers))

    return _p


@pytest.fixture(scope="session")
def cancel_lot(client, world):
    def _p(lot_id, body, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.post(f"{LOTS}/{lot_id}/cancel", json=body, headers=_hdr(world, role, headers))

    return _p


@pytest.fixture(scope="session")
def get_lots(client, world):
    def _g(params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get(LOTS, params=params, headers=_hdr(world, role, headers))

    return _g


@pytest.fixture(scope="session")
def get_txns(client, world):
    def _g(lot_id, params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get(f"{LOTS}/{lot_id}/transactions", params=params, headers=_hdr(world, role, headers))

    return _g


@pytest.fixture(scope="session")
def post_txn(client, world):
    def _p(lot_id, body, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.post(f"{LOTS}/{lot_id}/transactions", json=body, headers=_hdr(world, role, headers))

    return _p


@pytest.fixture(scope="session")
def post_transfer(client, world):
    def _p(lot_id, body, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.post(f"{LOTS}/{lot_id}/transfers", json=body, headers=_hdr(world, role, headers))

    return _p


@pytest.fixture(scope="session")
def get_loss(client, world):
    def _g(cycle_id: str, role: str = "FARM_OWNER", params: dict | None = None, headers: dict | None = None):
        return client.get(f"{CYCLES}/{cycle_id}/storage-loss", params=params, headers=_hdr(world, role, headers))

    return _g


@pytest.fixture(scope="session")
def get_profit(client, world):
    def _g(cycle_id: str, role: str = "FARM_OWNER", params: dict | None = None, headers: dict | None = None):
        return client.get(f"{CYCLES}/{cycle_id}/profit-summary", params=params, headers=_hdr(world, role, headers))

    return _g


@pytest.fixture(scope="session")
def mk_lot(post_lot, good):
    """mk_lot(cycle, qty=1000, role='FARM_OWNER', **over) -> the created lot (JSON) via the API."""

    def _m(cycle: dict, qty=1000, role: str = "FARM_OWNER", **over) -> dict:
        r = post_lot(good(cycle, initial_qty=qty, **over), role=role)
        assert r.status_code == 201, r.text
        return r.json()

    return _m


@pytest.fixture(scope="session")
def txn_rows(rows):
    def _t(lot_id) -> list[dict]:
        return rows("SELECT * FROM inventory_txn WHERE storage_lot_id = %s ORDER BY created_at, inventory_txn_id",
                    (str(lot_id),))

    return _t


@pytest.fixture(scope="session")
def audits(rows):
    def _a(entity_type: str, entity_id) -> list[dict]:
        return rows("SELECT * FROM audit_log WHERE entity_type = %s AND entity_id = %s ORDER BY performed_at",
                    (entity_type, str(entity_id)))

    return _a


@pytest.fixture(scope="session")
def mk_txn(rf):
    """mk_txn(lot_id, type, qty, approval=None, day=date(2027,5,11), reason='t', related_sales=None) -> a raw
    inventory_txn row (what WO-408/409 write; the quantity convention is the one of the spec)."""

    def _m(lot_id, txn_type: str, qty, approval: str | None = None, day: date = date(2027, 5, 11),
           reason: str = "t", related_sales=None, counterpart=None) -> dict:
        return rf.insert("inventory_txn", storage_lot_id=str(lot_id), txn_type=txn_type, txn_qty=qty, txn_date=day,
                         reason=reason, approval_status=approval, related_sales_log_id=related_sales,
                         counterpart_storage_lot_id=counterpart)

    return _m


@pytest.fixture(scope="session")
def mk_sale(rf, world):
    """mk_sale(cycle, qty, status='CONFIRMED', amount=None) -> a live Core sales_log row."""

    def _m(cycle: dict, qty, status: str = "CONFIRMED", amount=None) -> dict:
        return rf.insert("sales_log", crop_cycle_id=cycle["crop_cycle_id"], sold_qty=qty, unit_price_amount=1000,
                         sales_amount=amount if amount is not None else float(qty) * 1000, sold_at=date(2027, 5, 12),
                         approval_status=status, created_by=world["users"]["FARM_OWNER"]["app_user_id"])

    return _m


@pytest.fixture(scope="session")
def mk_cost(rf):
    """mk_cost(cycle, amount, basis='MANAGEMENT') -> a manual cost_log row (the total cost of the cycle)."""

    def _c(cycle: dict, amount, basis: str = "MANAGEMENT"):
        return rf.insert("cost_log", crop_cycle_id=cycle["crop_cycle_id"], cost_category="ETC", cost_origin="DIRECT",
                         amount=amount, recognition_basis=basis, incurred_date="2027-05-10")

    return _c


@pytest.fixture(scope="session")
def ctx_of(world):
    """ctx_of(role='FARM_OWNER') -> an AuthzContext for the public service functions (callers authorize before)."""
    from app.core.permissions import AuthzContext

    def _c(role: str = "FARM_OWNER") -> AuthzContext:
        return AuthzContext(
            user_id=world["users"][role]["app_user_id"], permission_code="STORAGE_CREATE",
            farm_business_id=world["fid"], roles=frozenset({role}), data_scopes=frozenset({"ALL_FARM"}),
            farm_business_ids=frozenset({world["fid"]}),
        )

    return _c
