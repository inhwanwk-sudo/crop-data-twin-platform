"""POST /auth/signup (FR-AUTH-26; ADR-0092, ADR-0090, PD-27 #4). Real PostgreSQL in a throwaway schema.

@trace FR-AUTH-26
"""
from __future__ import annotations

import pytest
from factories.wo103_fixtures import API, login, tc
from signup_support import (
    PASSWORD,
    TOKENS,
    send,
    signup,
    signup_body,
    verified_phone,
    verify,
)

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-01-IT")
def test_signup_without_login_creates_the_account(tc, client, sms, rows):
    phone = verified_phone(client, sms)
    body = signup_body(phone)
    r = signup(client, body)
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["user_id"] == body["user_id"] and out["username"] == body["username"]
    assert "password" not in out and "password_hash" not in out and phone not in r.text  # masked, no secrets
    assert rows("SELECT 1 FROM app_user WHERE user_id = %s", (body["user_id"],))


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-02-IT")
@pytest.mark.parametrize("missing", ["user_id", "username", "phone_number", "password", "terms_agreed", "privacy_agreed"])
def test_signup_missing_required_field_is_400(tc, client, sms, rows, missing):
    phone = verified_phone(client, sms)
    body = signup_body(phone)
    del body[missing]
    before = rows("SELECT count(*) AS n FROM app_user")[0]["n"]
    r = signup(client, body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert missing in [e["field"] for e in r.json()["field_errors"]]
    assert rows("SELECT count(*) AS n FROM app_user")[0]["n"] == before


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-02-IT")
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("user_id", "not-a-uuid"),
        ("user_id", "abc"),
        ("user_id", "UPPER1234"),
        ("user_id", "a" * 21),
        ("username", ""),
        ("username", "가" * 21),
        ("phone_number", ""),
        ("phone_number", "abc"),
        ("phone_number", "02-123-4567"),
        ("password", ""),
        ("password", "short7!"),
        ("email", "not-an-email"),
        ("terms_agreed", "yes"),
    ],
)
def test_signup_format_violations_are_400(tc, client, sms, rows, field, value):
    phone = verified_phone(client, sms)
    body = signup_body(phone)
    body[field] = value
    before = rows("SELECT count(*) AS n FROM app_user")[0]["n"]
    r = signup(client, body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (field, value, r.text)
    assert field in [e["field"] for e in r.json()["field_errors"]]
    assert rows("SELECT count(*) AS n FROM app_user")[0]["n"] == before
    assert "short7!" not in r.text  # input values are not echoed back


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-03-IT")
@pytest.mark.parametrize("role", ROLES)
def test_signup_is_public_and_the_caller_role_changes_nothing(tc, client, sms, make_user, member, farm, rows, role):
    """Corrected case (PD-07): a public API behaves the same for a logged-in caller of any of the 7 roles (201, not
    403); the new account has no membership or role; the caller's account and sessions are unchanged."""
    caller = make_user(role=role) if role == "SYS_ADMIN" else member(role, farm)
    headers = login(client, caller)
    before = rows("SELECT password_hash, is_active FROM app_user WHERE app_user_id = %s", (caller["app_user_id"],))[0]
    roles_before = rows("SELECT count(*) AS n FROM user_farm_role WHERE user_id = %s", (caller["app_user_id"],))[0]["n"]
    phone = verified_phone(client, sms)
    body = signup_body(phone)
    r = client.post(f"{API}/auth/signup", json=body, headers=headers)
    assert r.status_code == 201, r.text
    new = rows("SELECT * FROM app_user WHERE user_id = %s", (body["user_id"],))[0]
    assert new["primary_role_code"] != "SYS_ADMIN"
    assert rows("SELECT count(*) AS n FROM user_farm_role WHERE user_id = %s", (new["app_user_id"],))[0]["n"] == 0
    assert rows("SELECT count(*) AS n FROM user_farm_business WHERE user_id = %s", (new["app_user_id"],))[0]["n"] == 0
    after = rows("SELECT password_hash, is_active FROM app_user WHERE app_user_id = %s", (caller["app_user_id"],))[0]
    assert after == before  # the caller's account is untouched
    assert rows("SELECT count(*) AS n FROM user_farm_role WHERE user_id = %s", (caller["app_user_id"],))[0]["n"] == roles_before
    assert client.get(f"{API}/auth/me", headers=headers).status_code == 200  # the caller's session still works
    # undefined fields (role, primary_role_code, farm) stay a 400 for every caller
    p2 = verified_phone(client, sms)
    bad = signup_body(p2, primary_role_code="SYS_ADMIN", farm_business_id="00000000-0000-0000-0000-000000000000")
    rb = client.post(f"{API}/auth/signup", json=bad, headers=headers)
    assert rb.status_code == 400 and rb.json()["error_code"] == "VALIDATION_FAILED"
    assert not rows("SELECT 1 FROM app_user WHERE user_id = %s", (bad["user_id"],))


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-06-IT")
def test_signup_creates_only_the_user_account(tc, client, sms, rows, clock):
    phone = verified_phone(client, sms)
    counts_sql = (
        "SELECT (SELECT count(*) FROM user_farm_role) r, (SELECT count(*) FROM user_farm_business) b, "
        "(SELECT count(*) FROM farm_business) f"
    )
    before = rows(counts_sql)[0]
    body = signup_body(phone, email=None)
    del body["email"]  # email is optional
    r = signup(client, body)
    assert r.status_code == 201, r.text
    assert rows(counts_sql)[0] == before  # no membership, no role, no farm
    u = rows("SELECT * FROM app_user WHERE user_id = %s", (body["user_id"],))[0]
    assert u["password_hash"].startswith("$argon2id$") and PASSWORD not in u["password_hash"]
    assert u["phone_number"] == phone and u["phone_verified_at"] is not None
    assert u["primary_role_code"] != "SYS_ADMIN"  # PD-27 #4
    assert u["is_active"] and u["email"] is None
    otp = rows("SELECT * FROM phone_otp WHERE phone_number = %s", (phone,))[0]
    assert otp["consumed_at"] is not None  # one signup per verification
    log = rows("SELECT * FROM access_log WHERE action_code = 'SIGNUP_COMPLETED' AND user_id = %s", (u["app_user_id"],))
    assert len(log) == 1 and phone not in str(log[0]["detail"])
    ok = client.post(f"{API}/auth/login", json={"user_id": body["user_id"], "password": PASSWORD})
    assert ok.status_code == 200  # the new account can log in
    me = client.get(f"{API}/auth/me", headers={"Authorization": "Bearer " + ok.json()["access_token"]}).json()
    assert me["memberships"] == []


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-06-IT")
def test_signup_needs_a_confirmed_unconsumed_otp(tc, client, sms, rows, clock):
    body_for = signup_body
    # never verified -> 422, nothing created
    phone = "010" + "5" * 8
    r = signup(client, body_for(phone))  # a made-up token
    assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE"
    # sent but not verified -> 422
    assert send(client, phone).status_code == 200
    assert signup(client, body_for(phone)).status_code == 422
    # verified -> ok, and the confirmation cannot be used a second time
    v = verify(client, phone, sms.last_code(phone))
    assert v.status_code == 200
    TOKENS[phone] = v.json()["signup_token"]
    first = body_for(phone)
    assert signup(client, first).status_code == 201
    second = body_for(phone)
    again = signup(client, second)
    assert again.status_code in (409, 422)  # phone already has an account (409) / confirmation consumed (422)
    assert not rows("SELECT 1 FROM app_user WHERE user_id = %s", (second["user_id"],))
    # confirmation older than 30 minutes (ADR-0164 value, assumption) -> 422
    p2 = verified_phone(client, sms)
    clock.advance(minutes=31)
    assert signup(client, body_for(p2)).status_code == 422
    # still valid at 29 minutes
    p3 = verified_phone(client, sms)
    clock.advance(minutes=29)
    assert signup(client, body_for(p3)).status_code == 201


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-06-IT")
def test_signup_duplicates_are_409_and_do_not_consume_the_otp(tc, client, sms, rows, make_user):
    existing = make_user()
    p = verified_phone(client, sms)
    dup_id = signup(client, signup_body(p, user_id=existing["user_id"]))
    assert dup_id.status_code == 409 and dup_id.json()["error_code"] == "CONFLICT"
    assert rows("SELECT consumed_at FROM phone_otp WHERE phone_number = %s", (p,))[0]["consumed_at"] is None
    assert signup(client, signup_body(p)).status_code == 201  # same confirmation still usable after the 409
    # a number that already has an account
    phone_taken = existing["phone_number"]
    assert send(client, phone_taken).status_code == 200  # sending never reveals that the number is known
    v = verify(client, phone_taken, sms.last_code(phone_taken))
    assert v.status_code == 200
    TOKENS[phone_taken] = v.json()["signup_token"]
    assert signup(client, signup_body(phone_taken)).status_code == 409


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-06-IT")
@pytest.mark.parametrize("extra", [
    {"primary_role_code": "SYS_ADMIN"},
    {"role": "SYS_ADMIN"},
    {"role_code": "FARM_OWNER"},
    {"farm_business_id": "00000000-0000-0000-0000-000000000000"},
    {"is_active": False},
])
def test_signup_rejects_role_and_other_unlisted_fields(tc, client, sms, rows, extra):
    """PD-27 #4: a request can never set primary_role_code (or any role) at signup."""
    phone = verified_phone(client, sms)
    body = signup_body(phone, **extra)
    r = signup(client, body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert not rows("SELECT 1 FROM app_user WHERE user_id = %s", (body["user_id"],))
    assert not rows("SELECT 1 FROM app_user WHERE phone_number = %s", (phone,))


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-06-IT")
def test_no_signup_ever_produces_sys_admin(tc, client, sms, rows):
    for _ in range(3):
        phone = verified_phone(client, sms)
        r = signup(client, signup_body(phone))
        assert r.status_code == 201
        u = rows("SELECT primary_role_code FROM app_user WHERE user_id = %s", (r.json()["user_id"],))[0]
        assert u["primary_role_code"] != "SYS_ADMIN"


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-07-IT")
def test_consents_are_logged_with_term_versions(tc, client, sms, rows):
    phone = verified_phone(client, sms)
    body = signup_body(phone, marketing_agreed=True)
    assert signup(client, body).status_code == 201
    u = rows("SELECT app_user_id FROM app_user WHERE user_id = %s", (body["user_id"],))[0]
    logs = {
        r["term_code"]: r
        for r in rows("SELECT * FROM user_terms_consent_log WHERE user_id = %s", (u["app_user_id"],))
    }
    assert set(logs) == {"TERMS_OF_SERVICE", "PRIVACY_COLLECTION", "MARKETING_RECEIPT"}
    for row in logs.values():
        assert row["agreed"] is True and row["term_version"] and row["occurred_at"] is not None


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-08-IT")
@pytest.mark.parametrize("field", ["terms_agreed", "privacy_agreed"])
def test_required_consent_refused_blocks_signup(tc, client, sms, rows, field):
    phone = verified_phone(client, sms)
    body = signup_body(phone, **{field: False})
    r = signup(client, body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert field in [e["field"] for e in r.json()["field_errors"]]
    assert not rows("SELECT 1 FROM app_user WHERE user_id = %s", (body["user_id"],))
    # nothing was consumed: the same confirmation still works with the consents given
    assert signup(client, signup_body(phone)).status_code == 201


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-08-IT")
def test_marketing_consent_is_optional(tc, client, sms, rows):
    p1 = verified_phone(client, sms)
    refused = signup_body(p1, marketing_agreed=False)
    assert signup(client, refused).status_code == 201
    uid = rows("SELECT app_user_id FROM app_user WHERE user_id = %s", (refused["user_id"],))[0]["app_user_id"]
    m = rows("SELECT agreed FROM user_terms_consent_log WHERE user_id = %s AND term_code = 'MARKETING_RECEIPT'", (uid,))
    assert [x["agreed"] for x in m] == [False]
    p2 = verified_phone(client, sms)
    omitted = signup_body(p2)
    del omitted["marketing_agreed"]
    assert signup(client, omitted).status_code == 201
    uid2 = rows("SELECT app_user_id FROM app_user WHERE user_id = %s", (omitted["user_id"],))[0]["app_user_id"]
    assert not rows("SELECT 1 FROM user_terms_consent_log WHERE user_id = %s AND term_code = 'MARKETING_RECEIPT'", (uid2,))
    assert len(rows("SELECT 1 FROM user_terms_consent_log WHERE user_id = %s", (uid2,))) == 2


# @trace FR-AUTH-26
def test_hyphenated_phone_is_normalised_and_the_password_is_never_logged(client, sms, rows, caplog):
    phone = verified_phone(client, sms)
    hyphen = f"{phone[:3]}-{phone[3:7]}-{phone[7:]}"
    body = signup_body(hyphen)
    with caplog.at_level("DEBUG"):
        r = signup(client, body)
    assert r.status_code == 201, r.text
    assert rows("SELECT phone_number FROM app_user WHERE user_id = %s", (body["user_id"],))[0]["phone_number"] == phone
    assert PASSWORD not in caplog.text and phone not in caplog.text


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-06-IT")
def test_signup_needs_the_one_time_token_of_the_confirmed_number(tc, client, sms, rows, clock):
    """QA-D-023 / ADR-0169 #2: knowing a confirmed number is not enough; the token bound to it is required."""
    import hashlib

    phone = verified_phone(client, sms)
    token = TOKENS[phone]
    assert len(token) >= 43
    row = rows("SELECT token_hash, token_purpose FROM phone_otp WHERE phone_number = %s", (phone,))[0]
    assert row["token_hash"] == hashlib.sha256(token.encode()).hexdigest() and token not in row["token_hash"]
    assert row["token_purpose"] == "SIGNUP"
    # another client that only knows the number (victim scenario of QA-D-023): no token, wrong token -> no account
    missing = signup_body(phone)
    del missing["signup_token"]
    r = signup(client, missing)
    assert r.status_code == 400 and "signup_token" in [e["field"] for e in r.json()["field_errors"]]
    for fake in ("x" * 43, "A" * 64):
        r = signup(client, signup_body(phone, signup_token=fake))
        assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE"
    # a token of another number does not work for this number
    other = verified_phone(client, sms)
    r = signup(client, signup_body(phone, signup_token=TOKENS[other]))
    assert r.status_code == 422
    assert rows("SELECT consumed_at FROM phone_otp WHERE phone_number = %s", (phone,))[0]["consumed_at"] is None
    # the legitimate holder still succeeds, once
    ok = signup_body(phone)
    assert signup(client, ok).status_code == 201
    again = signup(client, signup_body(phone, user_id="z" + ok["user_id"][1:]))
    assert again.status_code in (409, 422)


# @trace FR-AUTH-26
@tc("TC-FR-AUTH-26-06-IT")
def test_signup_token_expires_after_thirty_minutes(tc, client, sms, clock):
    phone = verified_phone(client, sms)
    clock.advance(minutes=31)
    assert signup(client, signup_body(phone)).status_code == 422


# @trace FR-AUTH-26
def test_signup_is_audited_without_personal_data(client, sms, rows):
    phone = verified_phone(client, sms)
    body = signup_body(phone)
    assert signup(client, body).status_code == 201
    uid = rows("SELECT app_user_id FROM app_user WHERE user_id = %s", (body["user_id"],))[0]["app_user_id"]
    aud = rows("SELECT * FROM audit_log WHERE entity_type = 'app_user' AND entity_id = %s", (uid,))
    assert [a["action_type"] for a in aud] == ["SIGNUP"] and aud[0]["performed_by"] == uid
    text = str(aud[0]["after_value"]) + str(aud[0]["reason"])
    assert phone not in text and PASSWORD not in text and "hash" not in text.lower() and "@" not in text
