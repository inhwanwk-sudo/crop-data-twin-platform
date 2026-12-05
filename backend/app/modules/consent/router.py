"""Farm data policy and consent endpoints (API spec Core v1.26 section 14.1; FR-CONSENT-01..04).

* ``GET   /farm-businesses/{id}/data-policy``     CONSENT_VIEW
* ``PATCH /farm-businesses/{id}/data-policy``     CONSENT_MANAGE (FARM_OWNER), reason required, audit before/after
* ``GET   /farm-businesses/{id}/consents``        CONSENT_VIEW (history + current state per type)
* ``POST  /farm-businesses/{id}/consents``        CONSENT_MANAGE, a new row (granted_at)
* ``POST  /farm-businesses/{id}/consents/revoke`` CONSENT_MANAGE, a new row (revoked_at); no edit/delete endpoint exists

Consent records are append-only (ADR-0019/0074). The router commits once; the service never commits.
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core import cancel
from app.core.permissions import AuthzContext, require_permission
from app.modules.auth.deps import auth_db
from app.modules.consent import service
from app.modules.consent.schemas import ConsentBody, DataPolicyPatch

router = APIRouter(tags=["consent"])

_db = Depends(auth_db)
_view = Depends(require_permission("CONSENT_VIEW", farm_required=True))
_manage = Depends(require_permission("CONSENT_MANAGE", farm_required=True))


def _role(ctx: AuthzContext) -> str:
    return sorted(ctx.roles)[0] if ctx.roles else "UNKNOWN"


def _reason(body: ConsentBody) -> str | None:
    """``reason?`` is optional in the spec; a blank string is stored as no reason."""
    if body.reason is None:
        return None
    return body.reason.strip() or None


# @trace FR-CONSENT-01
@router.get("/farm-businesses/{farm_business_id}/data-policy")
def get_data_policy(farm_business_id: uuid.UUID, ctx: AuthzContext = _view, conn: Connection = _db) -> dict[str, Any]:
    return service.get_policy(conn, farm_business_id)


# @trace FR-CONSENT-01
@router.patch("/farm-businesses/{farm_business_id}/data-policy")
def patch_data_policy(farm_business_id: uuid.UUID, body: DataPolicyPatch, ctx: AuthzContext = _manage,
                      conn: Connection = _db) -> dict[str, Any]:
    reason = cancel.require_reason(body)
    result = service.change_policy(conn, farm_business_id, ctx.user_id, _role(ctx), body.data_use_scope, reason)
    conn.commit()
    return result


# @trace FR-CONSENT-02, FR-CONSENT-03
@router.get("/farm-businesses/{farm_business_id}/consents")
def list_consents(farm_business_id: uuid.UUID, ctx: AuthzContext = _view, conn: Connection = _db) -> dict[str, Any]:
    return service.list_consents(conn, farm_business_id)


# @trace FR-CONSENT-02, FR-CONSENT-04
@router.post("/farm-businesses/{farm_business_id}/consents", status_code=201)
def grant_consent(farm_business_id: uuid.UUID, body: ConsentBody, ctx: AuthzContext = _manage,
                  conn: Connection = _db) -> dict[str, Any]:
    result = service.grant(conn, farm_business_id, ctx.user_id, _role(ctx), body.consent_type, _reason(body))
    conn.commit()
    return result


# @trace FR-CONSENT-03
@router.post("/farm-businesses/{farm_business_id}/consents/revoke", status_code=201)
def revoke_consent(farm_business_id: uuid.UUID, body: ConsentBody, ctx: AuthzContext = _manage,
                   conn: Connection = _db) -> dict[str, Any]:
    result = service.revoke(conn, farm_business_id, ctx.user_id, _role(ctx), body.consent_type, _reason(body))
    conn.commit()
    return result
