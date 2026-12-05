"""Test-name helper for the data_source tests: TC-IDs in the pytest id plus trace marks (CONVENTION section 2)."""
from __future__ import annotations

import re

import pytest


def tcs(*tc_ids: str):
    """Run one test once per TC-ID (the same behaviour is specified under several FRs) and mark the FRs."""
    frs = sorted({re.sub(r"-\d+-IT$", "", i).replace("TC-", "") for i in tc_ids})

    def deco(fn):
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def login(client, user: dict) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}
