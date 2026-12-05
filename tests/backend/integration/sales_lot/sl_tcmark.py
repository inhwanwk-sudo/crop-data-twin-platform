"""Test helpers of the lot-allocation sales tests (WO-409): TC-IDs in the pytest name plus trace marks."""
from __future__ import annotations

import re
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

API = "/api/v1"
SALES = f"{API}/sales-logs"
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
VIEW_ROLES = ("FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER")  # SALES_VIEW (DDL 18 seed)
NO_VIEW_ROLES = ("FIELD_WORKER", "CONSULTANT", "SYS_ADMIN")
CREATE_ROLES = ("FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER")  # SALES_CREATE
NOBODY = "00000000-0000-0000-0000-000000000000"
SEOUL = ZoneInfo("Asia/Seoul")

# TC-FR-SALE-03-11 says 422 for "lot stock exceeded"; API spec Extended section 6 and ADR-0180 #3 say 409. The WO text
# (WO-409) orders the case's 422; the status lives in ONE place (sales_lot.rules.OVER_BALANCE_STATUS) and in this constant.
OVER_BALANCE_STATUS = 409


def seoul_today():
    """Evaluated at CALL time (W4 rule 7.1: no module constant for today)."""
    return datetime.now(SEOUL).date()


def tc(*tc_ids: str):
    """``@tc("TC-FR-SALE-03-10-IT")`` runs the test once per case id (the id appears in the test name)."""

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


def fresh_key() -> str:
    return "k-" + uuid.uuid4().hex
