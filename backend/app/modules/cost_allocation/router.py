"""Cost-allocation endpoints (API spec Core v1.26 section 9, section 0.5.3; WO-302).

* ``POST /cost-logs/allocations``                              COST_CREATE (FR-COST-03) split a shared cost over cycles
* ``PUT /cost-logs/allocations/{allocation_group_id}``         COST_CREATE (FR-COST-09) re-allocate the whole group
* ``POST /cost-logs/allocations/{allocation_group_id}/cancel`` COST_CREATE (FR-COST-09, FR-AUTH-25) cancel the group

All three are money endpoints: ``IdempotentRoute`` (header required, same key + same body replays, other body 409, none
400) and ``require_operational_account`` (a prep account is 403). The PUT also needs ``expected_updated_at`` (409
CONCURRENT_UPDATE). The router commits once. No ``from __future__ import annotations``: FastAPI must see real
annotation objects.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core.idempotency import IdempotentRoute
from app.core.permissions import AuthzContext, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.core.state_check import require_operational_account
from app.modules.auth.deps import auth_db
from app.modules.cost_allocation import gates, schemas, service

router = APIRouter(tags=["cost-allocation"])
money = APIRouter(tags=["cost-allocation"], route_class=IdempotentRoute)

HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | frozenset({"amount", "live_amount", "group_amount"})

_db = Depends(auth_db)
_create = Depends(require_permission("COST_CREATE", state_check=require_operational_account))
_group = Depends(gates.group_gate("COST_CREATE", state_check=require_operational_account))


def _hide(ctx: AuthzContext, data: Any) -> Any:
    return filter_sensitive(ctx.sensitive_roles, data, HIDDEN_FOR_FIELD_WORKER)


# @trace FR-COST-03
@money.post("/cost-logs/allocations", status_code=201)
def create_allocation(
    body: schemas.AllocationCreate, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    ctx_farm, _farm = gates.targets_context(
        conn, ctx, body.target_crop_cycle_ids, "COST_CREATE", state_check=require_operational_account
    )
    result = service.create_allocation(conn, ctx_farm, body)
    conn.commit()
    return _hide(ctx_farm, result)


# @trace FR-COST-09
@money.put("/cost-logs/allocations/{allocation_group_id}")
def reallocate(
    allocation_group_id: str, body: schemas.AllocationUpdate, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _group, conn: Connection = _db,
) -> Any:
    result = service.reallocate(conn, ctx, allocation_group_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-COST-09
@money.post("/cost-logs/allocations/{allocation_group_id}/cancel")
def cancel_allocation(
    allocation_group_id: str, body: schemas.AllocationCancel, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _group, conn: Connection = _db,
) -> Any:
    result = service.cancel_allocation(conn, ctx, allocation_group_id, body)
    conn.commit()
    return _hide(ctx, result)


router.include_router(money)
