"""Fixtures of the close-period tests (WO-310; FR-AUTH-20, FR-AUTH-21, FR-AUTH-22, FR-WORK-09).

Real PostgreSQL in a throwaway schema ``test_<hex>``; farm_db ``public`` is never touched. Built on the world of
``confirm_fixtures`` (farm A with a member per role, a second FARM_MANAGER, farm B, a prep account). Closings go through
the real endpoints; rows of other modules are inserted with the row factory or made through their own APIs.
"""
from __future__ import annotations

import uuid

import pytest

MONTH = "2027-03"
OTHER_ROLES = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _key() -> str:
    return "k-" + uuid.uuid4().hex


_SALT = [""]


@pytest.fixture(autouse=True)
def key_salt():
    """Explicit keys of a test get a per-test suffix: a test that runs once per TC-ID must not replay the stored
    response of its own earlier run (the world and its keys live for the whole session)."""
    _SALT[0] = uuid.uuid4().hex[:8]
    yield


def _hdr(world, role, headers, key):
    h = dict(headers if headers is not None else world["h"][role])
    if key == "":
        key = _key()
    elif key is not None:
        key = f"{key}-{_SALT[0]}"
    if key is not None:
        h["Idempotency-Key"] = key
    return h


@pytest.fixture(scope="session")
def close_month(client, world):
    """close_month(ym='2027-03', role='FARM_OWNER', key=<fresh>, body='default', farm=<farm A>, headers=None)."""

    def _c(ym: str | None = MONTH, role: str = "FARM_OWNER", key: str | None = "", body="default", farm=None,
           headers: dict | None = None, query: dict | None = None):
        h = _hdr(world, role, headers, key)
        kw = {} if body is None else {"json": {"period_year_month": ym} if body == "default" else body}
        return client.post(f"/api/v1/farm-businesses/{farm or world['fid']}/close-monthly", params=query,
                           headers=h, **kw)

    return _c


@pytest.fixture(scope="session")
def close_season(client, world):
    """close_season(cycle_or_id, role='FARM_OWNER', key=<fresh>, body=None, headers=None, query=None)."""

    def _c(cycle, role: str = "FARM_OWNER", key: str | None = "", body=None, headers: dict | None = None,
           query: dict | None = None):
        cid = cycle["crop_cycle_id"] if isinstance(cycle, dict) else cycle
        kw = {} if body is None else {"json": body}
        return client.post(f"/api/v1/crop-cycles/{cid}/close-season", params=query,
                           headers=_hdr(world, role, headers, key), **kw)

    return _c


@pytest.fixture(scope="session")
def req_reopen(client, world):
    """req_reopen(close_period_id, role='FARM_MANAGER', key=<fresh>, body='default', headers=None, query=None)."""

    def _r(cpid, role: str = "FARM_MANAGER", key: str | None = "", body="default", headers: dict | None = None,
           query: dict | None = None):
        kw = {} if body is None else {"json": {"reason": "마감 후 오입력 정정"} if body == "default" else body}
        return client.post(f"/api/v1/close-periods/{cpid}/reopen-requests", params=query,
                           headers=_hdr(world, role, headers, key), **kw)

    return _r


@pytest.fixture(scope="session")
def reopen(client, world):
    """reopen(close_period_id, role='FARM_OWNER', key=<fresh>, body='default', headers=None, query=None)."""

    def _r(cpid, role: str = "FARM_OWNER", key: str | None = "", body="default", headers: dict | None = None,
           query: dict | None = None):
        kw = {} if body is None else {"json": {"reason": "대표자 승인 사유"} if body == "default" else body}
        return client.post(f"/api/v1/close-periods/{cpid}/reopen", params=query,
                           headers=_hdr(world, role, headers, key), **kw)

    return _r


@pytest.fixture(scope="session")
def list_requests(client, world):
    """list_requests(params=None, role='FARM_OWNER', headers=None, farm=True) -> GET /close-periods/reopen-requests."""

    def _l(params: dict | None = None, role: str = "FARM_OWNER", headers: dict | None = None, farm=True):
        q = dict(params or {})
        if farm is True:
            q.setdefault("farm_business_id", str(world["fid"]))
        elif farm:
            q.setdefault("farm_business_id", str(farm))
        return client.get("/api/v1/close-periods/reopen-requests", params=q or None,
                          headers=headers if headers is not None else world["h"][role])

    return _l


@pytest.fixture(scope="session")
def get_close_status(client, world):
    """get_close_status(month=MONTH, role='FARM_OWNER', farm=None, headers=None, params=None)."""

    def _g(month: str | None = MONTH, role: str = "FARM_OWNER", farm=None, headers: dict | None = None,
           params: dict | None = None):
        q = dict(params or {})
        if month is not None:
            q.setdefault("month", month)
        return client.get(f"/api/v1/farm-businesses/{farm or world['fid']}/close-status", params=q or None,
                          headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def periods(rows, world):
    """periods(close_type=None, ym=None, cycle=None) -> close_period rows of farm A, oldest first."""

    def _p(close_type: str | None = None, ym: str | None = None, cycle: str | None = None):
        sql, args = "SELECT * FROM close_period WHERE farm_business_id = %s", [world["fid"]]
        if close_type:
            sql += " AND close_type = %s"
            args.append(close_type)
        if ym:
            sql += " AND period_year_month = %s"
            args.append(ym)
        if cycle:
            sql += " AND crop_cycle_id = %s"
            args.append(cycle)
        return rows(sql + " ORDER BY created_at, closed_at", tuple(args))

    return _p


@pytest.fixture(scope="session")
def audits(rows):
    """audits(close_period_id, action=None) -> audit rows of one close period."""

    def _a(cpid, action: str | None = None):
        sql, args = "SELECT * FROM audit_log WHERE entity_type = 'close_period' AND entity_id = %s", [cpid]
        if action:
            sql += " AND action_type = %s"
            args.append(action)
        return rows(sql + " ORDER BY performed_at", tuple(args))

    return _a


@pytest.fixture(scope="session")
def settled_cycle(mk_cycle):
    """settled_cycle(farm='A') -> a crop cycle in SETTLED (the only state a season may be closed from)."""
    return lambda farm="A": mk_cycle(farm=farm, status="SETTLED")


@pytest.fixture(scope="session")
def second_owner(admin, world, client):
    """A second FARM_OWNER of farm A (ADR-0102 section 3: one owner requests, another owner approves)."""
    from confirm_tcmark import login
    from factories.memberships import add_membership
    from factories.users import create_user

    u = create_user(admin, role="FARM_OWNER")
    add_membership(admin, u, world["fid"], "FARM_OWNER")
    return {"user": u, "h": login(client, u)}


@pytest.fixture(scope="session")
def closed_month(close_month):
    """closed_month(ym='2027-03') -> the JSON of a month closed through the API by the farm owner."""

    def _c(ym: str = MONTH):
        r = close_month(ym)
        assert r.status_code == 201, r.text
        return r.json()

    return _c
