"""Crop-cycle endpoints (API spec Core v1.26 section 3 DOM-03, ADR-0156 section 2; WO-201).

* ``POST /crop-cycles``                        CROP_CYCLE_CREATE   (FR-CYCLE-01/02/04/05/07/08)
* ``GET /crop-cycles?status=&field_id=&crop_id=``  CROP_CYCLE_VIEW (FR-CYCLE-06; FIELD_WORKER: assigned cycles only)
* ``GET /crop-cycles/{id}``                    CROP_CYCLE_VIEW     (no FR, PD-09 helper)
* ``PATCH /crop-cycles/{id}``                  CROP_CYCLE_UPDATE   (FR-CYCLE-07, targets only)
* ``POST /crop-cycles/{id}/transitions``       CROP_CYCLE_UPDATE   (FR-CYCLE-03)
* ``GET /crop-cycles/{id}/history``            CROP_CYCLE_VIEW     (FR-CYCLE-03)

No money/approval endpoint here (no ``IdempotentRoute``). The router commits once. This module deliberately has no
``from __future__ import annotations``: ``sensitive_response`` wraps the GET handlers, and FastAPI must see real
annotation objects instead of strings resolved against the wrapper's module.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, sensitive_response
from app.modules.auth.deps import auth_db
from app.modules.crop_cycle import gates, schemas, service

router = APIRouter(tags=["crop_cycle"])

# FR-AUTH-04 minimum plus the profit target: a target profit is a profit figure the field worker must not read.
HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | {"target_revenue_amount"}

_db = Depends(auth_db)
_create = Depends(require_permission("CROP_CYCLE_CREATE", farm_required=True))
_list = Depends(require_permission("CROP_CYCLE_VIEW", field_param="field_id", farm_required=True))
_view_row = Depends(gates.cycle_gate("CROP_CYCLE_VIEW"))
_update_row = Depends(gates.cycle_gate("CROP_CYCLE_UPDATE"))


# @trace FR-CYCLE-01, FR-CYCLE-02, FR-CYCLE-04, FR-CYCLE-05, FR-CYCLE-07, FR-CYCLE-08
@router.post("/crop-cycles", status_code=201)
def create_crop_cycle(
    body: schemas.CycleCreate, farm_business_id: uuid.UUID, ctx: AuthzContext = _create, conn: Connection = _db
) -> dict[str, Any]:
    result = service.create_cycle(conn, ctx, farm_business_id, body)
    conn.commit()
    return result


# @trace FR-CYCLE-06
@router.get("/crop-cycles")
@sensitive_response(HIDDEN_FOR_FIELD_WORKER)
def list_crop_cycles(
    status: str | None = None, field_id: uuid.UUID | None = None, crop_id: uuid.UUID | None = None,
    farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _list, conn: Connection = _db,
) -> dict[str, Any]:
    assert ctx.farm_business_id is not None  # farm_required=True: the account is named or follows from the field
    return {"items": service.list_cycles(conn, ctx, ctx.farm_business_id, field_id=field_id, status=status,
                                         crop_id=crop_id)}


# @trace FR-CYCLE-06
@router.get("/crop-cycles/{crop_cycle_id}")
@sensitive_response(HIDDEN_FOR_FIELD_WORKER)
def get_crop_cycle(
    crop_cycle_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view_row,
    conn: Connection = _db,
) -> dict[str, Any]:
    return service.get_crop_cycle(conn, crop_cycle_id)


# @trace FR-CYCLE-07
@router.patch("/crop-cycles/{crop_cycle_id}")
def update_crop_cycle(
    crop_cycle_id: str, body: schemas.CyclePatch, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _update_row, conn: Connection = _db,
) -> dict[str, Any]:
    result = service.update_cycle(conn, ctx, crop_cycle_id, body)
    conn.commit()
    return result


# @trace FR-CYCLE-03, FR-CYCLE-06
@router.post("/crop-cycles/{crop_cycle_id}/transitions")
def transition_crop_cycle(
    crop_cycle_id: str, body: schemas.TransitionBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _update_row, conn: Connection = _db,
) -> dict[str, Any]:
    result = service.transition_status(
        conn, crop_cycle_id=crop_cycle_id, new_status=body.new_status, reason=body.reason, actor_user=ctx.user_id,
        actor_role=service.actor_role(ctx),
    )
    conn.commit()
    return result


# @trace FR-CYCLE-03
@router.get("/crop-cycles/{crop_cycle_id}/history")
def get_crop_cycle_history(
    crop_cycle_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view_row,
    conn: Connection = _db,
) -> dict[str, Any]:
    return service.list_history(conn, crop_cycle_id)
