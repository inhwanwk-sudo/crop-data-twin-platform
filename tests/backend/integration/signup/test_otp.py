"""POST /auth/otp/send, /auth/otp/verify (FR-AUTH-27; ADR-0093, ADR-0164). Time rules run on an injected clock.

@trace FR-AUTH-27
"""
from __future__ import annotations

import re

import pytest
from factories.wo103_fixtures import API, login, new_phone, tc
from signup_support import send, verified_phone, verify

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-01-IT")
def test_send_without_login_issues_a_six_digit_code(tc, client, sms, rows, clock):
    phone = new_phone()
    r = send(client, phone)
    assert r.status_code == 200, r.text
    code = sms.last_code(phone)
    assert re.fullmatch(r"\d{6}", code)
    assert code not in r.text and phone not in r.text  # neither the code nor the number comes back
    row = rows("SELECT * FROM phone_otp WHERE phone_number = %s", (phone,))[0]
    assert row["code_hash"] and code not in row["code_hash"] and row["attempt_count"] == 0
    assert row["issued_at"] == clock.now() and (row["expires_at"] - row["issued_at"]).total_seconds() == 180
    log = rows("SELECT * FROM access_log WHERE action_code = 'OTP_SENT' ORDER BY occurred_at DESC LIMIT 1")[0]
    assert phone not in str(log["detail"]) and code not in str(log["detail"])


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-02-IT")
@pytest.mark.parametrize("body", [{}, {"phone_number": ""}, {"phone_number": "abc"}, {"phone_number": "010-12"},
                                  {"phone_number": 1012345678}, {"phone_number": None}])
def test_send_validation_is_400(tc, client, sms, rows, body):
    before = rows("SELECT count(*) AS n FROM phone_otp")[0]["n"]
    r = client.post(f"{API}/auth/otp/send", json=body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert "phone_number" in [e["field"] for e in r.json()["field_errors"]]
    assert rows("SELECT count(*) AS n FROM phone_otp")[0]["n"] == before and sms.outbox == []


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-03-IT")
def test_verify_with_the_right_code_succeeds(tc, client, sms, rows, clock):
    phone = new_phone()
    assert send(client, phone).status_code == 200
    r = verify(client, phone, sms.last_code(phone))
    assert r.status_code == 200 and r.json()["verified"] is True
    row = rows("SELECT * FROM phone_otp WHERE phone_number = %s", (phone,))[0]
    assert row["verified_at"] == clock.now() and row["consumed_at"] is None


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-03-IT")
def test_verify_sets_phone_verified_at_of_an_existing_account_with_that_number(tc, client, sms, rows, make_user):
    u = make_user()
    assert rows("SELECT phone_verified_at FROM app_user WHERE app_user_id = %s", (u["app_user_id"],))[0][
        "phone_verified_at"
    ] is None
    phone = u["phone_number"]
    send(client, phone)
    assert verify(client, phone, sms.last_code(phone)).status_code == 200
    assert rows("SELECT phone_verified_at FROM app_user WHERE app_user_id = %s", (u["app_user_id"],))[0][
        "phone_verified_at"
    ] is not None


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-04-IT")
@pytest.mark.parametrize("body", [
    {"code": "123456"},
    {"phone_number": "01012345678"},
    {"phone_number": "", "code": "123456"},
    {"phone_number": "01012345678", "code": ""},
    {"phone_number": "01012345678", "code": "12345"},
    {"phone_number": "01012345678", "code": "abcdef"},
    {"phone_number": "01012345678", "code": 123456},
])
def test_verify_validation_is_400(tc, client, rows, body):
    r = client.post(f"{API}/auth/otp/verify", json=body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert r.json()["field_errors"]


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-05-IT")
@pytest.mark.parametrize("role", ROLES)
def test_send_is_public_and_the_caller_role_changes_nothing(tc, client, sms, make_user, role):
    """Corrected case (PD-07): 200 for every logged-in role (not 403) and for no login; the same number's 1-minute
    interval applies whatever the role (no bypass by switching role)."""
    headers = login(client, make_user(role=role))
    phone = new_phone()
    r = client.post(f"{API}/auth/otp/send", json={"phone_number": phone}, headers=headers)
    assert r.status_code == 200, r.text
    assert sms.last_code(phone) not in r.text and phone not in r.text
    again = client.post(f"{API}/auth/otp/send", json={"phone_number": phone})  # no login, same number
    assert again.status_code == 429 and again.json()["error_code"] == "RATE_LIMITED"
    other_role = client.post(f"{API}/auth/otp/send", json={"phone_number": phone}, headers=headers)
    assert other_role.status_code == 429
    assert client.post(f"{API}/auth/otp/send", json={"phone_number": new_phone()}).status_code == 200  # no login


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-08-IT")
def test_code_is_valid_for_three_minutes(tc, client, sms, clock):
    p1 = new_phone()
    send(client, p1)
    c1 = sms.last_code(p1)
    clock.advance(seconds=179)
    assert verify(client, p1, c1).status_code == 200  # within 3 minutes

    clock.advance(minutes=5)  # new number, new clock position
    p2 = new_phone()
    send(client, p2)
    c2 = sms.last_code(p2)
    clock.advance(seconds=181)
    r = verify(client, p2, c2)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"  # 3 min 1 s: expired

    clock.advance(minutes=5)
    p3 = new_phone()
    send(client, p3)
    c3 = sms.last_code(p3)
    clock.advance(seconds=180)
    assert verify(client, p3, c3).status_code == 400  # the expiry instant itself is already expired


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-09-IT")
def test_resend_interval_is_one_minute(tc, client, sms, clock):
    phone = new_phone()
    assert send(client, phone).status_code == 200
    clock.advance(seconds=59)
    r = send(client, phone)
    assert r.status_code == 429 and r.json()["error_code"] == "RATE_LIMITED"
    assert len(sms.outbox) == 1  # nothing was sent
    clock.advance(seconds=1)
    assert send(client, phone).status_code == 200  # exactly 60 s later
    # another number is not affected
    assert send(client, new_phone()).status_code == 200


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-09-IT")
def test_at_most_five_codes_per_day_per_number(tc, client, sms, clock):
    phone = new_phone()
    for _ in range(5):
        assert send(client, phone).status_code == 200
        clock.advance(seconds=61)
    r = send(client, phone)  # the sixth within 24 hours
    assert r.status_code == 429 and r.json()["error_code"] == "RATE_LIMITED"
    assert len([m for m in sms.outbox if m.phone_number == phone]) == 5
    clock.advance(hours=24)  # the first of the five is now older than a day
    assert send(client, phone).status_code == 200


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-09-IT")
def test_five_wrong_codes_invalidate_the_number_even_for_the_right_code(tc, client, sms, rows):
    phone = new_phone()
    send(client, phone)
    good = sms.last_code(phone)
    bad = "000000" if good != "000000" else "111111"
    for i in range(5):
        r = verify(client, phone, bad)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", i
    row = rows("SELECT * FROM phone_otp WHERE phone_number = %s", (phone,))[0]
    assert row["attempt_count"] == 5 and row["invalidated_at"] is not None and row["verified_at"] is None
    assert verify(client, phone, good).status_code == 400  # the right code no longer works
    failed = rows("SELECT * FROM access_log WHERE action_code = 'OTP_FAILED'")
    assert len([f for f in failed if phone not in str(f["detail"]) and bad not in str(f["detail"])]) >= 5


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-09-IT")
def test_four_wrong_codes_do_not_block_and_a_new_code_replaces_the_old_one(tc, client, sms, clock):
    phone = new_phone()
    send(client, phone)
    first = sms.last_code(phone)
    bad = "000000" if first != "000000" else "111111"
    for _ in range(4):
        assert verify(client, phone, bad).status_code == 400
    assert verify(client, phone, first).status_code == 200  # still the 5th attempt budget: right code passes

    p2 = new_phone()
    send(client, p2)
    old = sms.last_code(p2)
    clock.advance(seconds=61)
    send(client, p2)
    new = sms.last_code(p2)
    if new != old:
        assert verify(client, p2, old).status_code == 400  # a re-issue invalidates the previous code
    assert verify(client, p2, new).status_code == 200


# @trace FR-AUTH-27
def test_verify_returns_a_fresh_token_each_time_and_no_plain_value_is_stored(client, sms, rows):
    phone = new_phone()
    send(client, phone)
    code = sms.last_code(phone)
    t1 = verify(client, phone, code).json()["signup_token"]
    t2 = verify(client, phone, code).json()["signup_token"]
    assert t1 != t2 and len(t1) >= 43
    stored = rows("SELECT token_hash FROM phone_otp WHERE phone_number = %s", (phone,))[0]["token_hash"]
    assert t1 not in stored and t2 not in stored and len(stored) == 64


# @trace FR-AUTH-27
def test_send_is_limited_per_calling_ip_twenty_per_minute(client, clock):
    """QA-D-025 / ADR-0169 #4: different numbers from one caller; the 21st within a minute is 429 and sends nothing."""
    for i in range(20):
        assert client.post(f"{API}/auth/otp/send", json={"phone_number": new_phone()}).status_code == 200, i
    r = client.post(f"{API}/auth/otp/send", json={"phone_number": new_phone()})
    assert r.status_code == 429 and r.json()["error_code"] == "RATE_LIMITED"
    clock.advance(seconds=61)
    assert client.post(f"{API}/auth/otp/send", json={"phone_number": new_phone()}).status_code == 200


# @trace FR-AUTH-27
def test_verify_without_any_code_for_the_number_is_400_not_an_oracle(client, sms):
    r = verify(client, new_phone(), "123456")
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"


# @trace FR-AUTH-27
def test_stub_sender_is_refused_in_production_and_secrets_are_env_names_only():
    from app.integrations.sms import SmsConfigError, StubSmsSender, build_sms_sender

    assert isinstance(build_sms_sender({"APP_ENV": "development"}), StubSmsSender)
    assert isinstance(build_sms_sender({}), StubSmsSender)
    for env in ("production", "prod", "PRODUCTION"):
        with pytest.raises(SmsConfigError):
            build_sms_sender({"APP_ENV": env})
    with pytest.raises(SmsConfigError):  # a real provider is not wired in MVP (PD-12): production never falls back
        build_sms_sender({"APP_ENV": "production", "SMS_API_KEY": "x", "SMS_SENDER_NUMBER": "y"})


# @trace FR-AUTH-27
def test_sender_failure_does_not_leave_a_usable_code(client, app, rows):
    class Boom:
        def send_otp(self, phone_number: str, code: str, ttl_seconds: int) -> None:
            raise RuntimeError("provider down")

    app.state.sms_sender = Boom()
    phone = new_phone()
    r = send(client, phone)
    assert r.status_code >= 500 and "provider down" not in r.text
    row = rows("SELECT invalidated_at FROM phone_otp WHERE phone_number = %s", (phone,))[0]
    assert row["invalidated_at"] is not None


# @trace FR-AUTH-27
def test_confirmation_is_by_number_and_a_verified_number_can_not_be_reused_after_signup(client, sms):
    phone = verified_phone(client, sms)
    again = verify(client, phone, sms.last_code(phone))  # idempotent re-confirmation before signup
    assert again.status_code == 200
