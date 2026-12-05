"""``GET /approvals/pending?type=&crop_cycle_id=`` (API spec Core v1.26 section 18, ADR-0063; WO-305, WO-413).

Read only (ADR-0059: approving stays on the action APIs). The list shows what the caller may approve now: his approval
Permission and Data Scope filter every source (``approvals/sources.py``), and a member who holds no approval right gets
an empty list, not 403 (ADR-0063 item 4, ADR-0180 section 3, QA-D-066). The endpoint itself is open to a logged-in
MEMBER: ``_member`` first tries the declared SALES_VIEW (route linter R3, NFR-20) and, when the role lacks it, falls
back to "active member of the named account" (or of any account when none is named). A caller outside the memberships,
or naming an account he is not in, is still 403; no token is 401. A caller without SALES_VIEW never gets ``amount``.
The router commits nothing.

``type`` also accepts the aliases ``STORAGE_DISPOSAL`` / ``DISPOSAL`` of the internal ``STORAGE_APPROVE``
(RESULT-WO-408 section 5); every other unknown value is 400. The ``type`` of a RESPONSE item of that source is the spec
value ``STORAGE_DISPOSAL`` (API spec Extended v1.10 section 10, ADR-0180 section 3, QA-D-082); the internal key stays
``STORAGE_APPROVE`` (``KNOWN_TYPES``, the filter, the source registry).
"""
import re
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core.errors import INVALID_QUERY, PERMISSION_DENIED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize, load_grants
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.approvals import sources
from app.modules.auth.deps import AuthUser, auth_db, current_user

DEFAULT_LIMIT = 100
MAX_LIMIT = 500
_HIDDEN = FIELD_WORKER_HIDDEN_FIELDS | {"amount"}
_CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")

# ADR-0063 item 2 + RESULT-WO-408 section 5: query aliases -> internal type. KNOWN_TYPES itself does not change.
TYPE_ALIASES: dict[str, str] = {"STORAGE_DISPOSAL": "STORAGE_APPROVE", "DISPOSAL": "STORAGE_APPROVE"}
# QA-D-082 (WO-414): internal source key -> the ``type`` shown in a response item (the spec value)
RESPONSE_TYPES: dict[str, str] = {"STORAGE_APPROVE": "STORAGE_DISPOSAL"}
_VIEW_CODE = "SALES_VIEW"

router = APIRouter(tags=["approvals"])


def _member(
    farm_business_id: uuid.UUID | None = None,
    user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db),
) -> AuthzContext:
    """The caller must be an active member of the named account (any account if none is named); the role needs no right.

    A SALES_VIEW holder gets the exact context ``require_permission`` would give (same roles, scopes, SYS_ADMIN
    rules). Any other member gets a context of his own roles in the account(s) whose grants all say
    ``grants_permission=False``: the sources re-check every approval right themselves, so this context only carries
    who and where. 403 when he is in no matching account."""
    try:
        return authorize(conn, user.app_user_id, _VIEW_CODE, farm_business_id)
    except AppError as exc:
        if exc.error_code != PERMISSION_DENIED:
            raise
    grants = [g for g in load_grants(conn, user.app_user_id, _VIEW_CODE)
              if farm_business_id is None or g.farm_business_id == farm_business_id]
    if not grants:
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    return AuthzContext(
        user_id=user.app_user_id, permission_code=_VIEW_CODE, farm_business_id=farm_business_id,
        roles=frozenset(g.role_code for g in grants), data_scopes=frozenset(s for g in grants for s in g.data_scopes),
        farm_business_ids=frozenset(g.farm_business_id for g in grants), grants=tuple(grants),
    )


_member.permission_code = _VIEW_CODE  # type: ignore[attr-defined]  # read by the route linter (R2/R3)


def _bad(field: str, message: str) -> AppError:
    return AppError(INVALID_QUERY, message, field_errors=[FieldError(field, "invalid_value", message)])


# @trace FR-SALE-04
@router.get("/approvals/pending")
def pending_approvals(
    type_: str | None = Query(None, alias="type"), crop_cycle_id: str | None = None,
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT), offset: int = Query(0, ge=0),
    farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = Depends(_member), conn: Connection = Depends(auth_db),
) -> Any:
    if type_ is not None:
        type_ = TYPE_ALIASES.get(type_, type_)
    if type_ is not None and type_ not in sources.KNOWN_TYPES:
        raise _bad("type", "type must be one of " + ", ".join(sources.KNOWN_TYPES))
    if crop_cycle_id is not None and not _CYCLE_ID_RE.match(crop_cycle_id):
        raise _bad("crop_cycle_id", "crop_cycle_id has an invalid format")
    items = sources.collect(conn, ctx, type_filter=type_, crop_cycle_id=crop_cycle_id)
    page = [
        {**{k: v for k, v in i.items() if k != "farm_business_id"}, "type": RESPONSE_TYPES.get(i["type"], i["type"])}
        for i in items[offset:offset + limit]
    ]
    data = {"items": page, "total": len(items), "limit": limit, "offset": offset}
    may_see_money = any(g.grants_permission for g in ctx.grants)  # SALES_VIEW holder; a plain member never sees amounts
    roles = ctx.sensitive_roles if may_see_money else frozenset({"FIELD_WORKER"})
    return filter_sensitive(roles, data, _HIDDEN)
