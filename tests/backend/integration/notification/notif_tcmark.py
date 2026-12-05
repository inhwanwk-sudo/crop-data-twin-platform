"""Helpers of the notification tests (WO-211): TC-IDs in the pytest name plus trace marks (CONVENTION section 2)."""
from __future__ import annotations

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

API = "/api/v1"
NOBODY = "00000000-0000-0000-0000-000000000000"
SEOUL = ZoneInfo("Asia/Seoul")


def tc(*tc_ids: str):
    """``@tc("TC-FR-PLAN-06-01-IT")`` runs the test once per case id (the id appears in the test name)."""

    def deco(fn):
        frs = sorted({m.group(1) for t in tc_ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def today_seoul() -> date:
    return datetime.now(SEOUL).date()


def login(client, user: dict) -> dict[str, str]:
    r = client.post(f"{API}/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}
