"""Invitation rules (WO-106; FR-AUTH-11, FR-AUTH-24, ADR-0054/0071/0072/0092, PD-27 #4).

Runs on the request connection; the router commits once (and also after the lazy EXPIRED write that precedes a 409).

* send: ``expires_at = invited_at + 6 days`` from the injected clock; one live PENDING invitation per (account, number);
  a PENDING row past its expiry does not count (ADR-0072 #5); response and audit hold the masked number only.
* expiry is judged when somebody acts (accept/decline write ``EXPIRED`` then 409; lists show it without writing).
  ``expire_invitations`` is the 03:00 sweep and gives the same result.
* accept: only the logged-in user whose VERIFIED phone number equals the invited number; creates / reactivates the
  membership and the role in one transaction. The invited role is checked again (never SYS_ADMIN / FARM_OWNER) and
  ``app_user.primary_role_code`` is never written.
* withdraw (cancel): the sender (permission ACCOUNT_INVITE of the account), reason required, PENDING or EXPIRED only.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit
from app.core.errors import (
    CONFLICT,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.masking import mask_phone
from app.core.permissions import AuthzContext
from app.modules.invitation.schemas import (
    FULL_INVITER_ROLES,
    INVITABLE_ROLES,
    LIMITED_INVITER_ROLES,
    InvitationCreate,
)

EXPIRY = timedelta(days=6)  # ADR-0072 #1
ENTITY = "farm_business_invitation"
STATUSES = ("PENDING", "ACCEPTED", "DECLINED", "EXPIRED", "CANCELLED")
_DENIED = "접근 권한이 없습니다"
_COLUMNS = ("invitation_id, farm_business_id, invited_phone_number, invited_role_code, invited_by, status, "
            "invited_at, expires_at, responded_at")


class InvitationExpired(AppError):
    """409 raised AFTER the row was set to EXPIRED: the router must commit that write before answering."""

    def __init__(self) -> None:
        super().__init__(INVALID_STATE_TRANSITION, "초대가 만료되었습니다")


def _role_of(ctx: AuthzContext) -> str:
    return sorted(ctx.roles)[0] if ctx.roles else "UNKNOWN"


def effective_status(row: Any, now: datetime) -> str:
    """A PENDING row past ``expires_at`` reads as EXPIRED (ADR-0072 #4); nothing is written."""
    return "EXPIRED" if row["status"] == "PENDING" and now > row["expires_at"] else str(row["status"])


def view(row: Any, now: datetime) -> dict[str, Any]:
    r = row._mapping if hasattr(row, "_mapping") else row
    return {
        "invitation_id": str(r["invitation_id"]),
        "farm_business_id": str(r["farm_business_id"]),
        "invited_phone_number": mask_phone(r["invited_phone_number"]),
        "invited_role_code": r["invited_role_code"],
        "invited_by": None if r["invited_by"] is None else str(r["invited_by"]),
        "status": effective_status(r, now),
        "invited_at": r["invited_at"].isoformat(),
        "expires_at": r["expires_at"].isoformat(),
        "responded_at": None if r["responded_at"] is None else r["responded_at"].isoformat(),
    }


def _audit_state(row: Any) -> dict[str, Any]:
    """Audit values: ids, role and status only; the number is masked (ADR-0020, ADR-0030)."""
    r = row._mapping if hasattr(row, "_mapping") else row
    return {
        "invitation_id": audit.to_jsonable(r["invitation_id"]),
        "farm_business_id": audit.to_jsonable(r["farm_business_id"]),
        "invited_phone_number": mask_phone(r["invited_phone_number"]),
        "invited_role_code": r["invited_role_code"],
        "status": r["status"],
        "expires_at": audit.to_jsonable(r["expires_at"]),
        "responded_at": audit.to_jsonable(r["responded_at"]),
    }


def _load(conn: Connection, invitation_id: uuid.UUID, *, lock: bool = False) -> Any:
    row = conn.execute(
        text(f"SELECT {_COLUMNS} FROM {ENTITY} WHERE invitation_id = :i" + (" FOR UPDATE" if lock else "")),
        {"i": invitation_id},
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return row


def invitation_farm(conn: Connection, invitation_id: uuid.UUID) -> uuid.UUID | None:
    f = conn.execute(text(f"SELECT farm_business_id FROM {ENTITY} WHERE invitation_id = :i"),
                     {"i": invitation_id}).scalar()
    return None if f is None else uuid.UUID(str(f))


def _digits(value: str | None) -> str:
    return re.sub(r"\D", "", value or "")


# ---- send / list ------------------------------------------------------------------------------------------------

def send(conn: Connection, ctx: AuthzContext, farm_id: uuid.UUID, body: InvitationCreate, now: datetime
         ) -> dict[str, Any]:
    if not (ctx.roles & set(FULL_INVITER_ROLES)) and body.invited_role_code not in LIMITED_INVITER_ROLES:
        raise AppError(  # ADR-0169 #3 (QA-D-024): the inviter's own reach caps the role he can hand out
            PERMISSION_DENIED, "이 역할로는 해당 역할을 초대할 수 없습니다",
            field_errors=[FieldError("invited_role_code", "role_not_allowed_for_inviter",
                                     "FIELD_WORKER·CONSULTANT만 초대할 수 있습니다")],
        )
    locked = conn.execute(text("SELECT 1 FROM farm_business WHERE farm_business_id = :f FOR UPDATE"),
                          {"f": farm_id}).first()  # serialises the duplicate check of one account
    if locked is None:
        raise AppError(NOT_FOUND, "resource not found")
    dup = conn.execute(
        text(f"SELECT 1 FROM {ENTITY} WHERE farm_business_id = :f AND invited_phone_number = :p "
             "AND status = 'PENDING' AND expires_at >= :now"),
        {"f": farm_id, "p": body.invited_phone_number, "now": now},
    ).first()
    if dup is not None:
        raise AppError(
            CONFLICT, "같은 번호의 대기 중인 초대가 있습니다",
            field_errors=[FieldError("invited_phone_number", "pending_exists", "이미 대기 중인 초대가 있습니다")],
        )
    row = conn.execute(
        text(f"INSERT INTO {ENTITY} (farm_business_id, invited_phone_number, invited_role_code, invited_by, status, "
             f"invited_at, expires_at) VALUES (:f, :p, :r, :u, 'PENDING', :at, :exp) RETURNING {_COLUMNS}"),
        {"f": farm_id, "p": body.invited_phone_number, "r": body.invited_role_code, "u": ctx.user_id, "at": now,
         "exp": now + EXPIRY},
    ).mappings().one()
    audit.record(conn, ENTITY, row["invitation_id"], "CREATE", None, _audit_state(row), None, ctx.user_id,
                 _role_of(ctx))
    return view(row, now)


def list_for_farm(conn: Connection, farm_id: uuid.UUID, status: str | None, now: datetime) -> dict[str, Any]:
    if status is not None and status not in STATUSES:
        raise AppError(VALIDATION_FAILED, "invalid status",
                       field_errors=[FieldError("status", "invalid", "허용되지 않는 상태입니다")])
    rows = conn.execute(
        text(f"SELECT {_COLUMNS} FROM {ENTITY} WHERE farm_business_id = :f ORDER BY invited_at DESC, invitation_id"),
        {"f": farm_id},
    ).mappings().all()
    items = [view(r, now) for r in rows]
    if status is not None:
        items = [i for i in items if i["status"] == status]
    return {"items": items}


# ---- the invitee ------------------------------------------------------------------------------------------------

def _require_invitee(conn: Connection, user_id: uuid.UUID, row: Any) -> None:
    """ADR-0092 / ADR-0071 #2: the logged-in user's VERIFIED phone number must equal the invited number, else 403."""
    me = conn.execute(
        text("SELECT phone_number, phone_verified_at FROM app_user WHERE app_user_id = :u AND is_active"),
        {"u": user_id},
    ).first()
    if (me is None or me.phone_verified_at is None or not me.phone_number
            or _digits(me.phone_number) != _digits(row["invited_phone_number"])):
        raise AppError(PERMISSION_DENIED, _DENIED)


def _guard_pending(conn: Connection, user_id: uuid.UUID, row: Any, now: datetime) -> None:
    if row["status"] != "PENDING":
        raise AppError(INVALID_STATE_TRANSITION, f"이미 처리된 초대입니다({row['status']})")
    if now > row["expires_at"]:  # lazy expiry (ADR-0072 #3): write EXPIRED, router commits, then 409
        after = conn.execute(
            text(f"UPDATE {ENTITY} SET status = 'EXPIRED' WHERE invitation_id = :i RETURNING {_COLUMNS}"),
            {"i": row["invitation_id"]},
        ).mappings().one()
        audit.record(conn, ENTITY, row["invitation_id"], "EXPIRE", _audit_state(row), _audit_state(after), None,
                     user_id, row["invited_role_code"])
        raise InvitationExpired()


def accept(conn: Connection, user_id: uuid.UUID, invitation_id: uuid.UUID, now: datetime) -> dict[str, Any]:
    row = _load(conn, invitation_id, lock=True)
    _require_invitee(conn, user_id, row)
    _guard_pending(conn, user_id, row, now)
    role = row["invited_role_code"]
    if role not in INVITABLE_ROLES:  # PD-27 #4: an invitation can never create SYS_ADMIN (or an owner)
        raise AppError(PERMISSION_DENIED, _DENIED)
    farm_id = row["farm_business_id"]
    farm = conn.execute(text("SELECT is_active FROM farm_business WHERE farm_business_id = :f FOR UPDATE"),
                        {"f": farm_id}).first()
    if farm is None or not farm.is_active:
        raise AppError(INVALID_STATE_TRANSITION, "영농경영계정이 사용 중지되어 수락할 수 없습니다")
    conn.execute(
        text("INSERT INTO user_farm_business (user_id, farm_business_id, status, joined_at) "
             "VALUES (:u, :f, 'ACTIVE', :at) ON CONFLICT (user_id, farm_business_id) "
             "DO UPDATE SET status = 'ACTIVE', joined_at = EXCLUDED.joined_at "
             "WHERE user_farm_business.status <> 'ACTIVE'"),
        {"u": user_id, "f": farm_id, "at": now},
    )
    existing = conn.execute(
        text("SELECT user_farm_role_id, revoked_at FROM user_farm_role "
             "WHERE user_id = :u AND farm_business_id = :f AND role_code = :r FOR UPDATE"),
        {"u": user_id, "f": farm_id, "r": role},
    ).first()
    if existing is None:
        role_row_id = conn.execute(
            text("INSERT INTO user_farm_role (user_id, farm_business_id, role_code, granted_at, granted_by) "
                 "VALUES (:u, :f, :r, :at, :by) RETURNING user_farm_role_id"),
            {"u": user_id, "f": farm_id, "r": role, "at": now, "by": row["invited_by"]},
        ).scalar_one()
        audit.record(conn, "user_farm_role", role_row_id, "GRANT", None,
                     {"role_code": role, "farm_business_id": str(farm_id), "via": "invitation"}, None, user_id, role)
    else:
        role_row_id = existing.user_farm_role_id
        if existing.revoked_at is not None:
            conn.execute(
                text("UPDATE user_farm_role SET revoked_at = NULL, revoked_by = NULL, granted_at = :at, "
                     "granted_by = :by WHERE user_farm_role_id = :i"),
                {"at": now, "by": row["invited_by"], "i": role_row_id},
            )
            audit.record(conn, "user_farm_role", role_row_id, "GRANT", {"revoked": True},
                         {"role_code": role, "farm_business_id": str(farm_id), "via": "invitation"}, None, user_id,
                         role)
    after = conn.execute(
        text(f"UPDATE {ENTITY} SET status = 'ACCEPTED', responded_at = :at WHERE invitation_id = :i "
             f"RETURNING {_COLUMNS}"),
        {"at": now, "i": invitation_id},
    ).mappings().one()
    audit.record(conn, ENTITY, invitation_id, "ACCEPT", _audit_state(row), _audit_state(after), None, user_id, role)
    out = view(after, now)
    out["user_farm_role_id"] = str(role_row_id)
    out["role_code"] = role
    return out


def decline(conn: Connection, user_id: uuid.UUID, invitation_id: uuid.UUID, reason: str | None, now: datetime
            ) -> dict[str, Any]:
    row = _load(conn, invitation_id, lock=True)
    _require_invitee(conn, user_id, row)
    _guard_pending(conn, user_id, row, now)
    after = conn.execute(
        text(f"UPDATE {ENTITY} SET status = 'DECLINED', responded_at = :at WHERE invitation_id = :i "
             f"RETURNING {_COLUMNS}"),
        {"at": now, "i": invitation_id},
    ).mappings().one()
    audit.record(conn, ENTITY, invitation_id, "DECLINE", _audit_state(row), _audit_state(after), reason, user_id,
                 row["invited_role_code"])
    return view(after, now)


# ---- the sender -------------------------------------------------------------------------------------------------

def cancel(conn: Connection, ctx: AuthzContext, invitation_id: uuid.UUID, reason: str, now: datetime
           ) -> dict[str, Any]:
    row = _load(conn, invitation_id, lock=True)
    if row["invited_by"] is None or uuid.UUID(str(row["invited_by"])) != ctx.user_id:
        raise AppError(PERMISSION_DENIED, "초대를 발송한 사용자만 회수할 수 있습니다")
    if row["status"] not in ("PENDING", "EXPIRED"):  # spec 0.0.10: an expired invitation can be withdrawn too
        raise AppError(INVALID_STATE_TRANSITION, f"회수할 수 없는 상태입니다({row['status']})")
    after = conn.execute(
        text(f"UPDATE {ENTITY} SET status = 'CANCELLED', responded_at = :at WHERE invitation_id = :i "
             f"RETURNING {_COLUMNS}"),
        {"at": now, "i": invitation_id},
    ).mappings().one()
    audit.record(conn, ENTITY, invitation_id, "CANCEL", _audit_state(row), _audit_state(after), reason, ctx.user_id,
                 _role_of(ctx))
    return view(after, now)


# ---- sweep (worker job invitation_expiry_sweep, daily 03:00, ADR-0083) ------------------------------------------

def expire_invitations(conn: Connection, now: datetime | None = None) -> int:
    """Set every PENDING invitation past ``expires_at`` to EXPIRED; same result as the lazy judgement. Returns the
    count. Does not commit (the caller owns the transaction). No audit row: a system action with no actor."""
    from datetime import UTC

    at = now if now is not None else datetime.now(UTC)
    res = conn.execute(
        text(f"UPDATE {ENTITY} SET status = 'EXPIRED' WHERE status = 'PENDING' AND expires_at < :now"),
        {"now": at},
    )
    return int(res.rowcount or 0)
