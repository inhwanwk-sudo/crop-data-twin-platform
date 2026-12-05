"""Quality grade-change endpoints (API spec Extended v1.10 section 4 DOM-14, 0.5; WO-406).

* ``POST /quality-tests/{id}/grade-changes``               QUALITY_CREATE (FR-QUAL-04; reason, audit, one PENDING)
* ``GET /quality-grade-changes?status=PENDING``            QUALITY_VIEW (the approvers hold it too)
* ``GET /quality-tests/{id}/history``                      QUALITY_VIEW
* ``POST /quality-grade-changes/{history_id}/approve``     QUALITY_APPROVE, money/approval endpoint of 0.5.3:
  ``IdempotentRoute`` (Idempotency-Key required), prep accounts blocked (FR-AUTH-06), closing lock on ``test_date``
  (ADR-0178 section 1), requester != approver (ADR-0056, BMD-0017)
* ``POST /quality-grade-changes/{history_id}/reject``      QUALITY_APPROVE, same guards, ``reason`` required

The rows hold no money field. The router commits once. No ``from __future__ import annotations``: FastAPI needs real
annotations.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core.errors import VALIDATION_FAILED, AppError, FieldError
from app.core.idempotency import IdempotentRoute
from app.core.permissions import AuthzContext, require_permission
from app.modules.auth.deps import auth_db
from app.modules.quality_change import gates, schemas, service

_db = Depends(auth_db)
_list = Depends(require_permission("QUALITY_VIEW"))
_create_gate = Depends(gates.quality_test_gate("QUALITY_CREATE"))
_view_gate = Depends(gates.quality_test_gate("QUALITY_VIEW"))
_decide_gate = Depends(gates.history_gate("QUALITY_APPROVE"))

money = APIRouter(tags=["quality"], route_class=IdempotentRoute)
plain = APIRouter(tags=["quality"])


# @trace FR-QUAL-04
@plain.post("/quality-tests/{quality_test_id}/grade-changes", status_code=201)
def request_grade_change(
    quality_test_id: str, body: schemas.GradeChangeCreate, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _create_gate, conn: Connection = _db,
) -> Any:
    result = service.create_grade_change(conn, ctx, quality_test_id, body)
    conn.commit()
    return result


# @trace FR-QUAL-04
@plain.get("/quality-tests/{quality_test_id}/history")
def grade_change_history(
    quality_test_id: str, farm_business_id: uuid.UUID | None = None,
    limit: int = Query(service.DEFAULT_LIMIT, ge=1, le=service.MAX_LIMIT), offset: int = Query(0, ge=0),
    ctx: AuthzContext = _view_gate, conn: Connection = _db,
) -> Any:
    return service.history_for_api(conn, uuid.UUID(quality_test_id), limit=limit, offset=offset)


# @trace FR-QUAL-04
@plain.get("/quality-grade-changes")
def list_grade_changes(
    status: str | None = None, farm_business_id: uuid.UUID | None = None,
    limit: int = Query(service.DEFAULT_LIMIT, ge=1, le=service.MAX_LIMIT), offset: int = Query(0, ge=0),
    ctx: AuthzContext = _list, conn: Connection = _db,
) -> Any:
    wanted = service.parse_status(status)
    if ctx.farm_business_id is None:
        raise AppError(
            VALIDATION_FAILED, "farm_business_id is required",
            field_errors=[FieldError("farm_business_id", "required", "농가(영농경영계정)를 지정하세요")],
        )
    return service.list_for_api(conn, ctx, ctx.farm_business_id, wanted, limit=limit, offset=offset)


# @trace FR-QUAL-04
@money.post("/quality-grade-changes/{history_id}/approve")
def approve_grade_change(
    history_id: str, body: schemas.ApproveBody | None = None, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _decide_gate, conn: Connection = _db,
) -> Any:
    result = service.approve_grade_change(conn, ctx, history_id, body)
    conn.commit()
    return result


# @trace FR-QUAL-04
@money.post("/quality-grade-changes/{history_id}/reject")
def reject_grade_change(
    history_id: str, body: schemas.RejectBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _decide_gate, conn: Connection = _db,
) -> Any:
    result = service.reject_grade_change(conn, ctx, history_id, body)
    conn.commit()
    return result


router = APIRouter()
router.include_router(money)
router.include_router(plain)
