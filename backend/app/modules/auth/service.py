"""Login, refresh rotation with reuse detection, logout, access log (ADR-0081, ADR-0020, ADR-0090).

Every function takes its own ``Connection`` and commits explicitly: failure paths (failed-login counter, lock,
reuse revocation, access_log) must persist even though the request ends in an error response, so the request-scoped
rollback-on-exception transaction of ``core.db.db_conn`` is not used here.
"""
from __future__ import annotations

import ipaddress
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit
from app.core.errors import (
    ACCOUNT_LOCKED,
    AUTH_INVALID,
    AUTH_REQUIRED,
    REFRESH_REUSED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.modules.auth import security

LOGIN_FAILED_MESSAGE = "사용자 ID 또는 비밀번호가 맞지 않습니다"  # same text for every login failure (ADR-0081 #5)
MAX_FAILED_LOGINS = 5
LOCK_MINUTES = 15
_IDENTIFIER_MAX = 64


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str
    expires_in: int = security.ACCESS_TOKEN_SECONDS
    must_change_password: bool = False


def normalize_ip(raw: str | None) -> str | None:
    """Return *raw* if it is an IP address (access_log.client_ip is INET), else None."""
    if not raw:
        return None
    try:
        return str(ipaddress.ip_address(raw))
    except ValueError:
        return None


def _log(
    conn: Connection,
    now: datetime,
    action: str,
    *,
    app_user_id: uuid.UUID | str | None,
    identifier: str | None,
    ip: str | None,
    detail: str | None = None,
) -> None:
    conn.execute(
        text(
            "INSERT INTO access_log (user_id, login_identifier, occurred_at, client_ip, action_code, detail) "
            "VALUES (:uid, :ident, :at, CAST(:ip AS inet), :action, :detail)"
        ),
        {
            "uid": str(app_user_id) if app_user_id else None,
            "ident": identifier[:_IDENTIFIER_MAX] if identifier else None,
            "at": now,
            "ip": ip,
            "action": action,
            "detail": detail,
        },
    )


def _insert_refresh(conn: Connection, now: datetime, app_user_id: uuid.UUID | str, family_id: str) -> str:
    token = security.new_refresh_token()
    conn.execute(
        text(
            "INSERT INTO auth_refresh_token (user_id, token_hash, family_id, issued_at, expires_at) "
            "VALUES (:uid, :h, :fam, :at, :exp)"
        ),
        {
            "uid": str(app_user_id),
            "h": security.hash_refresh_token(token),
            "fam": family_id,
            "at": now,
            "exp": now + timedelta(days=security.REFRESH_TOKEN_DAYS),
        },
    )
    return token


def _pair(
    secret: str,
    conn: Connection,
    now: datetime,
    app_user_id: uuid.UUID | str,
    family_id: str,
    must_change_password: bool = False,
) -> TokenPair:
    access = security.issue_access_token(secret, app_user_id, now)
    refresh_token = _insert_refresh(conn, now, app_user_id, family_id)
    return TokenPair(
        access_token=access.token, refresh_token=refresh_token, must_change_password=must_change_password
    )


# @trace FR-AUTH-13
def login(
    conn: Connection, *, secret: str, now: datetime, user_id: str, password: str, client_ip: str | None
) -> TokenPair:
    """Authenticate by user_id + password. Never reveals whether the account exists (ADR-0081 #5)."""
    row = (
        conn.execute(
            text(
                "SELECT app_user_id, password_hash, is_active, failed_login_count, locked_until, must_change_password "
                "FROM app_user WHERE user_id = :u FOR UPDATE"
            ),
            {"u": user_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        security.burn_password_check(password)
        _log(conn, now, "LOGIN_FAILED", app_user_id=None, identifier=user_id, ip=client_ip, detail="UNKNOWN_USER")
        conn.commit()
        raise AppError(AUTH_INVALID, LOGIN_FAILED_MESSAGE)

    uid = row["app_user_id"]
    failed = int(row["failed_login_count"])
    locked_until = row["locked_until"]

    if locked_until is not None and locked_until > now:
        _log(conn, now, "LOGIN_FAILED", app_user_id=uid, identifier=user_id, ip=client_ip, detail="LOCKED")
        conn.commit()
        raise AppError(ACCOUNT_LOCKED, "로그인 시도 횟수를 초과하여 계정이 잠겼습니다. 잠시 후 다시 시도하세요")
    if locked_until is not None:  # lock expired: start counting again
        failed = 0
        conn.execute(
            text("UPDATE app_user SET failed_login_count = 0, locked_until = NULL WHERE app_user_id = :id"),
            {"id": str(uid)},
        )

    if not row["is_active"]:
        security.burn_password_check(password)
        _log(conn, now, "LOGIN_FAILED", app_user_id=uid, identifier=user_id, ip=client_ip, detail="INACTIVE")
        conn.commit()
        raise AppError(AUTH_INVALID, LOGIN_FAILED_MESSAGE)

    if not security.verify_password(row["password_hash"], password):
        failed += 1
        lock_at = now + timedelta(minutes=LOCK_MINUTES) if failed >= MAX_FAILED_LOGINS else None
        conn.execute(
            text("UPDATE app_user SET failed_login_count = :n, locked_until = :lu WHERE app_user_id = :id"),
            {"n": failed, "lu": lock_at, "id": str(uid)},
        )
        detail = f"FAILED_COUNT={failed}"
        _log(conn, now, "LOGIN_FAILED", app_user_id=uid, identifier=user_id, ip=client_ip, detail=detail)
        if lock_at is not None:
            _log(conn, now, "ACCOUNT_LOCKED", app_user_id=uid, identifier=user_id, ip=client_ip, detail="LOCKED_15M")
        conn.commit()
        raise AppError(AUTH_INVALID, LOGIN_FAILED_MESSAGE)

    if failed != 0 or locked_until is not None:
        conn.execute(
            text("UPDATE app_user SET failed_login_count = 0, locked_until = NULL WHERE app_user_id = :id"),
            {"id": str(uid)},
        )
    pair = _pair(secret, conn, now, uid, str(uuid.uuid4()), bool(row["must_change_password"]))
    _log(conn, now, "LOGIN_SUCCESS", app_user_id=uid, identifier=None, ip=client_ip)
    conn.commit()
    return pair


def _revoke_family(conn: Connection, now: datetime, family_id: str, reason: str) -> int:
    res = conn.execute(
        text(
            "UPDATE auth_refresh_token SET revoked_at = :at, revoke_reason = :r "
            "WHERE family_id = :fam AND revoked_at IS NULL"
        ),
        {"at": now, "r": reason, "fam": str(family_id)},
    )
    return int(res.rowcount)


# @trace FR-AUTH-13
def refresh(conn: Connection, *, secret: str, now: datetime, refresh_token: str, client_ip: str | None) -> TokenPair:
    """Rotate: the presented token is consumed, a new one of the same family is issued.

    A token that was already consumed means theft or a replay: the whole family is revoked and the caller gets
    401 REFRESH_REUSED (ADR-0081 #3, API spec 14). Unknown, expired or revoked tokens are 401 AUTH_REQUIRED so the
    client goes back to the login screen (TOKEN_EXPIRED is reserved for access tokens, ADR-0160).
    """
    row = (
        conn.execute(
            text(
                "SELECT t.refresh_token_id, t.user_id, t.family_id, t.expires_at, t.used_at, t.revoked_at, "
                "u.is_active, u.must_change_password "
                "FROM auth_refresh_token t JOIN app_user u ON u.app_user_id = t.user_id "
                "WHERE t.token_hash = :h FOR UPDATE OF t"
            ),
            {"h": security.hash_refresh_token(refresh_token)},
        )
        .mappings()
        .first()
    )
    if row is None:
        conn.rollback()
        raise AppError(AUTH_REQUIRED, "인증이 필요합니다")
    uid, family = row["user_id"], str(row["family_id"])

    if row["used_at"] is not None:
        _revoke_family(conn, now, family, "REUSE_DETECTED")
        _log(conn, now, "REFRESH_REUSED", app_user_id=uid, identifier=None, ip=client_ip, detail="FAMILY_REVOKED")
        conn.commit()
        raise AppError(REFRESH_REUSED, "이미 사용된 토큰입니다. 다시 로그인하세요")
    if row["revoked_at"] is not None or row["expires_at"] <= now:
        conn.rollback()
        raise AppError(AUTH_REQUIRED, "인증이 필요합니다")
    if not row["is_active"]:
        _revoke_family(conn, now, family, "USER_INACTIVE")
        conn.commit()
        raise AppError(AUTH_REQUIRED, "인증이 필요합니다")

    conn.execute(
        text("UPDATE auth_refresh_token SET used_at = :at WHERE refresh_token_id = :id"),
        {"at": now, "id": str(row["refresh_token_id"])},
    )
    pair = _pair(secret, conn, now, uid, family, bool(row["must_change_password"]))
    conn.commit()
    return pair


# @trace FR-AUTH-13
def logout(conn: Connection, *, now: datetime, refresh_token: str, client_ip: str | None) -> None:
    """End the session the token belongs to (its whole family). Idempotent; unknown tokens are ignored."""
    row = (
        conn.execute(
            text("SELECT user_id, family_id FROM auth_refresh_token WHERE token_hash = :h"),
            {"h": security.hash_refresh_token(refresh_token)},
        )
        .mappings()
        .first()
    )
    if row is None:
        conn.rollback()
        return
    revoked = _revoke_family(conn, now, str(row["family_id"]), "LOGOUT")
    if revoked:
        _log(conn, now, "LOGOUT", app_user_id=row["user_id"], identifier=None, ip=client_ip)
    conn.commit()


# @trace FR-AUTH-28
def change_password(
    conn: Connection, *, now: datetime, app_user_id: uuid.UUID, current_password: str, new_password: str
) -> None:
    """ADR-0165 #2: verify the current password, store the new Argon2id hash, clear ``must_change_password``, revoke
    every refresh token of the user (all sessions log in again) and write ``audit_log`` (no password material).

    A wrong current password counts like a failed login (same 5-failure / 15-minute lock), so a stolen access token
    cannot be used to guess the password. ``access_log`` has no action code for this event (its CHECK is DDL-owned),
    so the audit row is the record; see RESULT-WO-103b.
    """
    row = (
        conn.execute(
            text(
                "SELECT password_hash, failed_login_count, locked_until FROM app_user "
                "WHERE app_user_id = :id FOR UPDATE"
            ),
            {"id": str(app_user_id)},
        )
        .mappings()
        .one()
    )
    if row["locked_until"] is not None and row["locked_until"] > now:
        conn.rollback()
        raise AppError(ACCOUNT_LOCKED, "시도 횟수를 초과하여 계정이 잠겼습니다. 잠시 후 다시 시도하세요")
    if not security.verify_password(row["password_hash"], current_password):
        failed = (0 if row["locked_until"] is not None else int(row["failed_login_count"])) + 1
        lock_at = now + timedelta(minutes=LOCK_MINUTES) if failed >= MAX_FAILED_LOGINS else None
        conn.execute(
            text("UPDATE app_user SET failed_login_count = :n, locked_until = :lu WHERE app_user_id = :id"),
            {"n": failed, "lu": lock_at, "id": str(app_user_id)},
        )
        conn.commit()
        raise AppError(
            VALIDATION_FAILED,
            "현재 비밀번호가 맞지 않습니다",
            field_errors=[FieldError("current_password", "incorrect", "현재 비밀번호가 맞지 않습니다")],
        )
    if security.verify_password(row["password_hash"], new_password):
        conn.rollback()
        raise AppError(
            VALIDATION_FAILED,
            "새 비밀번호는 현재 비밀번호와 달라야 합니다",
            field_errors=[FieldError("new_password", "same_as_current", "현재 비밀번호와 달라야 합니다")],
        )
    conn.execute(
        text(
            "UPDATE app_user SET password_hash = :h, must_change_password = FALSE, password_changed_at = :at, "
            "failed_login_count = 0, locked_until = NULL, updated_at = now(), updated_by = :id "
            "WHERE app_user_id = :id"
        ),
        {"h": security.hash_password(new_password), "at": now, "id": str(app_user_id)},
    )
    revoked = conn.execute(
        text(
            "UPDATE auth_refresh_token SET revoked_at = :at, revoke_reason = 'PASSWORD_CHANGED' "
            "WHERE user_id = :id AND revoked_at IS NULL"
        ),
        {"at": now, "id": str(app_user_id)},
    ).rowcount
    audit.record(
        conn, "app_user", app_user_id, "PASSWORD_CHANGE", {"credential": "SET"},
        {"credential": "CHANGED_BY_OWNER", "refresh_tokens_revoked": int(revoked)},
        "본인 비밀번호 변경(ADR-0165)", app_user_id, None,
    )
    conn.commit()
