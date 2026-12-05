"""Extended security probes of WO-505 (outside the catalog: LOCAL-SEC-*). Each probe asserts the SECURE behavior and is run
against the current code, so the JUnit is the status table: a pass is 'Fixed / holds', a strict xfail names its open defect.

Items (WO-505 task 3): QA-D-001 proxy IP bucket, QA-D-002 lock oracle, image decode limits / MPO / EXIF and COM, push endpoint
allow-list (SSRF), idempotency request hash with the query string, OTP send limit, invitation role cap, response headers and CORS.
"""
from __future__ import annotations

import io
import uuid

import pytest
from fastapi import APIRouter, Depends, Request
from fastapi.testclient import TestClient
from PIL import Image


@pytest.fixture()
def fresh(db_settings, db_engine):
    """A new application (fresh in-memory rate-limit state) for every probe."""
    from app.main import create_app

    def make(**kw):
        app = create_app(settings=db_settings, engine=db_engine, **kw)
        return app, TestClient(app, raise_server_exceptions=False)

    return make


# ---- QA-D-001 ---------------------------------------------------------------------------------------------------------

def test_LOCAL_SEC_login_limit_is_per_socket_ip_and_ignores_a_spoofed_forwarded_for_header(fresh):
    _app, c = fresh()
    codes = []
    for i in range(22):
        r = c.post("/api/v1/auth/login", json={"user_id": f"nouser{i % 5}", "password": "x"},
                   headers={"X-Forwarded-For": f"10.9.{i}.{i}"})
        codes.append(r.status_code)
    assert codes[:20] == [401] * 20 and codes[20:] == [429, 429], codes  # header rotation does not buy more attempts


@pytest.mark.xfail(strict=True, reason="QA-D-001 (Medium, open until Gate 5): behind the Compose web proxy every client shares the "
                   "proxy's socket IP, so one bucket serves all users; the X-Forwarded-For trust rule needs an ADR. "
                   "Not reproducible without a proxy: this probe asserts the intended rule and fails today.")
def test_LOCAL_SEC_login_limit_distinguishes_clients_behind_a_trusted_proxy(fresh):
    _app, c = fresh()
    for i in range(20):  # client A exhausts ITS bucket
        c.post("/api/v1/auth/login", json={"user_id": "nouserA", "password": "x"}, headers={"X-Forwarded-For": "203.0.113.5"})
    other = c.post("/api/v1/auth/login", json={"user_id": "nouserB", "password": "x"}, headers={"X-Forwarded-For": "203.0.113.77"})
    assert other.status_code == 401  # client B is a different person: must not be throttled by A


# ---- QA-D-002 ---------------------------------------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="QA-D-002 (Low, open, needs a product decision): a locked account answers 423 ACCOUNT_LOCKED "
                   "while an unknown user id stays 401, so the response tells whether an id exists (and lets anyone lock an account "
                   "for 15 minutes). The API spec itself defines the 423; ADR-0081 #5 asks for the same message.")
def test_LOCAL_SEC_unknown_and_known_user_ids_get_identical_login_responses(fresh, admin_conn):
    from factories.users import create_user

    known = create_user(admin_conn, role="FARM_OWNER")
    _app, c = fresh()
    known_codes = [c.post("/api/v1/auth/login", json={"user_id": known["user_id"], "password": "Wrong-Pass-1"}).status_code
                   for _ in range(8)]
    unknown_codes = [c.post("/api/v1/auth/login", json={"user_id": "nobody" + uuid.uuid4().hex[:6], "password": "Wrong-Pass-1"}).status_code
                     for _ in range(8)]
    assert known_codes == unknown_codes, (known_codes, unknown_codes)


# ---- images -----------------------------------------------------------------------------------------------------------

def test_LOCAL_SEC_decompression_bomb_is_refused_from_the_header_before_decoding():
    from app.core.errors import AppError
    from app.core.files import process_image

    buf = io.BytesIO()
    Image.new("1", (9000, 9000)).save(buf, "PNG")  # 81 million pixels, a few KB on disk
    assert len(buf.getvalue()) < 100_000
    with pytest.raises(AppError) as exc:
        process_image(buf.getvalue())
    assert exc.value.status_code == 413


def test_LOCAL_SEC_multi_picture_jpeg_is_accepted_as_its_first_frame():
    from app.core.files import process_image

    a, b = Image.new("RGB", (40, 30), "red"), Image.new("RGB", (40, 30), "blue")
    buf = io.BytesIO()
    a.save(buf, "MPO", save_all=True, append_images=[b])
    out = process_image(buf.getvalue())
    assert out.content_type == "image/jpeg"
    with Image.open(io.BytesIO(out.data)) as img:
        assert img.format == "JPEG" and img.size == (40, 30)


def test_LOCAL_SEC_exif_gps_and_jpeg_comment_are_removed_from_the_stored_file():
    from app.core.files import process_image

    img = Image.new("RGB", (50, 40), (10, 100, 200))
    exif = Image.Exif()
    exif[0x010F] = "SecretMaker"
    gps = exif.get_ifd(0x8825)
    gps[1], gps[2], gps[3], gps[4] = "N", (35.0, 0.0, 0.0), "E", (126.0, 0.0, 0.0)
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif, comment=b"owner=Hong Gil-dong lat=35.1")
    raw = buf.getvalue()
    assert b"SecretMaker" in raw and b"owner=Hong" in raw  # the input really carries them
    out = process_image(raw).data
    assert b"SecretMaker" not in out and b"owner=Hong" not in out and b"Exif" not in out[:40]
    with Image.open(io.BytesIO(out)) as res:
        assert not res.getexif() and "comment" not in res.info


# ---- push endpoint (SSRF) ---------------------------------------------------------------------------------------------

def test_LOCAL_SEC_push_subscription_endpoint_must_be_https_and_a_public_host(nfr_world):
    w = nfr_world
    h = w.headers["FIELD_WORKER"]
    bad = ["http://push.example.test/a", "https://127.0.0.1/a", "https://localhost/a", "https://10.0.0.5/a",
           "https://169.254.169.254/latest/meta-data", "https://[::1]/a", "https://192.168.1.10/a", "file:///etc/passwd",
           "https://user:pw@push.example.test/a", "https://intranet/a"]
    keys = {"p256dh_key": "BKey1234", "auth_key": "AKey1234"}
    for ep in bad:
        r = w.client.post("/api/v1/me/push-subscriptions", json={"endpoint": ep, **keys}, headers=h)
        assert r.status_code in (400, 422), (ep, r.status_code)
    ok = w.client.post("/api/v1/me/push-subscriptions", json={"endpoint": f"https://fcm.googleapis.com/fcm/send/{uuid.uuid4().hex}", **keys}, headers=h)
    assert ok.status_code in (200, 201), ok.text[:200]


# ---- idempotency hash includes the query (QA-D-014) -------------------------------------------------------------------

def test_LOCAL_SEC_same_idempotency_key_with_another_query_string_is_a_conflict_not_a_replay(fresh, nfr_world):
    from app.core.idempotency import IdempotentRoute
    from app.modules.auth.deps import current_user

    probe = APIRouter(prefix="/api/v1/zz-nfr-probe", route_class=IdempotentRoute)
    counter = {"n": 0}

    @probe.post("/echo")
    def echo(request: Request, _u=Depends(current_user)) -> dict:  # noqa: B008
        counter["n"] += 1
        return {"n": counter["n"], "q": request.url.query}

    app, c = fresh()
    app.include_router(probe)
    h = dict(nfr_world.headers["FARM_OWNER"])
    h["Idempotency-Key"] = "nfr-q-" + uuid.uuid4().hex
    a = c.post("/api/v1/zz-nfr-probe/echo?farm_business_id=A", json={}, headers=h)
    b = c.post("/api/v1/zz-nfr-probe/echo?farm_business_id=B", json={}, headers=h)
    assert a.status_code == 200 and b.status_code == 409 and counter["n"] == 1, (a.status_code, b.status_code, counter, a.text[:300])


# ---- OTP (QA-D-025) ---------------------------------------------------------------------------------------------------

def test_LOCAL_SEC_otp_send_is_limited_per_caller_not_only_per_number(fresh):
    _app, c = fresh()
    base = uuid.uuid4().int % 10**6
    codes = [c.post("/api/v1/auth/otp/send", json={"phone_number": f"010{base:06d}{i:02d}"}).status_code for i in range(30)]
    assert 429 in codes, sorted(set(codes))


# ---- invitation role cap (QA-D-024) -----------------------------------------------------------------------------------

def test_LOCAL_SEC_account_manager_cannot_invite_a_role_stronger_than_the_limited_set(nfr_world):
    w = nfr_world
    am = w.headers["ACCOUNT_MANAGER"]
    for role in ("FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER"):
        h = dict(am)
        h["Idempotency-Key"] = "nfr-inv-" + uuid.uuid4().hex
        r = w.client.post(f"/api/v1/farm-businesses/{w.farm}/invitations", headers=h,
                          json={"invited_phone_number": f"010{uuid.uuid4().int % 10**8:08d}", "invited_role_code": role})
        assert r.status_code in (403, 422), (role, r.status_code, r.text[:160])
    ok = w.client.post(f"/api/v1/farm-businesses/{w.farm}/invitations", headers=am,
                       json={"invited_phone_number": f"010{uuid.uuid4().int % 10**8:08d}", "invited_role_code": "FIELD_WORKER"})
    assert ok.status_code == 201, ok.text[:200]


# ---- headers and CORS -------------------------------------------------------------------------------------------------

def test_LOCAL_SEC_cross_origin_requests_get_no_cors_grant(fresh):
    _app, c = fresh()
    r = c.get("/api/v1/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}
    pre = c.options("/api/v1/auth/login", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in {k.lower() for k in pre.headers}


def test_LOCAL_SEC_error_bodies_do_not_leak_internals(fresh, nfr_world):
    _app, c = fresh()
    bodies = [
        c.get("/api/v1/no-such-route").text,
        c.post("/api/v1/auth/login", json={"user_id": "x'; DROP TABLE app_user;--", "password": "x"}).text,
        c.get("/api/v1/fields/not-a-uuid", headers=nfr_world.headers["FARM_OWNER"]).text,
        c.get("/api/v1/auth/me", headers={"Authorization": "Bearer abc"}).text,
    ]
    for body in bodies:
        low = body.lower()
        assert not any(w in low for w in ("traceback", "psycopg", "sqlalchemy", "select ", "postgres", ".py\"", "line ")), body[:200]


def test_LOCAL_SEC_token_responses_are_not_cacheable(nfr_world):
    w = nfr_world
    login = w.client.post("/api/v1/auth/login", json={"user_id": w.users["FARM_OWNER"]["user_id"], "password": w.users["FARM_OWNER"]["plain_password"]})
    assert login.status_code == 200
    cc = login.headers.get("cache-control", "")
    assert "no-store" in cc, f"login response (tokens) is cacheable: {cc!r}"
    pair = login.json()
    ref = w.client.post("/api/v1/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert ref.status_code == 200 and "no-store" in ref.headers.get("cache-control", "")


def test_LOCAL_SEC_token_responses_also_send_pragma_no_cache_and_error_answers_keep_working(nfr_world):
    """QA-D-098 (WO-436): login and refresh answer ``Cache-Control: no-store`` plus ``Pragma: no-cache`` (HTTP/1.0 caches); a
    refused login still answers 401 with the standard error body."""
    w = nfr_world
    user = w.users["FARM_OWNER"]
    login = w.client.post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert login.status_code == 200
    assert login.headers.get("cache-control") == "no-store" and login.headers.get("pragma") == "no-cache"
    ref = w.client.post("/api/v1/auth/refresh", json={"refresh_token": login.json()["refresh_token"]})
    assert ref.status_code == 200
    assert ref.headers.get("cache-control") == "no-store" and ref.headers.get("pragma") == "no-cache"
    bad = w.client.post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": "wrong-password-1!"})
    assert bad.status_code == 401
