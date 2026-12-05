"""Helpers of the signup/OTP tests: send + verify an OTP, build a valid signup body."""
from __future__ import annotations

import uuid

from factories.wo103_fixtures import API, new_phone

PASSWORD = "Signup-Passw0rd-1"
TOKENS: dict[str, str] = {}  # digits-only phone -> signup_token of its last confirmation


def send(client, phone: str):
    return client.post(f"{API}/auth/otp/send", json={"phone_number": phone})


def verify(client, phone: str, code: str):
    return client.post(f"{API}/auth/otp/verify", json={"phone_number": phone, "code": code})


def verified_phone(client, sms, phone: str | None = None) -> str:
    """Send an OTP to *phone* (a fresh number by default) and confirm it with the code the test sender captured."""
    phone = phone or new_phone()
    r = send(client, phone)
    assert r.status_code == 200, r.text
    code = sms.last_code(phone)
    v = verify(client, phone, code)
    assert v.status_code == 200, v.text
    TOKENS[phone] = v.json()["signup_token"]
    return phone


def new_user_id() -> str:
    return "s" + uuid.uuid4().hex[:12]


def signup_body(phone: str, **over) -> dict:
    body = {
        "user_id": new_user_id(),
        "username": "가입시험",
        "phone_number": phone,
        "signup_token": TOKENS.get("".join(c for c in phone if c.isdigit()), "x" * 43),
        "password": PASSWORD,
        "email": "signup@example.com",
        "terms_agreed": True,
        "privacy_agreed": True,
        "marketing_agreed": False,
    }
    body.update(over)
    return body


def signup(client, body: dict):
    return client.post(f"{API}/auth/signup", json=body)
