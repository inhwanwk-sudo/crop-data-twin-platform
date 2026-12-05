"""Refresh rotation, reuse detection, logout and access-token validation (WO-003, FR-AUTH-13, ADR-0081/0160)."""
from __future__ import annotations

import hashlib
from datetime import timedelta

import jwt
import pytest
from tcmark import bearer, do_login, do_logout, do_refresh, tc


def _login(client, u):
    r = do_login(client, u["user_id"], u["plain_password"])
    assert r.status_code == 200
    return r.json()


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-04-IT")
def test_refresh_rotates_token_and_keeps_family(tc, client, make_user, rows, clock):
    u = make_user()
    first = _login(client, u)
    clock.advance(minutes=5)
    r = do_refresh(client, first["refresh_token"])
    assert r.status_code == 200
    second = r.json()
    assert second["refresh_token"] != first["refresh_token"]
    assert second["access_token"] != first["access_token"]
    assert second["token_type"] == "Bearer" and second["expires_in"] == 900
    old = rows("SELECT * FROM auth_refresh_token WHERE token_hash = %s", (hashlib.sha256(first["refresh_token"].encode()).hexdigest(),))[0]
    new = rows("SELECT * FROM auth_refresh_token WHERE token_hash = %s", (hashlib.sha256(second["refresh_token"].encode()).hexdigest(),))[0]
    assert old["used_at"] == clock.now() and old["family_id"] == new["family_id"]
    assert new["used_at"] is None and new["expires_at"] - new["issued_at"] == timedelta(days=14)
    assert first["refresh_token"] not in {x["token_hash"] for x in rows("SELECT token_hash FROM auth_refresh_token")}
    # the new access token works on a protected route
    assert client.get("/api/v1/_test/whoami", headers=bearer(second["access_token"])).status_code == 200


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-05-IT")
@pytest.mark.parametrize("payload", [{}, {"refresh_token": ""}, {"refresh_token": None}, {"refresh_token": 123}, {"token": "x"}])
def test_refresh_validation_400_without_data_change(tc, payload, client, make_user, rows):
    u = make_user()
    _login(client, u)
    before = rows("SELECT * FROM auth_refresh_token WHERE user_id = %s", (u["app_user_id"],))
    r = client.post("/api/v1/auth/refresh", json=payload)
    assert r.status_code == 400
    assert r.json()["error_code"] == "VALIDATION_FAILED"
    assert "refresh_token" in {fe["field"] for fe in r.json()["field_errors"]}
    assert rows("SELECT * FROM auth_refresh_token WHERE user_id = %s", (u["app_user_id"],)) == before


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-03-IT")
def test_logout_revokes_refresh_token_and_logs(tc, client, make_user, rows):
    u = make_user()
    tokens = _login(client, u)
    r = do_logout(client, tokens["refresh_token"])
    assert r.status_code == 204 and r.content == b""
    row = rows("SELECT * FROM auth_refresh_token WHERE user_id = %s", (u["app_user_id"],))[0]
    assert row["revoked_at"] is not None and row["revoke_reason"] == "LOGOUT" and row["used_at"] is None
    assert "LOGOUT" in [x["action_code"] for x in rows("SELECT action_code FROM access_log WHERE user_id = %s", (u["app_user_id"],))]


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-03-IT")
def test_logout_only_ends_that_session_and_is_idempotent(tc, client, make_user, rows):
    u = make_user()
    a, b = _login(client, u), _login(client, u)  # two devices = two families
    assert do_logout(client, a["refresh_token"]).status_code == 204
    assert do_logout(client, a["refresh_token"]).status_code == 204  # repeat: still 2xx, one log row
    assert do_logout(client, "never-issued-token-value-xxxxxxxxxxxxxxxxxxxxxxx").status_code == 204
    assert [x["action_code"] for x in rows("SELECT action_code FROM access_log WHERE user_id = %s AND action_code = 'LOGOUT'", (u["app_user_id"],))] == ["LOGOUT"]
    assert do_refresh(client, b["refresh_token"]).status_code == 200  # the other session is untouched


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-03-IT")
@pytest.mark.parametrize("payload", [{}, {"refresh_token": ""}])
def test_logout_validation_400(tc, payload, client):
    r = client.post("/api/v1/auth/logout", json=payload)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-10-IT")
def test_refresh_after_logout_is_401(tc, client, make_user):
    u = make_user()
    tokens = _login(client, u)
    assert do_refresh(client, tokens["refresh_token"]).status_code == 200  # refresh works while logged in
    # tokens rotated: log out the latest one
    latest = _login(client, u)
    assert do_logout(client, latest["refresh_token"]).status_code == 204
    r = do_refresh(client, latest["refresh_token"])
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-10-IT")
def test_reused_refresh_token_revokes_whole_family(tc, client, make_user, rows):
    u = make_user()
    first = _login(client, u)
    other_device = _login(client, u)  # separate family
    second = do_refresh(client, first["refresh_token"]).json()
    third = do_refresh(client, second["refresh_token"]).json()
    # replaying an already-rotated token
    r = do_refresh(client, first["refresh_token"])
    assert r.status_code == 401 and r.json()["error_code"] == "REFRESH_REUSED"
    # the legitimate newest token of that family is dead too
    r2 = do_refresh(client, third["refresh_token"])
    assert r2.status_code == 401
    fam = rows("SELECT family_id, revoked_at, revoke_reason FROM auth_refresh_token WHERE user_id = %s", (u["app_user_id"],))
    revoked = [x for x in fam if x["revoked_at"] is not None]
    assert len(revoked) == 3 and {x["revoke_reason"] for x in revoked} == {"REUSE_DETECTED"}
    assert len({x["family_id"] for x in revoked}) == 1
    assert "REFRESH_REUSED" in [x["action_code"] for x in rows("SELECT action_code FROM access_log WHERE user_id = %s", (u["app_user_id"],))]
    # the other family is not affected
    assert do_refresh(client, other_device["refresh_token"]).status_code == 200


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-10-IT")
def test_unknown_and_expired_refresh_tokens_are_401(tc, client, make_user, clock):
    u = make_user()
    tokens = _login(client, u)
    r = do_refresh(client, "x" * 43)
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"
    clock.advance(days=14)  # refresh lifetime is 14 days
    r = do_refresh(client, tokens["refresh_token"])
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-10-IT")
def test_refresh_for_deactivated_user_is_refused(tc, client, make_user, admin):
    u = make_user()
    tokens = _login(client, u)
    admin.cursor().execute("UPDATE app_user SET is_active = FALSE WHERE app_user_id = %s", (u["app_user_id"],))
    r = do_refresh(client, tokens["refresh_token"])
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"


# ---- access-token validation on protected routes (ADR-0160) -----------------------------------------------

# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_protected_route_without_token_is_auth_required(tc, client):
    for headers in ({}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer"}, {"Authorization": "Bearer not.a.jwt"}):
        r = client.get("/api/v1/_test/whoami", headers=headers)
        assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED", headers


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_tampered_or_foreign_tokens_are_auth_required(tc, client, make_user, jwt_key, clock):
    u = make_user()
    good = _login(client, u)["access_token"]
    now = int(clock.now().timestamp())
    claims = {"sub": str(u["app_user_id"]), "iat": now, "exp": now + 900, "jti": "j1"}
    forged_key = jwt.encode(claims, "some-other-key-0123456789abcdef0123456789", algorithm="HS256")
    h, p, s = good.split(".")
    bad_sig = f"{h}.{p}.{s[:-2]}{'AA' if s[-2:] != 'AA' else 'BB'}"
    unsigned = jwt.encode(claims, key=None, algorithm="none")
    no_exp = jwt.encode({"sub": claims["sub"], "iat": now, "jti": "j"}, jwt_key, algorithm="HS256")
    no_sub = jwt.encode({"iat": now, "exp": now + 900, "jti": "j"}, jwt_key, algorithm="HS256")
    for tok in (forged_key, bad_sig, unsigned, no_exp, no_sub):
        r = client.get("/api/v1/_test/whoami", headers=bearer(tok))
        assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_expired_access_token_is_token_expired(tc, client, make_user):
    u = make_user()
    tok = _login(client, u)["access_token"]
    assert client.get("/api/v1/_test/whoami", headers=bearer(tok)).status_code == 200
    # `clock` advance is done through the app fixture state:
    client.app.state.auth_clock.advance(minutes=14, seconds=59)
    assert client.get("/api/v1/_test/whoami", headers=bearer(tok)).status_code == 200
    client.app.state.auth_clock.advance(seconds=1)  # exp == now -> expired
    r = client.get("/api/v1/_test/whoami", headers=bearer(tok))
    assert r.status_code == 401 and r.json()["error_code"] == "TOKEN_EXPIRED"


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_deactivated_user_token_stops_working(tc, client, make_user, admin):
    u = make_user()
    tok = _login(client, u)["access_token"]
    admin.cursor().execute("UPDATE app_user SET is_active = FALSE WHERE app_user_id = %s", (u["app_user_id"],))
    r = client.get("/api/v1/_test/whoami", headers=bearer(tok))
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-10-IT")
def test_logout_does_not_invalidate_access_token_until_expiry(tc, client, make_user):
    """ADR-0081 #7: access tokens stay valid until they expire (no deny-list)."""
    u = make_user()
    tokens = _login(client, u)
    assert do_logout(client, tokens["refresh_token"]).status_code == 204
    assert client.get("/api/v1/_test/whoami", headers=bearer(tokens["access_token"])).status_code == 200
