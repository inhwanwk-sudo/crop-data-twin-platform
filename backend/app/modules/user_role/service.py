"""Role grant / revoke and external-identifier lookup (WO-104; FR-AUTH-01, FR-AUTH-14).

Runs on the request connection; the router commits once. Rules and their sources:

* the target of a grant must be an ACTIVE member of the account (membership comes from sign-up/invitation, FR-AUTH-11);
* a duplicate active (user, account, role) is ``409 INVALID_STATE_TRANSITION`` (no other 409 code is registered); a role
  that was revoked earlier is re-activated on its row (DDL ``UNIQUE (user_id, farm_business_id, role_code)``), the
  earlier steps stay in ``audit_log``;
* revoke never deletes (ADR-0019): ``revoked_at/by`` + reason + audit; a role revoked twice is 409;
* FARM_OWNER cannot be revoked from the account's representative (ADR-0094 #2/#4, API spec 14 AF-17) nor from the last
  active FARM_OWNER (API spec 14, marked INFERENCE there, listed in the RESULT);
* SYS_ADMIN, a role that opens platform-level permissions inside an account, is handed out / taken back only by a
  SYS_ADMIN (conservative default, listed in the RESULT);
* ``app_user.primary_role_code`` is never written here (PD-27 #4).
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit
from app.core.errors import (
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.masking import mask_identifier
from app.core.permissions import AuthzContext
from app.modules.user_role.schemas import RoleGrantBody

SYS_ADMIN_ROLE = "SYS_ADMIN"
OWNER_ROLE = "FARM_OWNER"
EXTERNAL_ID_ENTITY = "EXTERNAL_ID_VIEW"  # API spec 14 / FR-AUTH-14: the literal entity_type of lookup records

_ROLE_COLUMNS = (
    "user_farm_role_id, user_id, farm_business_id, role_code, granted_at, granted_by, revoked_at, revoked_by"
)


def _role_of(ctx: AuthzContext) -> str:
    return sorted(ctx.roles)[0] if ctx.roles else "UNKNOWN"


def _body(row: Any) -> dict[str, Any]:
    r = row._mapping if hasattr(row, "_mapping") else row
    out = {k: audit.to_jsonable(r[k]) for k in ("user_farm_role_id", "farm_business_id", "role_code", "granted_at",
                                                "granted_by", "revoked_at", "revoked_by")}
    out["app_user_id"] = audit.to_jsonable(r["user_id"])  # user_farm_role.user_id holds app_user_id (UUID)
    return out


def _lock_farm(conn: Connection, farm_id: uuid.UUID) -> None:
    """Serialise role changes of one account (last-owner check, duplicate check)."""
    found = conn.execute(
        text("SELECT 1 FROM farm_business WHERE farm_business_id = :f FOR UPDATE"), {"f": farm_id}
    ).first()
    if found is None:
        raise AppError(NOT_FOUND, "resource not found")


def _need_sys_admin_for(role_code: str, ctx: AuthzContext) -> None:
    if role_code == SYS_ADMIN_ROLE and SYS_ADMIN_ROLE not in ctx.roles:
        raise AppError(PERMISSION_DENIED, "SYS_ADMIN 역할은 SYS_ADMIN만 부여·회수할 수 있습니다")


def role_row_farm(conn: Connection, app_user_id: uuid.UUID, user_farm_role_id: uuid.UUID) -> uuid.UUID | None:
    """Account of the role row of ``/users/{app_user_id}/roles/{user_farm_role_id}``; None if it is not that user's."""
    row = conn.execute(
        text("SELECT farm_business_id FROM user_farm_role WHERE user_farm_role_id = :r AND user_id = :u"),
        {"r": user_farm_role_id, "u": app_user_id},
    ).first()
    return None if row is None else uuid.UUID(str(row[0]))


# ---- grant ------------------------------------------------------------------------------------------------------

def grant_role(conn: Connection, ctx: AuthzContext, target_id: uuid.UUID, body: RoleGrantBody) -> dict[str, Any]:
    farm_id = body.farm_business_id
    _need_sys_admin_for(body.role_code, ctx)
    _lock_farm(conn, farm_id)
    target = conn.execute(
        text("SELECT 1 FROM app_user WHERE app_user_id = :u AND is_active"), {"u": target_id}
    ).first()
    if target is None:
        raise AppError(NOT_FOUND, "resource not found")
    member = conn.execute(
        text("SELECT 1 FROM user_farm_business WHERE user_id = :u AND farm_business_id = :f AND status = 'ACTIVE'"),
        {"u": target_id, "f": farm_id},
    ).first()
    if member is None:
        raise AppError(
            VALIDATION_FAILED, "target is not an active member of the account",
            field_errors=[FieldError("app_user_id", "not_a_member", "대상 사용자가 이 계정의 활성 구성원이 아닙니다")],
        )
    if body.data_scope_code is not None:
        seeded = conn.execute(
            text("SELECT 1 FROM role_data_scope WHERE role_code = :r AND data_scope_code = :s"),
            {"r": body.role_code, "s": body.data_scope_code},
        ).first()
        if seeded is None:
            raise AppError(
                VALIDATION_FAILED, "data_scope_code does not belong to the role",
                field_errors=[FieldError("data_scope_code", "not_for_role",
                                         "이 역할에 정의되지 않은 데이터 범위입니다(ADR-0041)")],
            )
    existing = conn.execute(
        text(f"SELECT {_ROLE_COLUMNS} FROM user_farm_role WHERE user_id = :u AND farm_business_id = :f "
             "AND role_code = :r FOR UPDATE"),
        {"u": target_id, "f": farm_id, "r": body.role_code},
    ).first()
    actor = ctx.user_id
    if existing is not None and existing.revoked_at is None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 부여된 역할입니다")
    if existing is None:
        new_id = conn.execute(
            text("INSERT INTO user_farm_role (user_id, farm_business_id, role_code, granted_by) "
                 "VALUES (:u, :f, :r, :a) RETURNING user_farm_role_id"),
            {"u": target_id, "f": farm_id, "r": body.role_code, "a": actor},
        ).scalar_one()
        before = None
    else:
        new_id = existing.user_farm_role_id
        before = _body(existing)
        conn.execute(
            text("UPDATE user_farm_role SET revoked_at = NULL, revoked_by = NULL, granted_at = now(), granted_by = :a "
                 "WHERE user_farm_role_id = :i"),
            {"a": actor, "i": new_id},
        )
    after_row = conn.execute(text(f"SELECT {_ROLE_COLUMNS} FROM user_farm_role WHERE user_farm_role_id = :i"),
                             {"i": new_id}).one()
    audit.record(conn, "user_farm_role", new_id, "GRANT", before, _body(after_row), None, actor, _role_of(ctx))
    return _body(after_row)


# ---- revoke -----------------------------------------------------------------------------------------------------

def revoke_role(
    conn: Connection, ctx: AuthzContext, target_id: uuid.UUID, user_farm_role_id: uuid.UUID, reason: str
) -> dict[str, Any]:
    farm_id = role_row_farm(conn, target_id, user_farm_role_id)
    if farm_id is None:
        raise AppError(NOT_FOUND, "resource not found")
    _lock_farm(conn, farm_id)
    row = conn.execute(
        text(f"SELECT {_ROLE_COLUMNS} FROM user_farm_role WHERE user_farm_role_id = :i FOR UPDATE"),
        {"i": user_farm_role_id},
    ).one()
    if row.revoked_at is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 회수된 역할입니다. 회수는 되돌릴 수 없고 다시 부여해야 합니다.")
    _need_sys_admin_for(row.role_code, ctx)
    if row.role_code == OWNER_ROLE:
        _assert_owner_can_go(conn, farm_id, target_id, user_farm_role_id)
    conn.execute(
        text("UPDATE user_farm_role SET revoked_at = now(), revoked_by = :a WHERE user_farm_role_id = :i"),
        {"a": ctx.user_id, "i": user_farm_role_id},
    )
    after = conn.execute(text(f"SELECT {_ROLE_COLUMNS} FROM user_farm_role WHERE user_farm_role_id = :i"),
                         {"i": user_farm_role_id}).one()
    audit.record(conn, "user_farm_role", user_farm_role_id, "REVOKE", _body(row), _body(after), reason, ctx.user_id,
                 _role_of(ctx))
    return _body(after)


def _assert_owner_can_go(conn: Connection, farm_id: uuid.UUID, target_id: uuid.UUID, role_row: uuid.UUID) -> None:
    rep = conn.execute(
        text("SELECT 1 FROM farm_business fb JOIN app_user u ON u.user_id = fb.representative_user_id "
             "WHERE fb.farm_business_id = :f AND u.app_user_id = :t"),
        {"f": farm_id, "t": target_id},
    ).first()
    if rep is not None:
        raise AppError(INVALID_STATE_TRANSITION,
                       "대표자의 FARM_OWNER 역할은 회수할 수 없습니다. 먼저 대표자를 이양하세요(ADR-0094).")
    others = conn.execute(
        text(
            """SELECT count(*) FROM user_farm_role ur
                 JOIN user_farm_business ub ON ub.user_id = ur.user_id AND ub.farm_business_id = ur.farm_business_id
                                           AND ub.status = 'ACTIVE'
                 JOIN app_user u ON u.app_user_id = ur.user_id AND u.is_active
                WHERE ur.farm_business_id = :f AND ur.role_code = 'FARM_OWNER' AND ur.revoked_at IS NULL
                  AND ur.user_farm_role_id <> :r"""
        ),
        {"f": farm_id, "r": role_row},
    ).scalar_one()
    if others == 0:
        raise AppError(INVALID_STATE_TRANSITION, "계정의 마지막 FARM_OWNER 역할은 회수할 수 없습니다.")


# ---- external identifier lookup (FR-AUTH-14) --------------------------------------------------------------------

def lookup_external_ids(conn: Connection, ctx: AuthzContext, target_id: uuid.UUID) -> dict[str, Any]:
    """Masked verification identifiers of the accounts the caller may verify (ACCOUNT_VERIFY) and the target belongs
    to. A permitted lookup is recorded; a target outside that scope is a plain 404 (nothing recorded)."""
    scope = [str(f) for f in ctx.farm_business_ids]
    shared = conn.execute(
        text(
            """SELECT ub.farm_business_id FROM user_farm_business ub
                 JOIN farm_business fb ON fb.farm_business_id = ub.farm_business_id AND fb.is_active
                 JOIN app_user u ON u.app_user_id = ub.user_id AND u.is_active
                WHERE ub.user_id = :t AND ub.status = 'ACTIVE' AND ub.farm_business_id = ANY(CAST(:f AS uuid[]))"""
        ),
        {"t": target_id, "f": scope},
    ).all()
    if not shared:  # unknown user, other account, removed member: one answer, no hint which (case: 403 or 404)
        raise AppError(NOT_FOUND, "resource not found")
    farm_ids = [str(r[0]) for r in shared]
    items = conn.execute(
        text(
            """SELECT verification_id, farm_business_id, verification_type, external_id_value_masked,
                      verification_status, created_at
                 FROM farm_business_verification WHERE farm_business_id = ANY(CAST(:f AS uuid[]))
                ORDER BY created_at, verification_id"""
        ),
        {"f": farm_ids},
    ).all()
    login = conn.execute(text("SELECT user_id FROM app_user WHERE app_user_id = :t"), {"t": target_id}).scalar_one()
    # one record per lookup: who looked at whom and which rows were returned, never the values themselves (ADR-0020)
    audit.record_event(
        conn, EXTERNAL_ID_ENTITY, target_id, "VIEW",
        {"farm_business_ids": sorted(farm_ids), "verification_ids": [str(r.verification_id) for r in items]},
        ctx.user_id, _role_of(ctx),
    )
    return {
        "app_user_id": str(target_id),
        "user_id": login,
        "items": [
            {
                "verification_id": str(r.verification_id),
                "farm_business_id": str(r.farm_business_id),
                "verification_type": r.verification_type,
                "external_id_value_masked": mask_identifier(r.external_id_value_masked, r.verification_type),
                "verification_status": r.verification_status,
            }
            for r in items
        ],
    }
