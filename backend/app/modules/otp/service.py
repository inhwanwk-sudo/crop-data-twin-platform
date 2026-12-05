"""Phone OTP issue and confirmation (FR-AUTH-27, ADR-0093, ADR-0164).

Rules: 6 digits, valid 3 minutes, a new code at most once a minute and 5 times in any 24 hours per number, 5 wrong codes
invalidate the number's code (failures go to ``access_log``). The code is stored only as a keyed hash (``code_hash``),
never in clear text, and neither the code nor a raw phone number appears in a response, a log line or ``access_log``.
Every function takes the request's connection, commits explicitly and uses the injected clock value ``now``.

@trace FR-AUTH-27
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import INTERNAL_ERROR, RATE_LIMITED, VALIDATION_FAILED, AppError, FieldError
from app.core.masking import mask_phone
from app.integrations.sms import SmsSender

CODE_DIGITS = 6
CODE_TTL = timedelta(minutes=3)
RESEND_INTERVAL = timedelta(minutes=1)
DAILY_WINDOW = timedelta(hours=24)  # "per day" is read as any rolling 24 hours (stricter than a calendar day)
DAILY_LIMIT = 5
MAX_WRONG_ATTEMPTS = 5
# ADR-0164: how long a confirmed number may be used for sign-up. The ADR gives 30 minutes as a proposal (one constant).
CONFIRMATION_WINDOW = timedelta(minutes=30)

_INVALID_CODE_MESSAGE = "인증번호가 맞지 않거나 만료되었습니다"


def _derived_key(secret: str) -> bytes:
    return hmac.new(secret.encode("utf-8"), b"phone-otp-code-v1", hashlib.sha256).digest()


def hash_code(secret: str, phone: str, code: str) -> str:
    """Keyed hash of ``phone:code``. A plain hash of 6 digits would be reversible from a database copy."""
    return hmac.new(_derived_key(secret), f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def new_signup_token() -> str:
    """256 random bits, URL-safe (43 characters). Shown to the client once; only its hash is stored (ADR-0169 #2)."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_code() -> str:
    return f"{secrets.randbelow(10**CODE_DIGITS):0{CODE_DIGITS}d}"


def _lock_number(conn: Connection, phone: str) -> None:
    """Serialise concurrent send/verify for one number (released at commit/rollback)."""
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:p))"), {"p": "phone_otp:" + phone})


def _access_log(conn: Connection, now: datetime, action: str, ip: str | None, detail: str) -> None:
    conn.execute(
        text(
            "INSERT INTO access_log (user_id, login_identifier, occurred_at, client_ip, action_code, detail) "
            "VALUES (NULL, NULL, :at, CAST(:ip AS inet), :action, :detail)"
        ),
        {"at": now, "ip": ip, "action": action, "detail": detail},
    )


# @trace FR-AUTH-27
def send_code(
    conn: Connection, *, secret: str, now: datetime, sender: SmsSender, phone: str, client_ip: str | None
) -> None:
    """Issue and send a new code. 429 RATE_LIMITED inside the 1-minute interval or after 5 codes in 24 hours."""
    _lock_number(conn, phone)
    last, recent = conn.execute(
        text(
            "SELECT max(issued_at), count(*) FILTER (WHERE issued_at > :since) FROM phone_otp WHERE phone_number = :p"
        ),
        {"p": phone, "since": now - DAILY_WINDOW},
    ).one()
    if last is not None and now - last < RESEND_INTERVAL:
        conn.rollback()
        raise AppError(RATE_LIMITED, "인증번호는 1분 후에 다시 요청할 수 있습니다")
    if recent >= DAILY_LIMIT:
        conn.rollback()
        raise AppError(RATE_LIMITED, "하루 인증번호 요청 횟수를 초과했습니다")

    # a re-issue replaces the previous unconfirmed code
    conn.execute(
        text(
            "UPDATE phone_otp SET invalidated_at = :at WHERE phone_number = :p AND invalidated_at IS NULL "
            "AND consumed_at IS NULL AND verified_at IS NULL"
        ),
        {"at": now, "p": phone},
    )
    code = new_code()
    otp_id = conn.execute(
        text(
            "INSERT INTO phone_otp (phone_number, code_hash, issued_at, expires_at) "
            "VALUES (:p, :h, :at, :exp) RETURNING otp_id"
        ),
        {"p": phone, "h": hash_code(secret, phone, code), "at": now, "exp": now + CODE_TTL},
    ).scalar_one()
    _access_log(conn, now, "OTP_SENT", client_ip, f"phone={mask_phone(phone)}")
    conn.commit()  # the issue is recorded before the message leaves, so a lost message still counts against the limits

    try:
        sender.send_otp(phone, code, int(CODE_TTL.total_seconds()))
    except Exception as exc:  # noqa: BLE001 - provider errors are never shown to the caller
        conn.execute(
            text("UPDATE phone_otp SET invalidated_at = :at WHERE otp_id = :id"),
            {"at": now, "id": uuid.UUID(str(otp_id))},
        )
        _access_log(conn, now, "OTP_FAILED", client_ip, f"phone={mask_phone(phone)} reason=SEND_ERROR")
        conn.commit()
        message = "인증번호를 보내지 못했습니다. 잠시 후 다시 시도하세요"
        raise AppError(INTERNAL_ERROR, message, status_code=503) from exc


def _invalid(field_code: str = "invalid_or_expired") -> AppError:
    return AppError(
        VALIDATION_FAILED, _INVALID_CODE_MESSAGE, field_errors=[FieldError("code", field_code, _INVALID_CODE_MESSAGE)]
    )


# @trace FR-AUTH-27
def verify_code(
    conn: Connection, *, secret: str, now: datetime, phone: str, code: str, client_ip: str | None
) -> str:
    """Confirm the number and return a one-time ``signup_token`` bound to this number (ADR-0169 #2).

    Every failure is the same 400 (no oracle about why). A repeated confirmation of the same code replaces the token.
    """
    _lock_number(conn, phone)
    row = (
        conn.execute(
            text(
                "SELECT otp_id, code_hash, expires_at, attempt_count, invalidated_at, verified_at, consumed_at "
                "FROM phone_otp WHERE phone_number = :p ORDER BY issued_at DESC LIMIT 1 FOR UPDATE"
            ),
            {"p": phone},
        )
        .mappings()
        .first()
    )
    masked = mask_phone(phone)
    if row is None or row["invalidated_at"] is not None or row["consumed_at"] is not None or now >= row["expires_at"]:
        reason = "NO_CODE" if row is None else "INVALID_OR_EXPIRED"
        _access_log(conn, now, "OTP_FAILED", client_ip, f"phone={masked} reason={reason}")
        conn.commit()
        raise _invalid()

    matches = hmac.compare_digest(row["code_hash"], hash_code(secret, phone, code))
    if not matches:
        if row["verified_at"] is not None:  # already confirmed: a wrong re-entry must not destroy the confirmation
            _access_log(conn, now, "OTP_FAILED", client_ip, f"phone={masked} reason=WRONG_AFTER_VERIFIED")
            conn.commit()
            raise _invalid()
        attempts = int(row["attempt_count"]) + 1
        invalidate = attempts >= MAX_WRONG_ATTEMPTS
        conn.execute(
            text(
                "UPDATE phone_otp SET attempt_count = :n, "
                "invalidated_at = CASE WHEN :inv THEN CAST(:at AS timestamptz) ELSE invalidated_at END "
                "WHERE otp_id = :id"
            ),
            {"n": attempts, "inv": invalidate, "at": now, "id": row["otp_id"]},
        )
        note = " INVALIDATED" if invalidate else ""
        _access_log(conn, now, "OTP_FAILED", client_ip, f"phone={masked} attempt={attempts}{note}")
        conn.commit()
        raise _invalid()

    token = new_signup_token()
    conn.execute(
        text(
            "UPDATE phone_otp SET verified_at = COALESCE(verified_at, CAST(:at AS timestamptz)), "
            "token_hash = :th, token_purpose = 'SIGNUP' WHERE otp_id = :id"
        ),
        {"at": now, "th": hash_token(token), "id": row["otp_id"]},
    )
    if row["verified_at"] is None:
        # FR-AUTH-27: the confirmation is recorded on the account that owns this number, if there already is one
        conn.execute(
            text("UPDATE app_user SET phone_verified_at = :at WHERE phone_number = :p AND is_active"),
            {"at": now, "p": phone},
        )
    conn.commit()
    return token
