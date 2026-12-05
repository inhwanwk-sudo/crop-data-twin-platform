"""Fixtures of the settlement tests (WO-306; FR-SETTLE-01, 04, 05). Built on the world of ``confirm_fixtures``.

Real PostgreSQL in a throwaway schema ``test_<hex>``; farm_db ``public`` is never touched. Sales are registered and
confirmed through the sales / sales-confirm APIs; payments and PENDING settlements are inserted with the row factory
(no input API exists for them yet).
"""

from __future__ import annotations

import uuid

import pytest

SETTLERS = ["FARM_OWNER", "SALES_MANAGER", "ACCOUNT_MANAGER"]


def _key() -> str:
    return "k-" + uuid.uuid4().hex


@pytest.fixture(scope="session")
def confirmed_sale(client, world, stocked, mk_sale, confirm):
    """confirmed_sale(confirmer='SALES_MANAGER', qty=1000, price=2500, **over) -> (cycle, sale) with a CONFIRMED sale.

    Registered by the FARM_MANAGER; the sale amount is qty x price (default 2,500,000)."""

    def _c(confirmer: str = "SALES_MANAGER", qty=1000, price=2500, cycle: dict | None = None, **over):
        c = cycle if cycle is not None else stocked()
        s = mk_sale(c, role="FARM_MANAGER", sold_qty=qty, unit_price_amount=price, **over)
        r = confirm(s["sales_log_id"], role=confirmer)
        assert r.status_code == 200, r.text
        return c, r.json()

    return _c


BODY = {"commission_amount": 400000, "transport_cost_amount": 100000, "other_deduction_amount": 0}


@pytest.fixture(scope="session")
def settle(client, world):
    """settle(sid, role='FARM_OWNER', key=<fresh>, body=BODY, farm_query=None, headers=None) -> response.
    ``key=None`` sends no Idempotency-Key; ``body=None`` sends no body."""

    def _s(sid, role: str = "FARM_OWNER", key: str | None = "", body="default", farm_query: str | None = None,
           headers: dict | None = None):
        h = dict(headers if headers is not None else world["h"][role])
        if key == "":
            key = _key()
        if key is not None:
            h["Idempotency-Key"] = key
        params = {"farm_business_id": farm_query} if farm_query else None
        kw = {} if body is None else {"json": BODY if body == "default" else body}
        return client.post(f"/api/v1/sales-logs/{sid}/settlement", params=params, headers=h, **kw)

    return _s


@pytest.fixture(scope="session")
def cancel_settlement(client, world):
    """cancel_settlement(settlement_id, role='FARM_OWNER', key=<fresh>, body={'reason': ...}, farm_query=None,
    headers=None)."""

    def _c(stid, role: str = "FARM_OWNER", key: str | None = "", body="default", farm_query: str | None = None,
           headers: dict | None = None):
        h = dict(headers if headers is not None else world["h"][role])
        if key == "":
            key = _key()
        if key is not None:
            h["Idempotency-Key"] = key
        params = {"farm_business_id": farm_query} if farm_query else None
        kw = {} if body is None else {"json": {"reason": "사유"} if body == "default" else body}
        return client.post(f"/api/v1/settlements/{stid}/cancel", params=params, headers=h, **kw)

    return _c


@pytest.fixture(scope="session")
def settled(confirmed_sale, settle):
    """settled(settler='FARM_OWNER', confirmer='SALES_MANAGER', **body) -> (cycle, sale, settlement) CONFIRMED."""

    def _s(settler: str = "FARM_OWNER", confirmer: str = "SALES_MANAGER", body: dict | None = None, **kw):
        c, sale = confirmed_sale(confirmer=confirmer, **kw)
        r = settle(sale["sales_log_id"], role=settler, body=BODY if body is None else body)
        assert r.status_code == 201, r.text
        return c, sale, r.json()

    return _s


@pytest.fixture(scope="session")
def mk_payment(rf):
    """mk_payment(settlement_id, amount=1000, cancelled=False) -> a payment row (no payment API exists yet)."""

    def _p(stid, amount=1000, cancelled=False):
        extra = {"cancelled_at": "2027-11-05 10:00+09", "cancel_reason": "테스트"} if cancelled else {}
        return rf.insert("payment_log", settlement_log_id=stid, paid_amount=amount, paid_at="2027-11-05", **extra)

    return _p


@pytest.fixture(scope="session")
def dual_user(admin, world):
    """One person holding SALES_MANAGER and ACCOUNT_MANAGER on farm A (two roles, one identity; TC-FR-AUTH-12)."""
    from factories.memberships import add_membership
    from factories.users import create_user

    u = create_user(admin, role="SALES_MANAGER")
    add_membership(admin, u, world["fid"], "SALES_MANAGER")
    add_membership(admin, u, world["fid"], "ACCOUNT_MANAGER")
    return u


@pytest.fixture(scope="session")
def dual_headers(client, dual_user):
    from confirm_tcmark import login

    return login(client, dual_user)
