"""Fixtures of the payment tests (WO-307; FR-SETTLE-02, 03, 06). Built on the worlds of ``confirm_fixtures`` and
``settle_fixtures``: real PostgreSQL in a throwaway schema ``test_<hex>``, farm_db ``public`` never touched. Sales and
settlements come from their APIs; payments through the payment API (or the row factory for fixed states)."""

from __future__ import annotations

import uuid

import pytest

PAY = {"paid_amount": 100000, "paid_at": "2027-11-20", "payment_method": "계좌이체"}
PAYERS = ["FARM_OWNER", "ACCOUNT_MANAGER"]
DENIED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _key() -> str:
    return "k-" + uuid.uuid4().hex


@pytest.fixture(scope="session")
def pay(client, world):
    """pay(settlement_id, role='FARM_OWNER', key=<fresh>, body=PAY, farm_query=None, headers=None) -> response.
    ``key=None`` sends no Idempotency-Key; ``body=None`` sends no body."""

    def _p(stid, role: str = "FARM_OWNER", key: str | None = "", body="default", farm_query: str | None = None,
           headers: dict | None = None):
        h = dict(headers if headers is not None else world["h"][role])
        if key == "":
            key = _key()
        if key is not None:
            h["Idempotency-Key"] = key
        params = {"farm_business_id": farm_query} if farm_query else None
        kw = {} if body is None else {"json": dict(PAY) if body == "default" else body}
        return client.post(f"/api/v1/settlements/{stid}/payments", params=params, headers=h, **kw)

    return _p


@pytest.fixture(scope="session")
def patch_pay(client, world):
    """patch_pay(payment_id, body, role='FARM_OWNER', key=<fresh>, farm_query=None, headers=None)."""

    def _p(pid, body, role: str = "FARM_OWNER", key: str | None = "", farm_query: str | None = None,
           headers: dict | None = None):
        h = dict(headers if headers is not None else world["h"][role])
        if key == "":
            key = _key()
        if key is not None:
            h["Idempotency-Key"] = key
        params = {"farm_business_id": farm_query} if farm_query else None
        kw = {} if body is None else {"json": body}
        return client.patch(f"/api/v1/payments/{pid}", params=params, headers=h, **kw)

    return _p


@pytest.fixture(scope="session")
def cancel_pay(client, world):
    """cancel_pay(payment_id, role='FARM_OWNER', body={'reason': ...}, farm_query=None, headers=None)."""

    def _c(pid, role: str = "FARM_OWNER", body="default", farm_query: str | None = None, headers: dict | None = None):
        h = dict(headers if headers is not None else world["h"][role])
        params = {"farm_business_id": farm_query} if farm_query else None
        kw = {} if body is None else {"json": {"reason": "사유"} if body == "default" else body}
        return client.post(f"/api/v1/payments/{pid}/cancel", params=params, headers=h, **kw)

    return _c


@pytest.fixture(scope="session")
def get_st(client, world):
    """get_st(settlement_id, role='FARM_OWNER', farm_query=None, headers=None, params=None)."""

    def _g(stid, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None,
           params: dict | None = None):
        q = dict(params or {})
        if farm_query:
            q["farm_business_id"] = farm_query
        return client.get(f"/api/v1/settlements/{stid}", params=q or None,
                          headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def st35(settled):
    """st35() -> (cycle, sale, settlement) CONFIRMED with settlement_amount 3,500,000 (4,000,000 - 500,000)."""

    def _s(**kw):
        return settled(qty=1000, price=4000, **kw)

    return _s


@pytest.fixture(scope="session")
def mk_pay(rf):
    """mk_pay(settlement_id, amount=1000, paid_at='2027-11-05', cancelled=False, method='현금') -> a payment row."""

    def _p(stid, amount=1000, paid_at="2027-11-05", cancelled=False, method="현금"):
        extra = {"cancelled_at": "2027-11-06 10:00+09", "cancel_reason": "테스트"} if cancelled else {}
        return rf.insert("payment_log", settlement_log_id=stid, paid_amount=amount, paid_at=paid_at,
                         payment_method=method, **extra)

    return _p
