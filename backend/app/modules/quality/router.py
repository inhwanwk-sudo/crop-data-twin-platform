"""Quality endpoints (API spec Extended v1.10 section 4 DOM-14; WO-405).

* ``POST /quality-tests``                       QUALITY_CREATE (FR-QUAL-01, FR-QUAL-02)
* ``PATCH /quality-tests/{id}``                 QUALITY_CREATE (FR-QUAL-01; measured values only, reason, audit)
* ``POST /quality-tests/{id}/cancel``           QUALITY_CREATE (FR-QUAL-01; reason, audit)
* ``GET /quality-tests?crop_cycle_id=&harvest_log_id=``   QUALITY_VIEW (FR-QUAL-01)
* ``GET /quality-tests/{id}``                   QUALITY_VIEW (FR-QUAL-01)
* ``GET /crop-cycles/{id}/quality-rates``       QUALITY_VIEW (FR-QUAL-03)

The grade systems (FR-QUAL-05/06) are managed with the Core ``/code-details`` endpoints (spec section 9), so there is no
route for them here. Grade change requests and approvals are WO-406. None of these is a money/approval endpoint of
API spec 0.5.3, so no ``IdempotentRoute``. The rows hold no money field. The router commits once. This module
deliberately has no ``from __future__ import annotations``: FastAPI must see real annotation objects.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize, require_permission
from app.modules.auth.deps import auth_db
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.quality import gates, schemas, service

router = APIRouter(tags=["quality"])

_db = Depends(auth_db)
_create = Depends(require_permission("QUALITY_CREATE"))
_list = Depends(require_permission("QUALITY_VIEW"))
_write_row = Depends(gates.quality_gate("QUALITY_CREATE"))
_view_row = Depends(gates.quality_gate("QUALITY_VIEW"))
_view_cycle = Depends(gates.cycle_gate("QUALITY_VIEW"))


# @trace FR-QUAL-01, FR-QUAL-02
@router.post("/quality-tests", status_code=201)
def create_quality_test(
    body: schemas.QualityCreate, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    result = service.create_quality_test(conn, ctx, body)
    conn.commit()
    return result


# @trace FR-QUAL-01
@router.get("/quality-tests")
def list_quality_tests(
    crop_cycle_id: str | None = None, harvest_log_id: str | None = None, farm_business_id: uuid.UUID | None = None,
    include_cancelled: bool = False, limit: int = Query(service.DEFAULT_LIMIT, ge=1, le=service.MAX_LIMIT),
    offset: int = Query(0, ge=0), ctx: AuthzContext = _list, conn: Connection = _db,
) -> Any:
    cycle, harvest = service.parse_list_query(crop_cycle_id=crop_cycle_id, harvest_log_id=harvest_log_id)
    farm = ctx.farm_business_id
    if cycle is not None:  # the cycle names the account
        try:
            cycle_farm = get_cycle_scope(conn, cycle).farm_business_id
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다") from exc
        if cycle_farm is None or (farm is not None and farm != cycle_farm):
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
        farm = cycle_farm
    if farm is None:
        raise AppError(
            VALIDATION_FAILED, "farm_business_id or crop_cycle_id is required",
            field_errors=[FieldError("farm_business_id", "required", "농가(영농경영계정) 또는 작형을 지정하세요")],
        )
    ctx_farm = authorize(conn, ctx.user_id, "QUALITY_VIEW", farm)
    if cycle is not None:
        ensure_cycle_access(conn, ctx_farm, cycle)
    return service.list_for_api(conn, farm, cycle, harvest, include_cancelled=include_cancelled, limit=limit,
                                offset=offset)


# @trace FR-QUAL-01
@router.get("/quality-tests/{quality_test_id}")
def get_quality_test(
    quality_test_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view_row,
    conn: Connection = _db,
) -> Any:
    return service.get_quality_test(conn, quality_test_id)


# @trace FR-QUAL-01, FR-QUAL-02
@router.patch("/quality-tests/{quality_test_id}")
def correct_quality_test(
    quality_test_id: str, body: schemas.QualityPatch, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.update_quality_test(conn, ctx, quality_test_id, body)
    conn.commit()
    return result


# @trace FR-QUAL-01
@router.post("/quality-tests/{quality_test_id}/cancel")
def cancel_quality_test(
    quality_test_id: str, body: schemas.CancelBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.cancel_quality_test(conn, ctx, quality_test_id, body.reason)
    conn.commit()
    return result


# @trace FR-QUAL-03
@router.get("/crop-cycles/{crop_cycle_id}/quality-rates")
def get_quality_rates(
    crop_cycle_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view_cycle,
    conn: Connection = _db,
) -> Any:
    return service.quality_rates_of_cycle(conn, crop_cycle_id)
