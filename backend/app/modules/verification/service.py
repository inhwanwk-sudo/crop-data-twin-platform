"""Verification request / approve / reject (WO-105; FR-AUTH-08/10/17).

* Type rules (FR-AUTH-10, BMD-0016): ``SELF_DECLARATION`` exists only for a joint farming organisation without legal
  personality; a joint farming organisation is verified either by ``CORP_REG_NO`` (legal entity) or by self declaration.
* The identifier is masked before it is stored (the column is ``external_id_value_masked``); a self declaration has no
  identifier, so nothing is stored for it (the declaration content has no column: design gap, see RESULT-WO-105).
* Approval: another ACCOUNT_VERIFY holder than the requester (API spec AF-03); a self declaration only by
  the platform SYS_ADMIN (``primary_role_code``, BMD-0016 step 3). The requester is the actor of the CREATE audit row
  (no requester column in DDL, PD-104).
* The account's verification status is not stored on ``farm_business``; it is the status of its latest verification.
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
from app.modules.verification.schemas import VerificationCreate

ENTITY = "farm_business_verification"
JOINT = "JOINT_FARMING_ORG"
SELF = "SELF_DECLARATION"
_COLS = (
    "verification_id, farm_business_id, verification_type, external_id_value_masked, verification_status, "
    "verified_by, verified_at, created_at"
)
_KEYS = (
    "verification_id", "farm_business_id", "verification_type", "external_id_value_masked", "verification_status",
    "verified_by", "verified_at", "created_at",
)


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def body_of(row: Any) -> dict[str, Any]:
    r = row._mapping if hasattr(row, "_mapping") else row
    return {k: audit.to_jsonable(r[k]) for k in _KEYS}


def row_farm(conn: Connection, verification_id: uuid.UUID) -> tuple[uuid.UUID, str] | None:
    row = conn.execute(
        text("SELECT farm_business_id, verification_type FROM farm_business_verification WHERE verification_id = :v"),
        {"v": verification_id},
    ).first()
    return None if row is None else (uuid.UUID(str(row[0])), str(row[1]))


def is_platform_admin(conn: Connection, app_user_id: uuid.UUID) -> bool:
    return bool(
        conn.execute(
            text("SELECT 1 FROM app_user WHERE app_user_id = :u AND is_active AND primary_role_code = 'SYS_ADMIN'"),
            {"u": app_user_id},
        ).first()
    )


_LIST_SQL = """
SELECT v.verification_id, v.farm_business_id, v.verification_type, v.external_id_value_masked, v.verification_status,
       v.created_at AS requested_at, v.verified_at AS processed_at, fb.business_name,
       req.app_user_id AS requested_by, req.user_id AS requested_by_user_id,
       prc.app_user_id AS processed_by, prc.user_id AS processed_by_user_id
  FROM farm_business_verification v
  JOIN farm_business fb ON fb.farm_business_id = v.farm_business_id
  LEFT JOIN app_user req ON req.app_user_id = (
        SELECT a.performed_by FROM audit_log a
         WHERE a.entity_type = :entity AND a.entity_id = v.verification_id AND a.action_type = 'CREATE'
         ORDER BY a.performed_at LIMIT 1)
  LEFT JOIN app_user prc ON prc.app_user_id = v.verified_by
 WHERE (CAST(:farm AS uuid) IS NULL OR v.farm_business_id = CAST(:farm AS uuid))
   AND (CAST(:status AS text) IS NULL OR v.verification_status = CAST(:status AS text))
   AND (NOT :self_only OR v.verification_type = :self_type)
 ORDER BY v.created_at DESC, v.verification_id DESC
"""


def list_verifications(
    conn: Connection, *, farm_id: uuid.UUID | None, status: str | None, self_only: bool
) -> list[dict[str, Any]]:
    """Verification rows for the account screen (ADR-0170 #2). Only the stored masked value is returned (a self
    declaration has none), never an identifier; the requester is the actor of the CREATE audit row (PD-104).
    ``self_only`` is the platform SYS_ADMIN's manual-approval queue (BMD-0016): self declarations of all accounts,
    with the account name."""
    rows = conn.execute(
        text(_LIST_SQL),
        {"entity": ENTITY, "farm": farm_id, "status": status, "self_only": self_only, "self_type": SELF},
    ).mappings()
    out: list[dict[str, Any]] = []
    for r in rows:
        item: dict[str, Any] = {
            "verification_id": str(r["verification_id"]),
            "farm_business_id": str(r["farm_business_id"]),
            "verification_type": r["verification_type"],
            "external_id_value_masked": r["external_id_value_masked"],
            "verification_status": r["verification_status"],
            "requested_by": None if r["requested_by"] is None else str(r["requested_by"]),
            "requested_by_user_id": r["requested_by_user_id"],
            "requested_at": audit.to_jsonable(r["requested_at"]),
            "processed_by": None if r["processed_by"] is None else str(r["processed_by"]),
            "processed_by_user_id": r["processed_by_user_id"],
            "processed_at": audit.to_jsonable(r["processed_at"]),
        }
        if self_only:
            item["business_name"] = r["business_name"]
        out.append(item)
    return out


def create(
    conn: Connection, farm_id: uuid.UUID, actor: uuid.UUID, actor_role: str, body: VerificationCreate
) -> dict[str, Any]:
    btype = conn.execute(
        text("SELECT business_type FROM farm_business WHERE farm_business_id = :f FOR SHARE"), {"f": farm_id}
    ).scalar()
    if btype is None:
        raise AppError(NOT_FOUND, "resource not found")
    vt = body.verification_type
    if vt == SELF and btype != JOINT:
        raise _bad("verification_type", "self_declaration_only_for_joint_org",
                   "자기신고 검증은 비법인 공동영농조직만 사용할 수 있습니다(BMD-0016)")
    if btype == JOINT and vt not in ("CORP_REG_NO", SELF):
        raise _bad("verification_type", "not_for_joint_org",
                   "공동영농조직은 법인등록번호(법인격 보유) 또는 자기신고(비법인)로 검증합니다(FR-AUTH-10)")
    masked = None if vt == SELF else mask_identifier(body.external_id_value, vt)
    vid = conn.execute(
        text("INSERT INTO farm_business_verification (farm_business_id, verification_type, external_id_value_masked) "
             "VALUES (:f, :t, :m) RETURNING verification_id"),
        {"f": farm_id, "t": vt, "m": masked},
    ).scalar_one()
    row = conn.execute(
        text(f"SELECT {_COLS} FROM farm_business_verification WHERE verification_id = :v"), {"v": vid}
    ).one()
    audit.record(conn, ENTITY, vid, "CREATE", None, body_of(row), None, actor, actor_role)
    return body_of(row)


def _requester(conn: Connection, verification_id: uuid.UUID) -> uuid.UUID | None:
    v = conn.execute(
        text("SELECT performed_by FROM audit_log WHERE entity_type = :e AND entity_id = :i AND action_type = 'CREATE' "
             "ORDER BY performed_at LIMIT 1"),
        {"e": ENTITY, "i": verification_id},
    ).scalar()
    return None if v is None else uuid.UUID(str(v))


def decide(
    conn: Connection, verification_id: uuid.UUID, actor: uuid.UUID, actor_role: str, *, approve: bool,
    reason: str | None,
) -> dict[str, Any]:
    row = conn.execute(
        text(f"SELECT {_COLS} FROM farm_business_verification WHERE verification_id = :v FOR UPDATE"),
        {"v": verification_id},
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    if _requester(conn, verification_id) == actor:
        raise AppError(PERMISSION_DENIED, "요청자 본인은 검증을 승인·반려할 수 없습니다")
    if row.verification_type == SELF and not is_platform_admin(conn, actor):
        raise AppError(PERMISSION_DENIED, "비법인 조직의 자기신고는 시스템관리자(SYS_ADMIN)만 승인·반려할 수 있습니다")
    if row.verification_status != "PENDING":
        raise AppError(INVALID_STATE_TRANSITION, f"이미 처리된 검증입니다({row.verification_status})")
    new = "APPROVED" if approve else "REJECTED"
    conn.execute(
        text("UPDATE farm_business_verification SET verification_status = :s, verified_by = :u, verified_at = now() "
             "WHERE verification_id = :v"),
        {"s": new, "u": actor, "v": verification_id},
    )
    after = conn.execute(
        text(f"SELECT {_COLS} FROM farm_business_verification WHERE verification_id = :v"), {"v": verification_id}
    ).one()
    audit.record(conn, ENTITY, verification_id, "APPROVE" if approve else "REJECT", body_of(row), body_of(after),
                 reason, actor, actor_role)
    return body_of(after)
