"""Temporary password, unlock and platform-wide user search (FR-AUTH-28, FR-AUTH-29; ADR-0091, ADR-0117, PD-31).

Passwords: only an Argon2id hash is stored; the temporary password exists in the response of the issuing call and
nowhere else (not in ``audit_log``, ``access_log`` or logs). Issuing revokes every refresh token of the target. Each
action writes ``audit_log`` (target, actor, reason) and ``access_log`` (ADR-0091 #6).

@trace FR-AUTH-28
@trace FR-AUTH-29
"""
from __future__ import annotations

import secrets
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit
from app.core.errors import INVALID_STATE_TRANSITION, NOT_FOUND, PERMISSION_DENIED, AppError
from app.core.masking import mask_phone
from app.core.permissions import SYS_ADMIN_ROLE, AuthzContext, authorize
from app.modules.auth import security

RESET_PERMISSION = "ACCOUNT_PASSWORD_RESET"
SEARCH_LIMIT = 100
# no look-alike characters (0/O, 1/l/I): the owner reads this out to the member
_TEMP_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
TEMP_PASSWORD_LENGTH = 14
_DENIED = "접근 권한이 없습니다"


def is_sys_admin(conn: Connection, app_user_id: uuid.UUID) -> bool:
    """Active account whose ``primary_role_code`` is SYS_ADMIN (PD-31: role gate, no separate Permission code)."""
    return bool(
        conn.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM app_user "
                "WHERE app_user_id = :id AND is_active AND primary_role_code = :r)"
            ),
            {"id": app_user_id, "r": SYS_ADMIN_ROLE},
        ).scalar()
    )


def require_sys_admin(conn: Connection, app_user_id: uuid.UUID) -> None:
    if not is_sys_admin(conn, app_user_id):
        raise AppError(PERMISSION_DENIED, _DENIED)


def new_temporary_password() -> str:
    return "".join(secrets.choice(_TEMP_ALPHABET) for _ in range(TEMP_PASSWORD_LENGTH))


def _reset_scope(conn: Connection, caller: uuid.UUID) -> AuthzContext | None:
    """None when the caller is a platform SYS_ADMIN (``primary_role_code``, ADR-0171 #2: with or without a farm
    membership, representative-only path). Otherwise the farm-bound authorization of ACCOUNT_PASSWORD_RESET
    (FARM_OWNER, ADR-0169 #1 target limit); anyone else gets 403."""
    if _sys_admin_holds_reset(conn, caller):  # ADR-0171 #2: the account attribute decides, membership or not
        return None
    return authorize(conn, caller, RESET_PERMISSION, None)


def _sys_admin_holds_reset(conn: Connection, caller: uuid.UUID) -> bool:
    return is_sys_admin(conn, caller) and bool(
        conn.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM role_permission rp "
                "JOIN permission p ON p.permission_id = rp.permission_id "
                "WHERE rp.role_code = :r AND p.permission_code = :c)"
            ),
            {"r": SYS_ADMIN_ROLE, "c": RESET_PERMISSION},
        ).scalar()
    )


def _is_owner(conn: Connection, app_user_id: uuid.UUID, login_user_id: str) -> bool:
    """FARM_OWNER holder (active membership, unrevoked role) or representative of an active farm."""
    return bool(
        conn.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM user_farm_role r JOIN user_farm_business ub "
                "ON ub.user_id = r.user_id AND ub.farm_business_id = r.farm_business_id "
                "WHERE r.user_id = :u AND r.role_code = 'FARM_OWNER' AND r.revoked_at IS NULL "
                "AND ub.status = 'ACTIVE') "
                "OR EXISTS (SELECT 1 FROM farm_business WHERE representative_user_id = :l AND is_active)"
            ),
            {"u": app_user_id, "l": login_user_id},
        ).scalar()
    )


# @trace FR-AUTH-28
def issue_temporary_password(conn: Connection, *, caller: uuid.UUID, target_id: uuid.UUID, now: datetime) -> str:
    """Owner -> member of the owner's farm (ADR-0091 #2); SYS_ADMIN -> a farm representative (ADR-0091 #3)."""
    ctx = _reset_scope(conn, caller)
    target = (
        conn.execute(
            text(
                "SELECT app_user_id, user_id, is_active, primary_role_code FROM app_user "
                "WHERE app_user_id = :id FOR UPDATE"
            ),
            {"id": target_id},
        )
        .mappings()
        .first()
    )
    if target is None:
        raise AppError(NOT_FOUND, "사용자를 찾을 수 없습니다")
    # never oneself (there is no self-service reset), never a platform administrator
    if target_id == caller or target["primary_role_code"] == SYS_ADMIN_ROLE:
        raise AppError(PERMISSION_DENIED, _DENIED)

    allowed = False
    if ctx is not None and _is_owner(conn, target_id, target["user_id"]):
        # ADR-0172 #1 (QA-D-038): an owner never issues to another owner (representative included); that is the
        # SYS_ADMIN path (representative) or the target's own OTP flow.
        raise AppError(PERMISSION_DENIED, _DENIED)
    if ctx is not None:
        # ADR-0169 #1 (QA-D-022): every active membership of the target must be in the caller's farms. A user who also
        # belongs to another farm (e.g. its owner) can only reset the password through the own OTP flow.
        allowed = bool(
            conn.execute(
                text(
                    "SELECT EXISTS (SELECT 1 FROM user_farm_business ub WHERE ub.user_id = :t AND ub.status = 'ACTIVE' "
                    "AND ub.farm_business_id = ANY(CAST(:farms AS uuid[]))) "
                    "AND NOT EXISTS (SELECT 1 FROM user_farm_business ub "
                    "WHERE ub.user_id = :t AND ub.status = 'ACTIVE' "
                    "AND NOT (ub.farm_business_id = ANY(CAST(:farms AS uuid[]))))"
                ),
                {"t": target_id, "farms": [str(f) for f in ctx.farm_business_ids]},
            ).scalar()
        )
    else:  # SYS_ADMIN: only the representative of a farm (the owner who forgot the password)
        allowed = bool(
            conn.execute(
                text("SELECT EXISTS (SELECT 1 FROM farm_business WHERE representative_user_id = :u AND is_active)"),
                {"u": target["user_id"]},
            ).scalar()
        )
    if not allowed:
        raise AppError(PERMISSION_DENIED, _DENIED)
    if not target["is_active"]:
        raise AppError(INVALID_STATE_TRANSITION, "비활성 계정에는 임시 비밀번호를 발급할 수 없습니다")

    temp = new_temporary_password()
    conn.execute(
        text("UPDATE app_user SET password_hash = :h, must_change_password = TRUE, updated_at = now(), "
            "updated_by = :by WHERE app_user_id = :id"),
        {"h": security.hash_password(temp), "by": caller, "id": target_id},
    )
    revoked = conn.execute(
        text(
            "UPDATE auth_refresh_token SET revoked_at = :at, revoke_reason = 'PASSWORD_RESET' "
            "WHERE user_id = :id AND revoked_at IS NULL"
        ),
        {"at": now, "id": target_id},
    ).rowcount
    role = "SYS_ADMIN" if ctx is None else "FARM_OWNER"
    audit.record(
        conn, "app_user", target_id, "PASSWORD_RESET", {"credential": "SET"},
        {"credential": "TEMPORARY_ISSUED", "refresh_tokens_revoked": int(revoked)},
        "임시 비밀번호 발급(ADR-0091)", caller, role,
    )
    conn.execute(
        text(
            "INSERT INTO access_log (user_id, login_identifier, occurred_at, action_code, detail) "
            "VALUES (:u, NULL, :at, 'PASSWORD_TEMP_ISSUED', :d)"
        ),
        {"u": target_id, "at": now, "d": f"by={caller}"},
    )
    conn.commit()
    return temp


# @trace FR-AUTH-28
def unlock(conn: Connection, *, caller: uuid.UUID, target_id: uuid.UUID, now: datetime) -> dict[str, Any]:
    row = (
        conn.execute(
            text(
                "SELECT app_user_id, failed_login_count, locked_until FROM app_user "
                "WHERE app_user_id = :id FOR UPDATE"
            ),
            {"id": target_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise AppError(NOT_FOUND, "사용자를 찾을 수 없습니다")
    conn.execute(
        text(
            "UPDATE app_user SET failed_login_count = 0, locked_until = NULL, updated_at = now(), updated_by = :by "
            "WHERE app_user_id = :id"
        ),
        {"by": caller, "id": target_id},
    )
    audit.record(
        conn, "app_user", target_id, "UNLOCK",
        {"failed_login_count": row["failed_login_count"], "locked_until": row["locked_until"]},
        {"failed_login_count": 0, "locked_until": None},
        "계정 잠금 해제(ADR-0091)", caller, "SYS_ADMIN",
    )
    conn.execute(
        text(
            "INSERT INTO access_log (user_id, login_identifier, occurred_at, action_code, detail) "
            "VALUES (:u, NULL, :at, 'ACCOUNT_UNLOCKED', :d)"
        ),
        {"u": target_id, "at": now, "d": f"by={caller}"},
    )
    conn.commit()
    return {"app_user_id": str(target_id), "failed_login_count": 0, "locked_until": None}


def _like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# @trace FR-AUTH-29
def search_users(
    conn: Connection, *, now: datetime, q: str | None, user_id: str | None, username: str | None,
    phone_number: str | None,
) -> list[dict[str, Any]]:
    """Partial-match search, conditions OR-combined; no condition -> empty (never list everybody).

    ``q`` is a convenience that applies the term to all three columns. Phone terms are matched on digits, so
    ``010-1234`` and ``1234`` both work. The phone number is returned masked (ADR-0020 section on external
    identifiers / ADR-0093 masking), and no credential column is selected.
    """
    clauses: list[str] = []
    params: dict[str, Any] = {"lim": SEARCH_LIMIT}

    def add_text(column: str, key: str, term: str | None) -> None:
        if term and term.strip():
            clauses.append(f"{column} ILIKE :{key} ESCAPE '\\'")
            params[key] = _like(term.strip())

    def add_phone(term: str | None, key: str) -> None:
        digits = "".join(ch for ch in (term or "") if ch.isdigit())
        if digits:
            clauses.append(f"phone_number LIKE :{key}")
            params[key] = f"%{digits}%"

    add_text("user_id", "uid", user_id)
    add_text("username", "uname", username)
    add_phone(phone_number, "ph")
    if q and q.strip():
        add_text("user_id", "q_uid", q)
        add_text("username", "q_uname", q)
        add_phone(q, "q_ph")
    if not clauses:
        return []
    rows = conn.execute(
        text(
            "SELECT app_user_id, user_id, username, phone_number, is_active, phone_verified_at, locked_until, "
            "failed_login_count, created_at FROM app_user WHERE "
            + " OR ".join(clauses)
            + " ORDER BY user_id LIMIT :lim"
        ),
        params,
    ).mappings()
    items: list[dict[str, Any]] = []
    for r in rows:
        locked = r["locked_until"] is not None and r["locked_until"] > now
        items.append(
            {
                "app_user_id": str(r["app_user_id"]),
                "user_id": r["user_id"],
                "username": r["username"],
                "phone_number": mask_phone(r["phone_number"]),
                "is_active": bool(r["is_active"]),
                "phone_verified_at": audit.to_jsonable(r["phone_verified_at"]),
                "locked": locked,
                "locked_until": audit.to_jsonable(r["locked_until"]) if locked else None,
                "created_at": audit.to_jsonable(r["created_at"]),
            }
        )
    return items

