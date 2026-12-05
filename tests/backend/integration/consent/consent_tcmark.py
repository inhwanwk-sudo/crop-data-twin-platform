"""Test-name helper for the consent tests (WO-108): TC-IDs in the pytest name plus trace marks."""
from __future__ import annotations

import re

import pytest


def tc(*tc_ids: str):
    """``@tc("TC-FR-CONSENT-01-01-IT")`` runs the test once per case id (the id appears in the test name)."""

    def deco(fn):
        frs = sorted({"FR-CONSENT-" + m.group(1) for t in tc_ids if (m := re.match(r"TC-FR-CONSENT-(\d+)-", t))})
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def login(client, user: dict) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}
