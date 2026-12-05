"""Test-name helper: puts the TC-ID into the pytest name (``test_x[TC-FR-AUTH-13-01-IT]``) and a trace mark."""
from __future__ import annotations

import pytest


def tc(tc_id: str):
    def deco(fn):
        fn = pytest.mark.parametrize("tc", [tc_id])(fn)
        return pytest.mark.trace(tc_id)(fn)

    return deco


def do_login(client, user_id: str, password: str):
    return client.post("/api/v1/auth/login", json={"user_id": user_id, "password": password})


def do_refresh(client, token: str):
    return client.post("/api/v1/auth/refresh", json={"refresh_token": token})


def do_logout(client, token: str):
    return client.post("/api/v1/auth/logout", json={"refresh_token": token})


def bearer(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}
