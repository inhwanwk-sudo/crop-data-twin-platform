"""Test helpers of the work-log correction tests (WO-209): TC-IDs in the pytest name plus trace marks (CONVENTION 2)."""
from __future__ import annotations

import re

import pytest

LOGS = "/api/v1/work-logs"
NOBODY = "00000000-0000-0000-0000-000000000000"
EDIT_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")  # WORK_LOG_UPDATE
DENY_EDIT = ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN")
VIEW_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "CONSULTANT")  # WORK_LOG_VIEW
DENY_VIEW = ("SALES_MANAGER", "ACCOUNT_MANAGER", "SYS_ADMIN")


def tc(*tc_ids: str):
    """``@tc("TC-FR-WORK-06-01-IT")`` runs the test once per case id (the id appears in the test name)."""

    def deco(fn):
        frs = sorted({m.group(1) for t in tc_ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def login(client, user: dict) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def field_errors(resp) -> set[str]:
    return {fe["field"] for fe in resp.json().get("field_errors", [])}
