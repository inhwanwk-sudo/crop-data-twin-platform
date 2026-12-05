"""Fixtures of the lot-allocation sales tests (WO-409; FR-SALE-03, FR-SALE-08).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. The world (farm A with
one member per role plus a second FARM_MANAGER, farm B, a prep account, a membership-less owner) is built once per
session because every login runs Argon2. Harvests and lots (with their INBOUND event, as the lot registration writes
it) are inserted with the row factory; the sales API under test writes the sales, allocations and stock events.
"""
from __future__ import annotations

import os
import secrets
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sl_tcmark import ROLES, SALES, fresh_key, login


@pytest.fixture(scope="session")
def sl_schema(schema_factory) -> str:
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
def settings(sl_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=sl_schema,
                    jwt_secret_key=secrets.token_urlsafe(48))


@pytest.fixture(scope="session")
def engine(settings):
    from app.core.db import build_engine

    eng = build_engine(settings)
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def app(settings, engine):
    from app.main import create_app

    return create_app(settings=settings, engine=engine)


@pytest.fixture(scope="session")
def client(app) -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="session")
def admin(sl_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(sl_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, sl_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, sl_schema)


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
    fm2 = create_user(admin, role="FARM_MANAGER")
    add_membership(admin, fm2, fid, "FARM_MANAGER")
    owner_b = create_user(admin, role="FARM_OWNER")
    farm_b = rf.insert("farm_business", representative_user_id=owner_b["user_id"])
    add_membership(admin, owner_b, farm_b["farm_business_id"], "FARM_OWNER")
    lonely = create_user(admin, role="FARM_OWNER")  # a FARM_OWNER role code but no membership anywhere
    prep_owner = create_user(admin, role="FARM_OWNER")
    prep_farm = rf.insert("farm_business", representative_user_id=prep_owner["user_id"],
                          business_type="FARM_STARTUP_PREP")
    add_membership(admin, prep_owner, prep_farm["farm_business_id"], "FARM_OWNER")
    return {
        "farm": farm, "fid": fid, "fid_b": farm_b["farm_business_id"], "users": users, "fm2": fm2,
        "h": {r: login(client, u) for r, u in users.items()}, "h_fm2": login(client, fm2),
        "h_b": login(client, owner_b), "h_lonely": login(client, lonely), "owner_b": owner_b,
        "prep_farm": prep_farm, "h_prep": login(client, prep_owner),
    }


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    """mk_cycle(farm='A', status='IN_PROGRESS') -> crop_cycle row on a new field of the farm."""

    def _c(farm: str = "A", status: str = "IN_PROGRESS") -> dict:
        fid = {"A": world["fid"], "B": world["fid_b"], "PREP": world["prep_farm"]["farm_business_id"]}[farm]
        field = rf.insert("field", farm_business_id=fid)
        return rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status=status)

    return _c


@pytest.fixture(scope="session")
def mk_lot(rf, world):
    """mk_lot(cycle, qty, stored_at=date(2027,10,1), code=None, cancelled=False, **over) -> a storage_lot row with its
    INBOUND event of the same quantity (what ``POST /storage-lots`` writes)."""
    counter = iter(range(1, 10**6))

    def _l(cycle: dict, qty, stored_at: date | str | None = date(2027, 10, 1), code: str | None = None,
           cancelled: bool = False, **over) -> dict:
        extra = {"cancelled_at": "2027-10-20T00:00:00+00:00", "cancel_reason": "t"} if cancelled else {}
        lot = rf.insert("storage_lot", crop_cycle_id=cycle["crop_cycle_id"], initial_qty=qty, unit="kg",
                        stored_at=stored_at, lot_code=code or f"L{next(counter):05d}",
                        created_by=world["users"]["FARM_OWNER"]["app_user_id"], **extra, **over)
        rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="INBOUND", txn_qty=qty,
                  txn_date=stored_at or date(2027, 10, 1))
        return lot

    return _l


@pytest.fixture(scope="session")
def mk_harvest(rf, world):
    def _h(cycle: dict, qty=10000) -> dict:
        return rf.insert("harvest_log", crop_cycle_id=cycle["crop_cycle_id"], harvest_date=date(2027, 5, 10),
                         raw_harvest_qty=float(qty) + 200, marketable_qty=qty, moisture_percent=20,
                         created_by=world["users"]["FARM_OWNER"]["app_user_id"])

    return _h


@pytest.fixture(scope="session")
def lot_scene(mk_cycle, mk_lot, mk_harvest):
    """lot_scene(lots=((600, '2027-10-01'), (500, '2027-10-05')), status='IN_PROGRESS', farm='A') -> (cycle, [lot rows])
    a cycle with a harvest of 10000 and the given live lots (INBOUND events written)."""

    def _s(lots=((600, "2027-10-01"), (500, "2027-10-05")), status: str = "IN_PROGRESS", farm: str = "A"):
        c = mk_cycle(farm=farm, status=status)
        mk_harvest(c)
        return c, [mk_lot(c, q, d) for q, d in lots]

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


def _with_key(h: dict, key: str | None) -> dict:
    h = dict(h)
    if key == "":
        key = fresh_key()
    if key is not None:
        h["Idempotency-Key"] = key
    return h


@pytest.fixture(scope="session")
def good():
    """good(cycle, allocs=None, **over) -> a valid POST /sales-logs body; ``allocs`` = [(lot_row, qty), ...] (sold_qty is
    their sum unless given). ``'__omit__'`` removes a key."""

    def _g(cycle: dict, allocs=None, **over) -> dict:
        b = {"crop_cycle_id": cycle["crop_cycle_id"], "buyer_name": "무안농협", "sold_qty": 1000,
             "unit_price_amount": 2500, "sold_at": "2027-11-02", "sales_channel": "AUCTION_MARKET"}
        if allocs is not None:
            b["allocations"] = [{"storage_lot_id": str(lot["storage_lot_id"]), "allocated_qty": q} for lot, q in allocs]
            b["sold_qty"] = sum(q for _, q in allocs)
        b.update(over)
        return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}

    return _g


@pytest.fixture(scope="session")
def post_sale(client, world):
    """post_sale(body, role='FARM_OWNER', key=<fresh>, farm_query=None, headers=None); ``key=None`` sends no key."""

    def _p(body, role: str = "FARM_OWNER", key: str | None = "", farm_query: str | None = None,
           headers: dict | None = None):
        params = {"farm_business_id": farm_query} if farm_query else None
        return client.post(SALES, params=params, json=body, headers=_with_key(_hdr(world, role, headers), key))

    return _p


@pytest.fixture(scope="session")
def patch_sale(client, world):
    def _p(sid, body, role: str = "FARM_OWNER", key: str | None = "", headers: dict | None = None):
        return client.patch(f"{SALES}/{sid}", json=body, headers=_with_key(_hdr(world, role, headers), key))

    return _p


@pytest.fixture(scope="session")
def cancel_sale(client, world):
    def _p(sid, body, role: str = "FARM_OWNER", key: str | None = "", headers: dict | None = None):
        return client.post(f"{SALES}/{sid}/cancel", json=body, headers=_with_key(_hdr(world, role, headers), key))

    return _p


@pytest.fixture(scope="session")
def get_allocs(client, world):
    def _g(sid, role: str = "FARM_OWNER", params: dict | None = None, headers: dict | None = None):
        return client.get(f"{SALES}/{sid}/allocations", params=params, headers=_hdr(world, role, headers))

    return _g


@pytest.fixture(scope="session")
def get_suggest(client, world):
    def _g(params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.get(f"{SALES}/allocation-suggestion", params=params, headers=_hdr(world, role, headers))

    return _g


@pytest.fixture(scope="session")
def mk_sale(post_sale, good):
    """mk_sale(cycle, allocs, role='FARM_OWNER', **over) -> the created lot-mode sale (JSON) via the API."""

    def _m(cycle: dict, allocs, role: str = "FARM_OWNER", **over) -> dict:
        r = post_sale(good(cycle, allocs, **over), role=role)
        assert r.status_code == 201, r.text
        return r.json()

    return _m


@pytest.fixture(scope="session")
def balance(rows):
    """balance(lot) -> the stock of a lot recomputed independently from its events (the oracle of these tests)."""
    from decimal import Decimal

    def _b(lot) -> Decimal:
        lid = str(lot["storage_lot_id"] if isinstance(lot, dict) else lot)
        total = Decimal(0)
        for t in rows("SELECT txn_type, txn_qty, approval_status FROM inventory_txn WHERE storage_lot_id = %s", (lid,)):
            q = Decimal(t["txn_qty"])
            if t["txn_type"] in ("INBOUND", "ADJUSTMENT", "TRANSFER"):
                total += q
            elif t["txn_type"] in ("OUTBOUND", "LOSS") or t["txn_type"] == "DISPOSAL" and t["approval_status"] == "APPROVED":
                total -= q
        return total

    return _b


@pytest.fixture(scope="session")
def txns_of(rows):
    """txns_of(sales_log_id) -> the inventory events linked to the sale, oldest first."""
    return lambda sid: rows(
        "SELECT * FROM inventory_txn WHERE related_sales_log_id = %s ORDER BY created_at, inventory_txn_id", (str(sid),))


@pytest.fixture(scope="session")
def alloc_rows(rows):
    return lambda sid: rows(
        "SELECT * FROM sales_lot_allocation WHERE sales_log_id = %s ORDER BY created_at, allocation_id", (str(sid),))


@pytest.fixture(scope="session")
def counts(rows):
    """counts(cycle) -> (sales_log rows, allocation rows, inventory events of the cycle's lots except INBOUND)."""

    def _c(cycle: dict):
        cid = cycle["crop_cycle_id"]
        s = rows("SELECT count(*) AS n FROM sales_log WHERE crop_cycle_id=%s", (cid,))[0]["n"]
        a = rows("""SELECT count(*) AS n FROM sales_lot_allocation a JOIN sales_log s USING (sales_log_id)
                     WHERE s.crop_cycle_id=%s""", (cid,))[0]["n"]
        t = rows("""SELECT count(*) AS n FROM inventory_txn t JOIN storage_lot l USING (storage_lot_id)
                     WHERE l.crop_cycle_id=%s AND t.txn_type <> 'INBOUND'""", (cid,))[0]["n"]
        return s, a, t

    return _c


@pytest.fixture(scope="session")
def audits(rows):
    return lambda entity_type, entity_id: rows(
        "SELECT * FROM audit_log WHERE entity_type = %s AND entity_id = %s ORDER BY performed_at",
        (entity_type, str(entity_id)))


@pytest.fixture()
def no_lot_hook(app):
    """Remove the lot-mode hook for one test (an environment without the Extended module), then restore it."""
    from app.modules import sales

    previous = sales.get_lot_mode()
    sales.register_lot_mode(None)
    try:
        yield
    finally:
        sales.register_lot_mode(previous)


@pytest.fixture(scope="session")
def grade_id(rows):
    """grade_id('GRADE1') -> the detail_id (text) of a QUALITY_GRADE_SYSTEM code (DDL 18 seed)."""

    def _g(code: str) -> str:
        r = rows("""SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                     WHERE c.category_group = 'QUALITY_GRADE_SYSTEM' AND d.detail_code = %s""", (code,))
        assert r, code
        return str(r[0]["detail_id"])

    return _g


@pytest.fixture(scope="session")
def order_of(client, world):
    """order_of(cycle) -> the sales_order_id (text) of a new order of the cycle (POST /sales-orders)."""

    def _o(cycle: dict) -> str:
        r = client.post("/api/v1/sales-orders", headers=world["h"]["FARM_OWNER"],
                        json={"crop_cycle_id": cycle["crop_cycle_id"], "buyer_name": "무안농협", "ordered_qty": 100,
                              "order_price_amount": 2000})
        assert r.status_code == 201, r.text
        return r.json()["sales_order_id"]

    return _o
