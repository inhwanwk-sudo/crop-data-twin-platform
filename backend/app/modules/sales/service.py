"""Sales logic (FR-SALE-01, 02, 06, 07; ADR-0003/0014/0019/0054/0055/0057/0069/0099/0100/0176; API Core v1.26).

The service never commits: the router commits once so the row and its ``audit_log`` row go together. The crop cycle
and the harvest total are reached only through the public functions of ``crop_cycle`` and ``harvest`` (PD-33).

Assumptions (RESULT-WO-304 section 5, conservative defaults):
* S-1 Direct deduction: sold_qty <= sum of live harvest marketable_qty - sum of live sold_qty of the cycle. The cycle
  row is locked ``FOR UPDATE`` first (the harvest correction takes the same lock). Over the limit: 422
  ``UNPROCESSABLE`` (TC-FR-SALE-06-09) with ``field_errors[sold_qty]``.
* S-2 A cycle with a live ``storage_lot`` sells through lot allocation only (ADR-0055, W4 WO-409): without
  ``allocations`` (or without the Extended handler, ``lot_hook``) the sale is 422 ``UNPROCESSABLE``; ``allocations``
  on a cycle without a live lot is 422 too. The lot is read with an EXISTS, so a database without any lot row behaves
  as "no lot". The lot work itself (allocation rows, OUTBOUND / ADJUSTMENT events) is the Extended ``sales_lot``.
* S-3 New sale: cycle IN_PROGRESS/HARVESTED; correction and cancel: also SETTLED; order: PLANNED..HARVESTED.
  Anything else is 409 ``INVALID_STATE_TRANSITION``.
* S-4 New-key retry guard: the same content (cycle, buyer, qty, price, date, channel, order) registered again within
  10 minutes is 409 ``CONFLICT`` (a lost response retried with a new Idempotency-Key must not sell twice).
* S-5 ``OTHER`` channel needs ``sales_channel_name`` (400). The name is stored in ``sales_log.sales_channel_name``
  (DDL 29; QA-D-091 / ADR-0182 decision 4 replaced the earlier audit-row-only keeping) and read back by every read; a
  channel other than ``OTHER`` stores NULL.
* S-6 Unit price >= 0, quantity > 0; amount = qty x price rounded half up to 2 decimals.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, cancel, close_guard, concurrency
from app.core.errors import (
    CONFLICT,
    INVALID_QUERY,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    UNPROCESSABLE,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, authorize
from app.core.state_check import require_operational_account
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.harvest import marketable_qty_total
from app.modules.sales import lot_hook, rules, schemas

_DENIED = "접근 권한이 없습니다"
DEFAULT_LIMIT = 100
MAX_LIMIT = 500
_COLS = ("sold_qty", "unit_price_amount", "buyer_name", "sales_channel", "sold_at")
_LIVE = "approval_status <> 'CANCELLED'"


@dataclass(frozen=True)
class SalesScope:
    """Where a sale lives and who acted on it; what the gate and WO-305/306/308 need."""

    sales_log_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID | None
    approval_status: str
    sold_at: date
    created_by: uuid.UUID | None
    approved_by: uuid.UUID | None


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _uuid(value: uuid.UUID | str) -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def _json(row: Any) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in dict(row).items()}


def actor_role(ctx: AuthzContext) -> str | None:
    for r in ("FARM_OWNER", "SALES_MANAGER", "FARM_MANAGER"):
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


# ---- reads (public) -------------------------------------------------------------------------------------------------

def _fetch(conn: Connection, sid: uuid.UUID | str, *, lock: bool = False) -> dict[str, Any]:
    row = conn.execute(text("SELECT * FROM sales_log WHERE sales_log_id = :s" + (" FOR UPDATE" if lock else "")),
                       {"s": _uuid(sid)}).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def get_sales_log(conn: Connection, sales_log_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: the sale as an API-shaped dict (404 when unknown or not an id; cancelled rows too)."""
    return _json(_fetch(conn, sales_log_id))


def get_sales_scope(conn: Connection, sales_log_id: uuid.UUID | str) -> SalesScope:
    """Public: account, cycle, status, date and the registrar / approver of a sale (404 when unknown)."""
    sid = _uuid(sales_log_id)
    r = conn.execute(
        text("""SELECT s.sales_log_id, s.crop_cycle_id, s.approval_status, s.sold_at, s.created_by, s.approved_by,
                       COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                  FROM sales_log s JOIN crop_cycle cc ON cc.crop_cycle_id = s.crop_cycle_id
                  JOIN field f ON f.field_id = cc.field_id WHERE s.sales_log_id = :s"""), {"s": sid}).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")

    def u(v: Any) -> uuid.UUID | None:
        return None if v is None else uuid.UUID(str(v))

    return SalesScope(sid, r.crop_cycle_id, u(r.farm_id), r.approval_status, r.sold_at, u(r.created_by),
                      u(r.approved_by))


def ensure_sales_access(conn: Connection, ctx: AuthzContext, sales_log_id: uuid.UUID | str) -> SalesScope:
    try:
        scope = get_sales_scope(conn, sales_log_id)
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
    except AppError as exc:
        raise _deny() from exc
    return scope


def list_sales_of_cycle(
    conn: Connection, crop_cycle_id: str, *, include_cancelled: bool = False, limit: int | None = None,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Public: the sales of a cycle, oldest sale date first; cancelled rows only on request."""
    sql = f"""SELECT * FROM sales_log WHERE crop_cycle_id = :c AND (:all OR {_LIVE})
              ORDER BY sold_at, created_at, sales_log_id"""
    p: dict[str, Any] = {"c": crop_cycle_id, "all": include_cancelled}
    if limit is not None:
        sql += " LIMIT :lim OFFSET :off"
        p.update(lim=limit, off=offset)
    return [_json(r) for r in conn.execute(text(sql), p).mappings()]


def _count(conn: Connection, crop_cycle_id: str, include_cancelled: bool) -> int:
    return int(conn.execute(
        text(f"SELECT count(*) FROM sales_log WHERE crop_cycle_id = :c AND (:all OR {_LIVE})"),
        {"c": crop_cycle_id, "all": include_cancelled}).scalar_one())


def _live_sold(conn: Connection, crop_cycle_id: str, *, excluding: uuid.UUID | None = None) -> Decimal:
    return Decimal(conn.execute(
        text(f"""SELECT COALESCE(SUM(sold_qty), 0) FROM sales_log
                  WHERE crop_cycle_id = :c AND {_LIVE}
                    AND (CAST(:x AS uuid) IS NULL OR sales_log_id <> :x)"""),
        {"c": crop_cycle_id, "x": excluding}).scalar_one())


def remaining_sellable_qty(conn: Connection, crop_cycle_id: str) -> Decimal:
    """Public: live harvest marketable quantity minus live sales (FR-SALE-06)."""
    return rules.remaining_qty(marketable_qty_total(conn, crop_cycle_id), _live_sold(conn, crop_cycle_id))


def net_sales_amount(conn: Connection, crop_cycle_id: str) -> Decimal:
    """Public: sum of ``sales_amount`` of the non-cancelled sales of a cycle (pending and confirmed)."""
    return Decimal(conn.execute(
        text(f"SELECT COALESCE(SUM(sales_amount), 0) FROM sales_log WHERE crop_cycle_id = :c AND {_LIVE}"),
        {"c": crop_cycle_id}).scalar_one())


def parse_list_query(*, crop_cycle_id: str | None) -> str:
    if crop_cycle_id is None:
        raise AppError(VALIDATION_FAILED, "crop_cycle_id is required",
                       field_errors=[FieldError("crop_cycle_id", "required", "작형(crop_cycle_id)을 지정하세요")])
    if not schemas.CYCLE_ID_RE.match(crop_cycle_id):
        msg = "crop_cycle_id has an invalid format"
        raise AppError(INVALID_QUERY, msg, field_errors=[FieldError("crop_cycle_id", "invalid_value", msg)])
    return crop_cycle_id


def list_for_api(
    conn: Connection, crop_cycle_id: str, *, include_cancelled: bool, limit: int, offset: int
) -> dict[str, Any]:
    return {
        "items": list_sales_of_cycle(conn, crop_cycle_id, include_cancelled=include_cancelled, limit=limit,
                                     offset=offset),
        "total": _count(conn, crop_cycle_id, include_cancelled), "limit": limit, "offset": offset,
        "remaining_sellable_qty": float(remaining_sellable_qty(conn, crop_cycle_id)),
    }


# ---- shared checks -------------------------------------------------------------------------------------------------

def _lock_cycle(conn: Connection, crop_cycle_id: str) -> str:
    conn.execute(text("SELECT 1 FROM crop_cycle WHERE crop_cycle_id = :c FOR UPDATE"), {"c": crop_cycle_id})
    return get_cycle_scope(conn, crop_cycle_id).status


def _assert_status(status: str, allowed: tuple[str, ...]) -> None:
    if status not in allowed:
        raise AppError(INVALID_STATE_TRANSITION, f"작형 상태({status})에서는 판매를 등록·정정·취소할 수 없습니다.")


def _channel(code: str, name: str | None, *, previous: str | None = None) -> None:
    """422 for an unknown code, 400 for the name rule. ``previous``: the stored channel of a correction."""
    if code not in rules.CHANNELS:
        raise AppError(UNPROCESSABLE, "판매채널 코드가 목록에 없습니다",
                       field_errors=[FieldError("sales_channel", "unknown_channel",
                                                "DIRECT·AUCTION_MARKET·WHOLESALE_MARKET·ONLINE·OTHER 중에서 고르세요")])
    if code == "OTHER" and name is None and previous == "OTHER":
        return  # the stored name is kept (S-5)
    issue = rules.channel_issue(code, name)
    if issue is not None:
        raise _bad("sales_channel_name", issue, "판매채널 OTHER 에는 명칭이 필요하며 다른 채널에는 쓸 수 없습니다")


def _check_remaining(
    conn: Connection, crop_cycle_id: str, qty: Decimal, *, excluding: uuid.UUID | None = None
) -> None:
    remaining = rules.remaining_qty(marketable_qty_total(conn, crop_cycle_id),
                                    _live_sold(conn, crop_cycle_id, excluding=excluding))
    if rules.exceeds_remaining(qty, remaining):
        raise AppError(
            UNPROCESSABLE, f"판매가능 잔여수량({max(remaining, rules.ZERO)})을 넘는 판매입니다.",
            field_errors=[FieldError("sold_qty", "exceeds_remaining_qty", "잔여 판매가능수량을 넘을 수 없습니다")])


def _holds(conn: Connection, ctx: AuthzContext, code: str, farm: uuid.UUID) -> bool:
    try:
        authorize(conn, ctx.user_id, code, farm)
    except AppError as exc:
        if exc.error_code != PERMISSION_DENIED:
            raise
        return False
    return True


def _ctx_for_cycle(
    conn: Connection, ctx: AuthzContext, crop_cycle_id: str, code: str
) -> tuple[AuthzContext, uuid.UUID]:
    try:
        farm = get_cycle_scope(conn, crop_cycle_id).farm_business_id
    except AppError as exc:
        raise _deny() from exc
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise _deny()
    ctx_farm = authorize(conn, ctx.user_id, code, farm, state_check=require_operational_account)
    ensure_cycle_access(conn, ctx_farm, crop_cycle_id)
    return ctx_farm, farm


def _with_remaining(conn: Connection, row: dict[str, Any]) -> dict[str, Any]:
    out = dict(row)
    out["remaining_sellable_qty"] = float(remaining_sellable_qty(conn, row["crop_cycle_id"]))
    return out


# ---- lot mode (FR-SALE-03, ADR-0055; the work is the Extended ``sales_lot`` handler) ---------------------

def _lot_error(code: str, message: str) -> AppError:
    return AppError(UNPROCESSABLE, message, field_errors=[FieldError("allocations", code, message)])


def _has_live_lot(conn: Connection, crop_cycle_id: str) -> bool:
    return bool(conn.execute(text("SELECT EXISTS (SELECT 1 FROM storage_lot WHERE crop_cycle_id = :c "
                                  "AND cancelled_at IS NULL)"), {"c": crop_cycle_id}).scalar_one())


def _is_lot_sale(conn: Connection, sales_log_id: uuid.UUID) -> bool:
    """True when the Extended handler says the sale has allocation rows (kept as history after a cancel too). Core
    names no Extended table (TC-FR-SALE-06-08); without a handler no sale is a lot sale."""
    handler = lot_hook.get_lot_mode()
    return handler is not None and handler.has_allocations(conn, sales_log_id)


def _handler() -> lot_hook.LotModeHandler:
    handler = lot_hook.get_lot_mode()
    if handler is None:
        raise _lot_error("lot_mode_unavailable", "로트 배분 판매를 처리할 수 없는 환경입니다(저장 모듈 없음).")
    return handler


def _requests(items: list[schemas.AllocationIn] | None) -> list[lot_hook.LotAllocationRequest] | None:
    if items is None:
        return None
    return [lot_hook.LotAllocationRequest(i.storage_lot_id, i.allocated_qty) for i in items]


def _check_grade(conn: Connection, grade: uuid.UUID | None) -> None:
    """``quality_grade_detail_id`` must be an active grade code of the quality grade system (400, like the quality
    tests); the unit price stays what the seller entered (ADR-0055)."""
    if grade is None:
        return
    r = conn.execute(
        text("""SELECT d.is_active, d.review_status, c.category_group, p.detail_code AS parent_code
                  FROM code_detail d JOIN code_category c ON c.category_id = d.category_id
                  LEFT JOIN code_detail p ON p.detail_id = d.parent_detail_id WHERE d.detail_id = :d"""),
        {"d": grade}).first()
    if (r is None or r.category_group != "QUALITY_GRADE_SYSTEM" or r.parent_code not in ("OFFICIAL", "BUYER")
            or not r.is_active or r.review_status == "DEPRECATED"):
        raise _bad("quality_grade_detail_id", "invalid_reference",
                   "품질등급 체계(QUALITY_GRADE_SYSTEM)의 사용 중인 등급 코드가 아닙니다")


# ---- order (FR-SALE-02) ---------------------------------------------------------------------------------------------

def create_order(conn: Connection, ctx: AuthzContext, body: schemas.SalesOrderCreate) -> dict[str, Any]:
    ctx_farm, farm = _ctx_for_cycle(conn, ctx, body.crop_cycle_id, "SALES_CREATE")
    status = _lock_cycle(conn, body.crop_cycle_id)
    close_guard.assert_open(conn, farm, crop_cycle_id=body.crop_cycle_id)  # ADR-0178 #1: before the status check
    _assert_status(status, rules.CYCLE_STATUSES_ORDER)
    oid = conn.execute(
        text("""INSERT INTO sales_order (crop_cycle_id, buyer_name, ordered_qty, order_price_amount, order_date,
                                         created_by, updated_by)
                VALUES (:c, :b, :q, :p, :d, :u, :u) RETURNING sales_order_id"""),
        {"c": body.crop_cycle_id, "b": body.buyer_name, "q": body.ordered_qty, "p": body.order_price_amount,
         "d": body.order_date, "u": ctx.user_id}).scalar_one()
    row = _json(conn.execute(text("SELECT * FROM sales_order WHERE sales_order_id = :o"), {"o": oid}).mappings().one())
    audit.record(conn, "sales_order", uuid.UUID(str(oid)), "CREATE", None, row, None, ctx.user_id,
                 actor_role(ctx_farm))
    return row


# ---- create (FR-SALE-01, FR-SALE-06) ---------------------------------------------------------------------------------

def _linked_order(conn: Connection, crop_cycle_id: str, order_id: str) -> uuid.UUID:
    oid = uuid.UUID(order_id)
    st = conn.execute(text("SELECT crop_cycle_id, status FROM sales_order WHERE sales_order_id = :o"),
                      {"o": oid}).first()
    if st is None or st.crop_cycle_id != crop_cycle_id or st.status == "CANCELLED":
        raise _bad("sales_order_id", "invalid_order", "이 작형의 유효한 주문이 아닙니다")
    return oid


def _duplicate(conn: Connection, crop_cycle_id: str, candidate: dict[str, Any]) -> bool:
    recent = conn.execute(
        text(f"""SELECT * FROM sales_log WHERE crop_cycle_id = :c AND {_LIVE}
                  AND created_at > now() - interval '{rules.DUPLICATE_WINDOW_MINUTES} minutes'"""),
        {"c": crop_cycle_id}).mappings()
    for r in recent:
        existing = dict(r)
        existing["sales_order_id"] = None if r["sales_order_id"] is None else str(r["sales_order_id"])
        if rules.same_content(existing, candidate):
            return True
    return False


def create_sales_log(conn: Connection, ctx: AuthzContext, body: schemas.SalesLogCreate) -> dict[str, Any]:
    cycle_id = body.crop_cycle_id
    ctx_farm, farm = _ctx_for_cycle(conn, ctx, cycle_id, "SALES_CREATE")
    status = _lock_cycle(conn, cycle_id)
    close_guard.assert_open(conn, farm, year_month=body.sold_at, crop_cycle_id=cycle_id)
    _assert_status(status, rules.CYCLE_STATUSES_NEW_SALE)
    _channel(body.sales_channel, body.sales_channel_name)
    order_id = None if body.sales_order_id is None else _linked_order(conn, cycle_id, body.sales_order_id)
    _check_grade(conn, body.quality_grade_detail_id)
    lot = _has_live_lot(conn, cycle_id)
    requested = _requests(body.allocations)
    handler: lot_hook.LotModeHandler | None = None
    if lot:  # ADR-0055: a cycle with a live lot sells through lot allocation only
        if not requested:
            raise _lot_error("allocations_required",
                             "저장 로트가 있는 작형은 로트 배분(allocations)으로만 판매할 수 있습니다(ADR-0055).")
        handler = _handler()
    else:
        if requested:
            raise _lot_error("no_live_lot", "저장 로트가 없는 작형에는 로트 배분을 보낼 수 없습니다.")
        _check_remaining(conn, cycle_id, body.sold_qty)
    if _duplicate(conn, cycle_id, {
        "buyer_name": body.buyer_name, "sold_qty": body.sold_qty, "unit_price_amount": body.unit_price_amount,
        "sold_at": body.sold_at, "sales_channel": body.sales_channel,
        "sales_order_id": None if order_id is None else str(order_id),
    }):
        raise AppError(CONFLICT, "같은 내용의 판매가 방금 등록되었습니다. 목록을 확인하세요(중복 등록 방지).")
    sid = conn.execute(
        text("""INSERT INTO sales_log (crop_cycle_id, sales_order_id, sold_qty, unit_price_amount, sales_amount,
                                       buyer_name, sales_channel, sales_channel_name, quality_grade_detail_id,
                                       sold_at, approval_status, created_by, updated_by)
                VALUES (:c, :o, :q, :p, :a, :b, :ch, :chn, :g, :d, 'PENDING', :u, :u) RETURNING sales_log_id"""),
        {"c": cycle_id, "o": order_id, "q": body.sold_qty, "p": body.unit_price_amount,
         "a": rules.sales_amount(body.sold_qty, body.unit_price_amount), "b": body.buyer_name,
         "ch": body.sales_channel, "chn": None if body.sales_channel_name is None else body.sales_channel_name.strip(),
         "g": body.quality_grade_detail_id, "d": body.sold_at, "u": ctx.user_id}).scalar_one()
    placed: list[dict[str, Any]] | None = None
    if handler is not None and requested:
        placed = handler.on_create(
            conn, ctx_farm, sales_log_id=uuid.UUID(str(sid)), crop_cycle_id=cycle_id, sold_qty=body.sold_qty,
            sold_at=body.sold_at, allocations=requested)
    row = get_sales_log(conn, sid)
    if placed is not None:
        row["allocations"] = placed
    audit.record(conn, "sales_log", uuid.UUID(str(sid)), "CREATE", None, row, None, ctx.user_id, actor_role(ctx_farm))
    return _with_remaining(conn, row)


# ---- correction (FR-SALE-07, FR-SALE-06) -----------------------------------------------------------------------------

def _may_touch_pending(conn: Connection, ctx: AuthzContext, farm: uuid.UUID, row: dict[str, Any]) -> None:
    """A pending sale is changed by its registrar or by a SALES_CONFIRM holder (API spec s.11)."""
    if row["created_by"] is not None and uuid.UUID(str(row["created_by"])) == ctx.user_id:
        return
    if not _holds(conn, ctx, "SALES_CONFIRM", farm):
        raise _deny()


def update_sales_log(
    conn: Connection, ctx: AuthzContext, sales_log_id: uuid.UUID | str, patch: schemas.SalesLogPatch
) -> dict[str, Any]:
    given = patch.model_fields_set
    for name in _COLS:
        if name in given and getattr(patch, name) is None:
            raise _bad(name, "null_not_allowed", f"{name} 은(는) null 로 지울 수 없습니다")
    wanted = {name: getattr(patch, name) for name in _COLS if name in given}
    name_given = "sales_channel_name" in given
    requested = _requests(patch.allocations)
    if not wanted and not name_given and requested is None:
        raise _bad("sold_qty", "nothing_to_change", "수정할 값이 없습니다")
    scope = ensure_sales_access(conn, ctx, sales_log_id)
    farm = scope.farm_business_id
    assert farm is not None
    status = _lock_cycle(conn, scope.crop_cycle_id)
    row = _fetch(conn, scope.sales_log_id, lock=True)
    _may_touch_pending(conn, ctx, farm, row)
    close_guard.assert_open(conn, farm, year_month=row["sold_at"], crop_cycle_id=scope.crop_cycle_id)
    new_day = wanted.get("sold_at")
    if new_day is not None and new_day != row["sold_at"]:
        close_guard.assert_open(conn, farm, year_month=new_day, crop_cycle_id=scope.crop_cycle_id)
    concurrency.assert_unmodified(conn, "sales_log", "sales_log_id", scope.sales_log_id, patch.expected_updated_at)
    if not rules.is_editable(row["approval_status"]):
        raise AppError(INVALID_STATE_TRANSITION,
                       f"확정 전(PENDING) 판매만 정정할 수 있습니다(현재 {row['approval_status']}).")
    _assert_status(status, rules.CYCLE_STATUSES_CHANGE)
    changes = {k: v for k, v in wanted.items() if row[k] != v}
    if "sales_channel" in wanted or name_given:
        code = wanted.get("sales_channel", row["sales_channel"])
        _channel(code, patch.sales_channel_name if name_given else None, previous=row["sales_channel"])
        new_name = (row["sales_channel_name"] if code == "OTHER" else None) if not (
            name_given and patch.sales_channel_name is not None) else patch.sales_channel_name.strip()
        if new_name != row["sales_channel_name"]:
            changes["sales_channel_name"] = new_name
    lot_sale = _is_lot_sale(conn, scope.sales_log_id)
    handler: lot_hook.LotModeHandler | None = None
    if lot_sale or requested is not None:
        handler = _handler()
        if not lot_sale and not _has_live_lot(conn, scope.crop_cycle_id):
            raise _lot_error("no_live_lot", "저장 로트가 없는 작형에는 로트 배분을 보낼 수 없습니다.")
    merged = {**row, **changes}
    before = _json(row)
    placed: list[dict[str, Any]] | None = None
    lots_changed = False
    if handler is not None:
        before["allocations"] = handler.allocations(conn, scope.sales_log_id)
        placed, lots_changed = handler.on_update(
            conn, ctx, sales_log_id=scope.sales_log_id, crop_cycle_id=scope.crop_cycle_id,
            sold_qty=Decimal(str(merged["sold_qty"])), sold_at=merged["sold_at"], allocations=requested,
            reason=patch.reason)
    if not changes and not name_given and not lots_changed:
        raise _bad("sold_qty", "no_change", "현재 값과 같아 수정할 내용이 없습니다")
    if "sold_qty" in changes and handler is None:  # direct deduction; a lot sale is limited by its lots' stock
        _check_remaining(conn, scope.crop_cycle_id, merged["sold_qty"], excluding=scope.sales_log_id)
    if "sold_qty" in changes or "unit_price_amount" in changes:
        changes["sales_amount"] = rules.sales_amount(merged["sold_qty"], merged["unit_price_amount"])
    if changes:
        sets = ", ".join(f"{k} = :{k}" for k in changes)  # keys come from the fixed column tuple, never from input
        conn.execute(text(f"UPDATE sales_log SET {sets}, updated_at = now(), updated_by = :actor "
                          "WHERE sales_log_id = :s"), {**changes, "actor": ctx.user_id, "s": scope.sales_log_id})
    result = get_sales_log(conn, scope.sales_log_id)
    if placed is not None:
        result["allocations"] = placed
    audit.record(conn, "sales_log", scope.sales_log_id, "UPDATE", before, dict(result), patch.reason, ctx.user_id,
                 actor_role(ctx))
    return _with_remaining(conn, result)


# ---- cancel (FR-SALE-07; ADR-0054 pattern A) -------------------------------------------------------------------------

def cancel_sales_log(
    conn: Connection, ctx: AuthzContext, sales_log_id: uuid.UUID | str, reason: str
) -> dict[str, Any]:
    why = cancel.require_reason({"reason": reason})
    scope = ensure_sales_access(conn, ctx, sales_log_id)
    farm = scope.farm_business_id
    assert farm is not None
    status = _lock_cycle(conn, scope.crop_cycle_id)
    row = _fetch(conn, scope.sales_log_id, lock=True)
    needed = rules.cancel_permission(row["approval_status"])
    if needed is None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 판매입니다. 취소는 되돌릴 수 없습니다.")
    role = actor_role(ctx)
    if needed == "SALES_CANCEL":
        ctx_cancel = authorize(conn, ctx.user_id, "SALES_CANCEL", farm, state_check=require_operational_account)
        role = actor_role(ctx_cancel)
    else:
        _may_touch_pending(conn, ctx, farm, row)
    close_guard.assert_open(conn, farm, year_month=row["sold_at"], crop_cycle_id=scope.crop_cycle_id)
    _assert_status(status, rules.CYCLE_STATUSES_CHANGE)
    if needed == "SALES_CANCEL":
        blocked = conn.execute(
            text("SELECT 1 FROM settlement_log WHERE sales_log_id = :s AND approval_status = 'CONFIRMED' LIMIT 1"),
            {"s": scope.sales_log_id}).first()
        if blocked is not None:
            raise AppError(INVALID_STATE_TRANSITION, "확정된 정산이 연결되어 있습니다. 정산을 먼저 취소하세요.")
    handler = _handler() if _is_lot_sale(conn, scope.sales_log_id) else None
    cancel.cancel_with_status(conn, "sales_log", "sales_log_id", scope.sales_log_id,
                              status_column="approval_status", to_status="CANCELLED",
                              allowed_from=("PENDING", "CONFIRMED"), reason=why, actor_user=ctx.user_id,
                              actor_role=role)
    result = get_sales_log(conn, scope.sales_log_id)
    if handler is not None:  # the reserved stock goes back; the allocation rows stay as history (ADR-0054)
        result["allocations"] = handler.on_cancel(
            conn, ctx, sales_log_id=scope.sales_log_id, crop_cycle_id=scope.crop_cycle_id, sold_at=row["sold_at"],
            reason=why)
    return _with_remaining(conn, result)


def sales_totals_of_cycles(conn: Connection, crop_cycle_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Public (ADR-0183, WO-438): per cycle the live sales' ``sales_amount`` total (``net_sales_amount``), the number
    of live sales and of PENDING ones, for many cycles in ONE statement (no N+1). Cycles without a live sale are
    absent."""
    if not crop_cycle_ids:
        return {}
    rows = conn.execute(
        text(
            f"""SELECT crop_cycle_id, COALESCE(SUM(sales_amount), 0) AS sales, count(*) AS live,
                       count(*) FILTER (WHERE approval_status = 'PENDING') AS pending
                  FROM sales_log WHERE crop_cycle_id = ANY(CAST(:ids AS text[])) AND {_LIVE}
                 GROUP BY crop_cycle_id"""
        ),
        {"ids": list(crop_cycle_ids)},
    ).mappings()
    return {
        r["crop_cycle_id"]: {"sales_amount": Decimal(r["sales"]), "live_count": int(r["live"]),
                             "pending_count": int(r["pending"])}
        for r in rows
    }
