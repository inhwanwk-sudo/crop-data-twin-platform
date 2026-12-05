"""Test-name helper for the farm_business tests (WO-104): TC-IDs in the pytest name plus trace marks."""
from __future__ import annotations

import re

import pytest


def tc(*tc_ids: str):
    """``@tc("TC-FR-AUTH-07-01-IT", "TC-FR-AUTH-09-01-IT")`` runs the test once per case id (id appears in the name)."""

    def deco(fn):
        frs = sorted({"FR-AUTH-" + m.group(1) for t in tc_ids if (m := re.match(r"TC-FR-AUTH-(\d+)-", t))})
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def login(client, user: dict) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}
