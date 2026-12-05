"""Login tests (WO-003, FR-AUTH-13, ADR-0081/0090/0160). Case texts: docs/traceability/test_cases.csv."""
from __future__ import annotations

import hashlib
import logging
from datetime import timedelta
from uuid import UUID

import jwt
import pytest
from tcmark import bearer, do_login, tc

GENERIC_MSG = "사용자 ID 또는 비밀번호가 맞지 않습니다"


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_login_happy_path_issues_tokens_and_logs(tc, client, make_user, rows, jwt_key, clock):
    u = make_user()
    r = do_login(client, u["user_id"], u["plain_password"])
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == 900
    claims = jwt.decode(body["access_token"], jwt_key, algorithms=["HS256"], options={"verify_exp": False, "verify_iat": False})
    assert set(claims) == {"sub", "exp", "iat", "jti"}  # no role / farm claims (ADR-0081 #1)
    assert claims["sub"] == str(u["app_user_id"])
    assert claims["exp"] - claims["iat"] == 15 * 60
    assert jwt.get_unverified_header(body["access_token"])["alg"] == "HS256"
    # refresh: 256-bit random, only the SHA-256 hash is stored
    refresh = body["refresh_token"]
    assert len(refresh) >= 43
    stored = rows("SELECT * FROM auth_refresh_token WHERE user_id = %s", (u["app_user_id"],))
    assert len(stored) == 1
    assert stored[0]["token_hash"] == hashlib.sha256(refresh.encode()).hexdigest()
    assert refresh not in stored[0]["token_hash"]
    assert stored[0]["expires_at"] - stored[0]["issued_at"] == timedelta(days=14)
    assert stored[0]["used_at"] is None and stored[0]["revoked_at"] is None
    log = rows("SELECT * FROM access_log WHERE user_id = %s", (u["app_user_id"],))
    assert [x["action_code"] for x in log] == ["LOGIN_SUCCESS"]
    assert u["plain_password"] not in r.text


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_login_failure_is_generic_and_logged(tc, client, make_user, rows):
    u = make_user()
    ghost = "ghost" + u["user_id"][:6]
    wrong = do_login(client, u["user_id"], "totally-wrong-pw")
    unknown = do_login(client, ghost, "totally-wrong-pw")
    for r in (wrong, unknown):
        assert r.status_code == 401
        assert r.json()["error_code"] == "AUTH_INVALID"
        assert r.json()["message"] == GENERIC_MSG
    assert wrong.json()["message"] == unknown.json()["message"]
    assert set(wrong.json()) == {"error_code", "message", "field_errors", "correlation_id"}
    log = rows("SELECT * FROM access_log WHERE login_identifier IN (%s, %s) ORDER BY occurred_at", (u["user_id"], ghost))
    assert {x["login_identifier"] for x in log} == {u["user_id"], ghost}
    assert all(x["action_code"] == "LOGIN_FAILED" for x in log)
    assert [x["user_id"] for x in log if x["login_identifier"] == ghost] == [None]
    assert rows("SELECT count(*) AS n FROM auth_refresh_token WHERE user_id = %s", (u["app_user_id"],))[0]["n"] == 0


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_inactive_user_cannot_log_in_with_generic_message(tc, client, make_user):
    u = make_user(is_active=False)
    r = do_login(client, u["user_id"], u["plain_password"])
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_INVALID"
    assert r.json()["message"] == GENERIC_MSG


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_five_failures_lock_for_15_minutes(tc, client, make_user, rows, clock):
    u = make_user()
    for i in range(5):
        r = do_login(client, u["user_id"], "wrong-password")
        assert r.status_code == 401, f"failure #{i + 1}"  # the 5th failure itself is still 401
    assert rows("SELECT failed_login_count, locked_until FROM app_user WHERE app_user_id = %s", (u["app_user_id"],))[0][
        "failed_login_count"
    ] == 5
    # locked: even the correct password is refused with 423
    r = do_login(client, u["user_id"], u["plain_password"])
    assert r.status_code == 423 and r.json()["error_code"] == "ACCOUNT_LOCKED"
    actions = [x["action_code"] for x in rows("SELECT action_code FROM access_log WHERE user_id = %s", (u["app_user_id"],))]
    assert "ACCOUNT_LOCKED" in actions
    clock.advance(minutes=14, seconds=59)
    assert do_login(client, u["user_id"], u["plain_password"]).status_code == 423
    clock.advance(seconds=1)  # exactly 15 minutes after the lock
    r = do_login(client, u["user_id"], u["plain_password"])
    assert r.status_code == 200
    row = rows("SELECT failed_login_count, locked_until FROM app_user WHERE app_user_id = %s", (u["app_user_id"],))[0]
    assert row["failed_login_count"] == 0 and row["locked_until"] is None


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_failures_must_be_consecutive_to_lock(tc, client, make_user):
    u = make_user()
    for _ in range(4):
        assert do_login(client, u["user_id"], "wrong-password").status_code == 401
    assert do_login(client, u["user_id"], u["plain_password"]).status_code == 200  # resets the counter
    for _ in range(4):
        assert do_login(client, u["user_id"], "wrong-password").status_code == 401
    assert do_login(client, u["user_id"], u["plain_password"]).status_code == 200  # never locked


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_unknown_user_ids_are_never_locked_out_of_the_generic_message(tc, client):
    for _ in range(7):
        r = do_login(client, "nobody0001", "wrong-password")
        assert r.status_code == 401 and r.json()["error_code"] == "AUTH_INVALID"  # no 423 for a nonexistent account


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_login_rate_limit_per_ip_20_per_minute(tc, client, clock):
    for i in range(20):
        assert do_login(client, "nobody0002", "wrong-password").status_code == 401, i
    r = do_login(client, "nobody0002", "wrong-password")
    assert r.status_code == 429 and r.json()["error_code"] == "RATE_LIMITED"
    clock.advance(seconds=61)
    assert do_login(client, "nobody0002", "wrong-password").status_code == 401


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-02-IT")
@pytest.mark.parametrize(
    ("mutation", "field"),
    [
        ({"user_id": None}, "user_id"),
        ({"password": None}, "password"),
        ({"user_id": "not-a-uuid"}, "user_id"),
        ({"user_id": "ABCDEF12"}, "user_id"),
        ({"user_id": "abc"}, "user_id"),
        ({"password": ""}, "password"),
        ({"user_id": 12345678}, "user_id"),
    ],
)
def test_login_validation_400_without_data_change(tc, mutation, field, client, make_user, rows):
    u = make_user()
    payload = {"user_id": u["user_id"], "password": u["plain_password"]}
    for k, v in mutation.items():
        if v is None:
            payload.pop(k)
        else:
            payload[k] = v
    before = rows("SELECT (SELECT count(*) FROM access_log) AS a, (SELECT count(*) FROM auth_refresh_token) AS t")[0]
    r = client.post("/api/v1/auth/login", json=payload)
    assert r.status_code == 400
    body = r.json()
    assert body["error_code"] == "VALIDATION_FAILED"
    assert field in {fe["field"] for fe in body["field_errors"]}
    assert all(fe["code"] for fe in body["field_errors"])
    after = rows("SELECT (SELECT count(*) FROM access_log) AS a, (SELECT count(*) FROM auth_refresh_token) AS t")[0]
    assert before == after
    assert rows("SELECT failed_login_count FROM app_user WHERE app_user_id = %s", (u["app_user_id"],))[0]["failed_login_count"] == 0


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-02-IT")
def test_login_rejects_non_json_body_with_400(tc, client):
    r = client.post("/api/v1/auth/login", content=b"user_id=abc", headers={"Content-Type": "application/json"})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"


# TC-FR-AUTH-13-06: the original literal text ("all 7 roles get 403 on POST /auth/login") contradicts TC-01, TC-09
# and the API spec (login permission is "(non-login)"). PD-24 / QA-WO-003 redefined the case as "login success is not
# access permission"; the redefined steps 1-5 are implemented in tests/backend/integration/authz/
# test_authz_middleware.py (WO-004) under the same TC-ID. The 7 literal tests were removed here, not skipped.
ALL_ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
@pytest.mark.parametrize("role", ALL_ROLES)
def test_login_succeeds_for_every_role_login_is_not_authorization(tc, role, client, make_user):
    u = make_user(role=role)
    r = do_login(client, u["user_id"], u["plain_password"])
    assert r.status_code == 200 and r.json()["token_type"] == "Bearer"


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-09-IT")
def test_login_success_is_not_data_access(tc, client, make_user, admin, rows):
    """Login 200, but a farm-scoped data API is 403 without membership; membership is checked per request."""
    from factories.db_rows import RowFactory

    outsider = make_user()
    member = make_user()
    schema = rows("SELECT current_schema() AS s")[0]["s"]
    admin.autocommit = False
    try:
        f = RowFactory(admin, schema)
        farm = f.insert("farm_business")
        f.insert("user_farm_role", user_id=member["app_user_id"], farm_business_id=farm["farm_business_id"], role_code="FARM_OWNER")
        admin.commit()
    finally:
        admin.autocommit = True
    farm_id = farm["farm_business_id"]
    UUID(str(farm_id))

    out_login = do_login(client, outsider["user_id"], outsider["plain_password"])
    assert out_login.status_code == 200
    token = out_login.json()["access_token"]
    claims = jwt.decode(token, options={"verify_signature": False})
    assert "role" not in claims and "farm_business_id" not in claims
    denied = client.get(f"/api/v1/_test/farms/{farm_id}/data", headers=bearer(token))
    assert denied.status_code == 403 and denied.json()["error_code"] == "PERMISSION_DENIED"

    ok_login = do_login(client, member["user_id"], member["plain_password"])
    assert ok_login.status_code == 200
    allowed = client.get(f"/api/v1/_test/farms/{farm_id}/data", headers=bearer(ok_login.json()["access_token"]))
    assert allowed.status_code == 200


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_secrets_never_reach_logs(tc, client, make_user, caplog):
    u = make_user()
    with caplog.at_level(logging.DEBUG):
        ok = do_login(client, u["user_id"], u["plain_password"])
        do_login(client, u["user_id"], "another-wrong-pw")
    text = caplog.text
    assert u["plain_password"] not in text and "another-wrong-pw" not in text
    assert ok.json()["access_token"] not in text and ok.json()["refresh_token"] not in text


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_missing_signing_key_fails_closed(tc, engine, settings, clock, make_user):
    """No JWT_SECRET_KEY: login must not issue anything (500), never an unsigned/default-key token."""
    from dataclasses import replace

    from app.main import create_app
    from fastapi.testclient import TestClient

    app = create_app(settings=settings, engine=engine)
    # start-up now rejects a missing key (QA-D-003); drop it afterwards to keep the request-time fail-closed check
    app.state.settings = replace(settings, jwt_secret_key=None)
    app.state.auth_clock = clock
    u = make_user()
    r = TestClient(app, raise_server_exceptions=False).post(
        "/api/v1/auth/login", json={"user_id": u["user_id"], "password": u["plain_password"]}
    )
    assert r.status_code == 500 and "access_token" not in r.text
