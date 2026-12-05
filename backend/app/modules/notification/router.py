"""Notification endpoints (API spec Core v1.26 sections 4 and 15; WO-211).

* ``GET /me/notifications``                       own inbox (no Permission code: "본인 것만")   FR-PLAN-06
* ``PATCH /me/notifications/{id}/read``           own row only                                  FR-PLAN-06
* ``GET /me/push-config``                         public VAPID key only (ADR-0086)              FR-PLAN-06
* ``POST/GET /me/push-subscriptions``, ``DELETE /me/push-subscriptions/{id}``   auxiliary (PD-09): one row per device;
  release = ``is_active = false`` (the one documented DELETE exception, ADR-0019/FR-AUTH-05, ADR-0086)
* ``GET /work-plans/overdue``                     WORK_PLAN_VIEW                                FR-PLAN-06

No money/approval endpoint (no ``IdempotentRoute``). The router commits once per write. This module deliberately has no
``from __future__ import annotations``: FastAPI must see real annotation objects.
"""
import os
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize, require_permission
from app.modules.auth.clock import Clock
from app.modules.auth.deps import AuthUser, auth_db, current_user, get_clock
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.notification import overdue, schemas, service

router = APIRouter(tags=["notification"])

_db = Depends(auth_db)
_me = Depends(current_user)
_view = Depends(require_permission("WORK_PLAN_VIEW"))


# @trace FR-PLAN-06
@router.get("/me/notifications")
def list_my_notifications(
    unread_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=service.MAX_LIMIT)] = service.DEFAULT_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
    farm_business_id: uuid.UUID | None = None,
    user: AuthUser = _me, conn: Connection = _db,
) -> dict[str, Any]:
    return {"items": service.list_notifications(
        conn, user.app_user_id, unread_only=unread_only, limit=limit, offset=offset)}


# @trace FR-PLAN-06
@router.patch("/me/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: str, farm_business_id: uuid.UUID | None = None, user: AuthUser = _me, conn: Connection = _db,
) -> dict[str, Any]:
    result = service.mark_read(conn, user.app_user_id, notification_id)
    conn.commit()
    return result


# @trace FR-PLAN-06
@router.get("/me/push-config")
def get_my_push_config(farm_business_id: uuid.UUID | None = None, user: AuthUser = _me) -> dict[str, Any]:
    return service.get_push_config(os.environ)


# @trace FR-PLAN-06
@router.post("/me/push-subscriptions")
def subscribe_push(
    body: schemas.SubscribeBody, response: Response, farm_business_id: uuid.UUID | None = None,
    user: AuthUser = _me, conn: Connection = _db,
) -> dict[str, Any]:
    row, created = service.register_subscription(
        conn, user.app_user_id, endpoint=body.endpoint, p256dh_key=body.p256dh_key, auth_key=body.auth_key
    )
    conn.commit()
    response.status_code = 201 if created else 200
    return row


# @trace FR-PLAN-06
@router.get("/me/push-subscriptions")
def list_my_push_subscriptions(
    farm_business_id: uuid.UUID | None = None, user: AuthUser = _me, conn: Connection = _db
) -> dict[str, Any]:
    return {"items": service.list_subscriptions(conn, user.app_user_id)}


# @trace FR-PLAN-06, FR-AUTH-05
@router.delete("/me/push-subscriptions/{subscription_id}", status_code=204)
def release_push_subscription(
    subscription_id: str, farm_business_id: uuid.UUID | None = None, user: AuthUser = _me, conn: Connection = _db,
) -> Response:
    """The one documented release route (ADR-0086, ADR-0019): the service only sets ``is_active = FALSE``."""
    service.deactivate_subscription(conn, user.app_user_id, subscription_id)
    conn.commit()
    return Response(status_code=204)


# @trace FR-PLAN-06
@router.get("/work-plans/overdue")
def list_overdue_work_plans(
    crop_cycle_id: str | None = None, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view,
    conn: Connection = _db, clock: Clock = Depends(get_clock),
) -> dict[str, Any]:
    """Plans past their date without a live work log (FR-PLAN-06). A FIELD_WORKER sees only own plans of assigned
    cycles; the manager side sees the account. A call naming no account covers every account the caller may view."""
    farms = set(ctx.farm_business_ids) if ctx.farm_business_id is None else {ctx.farm_business_id}
    if crop_cycle_id is not None:  # the cycle names the account
        try:
            cycle_farm = get_cycle_scope(conn, crop_cycle_id).farm_business_id
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다") from exc
        if cycle_farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != cycle_farm):
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
        ctx = authorize(conn, ctx.user_id, "WORK_PLAN_VIEW", cycle_farm)
        ensure_cycle_access(conn, ctx, crop_cycle_id)
        farms = {cycle_farm}
    if not farms:
        raise AppError(
            VALIDATION_FAILED, "farm_business_id or crop_cycle_id is required",
            field_errors=[FieldError("farm_business_id", "required", "농가(영농경영계정)를 지정하세요")],
        )
    items = overdue.list_overdue_plans(
        conn, today=overdue.seoul_today(clock.now()), farm_ids=farms, restricted_farm_ids=ctx.restricted_farm_ids,
        user_id=ctx.user_id, crop_cycle_id=crop_cycle_id,
    )
    return {"items": items}
