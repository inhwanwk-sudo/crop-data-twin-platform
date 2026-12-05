"""Varieties and the code-detail change history (API spec Core v1.26 section 1; WO-102).

FR-MASTER-02: a variety always carries a confidence grade (A/B/C) and a review status, so an unconfirmed variety is
never shown as a confirmed value. FR-MASTER-09: crops are registered through WO-101; here the variety cancel path
(``review_status = DEPRECATED``, reason required, audited, no physical delete) and the cancelled-out-of-lists rule.
FR-MASTER-04: ``GET /code-details/{id}/history`` is read from ``audit_log`` (no dedicated history table, API spec).

Assumptions (RESULT-WO-102): GETs need ``CODE_MASTER_VIEW`` (same reasoning as ADR-0166: selection lists for crop
cycles); writes need ``CODE_MASTER_MANAGE``. ``variety_code`` carries no hyphen (ADR-0159) and is frozen once a crop
cycle uses it.
"""
from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from app.core import audit, cancel
from app.core.errors import INVALID_STATE_TRANSITION, NOT_FOUND, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, require_permission
from app.modules.auth.deps import auth_db
from app.modules.variety.schemas import CancelBody, VarietyCreate, VarietyUpdate

router = APIRouter(tags=["variety"])

_manage = Depends(require_permission("CODE_MASTER_MANAGE"))
_view = Depends(require_permission("CODE_MASTER_VIEW"))
_db = Depends(auth_db)


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _role(ctx: AuthzContext) -> str | None:
    return sorted(ctx.roles)[0] if ctx.roles else None


def _json(row: dict[str, Any]) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in row.items()}


def _variety(conn: Connection, variety_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    r = conn.execute(
        text("SELECT * FROM crop_variety WHERE variety_id = :v" + (" FOR UPDATE" if lock else "")), {"v": variety_id}
    ).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def _crop(conn: Connection, crop_id: uuid.UUID) -> dict[str, Any]:
    r = conn.execute(
        text("SELECT crop_id, cancelled_at FROM crop_master WHERE crop_id = :c"), {"c": crop_id}
    ).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def _no_hyphen(value: str) -> None:
    if "-" in value:
        raise _bad(
            "variety_code", "hyphen_not_allowed", "하이픈(-)은 사용할 수 없습니다(crop_cycle_id 구성요소, ADR-0159)"
        )


def _duplicate() -> AppError:
    return _bad("variety_code", "duplicate", "이 작물에 이미 등록된 품종코드입니다")


def _dump(row: dict[str, Any]) -> dict[str, Any]:
    """Grade and status are always in the response (create requires both), so a DRAFT variety never looks confirmed."""
    return _json(row)


# @trace FR-MASTER-02, FR-MASTER-09
@router.get("/crops/{crop_id}/varieties")
def list_varieties(
    crop_id: uuid.UUID, include_cancelled: bool = False, _ctx: AuthzContext = _view, conn: Connection = _db
) -> dict[str, Any]:
    _crop(conn, crop_id)
    rows = conn.execute(
        text(
            """SELECT * FROM crop_variety WHERE crop_id = :c AND (:inc OR review_status <> 'DEPRECATED')
                ORDER BY variety_code"""
        ),
        {"c": crop_id, "inc": include_cancelled},
    ).mappings()
    return {"items": [_dump(dict(r)) for r in rows]}


# @trace FR-MASTER-02
@router.get("/varieties/{variety_id}")
def get_variety(variety_id: uuid.UUID, _ctx: AuthzContext = _view, conn: Connection = _db) -> dict[str, Any]:
    return _dump(_variety(conn, variety_id))


# @trace FR-MASTER-02
@router.post("/crops/{crop_id}/varieties", status_code=201)
def create_variety(
    crop_id: uuid.UUID, body: VarietyCreate, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    crop = _crop(conn, crop_id)
    if crop["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 작물에는 품종을 등록할 수 없습니다.")
    _no_hyphen(body.variety_code)
    if conn.execute(
        text("SELECT 1 FROM crop_variety WHERE crop_id = :c AND variety_code = :v"),
        {"c": crop_id, "v": body.variety_code},
    ).first():
        raise _duplicate()
    try:
        new_id = conn.execute(
            text(
                """INSERT INTO crop_variety (crop_id, variety_code, variety_name, confidence_level, review_status,
                                             attributes)
                   VALUES (:c, :v, :n, :cl, :rs, CAST(:a AS jsonb)) RETURNING variety_id"""
            ),
            {"c": crop_id, "v": body.variety_code, "n": body.variety_name, "cl": body.confidence_level,
             "rs": body.review_status, "a": json.dumps(body.attributes, ensure_ascii=False)},
        ).scalar_one()
    except IntegrityError as exc:
        conn.rollback()
        if getattr(exc.orig, "pgcode", None) == "23505":
            raise _duplicate() from exc
        raise
    after = _variety(conn, new_id)
    audit.record(conn, "crop_variety", new_id, "CREATE", None, after, None, ctx.user_id, _role(ctx))
    conn.commit()
    return _dump(after)


# @trace FR-MASTER-02
@router.patch("/varieties/{variety_id}")
def update_variety(
    variety_id: uuid.UUID, body: VarietyUpdate, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    before = _variety(conn, variety_id, lock=True)
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        return _dump(before)
    if before["review_status"] == "DEPRECATED":
        raise AppError(INVALID_STATE_TRANSITION, "사용 종료된 품종은 수정할 수 없습니다.")
    if "variety_code" in changes and changes["variety_code"] != before["variety_code"]:
        _no_hyphen(changes["variety_code"])
        if conn.execute(text("SELECT 1 FROM crop_cycle WHERE variety_id = :v LIMIT 1"), {"v": variety_id}).first():
            raise AppError(INVALID_STATE_TRANSITION, "작형이 있는 품종의 variety_code는 변경할 수 없습니다.")
        if conn.execute(
            text("SELECT 1 FROM crop_variety WHERE crop_id = :c AND variety_code = :v"),
            {"c": before["crop_id"], "v": changes["variety_code"]},
        ).first():
            raise _duplicate()
    params: dict[str, Any] = {k: v for k, v in changes.items() if k != "attributes"}
    sets = [f"{k} = :{k}" for k in params]
    if "attributes" in changes:
        sets.append("attributes = CAST(:attributes AS jsonb)")
        params["attributes"] = json.dumps(changes["attributes"], ensure_ascii=False)
    try:
        conn.execute(
            text(f"UPDATE crop_variety SET {', '.join(sets)}, updated_at = now() WHERE variety_id = :_id"),
            {**params, "_id": variety_id},
        )
    except IntegrityError as exc:
        conn.rollback()
        if getattr(exc.orig, "pgcode", None) == "23505":
            raise _duplicate() from exc
        raise
    after = _variety(conn, variety_id)
    audit.record(conn, "crop_variety", variety_id, "UPDATE", before, after, None, ctx.user_id, _role(ctx))
    conn.commit()
    return _dump(after)


# @trace FR-MASTER-02, FR-MASTER-09
@router.post("/varieties/{variety_id}/cancel")
def cancel_variety(
    variety_id: uuid.UUID, body: CancelBody, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    reason = cancel.require_reason(body)
    after = cancel.cancel_with_status(
        conn, "crop_variety", "variety_id", variety_id, status_column="review_status", to_status="DEPRECATED",
        allowed_from=("DRAFT", "REVIEWED", "APPROVED"), reason=reason, actor_user=ctx.user_id, actor_role=_role(ctx),
    )
    conn.commit()
    return after


# @trace FR-MASTER-04
@router.get("/code-details/{detail_id}/history")
def code_detail_history(detail_id: uuid.UUID, _ctx: AuthzContext = _view, conn: Connection = _db) -> dict[str, Any]:
    """Change history of one code detail, oldest first: the ``audit_log`` rows of ``entity_type='code_detail'``."""
    if conn.execute(text("SELECT 1 FROM code_detail WHERE detail_id = :d"), {"d": detail_id}).first() is None:
        raise AppError(NOT_FOUND, "resource not found")
    rows = conn.execute(
        text(
            """SELECT audit_log_id, entity_type, entity_id, action_type, before_value, after_value, reason,
                      performed_by, performed_at, actor_role
                 FROM audit_log WHERE entity_type = 'code_detail' AND entity_id = :d
                ORDER BY performed_at, audit_log_id"""
        ),
        {"d": detail_id},
    ).mappings()
    return {"items": [_json(dict(r)) for r in rows]}
