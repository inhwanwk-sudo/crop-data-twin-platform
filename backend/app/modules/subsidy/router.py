"""Subsidy endpoint (API spec Core v1.26 section 9; WO-302).

* ``POST /cost-logs/subsidies``   COST_CREATE (FR-COST-04, FR-COST-07) register a subsidy: type (3 codes), free-text
  name, amount. FARM_OWNER only (the permission code is shared with the other cost writes; the owner rule is the
  service's).

Money endpoint by decision of the coordinator (like ``POST /cost-logs``): ``IdempotentRoute`` and
``require_operational_account``. Correction and cancel of a subsidy row go through ``PATCH /cost-logs/{id}`` and
``POST /cost-logs/{id}/cancel`` (cost module). The router commits once. No ``from __future__ import annotations``:
FastAPI must see real annotation objects.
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
from app.modules.subsidy import gates, schemas, service

router = APIRouter(tags=["subsidy"])
money = APIRouter(tags=["subsidy"], route_class=IdempotentRoute)

HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | frozenset({"amount"})

_db = Depends(auth_db)
_create = Depends(require_permission("COST_CREATE", state_check=require_operational_account))


# @trace FR-COST-04, FR-COST-07
@money.post("/cost-logs/subsidies", status_code=201)
def create_subsidy(
    body: schemas.SubsidyCreate, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    ctx_farm, _scope = gates.cycle_context(
        conn, ctx, body.crop_cycle_id, "COST_CREATE", state_check=require_operational_account
    )
    result = service.create_subsidy(conn, ctx_farm, body)
    conn.commit()
    return filter_sensitive(ctx_farm.sensitive_roles, result, HIDDEN_FOR_FIELD_WORKER)


router.include_router(money)
