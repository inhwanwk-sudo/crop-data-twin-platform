"""Lot-allocated sales (FR-SALE-03, FR-SALE-08; ADR-0055, ADR-0054, ADR-0014, ADR-0068; API Extended v1.10 section 6).

The Core ``sales`` service does the permission, closing-lock, cycle-state, channel, order and duplicate checks and
calls the handler in this module (``sales.lot_hook``) in the same transaction; nothing here commits. The stock
itself is the
storage module's: ``lot_balance`` reads it, ``record_outbound`` / ``record_restore`` write the events (PD-33).

Assumptions (RESULT-WO-409 section 5, conservative defaults):
* A-1 The stock of a lot is reserved when the sale is registered (PENDING): one OUTBOUND event per lot, dated the sale
  date, linked by ``related_sales_log_id``. A correction writes only the per-lot difference (OUTBOUND for more,
  ADJUSTMENT + for less); a cancel puts every allocated lot back with an ADJUSTMENT + dated today (KST, at call time).
* A-2 More than a lot holds is ``OVER_BALANCE_CODE`` (409, API spec section 6 and ADR-0180 #3; the case SALE-03-11
  says 422 - qa corrects it). A sum different from the sold quantity, the same lot twice and a lot that
  is unknown / of another cycle or farm / cancelled are 422 with one generic message (no existence hint).
* A-3 Allocation rows are never deleted: a lot left out of a correction goes to 0 and its row stays; a cancelled sale's
  rows stay as history with their quantities.
* A-4 A lot cancelled after the sale was registered is skipped when the sale is cancelled (its stock is 0 and
  cannot take an event); a correction cannot take more from a cancelled lot.
* A-5 Lots are locked ``FOR UPDATE`` in id order before the balances are read (the sale's cycle row is locked by the
  Core service first), so two sales cannot take the same stock twice.
"""
from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import CONFLICT, NOT_FOUND, UNPROCESSABLE, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext
from app.modules.sales import LotAllocationRequest
from app.modules.storage import list_lots_of_cycle, lot_balance, record_outbound, record_restore

from . import rules

# The status of "more than the lot holds": 409 CONFLICT (API spec Extended section 6, ADR-0180 #3 as decided by the
# main session). Case TC-FR-SALE-03-11 says 422; its correction is WO-416's. One place to change.
OVER_BALANCE_CODE = CONFLICT
SEOUL = ZoneInfo("Asia/Seoul")
_LOT_ERROR = "배분할 수 없는 저장 로트입니다(없거나 이 작형의 로트가 아니거나 취소된 로트)."


def _err(code: str, message: str, error_code: str = UNPROCESSABLE) -> AppError:
    return AppError(error_code, message, field_errors=[FieldError("allocations", code, message)])


def _num(value: Decimal) -> float:
    return float(value)


def _iso(value: Any) -> str | None:
    return None if value is None else value.isoformat()


# ---- reads (public) ------------------------------------------------------------------------------------------------

def allocations_of_sale(conn: Connection, sales_log_id: uuid.UUID | str) -> list[dict[str, Any]]:
    """Public: the allocation rows of a sale with the lot's data, oldest stored lot first. Rows of a cancelled sale stay
    (history); ``balance_qty`` is the lot's stock now (0 for a cancelled lot). 404 for an id that is not a UUID."""
    try:
        sid = sales_log_id if isinstance(sales_log_id, uuid.UUID) else uuid.UUID(str(sales_log_id))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None
    found = conn.execute(
        text("""SELECT a.allocation_id, a.sales_log_id, a.storage_lot_id, a.allocated_qty, a.created_at,
                       l.lot_code, l.location, l.unit, l.stored_at, l.initial_qty, l.cancelled_at
                  FROM sales_lot_allocation a JOIN storage_lot l ON l.storage_lot_id = a.storage_lot_id
                 WHERE a.sales_log_id = :s
                 ORDER BY l.stored_at NULLS LAST, l.created_at, a.created_at, a.allocation_id"""),
        {"s": sid}).mappings().all()
    return [{
        "allocation_id": str(r["allocation_id"]), "sales_log_id": str(r["sales_log_id"]),
        "storage_lot_id": str(r["storage_lot_id"]), "allocated_qty": _num(Decimal(r["allocated_qty"])),
        "created_at": _iso(r["created_at"]), "lot_code": r["lot_code"], "location": r["location"], "unit": r["unit"],
        "stored_at": _iso(r["stored_at"]), "initial_qty": _num(Decimal(r["initial_qty"])),
        "balance_qty": _num(lot_balance(conn, r["storage_lot_id"])), "lot_cancelled": r["cancelled_at"] is not None,
    } for r in found]


def suggest_allocation(
    conn: Connection, crop_cycle_id: str, sold_qty: Decimal | float | int | str
) -> dict[str, Any]:
    """Public (FR-SALE-08, ADR-0068): which lots to sell ``sold_qty`` from, oldest stored first, and what is
    short. Reads only: no row is written and no stock moves. A cancelled lot and a lot without stock are left out."""
    qty = Decimal(str(sold_qty))
    live = list_lots_of_cycle(conn, crop_cycle_id)
    lots = []
    for lot in live:
        created = lot["created_at"]
        stored = lot["stored_at"]
        lots.append(rules.LotStock(
            lot["storage_lot_id"], lot["lot_code"], None if stored is None else date.fromisoformat(stored),
            None if created is None else datetime.fromisoformat(created), lot_balance(conn, lot["storage_lot_id"])))
    s = rules.suggest_fifo(lots, qty)
    by_id = {lot["storage_lot_id"]: lot for lot in live}
    return {
        "crop_cycle_id": crop_cycle_id, "requested_qty": _num(s.requested_qty),
        "suggested_total_qty": _num(s.suggested_total), "shortage_qty": _num(s.shortage_qty),
        "items": [{
            "rank": i.rank, "storage_lot_id": i.storage_lot_id, "lot_code": i.lot_code,
            "location": by_id[i.storage_lot_id]["location"], "stored_at": _iso(i.stored_at),
            "balance_qty": _num(i.balance), "suggested_qty": _num(i.suggested_qty),
        } for i in s.items],
    }


# ---- the handler of the Core sales service ----------------------------------------------------------------

def _today() -> date:
    return datetime.now(SEOUL).date()


def _lock_lots(conn: Connection, lot_ids: Sequence[uuid.UUID]) -> dict[str, dict[str, Any]]:
    """The lots locked ``FOR UPDATE`` in id order (A-5), by id."""
    if not lot_ids:
        return {}
    rows = conn.execute(
        text("""SELECT storage_lot_id, crop_cycle_id, lot_code, cancelled_at FROM storage_lot
                 WHERE storage_lot_id = ANY(CAST(:ids AS uuid[])) ORDER BY storage_lot_id FOR UPDATE"""),
        {"ids": list(lot_ids)}).mappings().all()
    return {str(r["storage_lot_id"]): dict(r) for r in rows}


def _target(requests: Sequence[LotAllocationRequest], sold_qty: Decimal) -> dict[str, Decimal]:
    """The wanted allocations by lot: every lot once (422), adding up exactly to the sold quantity (422)."""
    ids = [str(r.storage_lot_id) for r in requests]
    if rules.duplicate_lots(ids):
        raise _err("duplicate_lot", "같은 저장 로트를 두 번 배분할 수 없습니다.")
    if not rules.sum_matches((r.allocated_qty for r in requests), sold_qty):
        total = rules.total_allocated(r.allocated_qty for r in requests)
        raise _err("sum_mismatch",
                   f"배분 수량 합계({rules.fmt_qty(total)})가 판매수량({rules.fmt_qty(sold_qty)})과 같아야 합니다.")
    return {str(r.storage_lot_id): r.allocated_qty for r in requests}


def _check_takeable(
    conn: Connection, lots: dict[str, dict[str, Any]], crop_cycle_id: str, lot_id: str, more: Decimal
) -> None:
    """``more`` can be taken out of the lot: it exists, belongs to the cycle, is live and holds that much."""
    lot = lots.get(lot_id)
    if lot is None or lot["crop_cycle_id"] != crop_cycle_id or lot["cancelled_at"] is not None:
        raise _err("invalid_lot", _LOT_ERROR)
    balance = lot_balance(conn, lot_id)
    if more > balance:
        raise _err("exceeds_lot_balance",
                   f"저장 로트 {lot['lot_code'] or lot_id}의 재고 잔량({rules.fmt_qty(balance)})을 넘는 배분입니다"
                   f"(요청 {rules.fmt_qty(more)}).", OVER_BALANCE_CODE)


def _current(conn: Connection, sales_log_id: uuid.UUID) -> dict[str, Decimal]:
    rows = conn.execute(
        text("SELECT storage_lot_id, allocated_qty FROM sales_lot_allocation WHERE sales_log_id = :s FOR UPDATE"),
        {"s": sales_log_id}).all()
    return {str(r.storage_lot_id): Decimal(r.allocated_qty) for r in rows}


class LotModeHandler:
    """Implements ``sales.LotModeHandler`` (registered in ``__init__``)."""

    def on_create(
        self, conn: Connection, ctx: AuthzContext, *, sales_log_id: uuid.UUID, crop_cycle_id: str, sold_qty: Decimal,
        sold_at: date, allocations: Sequence[LotAllocationRequest],
    ) -> list[dict[str, Any]]:
        target = _target(allocations, sold_qty)
        lots = _lock_lots(conn, sorted(uuid.UUID(i) for i in target))
        for lot_id in sorted(target):  # validate everything before the first event is written
            _check_takeable(conn, lots, crop_cycle_id, lot_id, target[lot_id])
        for lot_id in sorted(target):
            record_outbound(conn, ctx, lot_id, target[lot_id], sold_at, sales_log_id)
            conn.execute(
                text("""INSERT INTO sales_lot_allocation (sales_log_id, storage_lot_id, allocated_qty)
                        VALUES (:s, :l, :q)"""), {"s": sales_log_id, "l": uuid.UUID(lot_id), "q": target[lot_id]})
        return allocations_of_sale(conn, sales_log_id)

    def on_update(
        self, conn: Connection, ctx: AuthzContext, *, sales_log_id: uuid.UUID, crop_cycle_id: str, sold_qty: Decimal,
        sold_at: date, allocations: Sequence[LotAllocationRequest] | None, reason: str,
    ) -> tuple[list[dict[str, Any]], bool]:
        current = _current(conn, sales_log_id)
        if allocations is None:
            if not rules.sum_matches(current.values(), sold_qty):
                raise _err("allocations_required", "판매수량을 바꾸면 로트별 배분(allocations)도 함께 보내야 합니다.")
            target = dict(current)
        else:
            target = _target(allocations, sold_qty)
        deltas = rules.diff_allocations(current, target)
        lots = _lock_lots(conn, sorted(uuid.UUID(d.storage_lot_id) for d in deltas))
        for d in deltas:
            if d.is_outbound:
                _check_takeable(conn, lots, crop_cycle_id, d.storage_lot_id, d.delta)
            elif d.storage_lot_id not in lots:
                raise _err("invalid_lot", _LOT_ERROR)
        for d in deltas:
            lot = lots[d.storage_lot_id]
            if d.is_outbound:
                record_outbound(conn, ctx, d.storage_lot_id, d.delta, sold_at, sales_log_id)
            elif lot["cancelled_at"] is None:  # A-4: a cancelled lot has no stock to put back
                record_restore(conn, ctx, d.storage_lot_id, -d.delta, _today(), sales_log_id, reason)
            self._write_row(conn, sales_log_id, d.storage_lot_id, target.get(d.storage_lot_id, rules.ZERO),
                            exists=d.storage_lot_id in current)
        return allocations_of_sale(conn, sales_log_id), bool(deltas)

    @staticmethod
    def _write_row(conn: Connection, sales_log_id: uuid.UUID, lot_id: str, qty: Decimal, *, exists: bool) -> None:
        if exists:
            conn.execute(
                text("""UPDATE sales_lot_allocation SET allocated_qty = :q
                         WHERE sales_log_id = :s AND storage_lot_id = :l"""),
                {"q": qty, "s": sales_log_id, "l": uuid.UUID(lot_id)})
        else:
            conn.execute(
                text("""INSERT INTO sales_lot_allocation (sales_log_id, storage_lot_id, allocated_qty)
                        VALUES (:s, :l, :q)"""), {"s": sales_log_id, "l": uuid.UUID(lot_id), "q": qty})

    def on_cancel(
        self, conn: Connection, ctx: AuthzContext, *, sales_log_id: uuid.UUID, crop_cycle_id: str, sold_at: date,
        reason: str,
    ) -> list[dict[str, Any]]:
        current = _current(conn, sales_log_id)
        lots = _lock_lots(conn, sorted(uuid.UUID(i) for i in current))
        for lot_id in sorted(current):
            if current[lot_id] > 0 and lots[lot_id]["cancelled_at"] is None:
                record_restore(conn, ctx, lot_id, current[lot_id], _today(), sales_log_id, reason)
        return allocations_of_sale(conn, sales_log_id)

    def allocations(self, conn: Connection, sales_log_id: uuid.UUID) -> list[dict[str, Any]]:
        return allocations_of_sale(conn, sales_log_id)

    def has_allocations(self, conn: Connection, sales_log_id: uuid.UUID) -> bool:
        return bool(conn.execute(
            text("SELECT EXISTS (SELECT 1 FROM sales_lot_allocation WHERE sales_log_id = :s)"),
            {"s": sales_log_id}).scalar_one())


# ---- query parsing (router) ------------------------------------------------------------------------------------------

def parse_suggestion_query(crop_cycle_id: str | None, sold_qty: str | None) -> tuple[str, Decimal]:
    if crop_cycle_id is None:
        raise AppError(VALIDATION_FAILED, "crop_cycle_id is required",
                       field_errors=[FieldError("crop_cycle_id", "required", "작형(crop_cycle_id)을 지정하세요")])
    if not rules.CYCLE_ID_RE.match(crop_cycle_id):
        msg = "crop_cycle_id has an invalid format"
        raise AppError(VALIDATION_FAILED, msg, field_errors=[FieldError("crop_cycle_id", "invalid_value", msg)])
    bad = AppError(VALIDATION_FAILED, "sold_qty must be a positive number",
                   field_errors=[FieldError("sold_qty", "invalid_value",
                                            "판매수량(sold_qty)은 0보다 큰 숫자여야 합니다")])
    if sold_qty is None or not sold_qty.strip():
        raise AppError(VALIDATION_FAILED, "sold_qty is required",
                       field_errors=[FieldError("sold_qty", "required", "판매수량(sold_qty)을 지정하세요")])
    try:
        qty = Decimal(sold_qty.strip())
    except ArithmeticError:
        raise bad from None
    if not qty.is_finite() or qty <= 0 or qty >= rules.MAX_QTY:
        raise bad
    return crop_cycle_id, qty
