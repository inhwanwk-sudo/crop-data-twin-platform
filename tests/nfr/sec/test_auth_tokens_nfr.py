"""TC-NFR-19-01(SEC): JWT access / refresh tokens and hashed passwords (NFR-19, ADR-0081, ADR-0161, ADR-0165, architecture section 3).

Pass criteria (case Expected 'no plaintext, token expiry and revocation'): the password column holds an Argon2id hash
(64 MiB, 3 iterations, parallelism 1) and nothing in the database or the application log contains a plaintext password or a
raw token, the access token lives 15 minutes and the refresh token 14 days, a logged-out or rotated token is refused, a reused
token revokes its whole lineage (ADR-0161 item 5) and forged / ``alg=none`` / expired tokens are 401.
Time is an injected clock (``app.state.auth_clock``), never a sleep.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import re
import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

ARGON = re.compile(r"^\$argon2id\$v=19\$m=65536,t=3,p=1\$")


class Clock:
    def __init__(self) -> None:
        self._now = datetime.now(UTC)

    def now(self) -> datetime:
        return self._now

    def advance(self, **kw: float) -> None:
        self._now += timedelta(**kw)


@pytest.fixture(scope="module")
def env(db_settings, db_engine, admin_conn, jwt_key):
    from factories.users import create_user

    from app.main import create_app

    app = create_app(settings=db_settings, engine=db_engine)
    clock = Clock()
    app.state.auth_clock = clock
    client = TestClient(app, raise_server_exceptions=False)
    users = [create_user(admin_conn, role="FARM_OWNER") for _ in range(3)]
    return {"app": app, "client": client, "clock": clock, "users": users, "key": jwt_key, "conn": admin_conn}


def _login(env, user, password=None):
    r = env["client"].post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": password or user["plain_password"]})
    assert r.status_code == 200, r.status_code
    return r.json()


def _rows(conn, sql, args=()):
    cur = conn.cursor()
    cur.execute(sql, args)
    out = cur.fetchall()
    cur.close()
    return out


def test_TC_NFR_19_01_SEC_password_column_is_argon2id_and_never_plaintext(env):
    conn = env["conn"]
    # rows named user000123 are placeholder parents made by the row factory (hash text "password_hash-N", nobody can log in with them);
    # every account that CAN log in (made by create_user / the API) must carry an Argon2id hash
    hashes = _rows(conn, "SELECT user_id, password_hash FROM app_user WHERE user_id !~ '^user[0-9]{6}$'")
    assert len(hashes) >= 3
    for uid, h in hashes:
        assert ARGON.match(h), f"{uid}: not an Argon2id hash with the approved parameters"
        for u in env["users"]:
            assert u["plain_password"] not in h
    # the hash is salted: the same password gives different hashes for different users
    assert len({h for _u, h in hashes}) == len(hashes)
    # the hash is verifiable by the production verifier and by nothing else (no reversible value is stored)
    from app.modules.auth.security import verify_password

    u0 = env["users"][0]
    assert verify_password(_rows(conn, "SELECT password_hash FROM app_user WHERE user_id = %s", (u0["user_id"],))[0][0],
                           u0["plain_password"]) is True


def test_TC_NFR_19_01_SEC_new_password_set_through_the_api_is_hashed_too(env):
    u = env["users"][1]
    pair = _login(env, u)
    new_pw = "Nfr19-" + uuid.uuid4().hex[:10]
    r = env["client"].post("/api/v1/auth/password/change", headers={"Authorization": "Bearer " + pair["access_token"]},
                           json={"current_password": u["plain_password"], "new_password": new_pw})
    assert r.status_code == 204
    stored = _rows(env["conn"], "SELECT password_hash FROM app_user WHERE user_id = %s", (u["user_id"],))[0][0]
    assert ARGON.match(stored) and new_pw not in stored
    u["plain_password"] = new_pw


def test_TC_NFR_19_01_SEC_no_plaintext_password_or_raw_token_in_any_table_or_log(env, caplog):
    """Scan every table of the schema and the captured application log for the secrets of this run."""
    caplog.set_level(logging.DEBUG)
    u = env["users"][2]
    bad = env["client"].post("/api/v1/auth/login", json={"user_id": u["user_id"], "password": "Wrong-Pass-1234"})
    assert bad.status_code == 401
    pair = _login(env, u)
    again = env["client"].post("/api/v1/auth/refresh", json={"refresh_token": pair["refresh_token"]}).json()
    env["client"].get("/api/v1/auth/me", headers={"Authorization": "Bearer " + pair["access_token"]})
    secrets_ = [u["plain_password"], "Wrong-Pass-1234", pair["access_token"], pair["refresh_token"], again["access_token"],
                again["refresh_token"]]
    names = [r[0] for r in _rows(env["conn"], "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                                              "WHERE n.nspname = current_schema() AND c.relkind = 'r'")]
    assert len(names) > 60
    for t in names:
        for s in secrets_:
            n = _rows(env["conn"], f'SELECT count(*) FROM "{t}" x WHERE x::text LIKE %s', ("%" + s + "%",))[0][0]  # noqa: S608
            assert n == 0, f"a secret appears in table {t}"
    text = "\n".join(rec.getMessage() for rec in caplog.records)
    for s in secrets_:
        assert s not in text, "a secret appears in the application log"
    # the refresh token is stored only as its SHA-256 (ADR-0161 item 3)
    h = hashlib.sha256(again["refresh_token"].encode()).hexdigest()
    assert _rows(env["conn"], "SELECT count(*) FROM auth_refresh_token WHERE token_hash = %s", (h,))[0][0] == 1
    # audit_log / access_log carry no secret either (covered by the table scan above); the access log has the event rows
    assert _rows(env["conn"], "SELECT count(*) FROM access_log WHERE action_code = 'LOGIN_FAILED'")[0][0] >= 1


def test_TC_NFR_19_01_SEC_access_token_is_15_minutes_and_carries_no_role(env):
    u = env["users"][0]
    pair = _login(env, u)
    assert pair["expires_in"] == 900 and pair["token_type"] == "Bearer"
    claims = jwt.decode(pair["access_token"], env["key"], algorithms=["HS256"], options={"verify_exp": False, "verify_iat": False})
    assert set(claims) == {"sub", "exp", "iat", "jti"}, sorted(claims)
    assert claims["exp"] - claims["iat"] == 15 * 60


def test_TC_NFR_19_01_SEC_refresh_token_is_14_days_and_random_256_bit(env):
    u = env["users"][0]
    pair = _login(env, u)
    h = hashlib.sha256(pair["refresh_token"].encode()).hexdigest()
    issued, expires = _rows(env["conn"], "SELECT issued_at, expires_at FROM auth_refresh_token WHERE token_hash = %s", (h,))[0]
    assert expires - issued == timedelta(days=14)
    raw = base64.urlsafe_b64decode(pair["refresh_token"] + "=" * (-len(pair["refresh_token"]) % 4))
    assert len(raw) == 32
    assert pair["refresh_token"] != _login(env, u)["refresh_token"]


def test_TC_NFR_19_01_SEC_access_token_expires_on_the_injected_clock(env):
    pair = _login(env, env["users"][0])
    h = {"Authorization": "Bearer " + pair["access_token"]}
    assert env["client"].get("/api/v1/auth/me", headers=h).status_code == 200
    env["clock"].advance(minutes=14, seconds=59)
    assert env["client"].get("/api/v1/auth/me", headers=h).status_code == 200
    env["clock"].advance(seconds=2)
    r = env["client"].get("/api/v1/auth/me", headers=h)
    assert r.status_code == 401 and r.json()["error_code"] == "TOKEN_EXPIRED"


def test_TC_NFR_19_01_SEC_refresh_token_expires_after_14_days_with_AUTH_REQUIRED(env):
    pair = _login(env, env["users"][0])
    env["clock"].advance(days=14, seconds=1)
    r = env["client"].post("/api/v1/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"  # ADR-0161 item 6: never TOKEN_EXPIRED


def test_TC_NFR_19_01_SEC_logout_and_rotation_revoke_old_refresh_tokens(env):
    c = env["client"]
    pair = _login(env, env["users"][0])
    nxt = c.post("/api/v1/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert nxt.status_code == 200 and nxt.json()["refresh_token"] != pair["refresh_token"]
    out = c.post("/api/v1/auth/logout", json={"refresh_token": nxt.json()["refresh_token"]})
    assert out.status_code == 204
    after = c.post("/api/v1/auth/refresh", json={"refresh_token": nxt.json()["refresh_token"]})
    assert after.status_code == 401
    # logout is idempotent (ADR-0161 item 2) and an unknown token is the same 204
    assert c.post("/api/v1/auth/logout", json={"refresh_token": nxt.json()["refresh_token"]}).status_code == 204
    assert c.post("/api/v1/auth/logout", json={"refresh_token": "x" * 40}).status_code == 204


def test_TC_NFR_19_01_SEC_reuse_of_a_rotated_token_revokes_exactly_its_own_lineage(env):
    c, u = env["client"], env["users"][0]
    a = _login(env, u)                       # lineage A
    b = _login(env, u)                       # lineage B of the same user (second device)
    a2 = c.post("/api/v1/auth/refresh", json={"refresh_token": a["refresh_token"]}).json()
    reuse = c.post("/api/v1/auth/refresh", json={"refresh_token": a["refresh_token"]})
    assert reuse.status_code == 401 and reuse.json()["error_code"] == "REFRESH_REUSED"
    # the legitimate successor of the SAME lineage is dead as well
    assert c.post("/api/v1/auth/refresh", json={"refresh_token": a2["refresh_token"]}).status_code == 401
    # the other device (lineage B) is untouched: ADR-0161 item 5 fixes the scope at the lineage, not at the user
    assert c.post("/api/v1/auth/refresh", json={"refresh_token": b["refresh_token"]}).status_code == 200
    actions = {r[0] for r in _rows(env["conn"], "SELECT action_code FROM access_log")}
    assert "REFRESH_REUSED" in actions


def test_TC_NFR_19_01_SEC_forged_tampered_none_and_unknown_subject_tokens_are_401(env):
    c, key = env["client"], env["key"]
    pair = _login(env, env["users"][0])
    good = pair["access_token"]
    head, payload, sig = good.split(".")
    now = int(env["clock"].now().timestamp())
    flipped = payload[:-2] + ("AA" if payload[-2:] != "AA" else "BB")
    claims = {"sub": str(uuid.uuid4()), "iat": now, "exp": now + 900, "jti": uuid.uuid4().hex}
    none_header = base64.urlsafe_b64encode(json.dumps({"alg": "none", "typ": "JWT"}).encode()).rstrip(b"=").decode()
    none_body = base64.urlsafe_b64encode(json.dumps(
        {**claims, "sub": jwt.decode(good, key, algorithms=["HS256"], options={"verify_exp": False, "verify_iat": False})["sub"]}
    ).encode()).rstrip(b"=").decode()
    cases = {
        "payload tampered": f"{head}.{flipped}.{sig}",
        "signature removed": f"{head}.{payload}.",
        "alg none": f"{none_header}.{none_body}.",
        "wrong key": jwt.encode(claims, "x" * 48, algorithm="HS256"),
        "valid signature, user does not exist": jwt.encode(claims, key, algorithm="HS256"),
        "garbage": "not.a.jwt",
        "empty bearer": "",
    }
    for what, token in cases.items():
        r = c.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + token})
        assert r.status_code == 401, (what, r.status_code)
        assert r.json()["error_code"] in {"AUTH_REQUIRED", "TOKEN_EXPIRED"}, what
    assert c.get("/api/v1/auth/me").status_code == 401
    assert c.get("/api/v1/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401


def test_TC_NFR_19_01_SEC_a_deactivated_user_loses_a_still_valid_access_token(env, admin_conn):
    from factories.users import create_user

    u = create_user(admin_conn, role="FARM_OWNER")
    pair = _login(env, u)
    h = {"Authorization": "Bearer " + pair["access_token"]}
    assert env["client"].get("/api/v1/auth/me", headers=h).status_code == 200
    _rows(admin_conn, "UPDATE app_user SET is_active = FALSE WHERE user_id = %s RETURNING 1", (u["user_id"],))
    assert env["client"].get("/api/v1/auth/me", headers=h).status_code == 401  # the DB is consulted on every request


def test_TC_NFR_19_01_SEC_password_change_revokes_every_refresh_token(env, admin_conn):
    from factories.users import create_user

    u = create_user(admin_conn, role="FARM_OWNER")
    a, b = _login(env, u), _login(env, u)
    r = env["client"].post("/api/v1/auth/password/change", headers={"Authorization": "Bearer " + a["access_token"]},
                           json={"current_password": u["plain_password"], "new_password": "Nfr19-" + uuid.uuid4().hex[:10]})
    assert r.status_code == 204
    for pair in (a, b):
        assert env["client"].post("/api/v1/auth/refresh", json={"refresh_token": pair["refresh_token"]}).status_code == 401


@pytest.mark.xfail(strict=True, reason="QA-D-026 (Low, open): an access token issued before a password change stays valid until "
                   "its 15 minute expiry. Remove this marker when password_changed_at > iat is rejected.")
def test_LOCAL_19_access_token_issued_before_a_password_change_is_refused(env, admin_conn):
    from factories.users import create_user

    u = create_user(admin_conn, role="FARM_OWNER")
    old = _login(env, u)
    new = _login(env, u)
    env["clock"].advance(seconds=5)
    env["client"].post("/api/v1/auth/password/change", headers={"Authorization": "Bearer " + new["access_token"]},
                       json={"current_password": u["plain_password"], "new_password": "Nfr19-" + uuid.uuid4().hex[:10]})
    r = env["client"].get("/api/v1/auth/me", headers={"Authorization": "Bearer " + old["access_token"]})
    assert r.status_code == 401
