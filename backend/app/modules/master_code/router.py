"""Master data endpoints (API spec Core v1.26 section 1, DOM-01; WO-101).

FR-MASTER-01 (crops, work codes, details), -05 (immutable ``detail_code``, display name only),
-06 (category 1 : detail N), -07 (category list, FARM_OWNER / SYS_ADMIN), -08 (growth-stage / cost-item seeds),
-10 (cultivation types, provisional).

Rules implemented here (ADR-0019/0057/0113/0116/0159, FR-MASTER-05):
* no physical delete and no DELETE route; deactivation is ``is_active = FALSE`` (PATCH, reason required, audited) for
  categories/details/work codes and ``POST /crops/{id}/cancel`` for crops (``crop_master`` has no ``is_active``);
* ``detail_code`` / ``category_group`` / ``category_code`` cannot be changed: the request models forbid the field;
* ``crop_code`` and ``cultivation_type`` detail codes carry no hyphen (they are crop_cycle_id parts, ADR-0159): the app
  answers ``400 VALIDATION_FAILED`` before the DDL 20 CHECK is reached;
* the list endpoints return everything by default (history stays readable); ``?selectable=true`` returns only what may
  be picked for NEW input (active, not DEPRECATED, not cancelled): FR-MASTER-05 (DEPRECATED leaves new input only).

Data is platform-wide (no farm). Permissions are farm-agnostic; SYS_ADMIN needs no membership
(``SYS_ADMIN_GLOBAL_PERMISSIONS``). ADR-0166: every GET (categories, details, crops, work codes) needs
``CODE_MASTER_VIEW`` (the DDL 18 seed grants it to six roles, not FIELD_WORKER); POST/PATCH/cancel need
``CODE_MASTER_MANAGE`` (FARM_OWNER, SYS_ADMIN).
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from app.core import audit, cancel
from app.core.errors import INVALID_STATE_TRANSITION, NOT_FOUND, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, require_permission
from app.modules.auth.deps import auth_db
from app.modules.master_code.schemas import (
    CancelBody,
    CategoryCreate,
    CategoryUpdate,
    CropCreate,
    CropUpdate,
    DetailCreate,
    DetailUpdate,
    WorkCodeCreate,
    WorkCodeUpdate,
)

router = APIRouter(tags=["master-code"])

_manage = Depends(require_permission("CODE_MASTER_MANAGE"))
_view = Depends(require_permission("CODE_MASTER_VIEW"))
_db = Depends(auth_db)

HYPHEN = "-"
CULTIVATION_GROUP = "CULTIVATION_TYPE"  # detail codes of this group are crop_cycle.cultivation_type values


# ---- helpers ------------------------------------------------------------------------------------------------------

def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _role(ctx: AuthzContext) -> str | None:
    return sorted(ctx.roles)[0] if ctx.roles else None


def _json(row: dict[str, Any]) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in row.items()}


def _row(conn: Connection, table: str, pk: str, key: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    r = conn.execute(
        text(f"SELECT * FROM {table} WHERE {pk} = :k" + (" FOR UPDATE" if lock else "")), {"k": key}
    ).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def _is_unique_violation(exc: IntegrityError) -> bool:
    return getattr(exc.orig, "pgcode", None) == "23505"


def _duplicate(field: str) -> AppError:
    return _bad(field, "duplicate", "이미 등록된 값입니다")


def _no_hyphen(field: str, value: str) -> None:
    if HYPHEN in value:
        raise _bad(field, "hyphen_not_allowed", "하이픈(-)은 사용할 수 없습니다(crop_cycle_id 구성요소, ADR-0159)")


def _update(conn: Connection, table: str, pk: str, key: uuid.UUID, changes: dict[str, Any],
            actor: uuid.UUID | None) -> None:
    """UPDATE the given columns (keys come from the request models, never from raw input) and bump updated_at."""
    if not changes:
        return
    sets = ", ".join(f"{c} = :{c}" for c in changes)
    extra = ", updated_by = :_u" if actor is not None else ""
    conn.execute(
        text(f"UPDATE {table} SET {sets}, updated_at = now(){extra} WHERE {pk} = :_k"),
        {**changes, "_k": key, "_u": actor},
    )


def _ref_detail(conn: Connection, value: uuid.UUID, field: str, group: str) -> None:
    """A detail picked for NEW input must exist, belong to ``group`` and be selectable (FR-MASTER-05)."""
    r = conn.execute(
        text(
            """SELECT d.is_active, d.review_status, c.category_group, c.is_active AS cat_active
                 FROM code_detail d JOIN code_category c USING (category_id) WHERE d.detail_id = :d"""
        ),
        {"d": value},
    ).first()
    if r is None:
        raise _bad(field, "invalid_reference", "존재하지 않는 코드입니다")
    if r.category_group != group:
        raise _bad(field, "wrong_category", f"{group} 상세코드여야 합니다")
    if not r.is_active or not r.cat_active or r.review_status == "DEPRECATED":
        raise _bad(field, "not_selectable", "사용중지되었거나 DEPRECATED 코드는 신규 입력에 쓸 수 없습니다")


def _deactivate_with(
    conn: Connection, ctx: AuthzContext, table: str, pk: str, key: uuid.UUID, body_reason: str | None,
) -> dict[str, Any]:
    """``cancel.deactivate`` (reason required, audit CANCEL); returns the row after."""
    cancel.deactivate(conn, table, pk, key, reason=body_reason, actor_user=ctx.user_id, actor_role=_role(ctx))
    return _row(conn, table, pk, key)


def _check_reason_first(body_reason: str | None) -> None:
    """Fail on a missing reason BEFORE any change is made (the whole request is one transaction anyway)."""
    cancel.require_reason({"reason": body_reason})


# ---- code categories ----------------------------------------------------------------------------------------------

# @trace FR-MASTER-06, FR-MASTER-07
@router.get("/code-categories")
def list_categories(group: str | None = None, _ctx: AuthzContext = _view, conn: Connection = _db) -> dict[str, Any]:
    rows = conn.execute(
        text(
            """SELECT * FROM code_category WHERE (CAST(:g AS text) IS NULL OR category_group = :g)
                ORDER BY category_group, category_code"""
        ),
        {"g": group},
    ).mappings()
    return {"items": [_json(dict(r)) for r in rows]}


# @trace FR-MASTER-07
@router.post("/code-categories", status_code=201)
def create_category(body: CategoryCreate, ctx: AuthzContext = _manage, conn: Connection = _db) -> dict[str, Any]:
    dup = conn.execute(
        text("SELECT 1 FROM code_category WHERE category_group = :g AND category_code = :c"),
        {"g": body.category_group, "c": body.category_code},
    ).first()
    if dup is not None:
        raise _duplicate("category_code")
    try:
        new_id = conn.execute(
            text(
                """INSERT INTO code_category (category_group, category_code, category_name, description)
                   VALUES (:g, :c, :n, :d) RETURNING category_id"""
            ),
            {"g": body.category_group, "c": body.category_code, "n": body.category_name, "d": body.description},
        ).scalar_one()
    except IntegrityError as exc:
        conn.rollback()
        if _is_unique_violation(exc):
            raise _duplicate("category_code") from exc
        raise
    after = _row(conn, "code_category", "category_id", new_id)
    audit.record(conn, "code_category", new_id, "CREATE", None, after, None, ctx.user_id, _role(ctx))
    conn.commit()
    return _json(after)


# @trace FR-MASTER-07
@router.patch("/code-categories/{category_id}")
def update_category(
    category_id: uuid.UUID, body: CategoryUpdate, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    before = _row(conn, "code_category", "category_id", category_id, lock=True)
    changes = body.model_dump(exclude_unset=True, exclude={"reason"})
    deactivating = changes.get("is_active") is False
    if deactivating:
        _check_reason_first(body.reason)
        changes.pop("is_active")
    if not changes and not deactivating:
        return _json(before)
    _update(conn, "code_category", "category_id", category_id, changes, None)
    if changes:
        mid = _row(conn, "code_category", "category_id", category_id)
        audit.record(conn, "code_category", category_id, "UPDATE", before, mid, None, ctx.user_id, _role(ctx))
    after = _deactivate_with(conn, ctx, "code_category", "category_id", category_id, body.reason) \
        if deactivating else _row(conn, "code_category", "category_id", category_id)
    conn.commit()
    return _json(after)


# ---- code details -------------------------------------------------------------------------------------------------

# @trace FR-MASTER-06, FR-MASTER-08, FR-MASTER-10
@router.get("/code-details")
def list_details(
    category_id: uuid.UUID | None = None, selectable: bool = False, _ctx: AuthzContext = _view,
    conn: Connection = _db,
) -> dict[str, Any]:
    rows = conn.execute(
        text(
            """SELECT d.* FROM code_detail d JOIN code_category c USING (category_id)
                WHERE (CAST(:c AS uuid) IS NULL OR d.category_id = :c)
                  AND (NOT :sel OR (d.is_active AND c.is_active AND d.review_status <> 'DEPRECATED'))
                ORDER BY c.category_group, d.created_at, d.detail_code"""
        ),
        {"c": category_id, "sel": selectable},
    ).mappings()
    return {"items": [_json(dict(r)) for r in rows]}


# @trace FR-MASTER-01, FR-MASTER-07, FR-MASTER-08, FR-MASTER-10
@router.post("/code-details", status_code=201)
def create_detail(body: DetailCreate, ctx: AuthzContext = _manage, conn: Connection = _db) -> dict[str, Any]:
    cat = conn.execute(
        text("SELECT category_group, is_active FROM code_category WHERE category_id = :c"), {"c": body.category_id}
    ).first()
    if cat is None:
        raise _bad("category_id", "invalid_reference", "존재하지 않는 대분류입니다(상세코드는 대분류가 있어야 합니다)")
    if not cat.is_active:
        raise _bad("category_id", "inactive_category", "사용중지된 대분류에는 상세코드를 추가할 수 없습니다")
    if cat.category_group == CULTIVATION_GROUP:  # TODO: FIELD_VALIDATION_REQUIRED (PD-15): values stay DRAFT
        _no_hyphen("detail_code", body.detail_code)
    if body.parent_detail_id is not None:
        parent = conn.execute(
            text("SELECT category_id, is_active FROM code_detail WHERE detail_id = :p"), {"p": body.parent_detail_id}
        ).first()
        if parent is None or str(parent.category_id) != str(body.category_id) or not parent.is_active:
            raise _bad("parent_detail_id", "invalid_parent", "같은 대분류의 활성 상세코드여야 합니다")
    dup = conn.execute(
        text("SELECT 1 FROM code_detail WHERE category_id = :c AND detail_code = :d"),
        {"c": body.category_id, "d": body.detail_code},
    ).first()
    if dup is not None:
        raise _duplicate("detail_code")
    try:
        new_id = conn.execute(
            text(
                """INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name)
                   VALUES (:c, :p, :d, :n) RETURNING detail_id"""
            ),
            {"c": body.category_id, "p": body.parent_detail_id, "d": body.detail_code, "n": body.detail_name},
        ).scalar_one()
    except IntegrityError as exc:
        conn.rollback()
        if _is_unique_violation(exc):
            raise _duplicate("detail_code") from exc
        raise
    after = _row(conn, "code_detail", "detail_id", new_id)  # review_status = DDL default 'DRAFT' (provisional)
    audit.record(conn, "code_detail", new_id, "CREATE", None, after, None, ctx.user_id, _role(ctx))
    conn.commit()
    return _json(after)


# @trace FR-MASTER-01, FR-MASTER-05
@router.patch("/code-details/{detail_id}")
def update_detail(
    detail_id: uuid.UUID, body: DetailUpdate, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    before = _row(conn, "code_detail", "detail_id", detail_id, lock=True)
    changes = body.model_dump(exclude_unset=True, exclude={"reason"})
    deactivating = changes.get("is_active") is False
    if deactivating:
        _check_reason_first(body.reason)
        changes.pop("is_active")
    if not changes and not deactivating:
        return _json(before)
    _update(conn, "code_detail", "detail_id", detail_id, changes, None)
    if changes:
        mid = _row(conn, "code_detail", "detail_id", detail_id)
        audit.record(conn, "code_detail", detail_id, "UPDATE", before, mid, None, ctx.user_id, _role(ctx))
    after = _deactivate_with(conn, ctx, "code_detail", "detail_id", detail_id, body.reason) \
        if deactivating else _row(conn, "code_detail", "detail_id", detail_id)
    conn.commit()
    return _json(after)


# ---- crops --------------------------------------------------------------------------------------------------------

# @trace FR-MASTER-01
@router.get("/crops")
def list_crops(selectable: bool = False, _ctx: AuthzContext = _view, conn: Connection = _db) -> dict[str, Any]:
    rows = conn.execute(
        text("SELECT * FROM crop_master WHERE (NOT :sel OR cancelled_at IS NULL) ORDER BY crop_code"),
        {"sel": selectable},
    ).mappings()
    return {"items": [_json(dict(r)) for r in rows]}


# @trace FR-MASTER-01
@router.get("/crops/{crop_id}")
def get_crop(crop_id: uuid.UUID, _ctx: AuthzContext = _view, conn: Connection = _db) -> dict[str, Any]:
    return _json(_row(conn, "crop_master", "crop_id", crop_id))


# @trace FR-MASTER-01
@router.post("/crops", status_code=201)
def create_crop(body: CropCreate, ctx: AuthzContext = _manage, conn: Connection = _db) -> dict[str, Any]:
    _no_hyphen("crop_code", body.crop_code)  # ADR-0159: crop_code is a crop_cycle_id part
    _ref_detail(conn, body.category_detail_id, "category_detail_id", "CROP_CATEGORY")
    if conn.execute(text("SELECT 1 FROM crop_master WHERE crop_code = :c"), {"c": body.crop_code}).first():
        raise _duplicate("crop_code")
    try:
        new_id = conn.execute(
            text(
                """INSERT INTO crop_master (crop_code, category_detail_id, name, created_by, updated_by)
                   VALUES (:c, :d, :n, :u, :u) RETURNING crop_id"""
            ),
            {"c": body.crop_code, "d": body.category_detail_id, "n": body.name, "u": ctx.user_id},
        ).scalar_one()
    except IntegrityError as exc:
        conn.rollback()
        if _is_unique_violation(exc):
            raise _duplicate("crop_code") from exc
        raise
    after = _row(conn, "crop_master", "crop_id", new_id)
    audit.record(conn, "crop_master", new_id, "CREATE", None, after, None, ctx.user_id, _role(ctx))
    conn.commit()
    return _json(after)


# @trace FR-MASTER-01
@router.patch("/crops/{crop_id}")
def update_crop(
    crop_id: uuid.UUID, body: CropUpdate, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    before = _row(conn, "crop_master", "crop_id", crop_id, lock=True)
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        return _json(before)
    if before["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 작물은 수정할 수 없습니다.")
    if "crop_code" in changes and changes["crop_code"] != before["crop_code"]:
        _no_hyphen("crop_code", changes["crop_code"])
        # crop_code is embedded in every crop_cycle_id of this crop (ADR-0006/0050): freeze it once one exists
        if conn.execute(text("SELECT 1 FROM crop_cycle WHERE crop_id = :c LIMIT 1"), {"c": crop_id}).first():
            raise AppError(INVALID_STATE_TRANSITION, "작형이 있는 작물의 crop_code는 변경할 수 없습니다.")
        if conn.execute(text("SELECT 1 FROM crop_master WHERE crop_code = :c"), {"c": changes["crop_code"]}).first():
            raise _duplicate("crop_code")
    if "category_detail_id" in changes and changes["category_detail_id"] != before["category_detail_id"]:
        _ref_detail(conn, changes["category_detail_id"], "category_detail_id", "CROP_CATEGORY")
    try:
        _update(conn, "crop_master", "crop_id", crop_id, changes, ctx.user_id)
    except IntegrityError as exc:
        conn.rollback()
        if _is_unique_violation(exc):
            raise _duplicate("crop_code") from exc
        raise
    after = _row(conn, "crop_master", "crop_id", crop_id)
    audit.record(conn, "crop_master", crop_id, "UPDATE", before, after, None, ctx.user_id, _role(ctx))
    conn.commit()
    return _json(after)


# @trace FR-MASTER-01
@router.post("/crops/{crop_id}/cancel")
def cancel_crop(
    crop_id: uuid.UUID, body: CancelBody, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    reason = cancel.require_reason(body)
    before = _row(conn, "crop_master", "crop_id", crop_id, lock=True)
    if before["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 작물입니다. 취소는 되돌릴 수 없습니다.")
    used = conn.execute(
        text("SELECT 1 FROM crop_cycle WHERE crop_id = :c AND status <> 'CANCELLED' LIMIT 1"), {"c": crop_id}
    ).first()
    if used is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소되지 않은 작형이 이 작물을 참조하고 있어 취소할 수 없습니다.")
    after = cancel.cancel_with_columns(
        conn, "crop_master", "crop_id", crop_id, reason=reason, actor_user=ctx.user_id, actor_role=_role(ctx)
    )
    conn.commit()
    return after


# ---- work codes ---------------------------------------------------------------------------------------------------

# @trace FR-MASTER-01
@router.get("/work-codes")
def list_work_codes(selectable: bool = False, _ctx: AuthzContext = _view, conn: Connection = _db) -> dict[str, Any]:
    rows = conn.execute(
        text("SELECT * FROM work_code WHERE (NOT :sel OR is_active) ORDER BY work_code"), {"sel": selectable}
    ).mappings()
    return {"items": [_json(dict(r)) for r in rows]}


# @trace FR-MASTER-01
@router.get("/work-codes/{work_code_id}")
def get_work_code(work_code_id: uuid.UUID, _ctx: AuthzContext = _view, conn: Connection = _db) -> dict[str, Any]:
    return _json(_row(conn, "work_code", "work_code_id", work_code_id))


# @trace FR-MASTER-01
@router.post("/work-codes", status_code=201)
def create_work_code(body: WorkCodeCreate, ctx: AuthzContext = _manage, conn: Connection = _db) -> dict[str, Any]:
    _ref_detail(conn, body.work_area_detail_id, "work_area_detail_id", "WORK_AREA")
    _ref_detail(conn, body.growth_stage_detail_id, "growth_stage_detail_id", "GROWTH_STAGE")
    if conn.execute(text("SELECT 1 FROM work_code WHERE work_code = :c"), {"c": body.work_code}).first():
        raise _duplicate("work_code")
    try:
        new_id = conn.execute(
            text(
                """INSERT INTO work_code (work_code, work_area_detail_id, growth_stage_detail_id, work_name)
                   VALUES (:c, :a, :g, :n) RETURNING work_code_id"""
            ),
            {"c": body.work_code, "a": body.work_area_detail_id, "g": body.growth_stage_detail_id,
             "n": body.work_name},
        ).scalar_one()
    except IntegrityError as exc:
        conn.rollback()
        if _is_unique_violation(exc):
            raise _duplicate("work_code") from exc
        raise
    after = _row(conn, "work_code", "work_code_id", new_id)
    audit.record(conn, "work_code", new_id, "CREATE", None, after, None, ctx.user_id, _role(ctx))
    conn.commit()
    return _json(after)


# @trace FR-MASTER-01
@router.patch("/work-codes/{work_code_id}")
def update_work_code(
    work_code_id: uuid.UUID, body: WorkCodeUpdate, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    before = _row(conn, "work_code", "work_code_id", work_code_id, lock=True)
    changes = body.model_dump(exclude_unset=True, exclude={"reason"})
    deactivating = changes.get("is_active") is False
    if deactivating:
        _check_reason_first(body.reason)
        changes.pop("is_active")
    if not changes and not deactivating:
        return _json(before)
    if "work_code" in changes and changes["work_code"] != before["work_code"]:
        used = conn.execute(
            text(
                """SELECT 1 WHERE EXISTS (SELECT 1 FROM work_plan WHERE work_code_id = :w)
                          OR EXISTS (SELECT 1 FROM work_log WHERE work_code_id = :w)"""
            ),
            {"w": work_code_id},
        ).first()
        if used is not None:
            raise AppError(INVALID_STATE_TRANSITION, "작업계획·작업일지가 쓰는 작업코드의 값은 변경할 수 없습니다.")
        if conn.execute(text("SELECT 1 FROM work_code WHERE work_code = :c"), {"c": changes["work_code"]}).first():
            raise _duplicate("work_code")
    for col, group in (("work_area_detail_id", "WORK_AREA"), ("growth_stage_detail_id", "GROWTH_STAGE")):
        if col in changes and str(changes[col]) != str(before[col]):
            _ref_detail(conn, changes[col], col, group)
    try:
        _update(conn, "work_code", "work_code_id", work_code_id, changes, None)
    except IntegrityError as exc:
        conn.rollback()
        if _is_unique_violation(exc):
            raise _duplicate("work_code") from exc
        raise
    if changes:
        mid = _row(conn, "work_code", "work_code_id", work_code_id)
        audit.record(conn, "work_code", work_code_id, "UPDATE", before, mid, None, ctx.user_id, _role(ctx))
    after = _deactivate_with(conn, ctx, "work_code", "work_code_id", work_code_id, body.reason) \
        if deactivating else _row(conn, "work_code", "work_code_id", work_code_id)
    conn.commit()
    return _json(after)
