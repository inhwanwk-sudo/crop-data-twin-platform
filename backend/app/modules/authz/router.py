"""GET /role-permissions, GET /role-data-scopes (API spec Core v1.26 section 14, FR-AUTH-18, ADR-0041).

Read-only views of the DDL 18 seed (``role_permission``, ``role_data_scope``). Permission: AUTH_ROLE_GRANT
(FARM_OWNER, SYS_ADMIN). The optional ``farm_business_id`` query parameter puts the call under account scope: a user
who does not belong to that farm gets 403 even if they hold the role elsewhere. Writes (SYS_ADMIN only per the spec)
are not part of this WO.
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext, require_permission
from app.modules.auth.deps import auth_db

router = APIRouter(tags=["authz"])

_perm = Depends(require_permission("AUTH_ROLE_GRANT"))
_db = Depends(auth_db)


# @trace FR-AUTH-18
@router.get("/role-permissions")
def list_role_permissions(
    farm_business_id: UUID | None = None, _ctx: AuthzContext = _perm, conn: Connection = _db
) -> dict[str, Any]:
    rows = conn.execute(
        text(
            """SELECT rp.role_permission_id, rp.role_code, rp.permission_id, p.permission_code
                 FROM role_permission rp JOIN permission p ON p.permission_id = rp.permission_id
                ORDER BY rp.role_code, p.permission_code"""
        )
    ).mappings()
    return {"items": [{k: (str(v) if k.endswith("_id") else v) for k, v in r.items()} for r in rows]}


# @trace FR-AUTH-18
@router.get("/role-data-scopes")
def list_role_data_scopes(
    farm_business_id: UUID | None = None, _ctx: AuthzContext = _perm, conn: Connection = _db
) -> dict[str, Any]:
    rows = conn.execute(
        text("SELECT role_data_scope_id, role_code, data_scope_code FROM role_data_scope ORDER BY role_code")
    ).mappings()
    return {"items": [{k: (str(v) if k.endswith("_id") else v) for k, v in r.items()} for r in rows]}
