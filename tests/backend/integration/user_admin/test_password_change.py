"""POST /auth/password/change and the forced-change guard (FR-AUTH-28; ADR-0165 #1-#3, WO-103b).

@trace FR-AUTH-28
"""
from __future__ import annotations

import pytest
from factories.wo103_fixtures import API, login, tc

NEW = "Another-Passw0rd-9"


def temp_session(client, member, farm):
    owner = member("FARM_OWNER", farm)
    worker = member("FIELD_WORKER", farm)
    temp = client.post(f"{API}/users/{worker['app_user_id']}/password-reset", headers=login(client, owner)).json()[
        "temporary_password"
    ]
    r = client.post(f"{API}/auth/login", json={"user_id": worker["user_id"], "password": temp})
    return worker, temp, r


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-07-IT")
def test_temp_login_flags_the_user_and_only_exempt_routes_work(tc, client, member, farm, rows):
    worker, _temp, r = temp_session(client, member, farm)
    assert r.status_code == 200 and r.json()["must_change_password"] is True
    assert rows("SELECT must_change_password FROM app_user WHERE app_user_id = %s", (worker["app_user_id"],))[0][
        "must_change_password"
    ]
    h = {"Authorization": "Bearer " + r.json()["access_token"]}
    me = client.get(f"{API}/auth/me", headers=h)
    assert me.status_code == 200 and me.json()["user"]["must_change_password"] is True
    for path in ("/role-permissions", "/users", "/nav-menu-items"):
        x = client.get(f"{API}{path}", headers=h)
        assert x.status_code == 403 and x.json()["error_code"] == "PASSWORD_CHANGE_REQUIRED", path
    # refresh and logout stay usable (they take the refresh token, not the access token)
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": r.json()["refresh_token"]}).status_code == 200


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-07-IT")
def test_change_clears_the_flag_revokes_every_session_and_is_audited(tc, client, member, farm, rows):
    worker, temp, r = temp_session(client, member, farm)
    second = client.post(f"{API}/auth/login", json={"user_id": worker["user_id"], "password": temp}).json()
    h = {"Authorization": "Bearer " + r.json()["access_token"]}
    ch = client.post(f"{API}/auth/password/change", headers=h, json={"current_password": temp, "new_password": NEW})
    assert ch.status_code == 204 and ch.content == b""
    u = rows("SELECT * FROM app_user WHERE app_user_id = %s", (worker["app_user_id"],))[0]
    assert u["must_change_password"] is False and u["password_changed_at"] is not None
    assert u["password_hash"].startswith("$argon2id$") and NEW not in u["password_hash"]
    for tok in (r.json()["refresh_token"], second["refresh_token"]):
        assert client.post(f"{API}/auth/refresh", json={"refresh_token": tok}).status_code == 401
    aud = rows("SELECT * FROM audit_log WHERE entity_type = 'app_user' AND entity_id = %s AND action_type = 'PASSWORD_CHANGE'",
               (worker["app_user_id"],))
    assert len(aud) == 1 and aud[0]["performed_by"] == worker["app_user_id"]
    assert NEW not in str(aud[0]["after_value"]) and temp not in str(aud[0]["after_value"])
    assert client.post(f"{API}/auth/login", json={"user_id": worker["user_id"], "password": temp}).status_code == 401
    assert client.post(f"{API}/auth/login", json={"user_id": worker["user_id"], "password": NEW}).status_code == 200


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-07-IT")
def test_change_validation_and_wrong_current_password(tc, client, make_user, rows):
    u = make_user()
    h = login(client, u)
    pw = u["plain_password"]
    url = f"{API}/auth/password/change"
    for body, field in (
        ({"new_password": NEW}, "current_password"),
        ({"current_password": pw}, "new_password"),
        ({"current_password": pw, "new_password": "short7!"}, "new_password"),
        ({"current_password": pw, "new_password": ""}, "new_password"),
    ):
        r = client.post(url, headers=h, json=body)
        assert r.status_code == 400 and field in [e["field"] for e in r.json()["field_errors"]], body
    same = client.post(url, headers=h, json={"current_password": pw, "new_password": pw})
    assert same.status_code == 400 and "new_password" in [e["field"] for e in same.json()["field_errors"]]
    wrong = client.post(url, headers=h, json={"current_password": "Wrong-Passw0rd-1", "new_password": NEW})
    assert wrong.status_code == 400 and "current_password" in [e["field"] for e in wrong.json()["field_errors"]]
    assert client.post(url, json={"current_password": pw, "new_password": NEW}).status_code == 401
    assert client.post(f"{API}/auth/login", json={"user_id": u["user_id"], "password": pw}).status_code == 200  # unchanged


# @trace FR-AUTH-28
@tc("TC-FR-AUTH-28-07-IT")
def test_wrong_current_password_five_times_locks_the_account(tc, client, make_user):
    u = make_user()
    h = login(client, u)
    for _ in range(5):
        client.post(f"{API}/auth/password/change", headers=h,
                    json={"current_password": "Wrong-Passw0rd-1", "new_password": NEW})
    r = client.post(f"{API}/auth/password/change", headers=h,
                    json={"current_password": u["plain_password"], "new_password": NEW})
    assert r.status_code == 423 and r.json()["error_code"] == "ACCOUNT_LOCKED"


# @trace FR-AUTH-28
@pytest.mark.parametrize(("code", "status"), [("CONFLICT", 409), ("UNPROCESSABLE", 422), ("PASSWORD_CHANGE_REQUIRED", 403)])
def test_new_error_codes_are_registered(code, status):
    from app.core.errors import AppError, status_for

    assert status_for(code) == status and AppError(code, "m").status_code == status
