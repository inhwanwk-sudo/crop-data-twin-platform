"""POST /users/{id}/password-reset, POST /admin/users/{id}/unlock, GET /users (FR-AUTH-28, FR-AUTH-29).

* password-reset: ``ACCOUNT_PASSWORD_RESET``. A FARM_OWNER reaches members of the owner's own farm; SYS_ADMIN reaches a
  farm representative (ADR-0091). The temporary password is in this response only, never cached (``no-store``).
* unlock: ``ACCOUNT_UNLOCK`` (SYS_ADMIN, farm-independent code: no farm is named).
* GET /users: gated by the role itself (active ``primary_role_code = SYS_ADMIN``), no separate Permission code
  (API spec Core v1.26, PD-31).
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext, require_permission
from app.modules.auth.clock import Clock
from app.modules.auth.deps import AuthUser, auth_db, current_user, get_clock
from app.modules.user_admin import service

router = APIRouter(tags=["user-admin"])

_unlock = Depends(require_permission("ACCOUNT_UNLOCK"))


# @trace FR-AUTH-28
@router.post("/users/{user_app_id}/password-reset")
def password_reset(
    user_app_id: uuid.UUID,
    response: Response,
    user: AuthUser = Depends(current_user),
    conn: Connection = Depends(auth_db),
    clock: Clock = Depends(get_clock),
) -> dict[str, Any]:
    temp = service.issue_temporary_password(conn, caller=user.app_user_id, target_id=user_app_id, now=clock.now())
    response.headers["Cache-Control"] = "no-store"
    return {"temporary_password": temp, "must_change_on_first_login": True}


# @trace FR-AUTH-28
@router.post("/admin/users/{user_app_id}/unlock")
def unlock_user(
    user_app_id: uuid.UUID,
    ctx: AuthzContext = _unlock,
    conn: Connection = Depends(auth_db),
    clock: Clock = Depends(get_clock),
) -> dict[str, Any]:
    return service.unlock(conn, caller=ctx.user_id, target_id=user_app_id, now=clock.now())


# @trace FR-AUTH-29
@router.get("/users")
def search_users(
    q: str | None = Query(default=None, max_length=100),
    user_id: str | None = Query(default=None, max_length=100),
    username: str | None = Query(default=None, max_length=100),
    phone_number: str | None = Query(default=None, max_length=30),
    user: AuthUser = Depends(current_user),
    conn: Connection = Depends(auth_db),
    clock: Clock = Depends(get_clock),
) -> dict[str, Any]:
    service.require_sys_admin(conn, user.app_user_id)
    items = service.search_users(
        conn, now=clock.now(), q=q, user_id=user_id, username=username, phone_number=phone_number
    )
    return {"items": items}
