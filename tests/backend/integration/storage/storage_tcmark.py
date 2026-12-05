"""Test helpers of the storage tests (WO-407): TC-IDs in the pytest name plus trace marks (CONVENTION section 2)."""
from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

API = "/api/v1"
LOTS = f"{API}/storage-lots"
CYCLES = f"{API}/crop-cycles"
NOBODY = "00000000-0000-0000-0000-000000000000"
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
CREATE_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")  # STORAGE_CREATE (DDL 18 seed)
VIEW_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "CONSULTANT")  # STORAGE_VIEW
NO_CREATE_ROLES = ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN")
NO_VIEW_ROLES = ("SALES_MANAGER", "ACCOUNT_MANAGER", "SYS_ADMIN")
PROFIT_ROLES = ("FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER")  # PROFIT_VIEW
NO_PROFIT_ROLES = ("FIELD_WORKER", "CONSULTANT", "SYS_ADMIN")
SEOUL = ZoneInfo("Asia/Seoul")


def seoul_today():
    """Evaluated at CALL time (W4 rule 7.1: no module constant for today)."""
    return datetime.now(SEOUL).date()


def tc(*tc_ids: str):
    """``@tc("TC-FR-STORE-01-01-IT")`` runs the test once per case id (the id appears in the test name)."""

    def deco(fn):
        frs = sorted({m.group(1) for t in tc_ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def login(client, user: dict) -> dict[str, str]:
    r = client.post(f"{API}/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def field_errors(resp) -> set[str]:
    return {fe["field"] for fe in resp.json().get("field_errors", [])}


def oracle_balance(txn_rows: list[dict]) -> float:
    """An independent oracle of the balance (the service has its own SQL). Spec section 5: INBOUND +,
    OUTBOUND / LOSS -, DISPOSAL - only when APPROVED, ADJUSTMENT and TRANSFER are stored signed."""
    total = 0.0
    for t in txn_rows:
        q, kind = float(t["txn_qty"]), t["txn_type"]
        if kind == "INBOUND":
            total += q
        elif kind in ("OUTBOUND", "LOSS"):
            total -= q
        elif kind == "DISPOSAL":
            total -= q if t["approval_status"] == "APPROVED" else 0
        elif kind in ("ADJUSTMENT", "TRANSFER"):
            total += q
    return total
