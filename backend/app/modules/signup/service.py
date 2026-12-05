"""Create a user account from a confirmed phone number (FR-AUTH-26, ADR-0092, ADR-0090, ADR-0164).

One transaction: lock the number's confirmed OTP, insert ``app_user`` (Argon2id hash), write the consent history with
the term versions, consume the confirmation, log ``SIGNUP_COMPLETED``. A failure (409 duplicate, 422 not confirmed)
leaves the confirmation unconsumed. No membership, role grant or farm is created, and ``primary_role_code`` is a server
constant that is never SYS_ADMIN (PD-27 #4).

@trace FR-AUTH-26
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from app.core import audit
from app.core.errors import CONFLICT, UNPROCESSABLE, AppError, FieldError
from app.modules.auth import security
from app.modules.otp.service import CONFIRMATION_WINDOW, hash_token
from app.modules.signup.schemas import SignupRequest

# Display-only default of app_user.primary_role_code (DDL 001). Fixed on the server; a sign-up can never be SYS_ADMIN.
SIGNUP_PRIMARY_ROLE = "FARM_OWNER"
if SIGNUP_PRIMARY_ROLE == "SYS_ADMIN":  # pragma: no cover - guards a future edit of the constant
    raise RuntimeError("sign-up must never create a SYS_ADMIN")

# Version labels recorded with each consent. No ADR or table defines the terms' version numbering yet, so these are
# constants (assumption recorded in RESULT-WO-103); the consent row keeps the version that was shown at sign-up time.
TERM_VERSIONS: dict[str, str] = {"TERMS_OF_SERVICE": "v1.0", "PRIVACY_COLLECTION": "v1.0", "MARKETING_RECEIPT": "v1.0"}


def _conflict(field: str, code: str, message: str) -> AppError:
    return AppError(CONFLICT, message, field_errors=[FieldError(field, code, message)])  # ADR-0165 #6


# @trace FR-AUTH-26
def signup(conn: Connection, *, now: datetime, body: SignupRequest, client_ip: str | None) -> dict[str, Any]:
    otp = conn.execute(
        text(
            "SELECT otp_id, verified_at FROM phone_otp WHERE phone_number = :p AND token_hash = :th "
            "AND token_purpose = 'SIGNUP' AND verified_at IS NOT NULL AND consumed_at IS NULL "
            "AND invalidated_at IS NULL AND verified_at > :cutoff AND verified_at <= :now FOR UPDATE"
        ),
        {"p": body.phone_number, "th": hash_token(body.signup_token), "cutoff": now - CONFIRMATION_WINDOW, "now": now},
    ).first()
    if otp is None:
        conn.rollback()
        raise AppError(
            UNPROCESSABLE,
            "휴대폰번호 인증이 필요합니다",
            field_errors=[FieldError("phone_number", "phone_not_verified", "휴대폰번호 인증을 먼저 완료하세요")],
        )

    try:
        user = (
            conn.execute(
                text(
                    "INSERT INTO app_user (user_id, username, phone_number, email, password_hash, primary_role_code, "
                    "phone_verified_at) VALUES (:uid, :name, :phone, :email, :hash, :role, :verified) "
                    "RETURNING app_user_id, user_id, username, created_at"
                ),
                {
                    "uid": body.user_id,
                    "name": body.username,
                    "phone": body.phone_number,
                    "email": body.email,
                    "hash": security.hash_password(body.password),
                    "role": SIGNUP_PRIMARY_ROLE,
                    "verified": otp.verified_at,
                },
            )
            .mappings()
            .one()
        )
    except IntegrityError as exc:
        conn.rollback()
        constraint = str(getattr(getattr(exc.orig, "diag", None), "constraint_name", "") or "")
        if "phone" in constraint:
            raise _conflict("phone_number", "duplicate_phone", "이미 가입된 휴대폰번호입니다") from exc
        raise _conflict("user_id", "duplicate_user_id", "이미 사용 중인 사용자 ID입니다") from exc

    consents = [("TERMS_OF_SERVICE", True), ("PRIVACY_COLLECTION", True)]
    if body.marketing_agreed is not None:
        consents.append(("MARKETING_RECEIPT", body.marketing_agreed))
    for term_code, agreed in consents:
        conn.execute(
            text(
                "INSERT INTO user_terms_consent_log (user_id, term_code, term_version, agreed, occurred_at, client_ip) "
                "VALUES (:u, :t, :v, :a, :at, CAST(:ip AS inet))"
            ),
            {
                "u": user["app_user_id"],
                "t": term_code,
                "v": TERM_VERSIONS[term_code],
                "a": agreed,
                "at": now,
                "ip": client_ip,
            },
        )
    conn.execute(text("UPDATE phone_otp SET consumed_at = :at WHERE otp_id = :id"), {"at": now, "id": otp.otp_id})
    conn.execute(
        text(
            "INSERT INTO access_log (user_id, login_identifier, occurred_at, client_ip, action_code, detail) "
            "VALUES (:u, NULL, :at, CAST(:ip AS inet), 'SIGNUP_COMPLETED', NULL)"
        ),
        {"u": user["app_user_id"], "at": now, "ip": client_ip},
    )
    audit.record(  # ADR-0169 #5 (QA-D-027): no phone number, no credential
        conn, "app_user", user["app_user_id"], "SIGNUP", None,
        {"user_id": user["user_id"], "primary_role_code": SIGNUP_PRIMARY_ROLE}, "회원가입", user["app_user_id"], None,
    )
    conn.commit()
    return {"app_user_id": str(user["app_user_id"]), "user_id": user["user_id"], "username": user["username"]}
