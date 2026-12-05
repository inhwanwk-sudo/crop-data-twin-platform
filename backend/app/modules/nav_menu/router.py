"""nav_menu endpoints (API spec Core v1.26 section 14.2, FR-MENU-01, ADR-0144).

GET is open to every logged-in user; writes need ``NAV_MENU_MANAGE`` (FARM_OWNER, SYS_ADMIN). Deactivation follows
ADR-0019/0057: no physical delete, reason required, before/after in ``audit_log``. ``parent_id`` is not an editable
field. The group/child shape rules are the DDL 12 CHECK; they are also checked here so the caller gets a 400 with
``field_errors`` instead of a database error.
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from app.core import audit, cancel
from app.core.errors import INVALID_STATE_TRANSITION, NOT_FOUND, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, is_valid_permission_code, require_permission
from app.modules.auth.deps import AuthUser, auth_db, current_user

router = APIRouter(tags=["nav-menu"])

_manage = Depends(require_permission("NAV_MENU_MANAGE"))
_db = Depends(auth_db)

_COLS = (
    "nav_menu_id, parent_id, menu_key, icon, screen_prefix, sort_order, is_active, permission_code, "
    "created_at, updated_at, deactivated_at, deactivated_by, deactivate_reason"
)


class _Text(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("permission_code", check_fields=False)
    @classmethod
    def _perm_format(cls, v: str | None) -> str | None:
        if v is not None and not is_valid_permission_code(v):
            raise ValueError("permission code must look like DOMAIN_ACTION")
        return v


class NavMenuCreate(_Text):
    parent_id: uuid.UUID | None = None
    menu_key: str = Field(min_length=1)
    icon: str | None = Field(default=None, min_length=1)
    screen_prefix: str | None = Field(default=None, min_length=1)
    sort_order: StrictInt
    permission_code: str | None = Field(default=None, min_length=1)


class NavMenuUpdate(_Text):  # parent_id is deliberately absent: extra="forbid" turns it into a 400
    menu_key: str | None = Field(default=None, min_length=1)
    icon: str | None = Field(default=None, min_length=1)
    screen_prefix: str | None = Field(default=None, min_length=1)
    sort_order: StrictInt | None = None
    permission_code: str | None = Field(default=None, min_length=1)

    @field_validator("menu_key", "sort_order")
    @classmethod
    def _not_null(cls, v: object) -> object:  # NOT NULL columns: an explicit null is a 400 (QA-D-008)
        if v is None:
            raise ValueError("must not be null")
        return v


class DeactivateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str | None = None


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _row(conn: Connection, item_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    r = conn.execute(
        text(f"SELECT {_COLS} FROM nav_menu WHERE nav_menu_id = :i" + (" FOR UPDATE" if lock else "")),
        {"i": item_id},
    ).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def _json(row: dict[str, Any]) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in row.items()}


def _check_shape(is_group: bool, icon: str | None, screen_prefix: str | None) -> None:
    """DDL 12 chk_nav_menu_group_or_child: a group has no screen_prefix, a child has no icon."""
    if is_group and screen_prefix is not None:
        raise _bad("screen_prefix", "not_allowed_for_group", "그룹에는 screen_prefix를 지정할 수 없습니다")
    if not is_group and icon is not None:
        raise _bad("icon", "not_allowed_for_child", "하위메뉴에는 icon을 지정할 수 없습니다")


def _check_unique(
    conn: Connection, parent_id: uuid.UUID | None, menu_key: str, exclude: uuid.UUID | None = None
) -> None:
    dup = conn.execute(
        text(
            """SELECT 1 FROM nav_menu WHERE deactivated_at IS NULL AND menu_key = :k
                  AND parent_id IS NOT DISTINCT FROM CAST(:p AS uuid)
                  AND (CAST(:x AS uuid) IS NULL OR nav_menu_id <> CAST(:x AS uuid))"""
        ),
        {"k": menu_key, "p": parent_id, "x": exclude},
    ).first()
    if dup is not None:
        raise _duplicate()


def _is_duplicate_label(exc: IntegrityError) -> bool:
    return "uq_nav_menu_active_label" in str(exc.orig)


def _duplicate() -> AppError:
    return _bad("menu_key", "duplicate", "같은 위치에 같은 이름의 활성 메뉴가 이미 있습니다")


def _role(ctx: AuthzContext) -> str | None:
    return sorted(ctx.roles)[0] if ctx.roles else None


# @trace FR-MENU-01
@router.get("/nav-menu-items")
def list_nav_menu(_user: AuthUser = Depends(current_user), conn: Connection = _db) -> dict[str, Any]:
    rows = conn.execute(
        text(
            f"""SELECT {_COLS} FROM nav_menu
                 WHERE deactivated_at IS NULL AND is_active ORDER BY sort_order, menu_key"""
        )
    ).mappings()
    groups: list[dict[str, Any]] = []
    children: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        item = _json(dict(r))
        if r["parent_id"] is None:
            item["children"] = []
            groups.append(item)
        else:
            children.setdefault(str(r["parent_id"]), []).append(item)
    for g in groups:  # a child of a deactivated group is not reachable from the tree
        g["children"] = children.get(g["nav_menu_id"], [])
    return {"items": groups}


# @trace FR-MENU-01
@router.post("/nav-menu-items", status_code=201)
def create_nav_menu(body: NavMenuCreate, ctx: AuthzContext = _manage, conn: Connection = _db) -> dict[str, Any]:
    _check_shape(body.parent_id is None, body.icon, body.screen_prefix)
    if body.parent_id is not None:
        parent = conn.execute(
            text("SELECT parent_id, deactivated_at FROM nav_menu WHERE nav_menu_id = :p"), {"p": body.parent_id}
        ).first()
        if parent is None or parent.parent_id is not None or parent.deactivated_at is not None:
            raise _bad("parent_id", "invalid_parent", "parent_id는 활성 그룹이어야 합니다")
    _check_unique(conn, body.parent_id, body.menu_key)
    try:
        new_id = conn.execute(
            text(
                """INSERT INTO nav_menu (parent_id, menu_key, icon, screen_prefix, sort_order, permission_code,
                                         created_by, updated_by)
                   VALUES (:p, :k, :i, :s, :o, :c, :u, :u) RETURNING nav_menu_id"""
            ),
            {"p": body.parent_id, "k": body.menu_key, "i": body.icon, "s": body.screen_prefix,
             "o": body.sort_order, "c": body.permission_code, "u": ctx.user_id},
        ).scalar_one()
    except IntegrityError as exc:  # lost a race with a concurrent registration (QA-D-009)
        conn.rollback()
        if _is_duplicate_label(exc):
            raise _duplicate() from exc
        raise
    after = _row(conn, new_id)
    audit.record(conn, "nav_menu", new_id, "CREATE", None, after, None, ctx.user_id, _role(ctx))
    conn.commit()
    return _json(after)


# @trace FR-MENU-01
@router.patch("/nav-menu-items/{item_id}")
def update_nav_menu(
    item_id: uuid.UUID, body: NavMenuUpdate, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    before = _row(conn, item_id, lock=True)
    if before["deactivated_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "사용중지된 메뉴는 수정할 수 없습니다.")
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        return _json(before)
    merged = {**before, **changes}
    _check_shape(before["parent_id"] is None, merged["icon"], merged["screen_prefix"])
    if "menu_key" in changes:
        _check_unique(conn, before["parent_id"], merged["menu_key"], exclude=item_id)
    cols = list(changes)  # keys come from the model fields, never from the request
    sets = ", ".join(f"{c} = :{c}" for c in cols)
    try:
        conn.execute(
            text(f"UPDATE nav_menu SET {sets}, updated_at = now(), updated_by = :_u WHERE nav_menu_id = :_id"),
            {**changes, "_u": ctx.user_id, "_id": item_id},
        )
    except IntegrityError as exc:  # lost a race with a concurrent rename/registration (QA-D-009)
        conn.rollback()
        if _is_duplicate_label(exc):
            raise _duplicate() from exc
        raise
    after = _row(conn, item_id)
    audit.record(conn, "nav_menu", item_id, "UPDATE", before, after, None, ctx.user_id, _role(ctx))
    conn.commit()
    return _json(after)


# @trace FR-MENU-01
@router.patch("/nav-menu-items/{item_id}/deactivate")
def deactivate_nav_menu(
    item_id: uuid.UUID, body: DeactivateBody, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    reason = cancel.require_reason(body)
    before = _row(conn, item_id, lock=True)
    if before["deactivated_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 사용중지된 메뉴입니다.")
    conn.execute(
        text(
            """UPDATE nav_menu SET is_active = FALSE, deactivated_at = now(), deactivated_by = :u,
                      deactivate_reason = :r, updated_at = now(), updated_by = :u WHERE nav_menu_id = :i"""
        ),
        {"u": ctx.user_id, "r": reason, "i": item_id},
    )
    after = _row(conn, item_id)
    audit.record(conn, "nav_menu", item_id, "CANCEL", before, after, reason, ctx.user_id, _role(ctx))
    conn.commit()
    return _json(after)
