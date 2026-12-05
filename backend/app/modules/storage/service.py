"""Storage lots and stock events: register, correct, cancel, read, transfer, and the storage loss of a crop cycle.

FR-STORE-01, FR-STORE-02, FR-STORE-03; ADR-0003, 0014, 0019, 0054, 0055, 0056, 0057, 0168, 0176 #2, 0178 #1, 0180.

The service never commits (the router commits once, so the lot, its INBOUND event and its ``audit_log`` row go
together). Other modules are reached only through their public functions (PD-33): ``crop_cycle``, ``harvest``,
``sales``; ``profit`` only lazily and only when the caller gives no total cost (the profit view itself calls
``storage_loss_of_cycle`` with its own total cost, so the two never recurse).

Assumptions (RESULT-WO-407 section 5; each one is the conservative default of the work order):
* A-1 The close month of a lot is the month of ``stored_at`` (a lot stored without a date gets the day of the call in
  Korean time), of an event the month of ``txn_date``; the cycle's season close applies as well. The close check runs
  BEFORE the state checks (ADR-0178 #1).
* A-2 A lot is registered while the cycle is IN_PROGRESS or HARVESTED; events (loss, adjustment, transfer, later
  stock-in) are recorded while it is IN_PROGRESS, HARVESTED or SETTLED (the same sets as a new sale and a sale
  correction in the sales module). Anything else is 409 INVALID_STATE_TRANSITION.
* A-3 A later INBOUND on an existing lot obeys the same entry limit as a new lot (it stores more of the harvest); an
  ADJUSTMENT does not (it corrects a record).
* A-4 A FIELD_WORKER registers lots and records stock-in / loss / transfers in the cycles they are assigned to, and
  corrects (PATCH), cancels or ADJUSTS only a lot they wrote (API spec Extended section 0). A FIELD_WORKER who sends a
  money key gets 403 (ADR-0176 #2).
* A-5 ``storage_loss_amount`` = loss quantity x total cost / marketable quantity, rounded to two decimals (half up) from
  the exact ratio; ``unit_cost_per_kg`` is the same ratio rounded to two decimals. The total cost is the one of the
  profit view of the asked basis (default MANAGEMENT). Without a marketable quantity both are null (ADR-0055).
* A-6 Auto lot code ``LOT-YYYYMMDD-NNN`` (the day it was stored, a number that is free in the account).
* A-7 Quantities are kg whatever label ``unit`` carries (the harvest quantities are kg); ``unit`` defaults to ``kg``.
"""
from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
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
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, authorize
from app.core.sensitive import must_hide_sensitive
from app.modules.crop_cycle import assert_cycle_status, ensure_cycle_access, get_cycle_scope
from app.modules.harvest import marketable_qty_total
from app.modules.sales import remaining_sellable_qty
from app.modules.storage import ledger, rules

_DENIED = "접근 권한이 없습니다"
CYCLE_STATUSES_NEW_LOT: tuple[str, ...] = ("IN_PROGRESS", "HARVESTED")
CYCLE_STATUSES_EVENT: tuple[str, ...] = ("IN_PROGRESS", "HARVESTED", "SETTLED")

_LOT_SQL = f"""
SELECT l.storage_lot_id, l.crop_cycle_id, l.lot_code, l.location, l.initial_qty, l.unit, l.stored_at, l.created_at,
       l.created_by, l.updated_at, l.updated_by, l.cancelled_at, l.cancelled_by, l.cancel_reason,
       CASE WHEN l.cancelled_at IS NOT NULL THEN 0 ELSE
            (SELECT {rules.SQL_BALANCE} FROM inventory_txn t WHERE t.storage_lot_id = l.storage_lot_id) END
            AS balance_qty,
       (SELECT COALESCE(SUM(p.txn_qty), 0) FROM inventory_txn p WHERE p.storage_lot_id = l.storage_lot_id
         AND p.txn_type = 'DISPOSAL' AND p.approval_status = 'PENDING') AS pending_disposal_qty
  FROM storage_lot l
"""


@dataclass(frozen=True)
class LotScope:
    """Where a lot lives; what the gate needs to authorize a call about it."""

    storage_lot_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID | None
    stored_at: date | None
    created_at: datetime | None
    created_by: uuid.UUID | None
    is_cancelled: bool

    @property
    def close_month(self) -> date | None:
        """The date that picks the close month (A-1): the day it was stored, else the day it was recorded."""
        return self.stored_at if self.stored_at is not None else (
            None if self.created_at is None else self.created_at.date())


def deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _opt_str(value: Any) -> str | None:
    return None if value is None else str(value)


def _iso(value: Any) -> str | None:
    return None if value is None else value.isoformat()


def _num(value: Any) -> Any:
    return float(value) if isinstance(value, Decimal) else value


def _present_lot(r: Mapping[Any, Any]) -> dict[str, Any]:
    return {
        "storage_lot_id": str(r["storage_lot_id"]),
        "crop_cycle_id": r["crop_cycle_id"],
        "lot_code": r["lot_code"],
        "location": r["location"],
        "initial_qty": _num(r["initial_qty"]),
        "unit": r["unit"],
        "stored_at": _iso(r["stored_at"]),
        "balance_qty": _num(Decimal(r["balance_qty"])),  # the sum of the events, never a stored column (ADR-0003)
        "pending_disposal_qty": _num(Decimal(r["pending_disposal_qty"])),  # shown apart: not in the balance
        "created_at": _iso(r["created_at"]),
        "created_by": _opt_str(r["created_by"]),
        "updated_at": _iso(r["updated_at"]),
        "cancelled_at": _iso(r["cancelled_at"]),
        "cancelled_by": _opt_str(r["cancelled_by"]),
        "cancel_reason": r["cancel_reason"],
    }


# ---- reads ---------------------------------------------------------------------------------------------------------

def _lot_view(conn: Connection, lid: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(text(_LOT_SQL + " WHERE l.storage_lot_id = :l"), {"l": lid}).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return _present_lot(row)


def get_lot(conn: Connection, storage_lot_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: one lot with its balance and pending disposal quantity (404 when unknown; a cancelled lot too)."""
    return _lot_view(conn, ledger.to_uuid(storage_lot_id))


def list_lots_of_cycle(conn: Connection, crop_cycle_id: str, include_cancelled: bool = False) -> list[dict[str, Any]]:
    """Public: the lots of a cycle, oldest stored first, each with ``balance_qty`` (sum of events) and
    ``pending_disposal_qty``. Cancelled lots only on request."""
    rows = conn.execute(
        text(_LOT_SQL + """ WHERE l.crop_cycle_id = :c AND (:cancelled OR l.cancelled_at IS NULL)
                ORDER BY l.stored_at NULLS LAST, l.created_at, l.storage_lot_id"""),
        {"c": crop_cycle_id, "cancelled": include_cancelled},
    ).mappings()
    return [_present_lot(r) for r in rows]


def get_lot_scope(conn: Connection, storage_lot_id: uuid.UUID | str) -> LotScope:
    lid = ledger.to_uuid(storage_lot_id)
    r = conn.execute(
        text(
            """SELECT l.storage_lot_id, l.crop_cycle_id, l.stored_at, l.created_at, l.created_by, l.cancelled_at,
                      COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                 FROM storage_lot l JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id
                 JOIN field f ON f.field_id = cc.field_id WHERE l.storage_lot_id = :l"""
        ),
        {"l": lid},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return LotScope(
        lid, r.crop_cycle_id, None if r.farm_id is None else uuid.UUID(str(r.farm_id)), r.stored_at, r.created_at,
        None if r.created_by is None else uuid.UUID(str(r.created_by)), r.cancelled_at is not None,
    )


def ensure_lot_access(conn: Connection, ctx: AuthzContext, storage_lot_id: uuid.UUID | str) -> LotScope:
    """403 unless the caller may see the lot's cycle (account + ASSIGNED_FIELDS, ADR-0168). Unknown id: same 403."""
    try:
        scope = get_lot_scope(conn, storage_lot_id)
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
    except AppError as exc:
        raise deny() from exc
    return scope


def parse_list_query(*, crop_cycle_id: str | None) -> str | None:
    if crop_cycle_id is not None and not rules.CYCLE_ID_RE.match(crop_cycle_id):
        msg = "crop_cycle_id has an invalid format"
        raise AppError(INVALID_QUERY, msg, field_errors=[FieldError("crop_cycle_id", "invalid_value", msg)])
    return crop_cycle_id


def list_for_api(
    conn: Connection, ctx: AuthzContext, farm: uuid.UUID, crop_cycle_id: str | None, *, limit: int, offset: int,
    include_cancelled: bool = False,
) -> dict[str, Any]:
    """Live lots of a cycle (or of the account, within the caller's scope) with ``total`` / ``limit`` / ``offset``;
    cancelled lots only with ``include_cancelled`` (QA-D-092 / ADR-0182 decision 3).
    FIELD_WORKER (ASSIGNED_FIELDS): only cycles with a current assignment."""
    where = """COALESCE(cc.farm_business_id, f.farm_business_id) = :farm AND (:inc OR l.cancelled_at IS NULL)
        AND (CAST(:cycle AS text) IS NULL OR l.crop_cycle_id = :cycle)
        AND (NOT :restricted OR EXISTS (SELECT 1 FROM field_assignment fa WHERE fa.crop_cycle_id = l.crop_cycle_id
                                         AND fa.user_id = :uid AND fa.revoked_at IS NULL))"""
    params = {"farm": farm, "cycle": crop_cycle_id, "restricted": farm in ctx.restricted_farm_ids, "uid": ctx.user_id,
              "inc": include_cancelled}
    join = ("FROM storage_lot l JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id "
            "JOIN field f ON f.field_id = cc.field_id")
    total = conn.execute(text(f"SELECT count(*) {join} WHERE {where}"), params).scalar_one()
    ids = [uuid.UUID(str(r[0])) for r in conn.execute(
        text(f"""SELECT l.storage_lot_id {join} WHERE {where}
                 ORDER BY l.stored_at DESC NULLS LAST, l.created_at DESC, l.storage_lot_id LIMIT :lim OFFSET :off"""),
        {**params, "lim": limit, "off": offset},
    ).all()]
    items = [_lot_view(conn, i) for i in ids]
    return {"items": items, "total": int(total), "limit": limit, "offset": offset}


def list_transactions(
    conn: Connection, storage_lot_id: uuid.UUID | str, *, limit: int, offset: int
) -> dict[str, Any]:
    """The events of a lot in the order they were recorded, with the live evidence photos of each DISPOSAL (``file_id``,
    ``upload_channel``; never a storage key), the balance and the pending disposal quantity of the lot."""
    lid = ledger.to_uuid(storage_lot_id)
    total = conn.execute(text("SELECT count(*) FROM inventory_txn WHERE storage_lot_id = :l"), {"l": lid}).scalar_one()
    rows = conn.execute(
        text(f"""SELECT {ledger._TXN_COLUMNS} FROM inventory_txn WHERE storage_lot_id = :l
                  ORDER BY created_at, inventory_txn_id LIMIT :lim OFFSET :off"""),
        {"l": lid, "lim": limit, "off": offset},
    ).mappings().all()
    ids = [r["inventory_txn_id"] for r in rows if r["txn_type"] == "DISPOSAL"]
    photos: dict[str, list[dict[str, Any]]] = {}
    if ids:
        for p in conn.execute(
            text("""SELECT evidence_photo_id, inventory_txn_id, upload_channel, description, created_at, created_by
                      FROM evidence_photo WHERE inventory_txn_id = ANY(:ids) AND cancelled_at IS NULL
                     ORDER BY created_at, evidence_photo_id"""),
            {"ids": ids},
        ).mappings():
            photos.setdefault(str(p["inventory_txn_id"]), []).append({
                "file_id": str(p["evidence_photo_id"]), "upload_channel": p["upload_channel"],
                "description": p["description"],
                "created_at": _iso(p["created_at"]), "created_by": _opt_str(p["created_by"]),
            })
    items = []
    for r in rows:
        item = ledger.present_txn(r)
        if r["txn_type"] == "DISPOSAL":
            item["evidence_photos"] = photos.get(str(r["inventory_txn_id"]), [])
        items.append(item)
    cancelled = conn.execute(
        text("SELECT cancelled_at IS NOT NULL FROM storage_lot WHERE storage_lot_id = :l"), {"l": lid}
    ).scalar()
    balance = Decimal(0) if cancelled else ledger.raw_balance(conn, lid)
    return {"items": items, "total": int(total), "limit": limit, "offset": offset, "balance_qty": _num(balance),
            "pending_disposal_qty": _num(ledger.pending_disposal_qty(conn, lid))}


# ---- shared checks -------------------------------------------------------------------------------------------------

def assert_may_write_record(ctx: AuthzContext, created_by: uuid.UUID | None) -> None:
    """API spec Extended section 0: a caller who is only FIELD_WORKER corrects only the records they wrote."""
    if must_hide_sensitive(ctx.roles) and created_by != ctx.user_id:
        raise deny()


def reject_money_from_field_worker(ctx: AuthzContext, given: Any) -> None:
    """ADR-0176 #2: a FIELD_WORKER who sends a money key gets 403 (checked before the unknown-field 400)."""
    sent = sorted(k for k in given if k in rules.MONEY_FIELDS)
    if sent and must_hide_sensitive(ctx.sensitive_roles):
        raise AppError(
            PERMISSION_DENIED, "현장 작업자는 금액을 입력할 수 없습니다.",
            field_errors=[FieldError(k, "money_not_allowed", "금액 입력 권한이 없습니다") for k in sent],
        )


def _body(raw: Any) -> Mapping[str, Any]:
    if not isinstance(raw, Mapping):
        raise rules.bad("body", "invalid_type", "요청 본문은 JSON 객체여야 합니다")
    return raw


def _lock_cycle(conn: Connection, crop_cycle_id: str) -> None:
    """Serialise the writers that move quantity between harvest, sales and lots (sales locks the same row)."""
    conn.execute(text("SELECT 1 FROM crop_cycle WHERE crop_cycle_id = :c FOR UPDATE"), {"c": crop_cycle_id})


def _lock_farm_codes(conn: Connection, farm: uuid.UUID) -> None:
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"storage_lot_code:{farm}"})


def _code_taken(conn: Connection, farm: uuid.UUID, code: str, excluding: uuid.UUID | None = None) -> bool:
    return bool(conn.execute(
        text(
            """SELECT EXISTS (SELECT 1 FROM storage_lot l JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id
                 JOIN field f ON f.field_id = cc.field_id
                WHERE COALESCE(cc.farm_business_id, f.farm_business_id) = :farm AND l.lot_code = :code
                  AND l.cancelled_at IS NULL AND (CAST(:x AS uuid) IS NULL OR l.storage_lot_id <> :x))"""
        ),
        {"farm": farm, "code": code, "x": excluding},
    ).scalar_one())


def _duplicate_code() -> AppError:
    msg = "같은 로트 코드가 이미 있습니다. 다른 코드를 쓰세요."
    return AppError(CONFLICT, msg, field_errors=[FieldError("lot_code", "duplicate", msg)])


def _auto_code(conn: Connection, farm: uuid.UUID, stored_at: date) -> str:
    n = conn.execute(
        text(
            """SELECT count(*) FROM storage_lot l JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id
                 JOIN field f ON f.field_id = cc.field_id
                WHERE COALESCE(cc.farm_business_id, f.farm_business_id) = :farm"""
        ),
        {"farm": farm},
    ).scalar_one()
    seq = int(n) + 1
    while _code_taken(conn, farm, rules.auto_lot_code(stored_at, seq)):
        seq += 1
    return rules.auto_lot_code(stored_at, seq)


def stock_in_limit(conn: Connection, crop_cycle_id: str) -> Decimal:
    """What may still be stored from the cycle (ADR-0055): Σ marketable_qty of the live harvests − what was sold
    the Core way (a sale that did not come out of a lot) − what the live lots took in. The cycle row must be locked
    by the caller. Built from the public functions of harvest and sales plus the two tables of this domain."""
    marketable = marketable_qty_total(conn, crop_cycle_id)
    unsold = remaining_sellable_qty(conn, crop_cycle_id)  # marketable - every live sale
    allocated = Decimal(conn.execute(
        text("""SELECT COALESCE(SUM(a.allocated_qty), 0) FROM sales_lot_allocation a
                  JOIN sales_log s ON s.sales_log_id = a.sales_log_id
                 WHERE s.crop_cycle_id = :c AND s.approval_status <> 'CANCELLED'"""), {"c": crop_cycle_id}
    ).scalar_one())
    inbound = Decimal(conn.execute(
        text("""SELECT COALESCE(SUM(t.txn_qty), 0) FROM inventory_txn t JOIN storage_lot l
                    ON l.storage_lot_id = t.storage_lot_id
                 WHERE l.crop_cycle_id = :c AND l.cancelled_at IS NULL AND t.txn_type = 'INBOUND'"""),
        {"c": crop_cycle_id}).scalar_one())
    return rules.entry_limit(marketable_total=marketable, core_sold=marketable - unsold - allocated,
                             lots_inbound=inbound)


def _assert_within_limit(conn: Connection, crop_cycle_id: str, qty: Decimal) -> None:
    room = stock_in_limit(conn, crop_cycle_id)
    if qty > room:
        shown = rules.fmt_qty(max(room, Decimal(0)))
        msg = f"입고 한도를 넘습니다. 남은 입고 가능 수량 {shown}, 요청 {rules.fmt_qty(qty)} (ADR-0055)."
        raise AppError(CONFLICT, msg, field_errors=[FieldError("initial_qty", "exceeds_entry_limit", msg)])


def _audit_lot(conn: Connection, lid: uuid.UUID) -> dict[str, Any]:
    r = _lot_view(conn, lid)
    keys = ("storage_lot_id", "crop_cycle_id", "lot_code", "location", "initial_qty", "unit", "stored_at",
            "created_by", "cancelled_at", "cancelled_by", "cancel_reason")
    return {k: r[k] for k in keys}


# ---- create (FR-STORE-01) ------------------------------------------------------------------------------------------

def _parse_create(body: Mapping[str, Any]) -> dict[str, Any]:
    rules.unknown_fields(body.keys(), rules.LOT_CREATE_FIELDS)
    if "initial_qty" not in body or body["initial_qty"] is None:
        raise rules.missing("initial_qty", "입고 수량")
    out: dict[str, Any] = {"initial_qty": rules.parse_qty("initial_qty", body["initial_qty"])}
    if "lot_code" in body and body["lot_code"] is not None:
        out["lot_code"] = rules.parse_text("lot_code", body["lot_code"], rules.MAX_CODE, "로트 코드")
    if "location" in body and body["location"] is not None:
        out["location"] = rules.parse_text("location", body["location"], rules.MAX_LOCATION, "보관 위치")
    out["unit"] = (rules.parse_text("unit", body["unit"], rules.MAX_UNIT, "단위")
                   if body.get("unit") is not None else rules.DEFAULT_UNIT)
    if body.get("stored_at") is not None:
        out["stored_at"] = rules.parse_date("stored_at", body["stored_at"])
    return out


# @trace FR-STORE-01
def create_lot(
    conn: Connection, ctx: AuthzContext, raw_body: Any, today: date
) -> tuple[dict[str, Any], AuthzContext]:
    """Register a lot and its INBOUND event. Order: cycle id (400) -> account and assignment (403) -> FIELD_WORKER money
    (403) -> format (400) -> close period (409) -> cycle state (409) -> code (409) -> entry limit (409) -> rows ->
    audit. Returns the lot and the context judged for the cycle's account."""
    body = _body(raw_body)
    if rules.is_blank(body.get("crop_cycle_id")):
        raise rules.missing("crop_cycle_id", "작형")
    cycle_id = rules.parse_cycle_id("crop_cycle_id", body["crop_cycle_id"])
    try:
        farm = get_cycle_scope(conn, cycle_id).farm_business_id
    except AppError as exc:
        raise deny() from exc
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise deny()
    ctx_farm = authorize(conn, ctx.user_id, "STORAGE_CREATE", farm)
    ensure_cycle_access(conn, ctx_farm, cycle_id)
    reject_money_from_field_worker(ctx_farm, body.keys())
    v = _parse_create(body)
    stored_at: date = v.get("stored_at") or today
    close_guard.assert_open(conn, farm, year_month=stored_at, crop_cycle_id=cycle_id)
    assert_cycle_status(conn, cycle_id, CYCLE_STATUSES_NEW_LOT)
    _lock_cycle(conn, cycle_id)
    _lock_farm_codes(conn, farm)
    code = v.get("lot_code")
    if code is None:
        code = _auto_code(conn, farm, stored_at)
    elif _code_taken(conn, farm, code):
        raise _duplicate_code()
    _assert_within_limit(conn, cycle_id, v["initial_qty"])
    lid = uuid.UUID(str(conn.execute(
        text(
            """INSERT INTO storage_lot (crop_cycle_id, lot_code, location, initial_qty, unit, stored_at, created_by,
                                        updated_by)
               VALUES (:c, :code, :loc, :q, :u, :d, :by, :by) RETURNING storage_lot_id"""
        ),
        {"c": cycle_id, "code": code, "loc": v.get("location"), "q": v["initial_qty"], "u": v["unit"],
         "d": stored_at, "by": ctx.user_id},
    ).scalar_one()))
    inbound = ledger.insert_txn(conn, lid, "INBOUND", v["initial_qty"], stored_at, None, ctx.user_id)
    after = _audit_lot(conn, lid)
    after["inbound_txn_id"] = inbound["inventory_txn_id"]
    audit.record(conn, "storage_lot", lid, "CREATE", None, after, None, ctx.user_id, ledger.actor_role(ctx_farm))
    out = _lot_view(conn, lid)
    out["inbound_txn_id"] = inbound["inventory_txn_id"]
    return out, ctx_farm


# ---- correction (FR-AUTH-25 pattern B) -----------------------------------------------------------------------------

def _parse_patch(body: Mapping[str, Any]) -> tuple[dict[str, Any], datetime | None, Any]:
    if "initial_qty" in body:
        raise rules.bad("initial_qty", "not_editable",
                        "입고 수량은 수정할 수 없습니다. 잔량 정정은 조정(ADJUSTMENT) 사건으로 합니다")
    rules.unknown_fields(body.keys(), rules.LOT_PATCH_FIELDS | rules.LOT_PATCH_CONTROL)
    parsed: dict[str, Any] = {}
    if "lot_code" in body:
        if body["lot_code"] is None:
            raise rules.bad("lot_code", "null_not_allowed", "lot_code 은(는) null 로 지울 수 없습니다")
        parsed["lot_code"] = rules.parse_text("lot_code", body["lot_code"], rules.MAX_CODE, "로트 코드")
    if "location" in body:
        parsed["location"] = (None if body["location"] is None
                              else rules.parse_text("location", body["location"], rules.MAX_LOCATION, "보관 위치"))
    expected = body.get("expected_updated_at")
    return parsed, (None if expected is None else rules.parse_expected_updated_at(expected)), body.get("reason")


# @trace FR-STORE-01
def update_lot(
    conn: Connection, ctx: AuthzContext, storage_lot_id: uuid.UUID | str, raw_body: Any
) -> dict[str, Any]:
    """Correct ``lot_code`` / ``location`` (never the quantity). Order: format (400) -> FIELD_WORKER money (403) ->
    own record (403) -> close period (409) -> optimistic lock (409) -> cancelled (409) -> reason and change (400) ->
    duplicate code (409) -> update -> audit."""
    body = _body(raw_body)
    reject_money_from_field_worker(ctx, body.keys())
    parsed, expected, reason_raw = _parse_patch(body)
    scope = ensure_lot_access(conn, ctx, storage_lot_id)
    farm = scope.farm_business_id
    assert farm is not None
    lot = ledger.lock_lot(conn, scope.storage_lot_id)
    assert_may_write_record(ctx, scope.created_by)
    month = scope.close_month
    close_guard.assert_open(conn, farm, year_month=month, crop_cycle_id=scope.crop_cycle_id)
    if expected is not None:
        concurrency.assert_unmodified(conn, "storage_lot", "storage_lot_id", scope.storage_lot_id, expected)
    if lot["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 저장 로트는 수정할 수 없습니다.")
    reason = cancel.require_reason({"reason": reason_raw})
    changes = {k: v for k, v in parsed.items() if lot[k] != v}
    if not changes:
        raise rules.bad(next(iter(parsed), "reason"), "no_change" if parsed else "nothing_to_change",
                        "수정할 내용이 없습니다")
    if "lot_code" in changes:
        _lock_farm_codes(conn, farm)
        if _code_taken(conn, farm, changes["lot_code"], excluding=scope.storage_lot_id):
            raise _duplicate_code()
    before = _audit_lot(conn, scope.storage_lot_id)
    sets = ", ".join(f"{k} = :{k}" for k in changes if k in rules.LOT_PATCH_FIELDS)  # names from the fixed set only
    conn.execute(
        text(f"UPDATE storage_lot SET {sets}, updated_at = now(), updated_by = :by WHERE storage_lot_id = :l"),
        {**changes, "by": ctx.user_id, "l": scope.storage_lot_id},
    )
    after = _audit_lot(conn, scope.storage_lot_id)
    audit.record(conn, "storage_lot", scope.storage_lot_id, "UPDATE", before, after, reason, ctx.user_id,
                 ledger.actor_role(ctx))
    return _lot_view(conn, scope.storage_lot_id)


# ---- cancel (FR-STORE-01; ADR-0057 pattern: cancelled_at columns, DDL 3) --------------------------------------------

# @trace FR-STORE-01
def cancel_lot(
    conn: Connection, ctx: AuthzContext, storage_lot_id: uuid.UUID | str, raw_body: Any
) -> dict[str, Any]:
    """Cancel a lot: kept for good, out of the balance and of the entry limit. Reason mandatory, audited. A lot with an
    event other than INBOUND, or with a sales allocation, cannot be cancelled (409); neither can one in a closed
    period."""
    why = cancel.require_reason(raw_body)
    scope = ensure_lot_access(conn, ctx, storage_lot_id)
    farm = scope.farm_business_id
    assert farm is not None
    lot = ledger.lock_lot(conn, scope.storage_lot_id)
    assert_may_write_record(ctx, scope.created_by)
    close_guard.assert_open(conn, farm, year_month=scope.close_month, crop_cycle_id=scope.crop_cycle_id)
    if lot["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 저장 로트입니다. 취소는 되돌릴 수 없습니다.")
    other = conn.execute(
        text("SELECT EXISTS (SELECT 1 FROM inventory_txn WHERE storage_lot_id = :l AND txn_type <> 'INBOUND')"),
        {"l": scope.storage_lot_id},
    ).scalar_one()
    allocated = conn.execute(
        text("SELECT EXISTS (SELECT 1 FROM sales_lot_allocation WHERE storage_lot_id = :l)"),
        {"l": scope.storage_lot_id},
    ).scalar_one()
    if other or allocated:
        raise AppError(
            CONFLICT,
            "입고 외의 재고 사건이나 판매 배분이 있는 로트는 취소할 수 없습니다. "
            "잔량은 조정(ADJUSTMENT)으로 정정하세요.",
        )
    cancel.cancel_with_columns(conn, "storage_lot", "storage_lot_id", scope.storage_lot_id, reason=why,
                               actor_user=ctx.user_id, actor_role=ledger.actor_role(ctx))
    return _lot_view(conn, scope.storage_lot_id)


# ---- events (FR-STORE-02) ------------------------------------------------------------------------------------------

def _parse_txn(body: Mapping[str, Any]) -> dict[str, Any]:
    rules.unknown_fields(body.keys(), rules.TXN_FIELDS)
    for name, label in (("txn_type", "사건 유형"), ("txn_qty", "수량"), ("txn_date", "사건일"), ("reason", "사유")):
        if rules.is_blank(body.get(name)):
            raise rules.missing(name, label)
    kind = body["txn_type"]
    if not isinstance(kind, str) or kind not in rules.USER_TXN_TYPES:
        hint = ("출고(OUTBOUND)는 판매 배분, 폐기(DISPOSAL)는 폐기 등록, 이동(TRANSFER)은 /transfers 로만 기록합니다"
                if kind in rules.OTHER_TXN_TYPES else "")
        msg = f"사건 유형은 INBOUND, LOSS, ADJUSTMENT 중 하나입니다. {hint}".strip()
        raise rules.bad("txn_type", "invalid_choice", msg)
    return {
        "txn_type": kind,
        "txn_qty": rules.parse_qty("txn_qty", body["txn_qty"], signed=kind == "ADJUSTMENT"),
        "txn_date": rules.parse_date("txn_date", body["txn_date"]),
        "reason": rules.parse_reason(body["reason"]),
    }


# @trace FR-STORE-02
def record_transaction(
    conn: Connection, ctx: AuthzContext, storage_lot_id: uuid.UUID | str, raw_body: Any
) -> dict[str, Any]:
    """INBOUND / LOSS / ADJUSTMENT on a lot. Order: FIELD_WORKER money (403) -> format (400) -> own lot for an
    ADJUSTMENT (403) -> close period (409) -> lot and cycle state (409) -> entry limit for INBOUND (409) -> balance
    (409) -> row -> audit. The event is immutable once written (ADR-0054)."""
    body = _body(raw_body)
    reject_money_from_field_worker(ctx, body.keys())
    v = _parse_txn(body)
    scope = ensure_lot_access(conn, ctx, storage_lot_id)
    farm = scope.farm_business_id
    assert farm is not None
    lot = ledger.lock_lot(conn, scope.storage_lot_id)
    if v["txn_type"] == "ADJUSTMENT":
        assert_may_write_record(ctx, scope.created_by)
    close_guard.assert_open(conn, farm, year_month=v["txn_date"], crop_cycle_id=scope.crop_cycle_id)
    ledger.assert_lot_live(lot)
    assert_cycle_status(conn, scope.crop_cycle_id, CYCLE_STATUSES_EVENT)
    kind, qty = v["txn_type"], v["txn_qty"]
    if kind == "INBOUND":
        _lock_cycle(conn, scope.crop_cycle_id)
        _assert_within_limit(conn, scope.crop_cycle_id, qty)
    else:
        balance = ledger.raw_balance(conn, scope.storage_lot_id)
        outgoing = qty if kind == "LOSS" else -qty if qty < 0 else Decimal(0)
        if outgoing > 0 and balance - outgoing < 0:
            raise ledger.shortage_error(balance, outgoing)
    out = ledger.insert_txn(conn, scope.storage_lot_id, kind, qty, v["txn_date"], v["reason"], ctx.user_id)
    audit.record(conn, "inventory_txn", uuid.UUID(out["inventory_txn_id"]), "CREATE", None, out, v["reason"],
                 ctx.user_id, ledger.actor_role(ctx))
    out["balance_qty"] = _num(ledger.raw_balance(conn, scope.storage_lot_id))
    return out


def _parse_transfer(body: Mapping[str, Any]) -> dict[str, Any]:
    rules.unknown_fields(body.keys(), rules.TRANSFER_FIELDS)
    for name, label in (("target_storage_lot_id", "도착 로트"), ("txn_qty", "수량"), ("txn_date", "이동일"),
                        ("reason", "사유")):
        if rules.is_blank(body.get(name)):
            raise rules.missing(name, label)
    return {
        "target": rules.parse_uuid("target_storage_lot_id", body["target_storage_lot_id"]),
        "txn_qty": rules.parse_qty("txn_qty", body["txn_qty"]),
        "txn_date": rules.parse_date("txn_date", body["txn_date"]),
        "reason": rules.parse_reason(body["reason"]),
    }


def _target_unavailable(message: str) -> AppError:
    return AppError(UNPROCESSABLE, message,
                    field_errors=[FieldError("target_storage_lot_id", "invalid_target", message)])


# @trace FR-STORE-02
def transfer(
    conn: Connection, ctx: AuthzContext, storage_lot_id: uuid.UUID | str, raw_body: Any
) -> dict[str, Any]:
    """Move stock to another lot of the SAME cycle: a departure row (-qty) and an arrival row (+qty), each naming the
    other lot, in one transaction (ADR-0056). Order: FIELD_WORKER money (403) -> format (400) -> close period (409) ->
    source state (409) -> target (422 unknown / other account / other cycle / same lot; 409 cancelled) -> balance
    (409) -> rows -> one audit row."""
    body = _body(raw_body)
    reject_money_from_field_worker(ctx, body.keys())
    v = _parse_transfer(body)
    scope = ensure_lot_access(conn, ctx, storage_lot_id)
    farm = scope.farm_business_id
    assert farm is not None
    src_id, dst_id = scope.storage_lot_id, v["target"]
    close_guard.assert_open(conn, farm, year_month=v["txn_date"], crop_cycle_id=scope.crop_cycle_id)
    if src_id == dst_id:
        raise _target_unavailable("같은 로트로는 이동할 수 없습니다")
    try:
        target = get_lot_scope(conn, dst_id)
    except AppError:
        raise _target_unavailable("도착 로트를 찾을 수 없습니다") from None
    if target.farm_business_id != farm:
        raise _target_unavailable("도착 로트를 찾을 수 없습니다")  # another account: no hint that the id exists
    if target.crop_cycle_id != scope.crop_cycle_id:
        raise _target_unavailable("같은 작형의 로트로만 이동할 수 있습니다")
    locked = {r["storage_lot_id"]: r for r in (ledger.lock_lot(conn, i) for i in sorted((src_id, dst_id), key=str))}
    ledger.assert_lot_live(locked[src_id])
    ledger.assert_lot_live(locked[dst_id])
    assert_cycle_status(conn, scope.crop_cycle_id, CYCLE_STATUSES_EVENT)
    qty: Decimal = v["txn_qty"]
    balance = ledger.raw_balance(conn, src_id)
    if balance - qty < 0:
        raise ledger.shortage_error(balance, qty)
    out_row = ledger.insert_txn(conn, src_id, "TRANSFER", -qty, v["txn_date"], v["reason"], ctx.user_id,
                                counterpart=dst_id)
    in_row = ledger.insert_txn(conn, dst_id, "TRANSFER", qty, v["txn_date"], v["reason"], ctx.user_id,
                               counterpart=src_id)
    audit.record(conn, "inventory_txn", uuid.UUID(out_row["inventory_txn_id"]), "TRANSFER", None,
                 {"departure": out_row, "arrival": in_row}, v["reason"], ctx.user_id, ledger.actor_role(ctx))
    return {"departure": out_row, "arrival": in_row,
            "source_balance_qty": _num(ledger.raw_balance(conn, src_id)),
            "target_balance_qty": _num(ledger.raw_balance(conn, dst_id))}


# ---- loss of a cycle (FR-STORE-03) ---------------------------------------------------------------------------------

def parse_basis(basis: str | None) -> str:
    """The basis of the total cost (CASH / MANAGEMENT, default MANAGEMENT like the profit view); else 400."""
    from app.modules.profit import BASES, MANAGEMENT

    if basis is None:
        return MANAGEMENT
    if basis not in BASES:
        msg = "basis는 CASH 또는 MANAGEMENT 중 하나입니다"
        raise AppError(INVALID_QUERY, msg, field_errors=[FieldError("basis", "invalid_value", msg)])
    return basis


# @trace FR-STORE-03
def storage_loss_of_cycle(
    conn: Connection, crop_cycle_id: str, *, total_cost_amount: Decimal | None = None, basis: str | None = None
) -> dict[str, Any]:
    """Public: the storage loss of a cycle (ADR-0055; the profit view and the dashboard wire it into ``loss_factors``).

    ``storage_loss_qty`` = Σ LOSS + Σ APPROVED DISPOSAL of the live lots (a pending or rejected disposal is no loss);
    ``unit_cost_per_kg`` = total cost / Σ marketable_qty of the live harvests and ``storage_loss_amount`` = loss
    quantity x that cost, both ``None`` without a marketable quantity. ``total_cost_amount`` is the total cost of the
    profit view (the profit module passes its own, so no recursion); without it the profit view of ``basis`` (default
    MANAGEMENT) is asked. It returns figures only: the loss is shown beside the net profit and never subtracted from it
    (ADR-0055). Whether the caller may see money is the caller's duty (``rules.MONEY_FIELDS``). Amounts are
    ``Decimal``."""
    row = conn.execute(
        text(
            """SELECT COALESCE(SUM(CASE WHEN t.txn_type = 'LOSS' THEN t.txn_qty END), 0) AS loss,
                      COALESCE(SUM(CASE WHEN t.txn_type = 'DISPOSAL' AND t.approval_status = 'APPROVED'
                                        THEN t.txn_qty END), 0) AS disposal,
                      COALESCE(SUM(CASE WHEN t.txn_type = 'DISPOSAL' AND t.approval_status = 'PENDING'
                                        THEN t.txn_qty END), 0) AS pending,
                      count(DISTINCT l.storage_lot_id) AS lots
                 FROM storage_lot l LEFT JOIN inventory_txn t ON t.storage_lot_id = l.storage_lot_id
                WHERE l.crop_cycle_id = :c AND l.cancelled_at IS NULL"""
        ),
        {"c": crop_cycle_id},
    ).mappings().one()
    loss, disposal = Decimal(row["loss"]), Decimal(row["disposal"])
    marketable = marketable_qty_total(conn, crop_cycle_id)
    unit_cost: Decimal | None = None
    amount: Decimal | None = None
    if marketable > 0:
        cost = total_cost_amount
        if cost is None:
            from app.modules.profit import get_profit_summary

            cost = Decimal(str(get_profit_summary(conn, crop_cycle_id, parse_basis(basis))["total_cost_amount"]))
        unit_cost = rules.q2(cost / marketable)
        amount = rules.q2((loss + disposal) * cost / marketable)
    return {
        "crop_cycle_id": crop_cycle_id,
        "storage_loss_qty": loss + disposal,
        "loss_qty_by_type": {"LOSS": loss, "DISPOSAL": disposal},
        "pending_disposal_qty": Decimal(row["pending"]),
        "marketable_qty_total": marketable,
        "lot_count": int(row["lots"]),
        "unit_cost_per_kg": unit_cost,
        "storage_loss_amount": amount,
    }


def loss_factors_for_profit(conn: Connection, crop_cycle_id: str, total_cost_amount: Decimal) -> Any:
    """The ``loss_factors`` of the profit view (ADR-0055, ADR-0180 #1; registered with the profit hook when this
    package loads): an object when the cycle has a live storage lot or a live disaster log, else the W3 empty list.
    Figures only; the net profit is never touched."""
    from app.modules.disaster import disaster_loss_of_cycle

    disaster = disaster_loss_of_cycle(conn, crop_cycle_id)
    if disaster["record_count"] == 0 and not ledger.has_live_lot(conn, crop_cycle_id):
        return []
    storage = storage_loss_of_cycle(conn, crop_cycle_id, total_cost_amount=total_cost_amount)
    return {
        "storage_loss_qty": storage["storage_loss_qty"],
        "storage_loss_amount": storage["storage_loss_amount"],
        "unit_cost_per_kg": storage["unit_cost_per_kg"],
        "disaster_estimated_loss_amount": disaster["total_estimated_loss_amount"],
        "disaster_is_estimate": disaster["is_estimate"],
    }


def loss_factors_of_cycles(conn: Connection, total_costs: Mapping[str, Decimal]) -> dict[str, dict[str, Decimal]]:
    """Public (ADR-0183, WO-438): the ``loss_factors`` figures of many cycles in a constant number of statements (no
    N+1). ``total_costs`` maps each cycle to the total cost of the profit view it is shown with (what
    ``loss_factors_for_profit`` receives). Only cycles with a live storage lot or a live disaster log are present (the
    others carry the empty list). Per cycle: ``storage_loss_qty`` (LOSS + APPROVED DISPOSAL of the live lots),
    ``storage_loss_amount`` (loss x total cost / marketable quantity, two decimals half up, 0 without a marketable
    quantity) and ``disaster_estimated_loss_amount``. Figures only; the net profit is never touched (ADR-0055)."""
    from app.modules.disaster import disaster_losses_of_cycles
    from app.modules.harvest import marketable_qty_of_cycles

    ids = list(total_costs)
    if not ids:
        return {}
    disaster = disaster_losses_of_cycles(conn, ids)
    lots = {
        r[0]: Decimal(r[1]) + Decimal(r[2])
        for r in conn.execute(
            text(
                """SELECT l.crop_cycle_id,
                          COALESCE(SUM(CASE WHEN t.txn_type = 'LOSS' THEN t.txn_qty END), 0),
                          COALESCE(SUM(CASE WHEN t.txn_type = 'DISPOSAL' AND t.approval_status = 'APPROVED'
                                            THEN t.txn_qty END), 0)
                     FROM storage_lot l LEFT JOIN inventory_txn t ON t.storage_lot_id = l.storage_lot_id
                    WHERE l.crop_cycle_id = ANY(CAST(:ids AS text[])) AND l.cancelled_at IS NULL
                    GROUP BY l.crop_cycle_id"""
            ),
            {"ids": ids},
        )
    }
    marked = sorted(set(disaster) | set(lots))
    marketable = marketable_qty_of_cycles(conn, marked)
    out: dict[str, dict[str, Decimal]] = {}
    for cid in marked:
        qty = lots.get(cid, Decimal(0))
        base = marketable.get(cid, Decimal(0))
        amount = Decimal(0)
        if base > 0:
            amount = rules.q2(qty * total_costs[cid] / base)
        out[cid] = {
            "storage_loss_qty": qty, "storage_loss_amount": amount,
            "disaster_estimated_loss_amount": disaster.get(cid, Decimal(0)),
        }
    return out
