"""Permission gate of the market-risk routes whose path names a record (``/market-risks/{risk_id}...``; WO-411).

Like ``harvest.gates``: the record fixes the account (a ``farm_business_id`` query for another account is 403),
roles and
data scopes are judged for that account, and a record of a cycle follows the cycle's access rule (ADR-0168).

* A key that is not a UUID is a plain 404: nothing to disclose.
* An unknown id is the same 403 as another account's id (QA-D-036: no existence hint across accounts).
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.market_risk import service


def risk_gate(permission_code: str, path_param: str = "risk_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            key = uuid.UUID(str(request.path_params[path_param]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        scope = service.scope_or_deny(conn, key)
        named: uuid.UUID | None = None
        q = request.query_params.get("farm_business_id")
        if q:
            try:
                named = uuid.UUID(q)
            except ValueError:
                raise AppError(
                    VALIDATION_FAILED, "farm_business_id must be a UUID",
                    field_errors=[FieldError("farm_business_id", "invalid_uuid", "UUID 형식이 아닙니다")],
                ) from None
        return service.authorize_for_risk(conn, user.app_user_id, permission_code, scope, named)

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
