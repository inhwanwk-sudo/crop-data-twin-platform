"""Test-name helper for the authz tests: TC-ID in the pytest name plus a trace mark."""
from __future__ import annotations

import pytest


def tc(tc_id: str):
    def deco(fn):
        fn = pytest.mark.parametrize("tc", [tc_id])(fn)
        return pytest.mark.trace(tc_id)(fn)

    return deco


def login(client, user: dict) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


# shared mutable state of the test-only business-state guard (see conftest)
STATE = {"closed": False, "calls": 0}
