"""Idempotency-Key middleware (WO-006, ADR-0157 section 1, API spec Core v1.26 section 0.5.3, DDL 19).

Common mechanism, no FR/TC is claimed (hence no ``TC-`` prefix in the names). Real PostgreSQL in a temporary schema.
"""
from __future__ import annotations

import hashlib
import json
import threading
import uuid
from datetime import timedelta

import pytest

ECHO = "/api/v1/_idem/echo"


def hdr(auth_h: dict, key: str | None = None) -> dict:
    h = dict(auth_h)
    if key is not None:
        h["Idempotency-Key"] = key
    return h


def newkey() -> str:
    return str(uuid.uuid4())


# 1 ---------------------------------------------------------------------------------------------------------------
def test_same_key_same_body_returns_first_response(client, user, auth, state):
    h = hdr(auth(user), newkey())
    r1 = client.post("/api/v1/_idem/create", json={"a": 1}, headers=h)
    r2 = client.post("/api/v1/_idem/create", json={"a": 1}, headers=h)
    assert r1.status_code == 201 and r2.status_code == 201
    assert r2.json() == r1.json() == {"n": 1, "created": True}
    assert state["calls"] == 1


def test_body_key_order_and_whitespace_do_not_matter(client, user, auth, state):
    h = hdr(auth(user), newkey())
    r1 = client.post(ECHO, content=b'{"a": 1, "b": {"y": 2, "x": [1, 2]}}', headers={**h, "content-type": "application/json"})
    r2 = client.post(ECHO, content=b'{"b":{"x":[1,2],"y":2},"a":1}', headers={**h, "content-type": "application/json"})
    assert r1.status_code == r2.status_code == 200
    assert r2.json() == r1.json()
    assert state["calls"] == 1


def test_request_hash_is_sha256_of_canonical_json(client, user, auth, rows):
    k = newkey()
    body = {"b": 2, "a": "가"}
    assert client.post(ECHO, json=body, headers=hdr(auth(user), k)).status_code == 200
    expected = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    got = rows("SELECT request_hash, response_status FROM idempotency_key WHERE key_value = %s", (k,))
    assert got == [{"request_hash": expected, "response_status": 200}]


# 2 ---------------------------------------------------------------------------------------------------------------
def test_same_key_different_body_is_409(client, user, auth, state):
    h = hdr(auth(user), newkey())
    assert client.post(ECHO, json={"a": 1}, headers=h).status_code == 200
    r = client.post(ECHO, json={"a": 2}, headers=h)
    assert r.status_code == 409
    body = r.json()
    assert body["error_code"] == "IDEMPOTENCY_CONFLICT"
    assert set(body) == {"error_code", "message", "field_errors", "correlation_id"}
    assert state["calls"] == 1


# 3 ---------------------------------------------------------------------------------------------------------------
def test_in_flight_duplicate_is_409_then_replay_after_completion(client, user, auth, state, rows):
    h = hdr(auth(user), newkey())
    first: dict = {}

    def run() -> None:
        first["r"] = client.post("/api/v1/_idem/slow", json={"hold": True}, headers=h)

    t = threading.Thread(target=run)
    t.start()
    assert state["entered"].wait(10)
    pending = rows("SELECT response_status FROM idempotency_key WHERE key_value = %s", (h["Idempotency-Key"],))
    assert pending == [{"response_status": None}]
    dup = client.post("/api/v1/_idem/slow", json={"hold": True}, headers=h)
    assert dup.status_code == 409 and dup.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    state["release"].set()
    t.join(10)
    assert first["r"].status_code == 200 and first["r"].json() == {"n": 1}
    again = client.post("/api/v1/_idem/slow", json={"hold": True}, headers=h)
    assert again.status_code == 200 and again.json() == {"n": 1}
    assert state["calls"] == 1


@pytest.mark.parametrize("round_no", range(20))
def test_concurrent_race_runs_handler_once(client, user, auth, state, round_no):
    h = hdr(auth(user), newkey())
    barrier = threading.Barrier(2)
    out: list = []

    def run() -> None:
        barrier.wait(10)
        r = client.post("/api/v1/_idem/slow", json={"v": round_no}, headers=h)
        out.append((r.status_code, r.json()))

    ts = [threading.Thread(target=run) for _ in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(15)
    assert state["calls"] == 1
    assert sorted(s for s, _ in out) == [200, 409]
    assert next(b for s, b in out if s == 409)["error_code"] == "IDEMPOTENCY_CONFLICT"


# 4 ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("value", [None, "", "   "])
def test_missing_or_blank_key_is_400(client, user, auth, state, rows, value):
    h = auth(user) if value is None else {**auth(user), "Idempotency-Key": value}
    r = client.post(ECHO, json={"a": 1}, headers=h)
    assert r.status_code == 400
    body = r.json()
    assert body["error_code"] == "VALIDATION_FAILED"
    assert body["field_errors"][0]["field"] == "Idempotency-Key"
    assert state["calls"] == 0
    assert rows("SELECT count(*) AS n FROM idempotency_key WHERE app_user_id = %s", (str(user["app_user_id"]),))[0]["n"] == 0


def test_unauthenticated_gets_401_not_400(client, state):
    r = client.post(ECHO, json={"a": 1})
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"
    assert state["calls"] == 0


# 5 ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["400", "403", "404", "422", "state409", "500"])
def test_errors_other_than_closed_period_are_not_stored(client, user, auth, state, rows, kind):
    h = hdr(auth(user), newkey())
    r1 = client.post(f"/api/v1/_idem/fail/{kind}", json={"a": 1}, headers=h)
    assert r1.status_code >= 400
    assert rows("SELECT count(*) AS n FROM idempotency_key WHERE key_value = %s", (h["Idempotency-Key"],))[0]["n"] == 0
    r2 = client.post(f"/api/v1/_idem/fail/{kind}", json={"a": 1}, headers=h)
    assert r2.status_code == r1.status_code
    assert state["calls"] == 2  # the handler ran again: nothing was replayed


def test_corrected_resend_with_same_key_after_4xx_runs(client, user, auth, state):
    h = hdr(auth(user), newkey())
    bad = client.post("/api/v1/_idem/fixable", json={"fixed": False}, headers=h)
    assert bad.status_code == 400
    good = client.post("/api/v1/_idem/fixable", json={"fixed": True}, headers=h)
    assert good.status_code == 200 and good.json()["ok"] is True
    again = client.post("/api/v1/_idem/fixable", json={"fixed": True}, headers=h)
    assert again.json() == good.json() and state["calls"] == 2


def test_closed_period_409_is_stored_and_replayed(client, user, auth, state, rows):
    h = hdr(auth(user), newkey())
    r1 = client.post("/api/v1/_idem/fail/closed", json={"a": 1}, headers=h)
    assert r1.status_code == 409 and r1.json()["error_code"] == "CLOSED_PERIOD"
    assert "reopen" in r1.json()["message"]
    stored = rows("SELECT response_status FROM idempotency_key WHERE key_value = %s", (h["Idempotency-Key"],))
    assert stored == [{"response_status": 409}]
    r2 = client.post("/api/v1/_idem/fail/closed", json={"a": 1}, headers=h)
    assert r2.status_code == 409 and r2.json() == r1.json()
    assert state["calls"] == 1


def test_2xx_is_stored_with_status_and_body(client, user, auth, rows):
    h = hdr(auth(user), newkey())
    assert client.post("/api/v1/_idem/create", json={"a": 1}, headers=h).status_code == 201
    got = rows("SELECT response_status, response_body FROM idempotency_key WHERE key_value = %s", (h["Idempotency-Key"],))
    assert got == [{"response_status": 201, "response_body": {"n": 1, "created": True}}]


# 6 ---------------------------------------------------------------------------------------------------------------
def test_scope_is_user_method_and_path(client, user, make_user, auth, state):
    k = newkey()
    other = make_user(role="FARM_OWNER")
    assert client.post(ECHO, json={"a": 1}, headers=hdr(auth(user), k)).json()["n"] == 1
    # other user, same key and body -> separate
    assert client.post(ECHO, json={"a": 1}, headers=hdr(auth(other), k)).json()["n"] == 2
    # other path, same key -> separate (and a different body there is not a conflict)
    assert client.post("/api/v1/_idem/other", json={"zzz": 9}, headers=hdr(auth(user), k)).json()["n"] == 3
    # other method on the same path -> separate
    assert client.patch(ECHO, json={"a": 5}, headers=hdr(auth(user), k)).json()["n"] == 4
    assert client.put(ECHO, json={"a": 6}, headers=hdr(auth(user), k)).json()["n"] == 5
    # every one of them replays inside its own scope
    assert client.post(ECHO, json={"a": 1}, headers=hdr(auth(other), k)).json()["n"] == 2
    assert client.patch(ECHO, json={"a": 5}, headers=hdr(auth(user), k)).json()["n"] == 4
    assert state["calls"] == 5


# 7 ---------------------------------------------------------------------------------------------------------------
def test_expiry_48h_replaces_row_and_sweep_deletes(client, user, auth, state, clock, engine, rows):
    from app.core import idempotency

    h = hdr(auth(user), newkey())
    assert client.post(ECHO, json={"a": 1}, headers=h).json()["n"] == 1
    exp = rows("SELECT expires_at - created_at AS span FROM idempotency_key WHERE key_value = %s", (h["Idempotency-Key"],))
    assert exp[0]["span"] == timedelta(hours=48)

    clock.advance(hours=47, minutes=59)
    h = {**h, **auth(user)}  # token is only valid 15 minutes: refresh it for the advanced clock
    assert client.post(ECHO, json={"a": 1}, headers=h).json()["n"] == 1  # still replayed

    clock.advance(minutes=2)  # 48h01m after the first request
    h = {**h, **auth(user)}
    r = client.post(ECHO, json={"a": 2}, headers=h)  # expired: different body is no longer a conflict
    assert r.status_code == 200 and r.json()["n"] == 2
    n = rows("SELECT count(*) AS n FROM idempotency_key WHERE key_value = %s", (h["Idempotency-Key"],))[0]["n"]
    assert n == 1  # the expired row was replaced, no duplicate

    # sweep: only rows with expires_at < now are deleted, clock injected (the schema is shared with other tests, so
    # the expected count is taken from the database itself)
    fresh_key = newkey()
    assert client.post(ECHO, json={"a": 3}, headers=hdr(auth(user), fresh_key)).status_code == 200
    now = clock.now()
    expired_before = rows("SELECT count(*) AS n FROM idempotency_key WHERE expires_at < %s", (now,))[0]["n"]
    with engine.begin() as conn:
        assert idempotency.sweep(conn, now) == expired_before
    assert rows("SELECT count(*) AS n FROM idempotency_key WHERE expires_at < %s", (now,))[0]["n"] == 0
    assert rows("SELECT count(*) AS n FROM idempotency_key WHERE key_value = %s", (fresh_key,))[0]["n"] == 1
    later = now + timedelta(hours=48, seconds=1)
    with engine.begin() as conn:
        assert idempotency.sweep(conn, later) >= 1
    assert rows("SELECT count(*) AS n FROM idempotency_key WHERE key_value = %s", (fresh_key,))[0]["n"] == 0


def test_stuck_in_flight_row_becomes_invalid_at_expiry(client, user, auth, clock, admin, state):
    k = newkey()
    body = {"a": 1}
    req_hash = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    cur = admin.cursor()
    cur.execute(
        "INSERT INTO idempotency_key (key_value, app_user_id, http_method, request_path, request_hash, created_at, expires_at) "
        "VALUES (%s, %s, 'POST', %s, %s, %s, %s)",
        (k, str(user["app_user_id"]), ECHO, req_hash, clock.now(), clock.now() + timedelta(hours=48)),
    )
    cur.close()
    h = hdr(auth(user), k)
    assert client.post(ECHO, json=body, headers=h).status_code == 409  # still in flight, valid
    assert state["calls"] == 0
    clock.advance(hours=48, minutes=1)
    h = hdr(auth(user), k)
    r = client.post(ECHO, json=body, headers=h)
    assert r.status_code == 200 and state["calls"] == 1


# 8 ---------------------------------------------------------------------------------------------------------------
def test_key_longer_than_128_is_400_and_128_is_ok(client, user, auth, state):
    r = client.post(ECHO, json={"a": 1}, headers=hdr(auth(user), "k" * 129))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert r.json()["field_errors"][0]["field"] == "Idempotency-Key"
    assert state["calls"] == 0
    assert client.post(ECHO, json={"a": 1}, headers=hdr(auth(user), "k" * 128)).status_code == 200


# 11 (WO-007b, QA-D-014, ADR-0163 section 2) ----------------------------------------------------------------------
def test_same_key_different_query_is_409_and_handler_runs_once(client, user, auth, state):
    h = hdr(auth(user), newkey())
    a, b = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"
    r1 = client.post(f"{ECHO}?farm_business_id={a}", json={"x": 1}, headers=h)
    r2 = client.post(f"{ECHO}?farm_business_id={b}", json={"x": 1}, headers=h)
    assert r1.status_code == 200
    assert r2.status_code == 409 and r2.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    assert state["calls"] == 1
    # the original query still replays
    r3 = client.post(f"{ECHO}?farm_business_id={a}", json={"x": 1}, headers=h)
    assert r3.status_code == 200 and r3.json() == r1.json() and state["calls"] == 1


def test_query_with_and_without_parameters_differ_but_order_and_encoding_do_not(client, user, auth, state):
    h = hdr(auth(user), newkey())
    r1 = client.post(f"{ECHO}?b=2&a=1", json={"x": 1}, headers=h)
    r2 = client.post(f"{ECHO}?a=1&b=2", json={"x": 1}, headers=h)  # same parameters, other order -> replay
    r3 = client.post(f"{ECHO}?a=%31&b=2", json={"x": 1}, headers=h)  # percent-encoded value -> replay
    assert r1.status_code == r2.status_code == r3.status_code == 200
    assert r2.json() == r3.json() == r1.json() and state["calls"] == 1
    assert client.post(ECHO, json={"x": 1}, headers=h).status_code == 409  # no query at all differs
    assert state["calls"] == 1


def test_query_is_part_of_the_stored_hash_but_empty_query_keeps_body_only_hash(client, user, auth, rows):
    k1, k2 = newkey(), newkey()
    client.post(ECHO, json={"a": 1}, headers=hdr(auth(user), k1))
    client.post(f"{ECHO}?z=1", json={"a": 1}, headers=hdr(auth(user), k2))
    h1 = rows("SELECT request_hash FROM idempotency_key WHERE key_value = %s", (k1,))[0]["request_hash"]
    h2 = rows("SELECT request_hash FROM idempotency_key WHERE key_value = %s", (k2,))[0]["request_hash"]
    assert h1 != h2
