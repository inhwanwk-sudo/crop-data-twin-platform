"""Test helpers of the quality grade-change tests (WO-406): TC-IDs in the pytest name plus trace marks."""

from __future__ import annotations

import re

import pytest

API = "/api/v1"
QUALITY_TESTS = f"{API}/quality-tests"
CHANGES = f"{API}/quality-grade-changes"
APPROVALS = f"{API}/approvals/pending"
NOBODY = "00000000-0000-0000-0000-000000000000"


def tc(*tc_ids: str):
    """``@tc("TC-FR-QUAL-04-10-IT")`` runs the test once per case id (the id appears in the test name)."""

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
