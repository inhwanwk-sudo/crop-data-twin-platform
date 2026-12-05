"""Stock ledger of the storage module: the balance of a lot as the sum of its events, and the writers of events.

FR-STORE-01, FR-STORE-02; ADR-0003 (stock = sum of events, no stored balance), ADR-0014, ADR-0054 (``inventory_txn`` is
immutable: no UPDATE and no DELETE anywhere in this module, a mistake is corrected by an ADJUSTMENT), ADR-0056
(DISPOSAL counts only when APPROVED; a transfer is two rows), ADR-0178 #1.

Every function works on the caller's ``Connection`` and never commits. A writer locks the ``storage_lot`` row
(``FOR UPDATE``; two lots in id order for a transfer) before it reads the balance, so two parallel writers cannot both
pass the check on a stale balance.
"""
from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit
from app.core.errors import CONFLICT, INVALID_STATE_TRANSITION, NOT_FOUND, AppError, FieldError
from app.core.permissions import AuthzContext
from app.modules.storage import rules

_ROLE_ORDER = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")
_TXN_COLUMNS = ("inventory_txn_id, storage_lot_id, txn_type, txn_qty, txn_date, reason, approval_status, approved_by, "
                "counterpart_storage_lot_id, related_sales_log_id, created_at, created_by")


def to_uuid(value: uuid.UUID | str) -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def actor_role(ctx: AuthzContext) -> str | None:
    for r in _ROLE_ORDER:
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


def _iso(value: Any) -> str | None:
    return None if value is None else value.isoformat()


def _opt_str(value: Any) -> str | None:
    return None if value is None else str(value)


def _num(value: Any) -> Any:
    return float(value) if isinstance(value, Decimal) else value


def present_txn(r: Mapping[Any, Any]) -> dict[str, Any]:
    """API shape of an ``inventory_txn`` row."""
    return {
        "inventory_txn_id": str(r["inventory_txn_id"]),
        "storage_lot_id": str(r["storage_lot_id"]),
        "txn_type": r["txn_type"],
        "txn_qty": _num(r["txn_qty"]),
        "txn_date": _iso(r["txn_date"]),
        "reason": r["reason"],
        "approval_status": r["approval_status"],
        "approved_by": _opt_str(r["approved_by"]),
        "counterpart_storage_lot_id": _opt_str(r["counterpart_storage_lot_id"]),
        "related_sales_log_id": _opt_str(r["related_sales_log_id"]),
        "created_at": _iso(r["created_at"]),
        "created_by": _opt_str(r["created_by"]),
    }


# ---- reads (public) ----------------------------------------------------------------------------------------

def lot_balance(conn: Connection, storage_lot_id: uuid.UUID | str) -> Decimal:
    """Public: the stock of a lot = the sum of its events (INBOUND +, OUTBOUND / LOSS -, DISPOSAL - only when
    APPROVED, ADJUSTMENT and TRANSFER signed). A cancelled lot has no stock (0). 404 for an unknown id."""
    lid = to_uuid(storage_lot_id)
    cancelled = conn.execute(
        text("SELECT cancelled_at IS NOT NULL FROM storage_lot WHERE storage_lot_id = :l"), {"l": lid}
    ).scalar()
    if cancelled is None:
        raise AppError(NOT_FOUND, "resource not found")
    if cancelled:
        return Decimal(0)
    return raw_balance(conn, lid)


def raw_balance(conn: Connection, lid: uuid.UUID) -> Decimal:
    return Decimal(conn.execute(
        text(f"SELECT {rules.SQL_BALANCE} FROM inventory_txn t WHERE t.storage_lot_id = :l"), {"l": lid}
    ).scalar_one())


def pending_disposal_qty(conn: Connection, lid: uuid.UUID) -> Decimal:
    return Decimal(conn.execute(
        text("""SELECT COALESCE(SUM(txn_qty), 0) FROM inventory_txn
                 WHERE storage_lot_id = :l AND txn_type = 'DISPOSAL' AND approval_status = 'PENDING'"""),
        {"l": lid},
    ).scalar_one())


def has_live_lot(conn: Connection, crop_cycle_id: str) -> bool:
    """Public: True when the cycle has at least one lot that is not cancelled (its new sales must be lot allocations,
    ADR-0055)."""
    return bool(conn.execute(
        text("SELECT EXISTS (SELECT 1 FROM storage_lot WHERE crop_cycle_id = :c AND cancelled_at IS NULL)"),
        {"c": crop_cycle_id},
    ).scalar_one())


# ---- locking and writing -----------------------------------------------------------------------------------

def lock_lot(conn: Connection, storage_lot_id: uuid.UUID | str) -> dict[str, Any]:
    """The lot row locked ``FOR UPDATE``; 404 when unknown."""
    row = conn.execute(
        text("""SELECT storage_lot_id, crop_cycle_id, lot_code, location, initial_qty, unit, stored_at, created_at,
                       created_by, updated_at, cancelled_at
                  FROM storage_lot WHERE storage_lot_id = :l FOR UPDATE"""),
        {"l": to_uuid(storage_lot_id)},
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def assert_lot_live(lot: Mapping[str, Any]) -> None:
    if lot["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 저장 로트에는 재고 사건을 기록할 수 없습니다.")


def shortage_error(balance: Decimal, wanted: Decimal) -> AppError:
    short = wanted - balance
    msg = (f"재고 잔량이 부족합니다. 현재 잔량 {rules.fmt_qty(balance)}, 요청 {rules.fmt_qty(wanted)}, "
           f"부족 수량 {rules.fmt_qty(short)}")
    return AppError(CONFLICT, msg, field_errors=[FieldError("txn_qty", "insufficient_stock", msg)])


def insert_txn(
    conn: Connection, lot_id: uuid.UUID, txn_type: str, qty: Decimal, day: date, reason: str | None,
    created_by: uuid.UUID, *, counterpart: uuid.UUID | None = None, related_sales: uuid.UUID | str | None = None,
) -> dict[str, Any]:
    """Insert one event (the only writer of ``inventory_txn`` here). The caller has locked the lot and checked the
    balance. Returns the API-shaped row."""
    row = conn.execute(
        text(f"""INSERT INTO inventory_txn (storage_lot_id, txn_type, txn_qty, txn_date, reason,
                                            counterpart_storage_lot_id, related_sales_log_id, created_by)
                 VALUES (:l, :t, :q, :d, :r, :cp, :rs, :u) RETURNING {_TXN_COLUMNS}"""),
        {"l": lot_id, "t": txn_type, "q": qty, "d": day, "r": reason, "cp": counterpart,
         "rs": None if related_sales is None else to_uuid(related_sales), "u": created_by},
    ).mappings().one()
    return present_txn(row)


def _write_sales_event(
    conn: Connection, ctx: AuthzContext, storage_lot_id: uuid.UUID | str, txn_type: str, qty: Decimal | float | int,
    txn_date: date, related_sales_log_id: uuid.UUID | str, reason: str | None, *, outgoing: bool,
) -> dict[str, Any]:
    amount = rules.parse_qty("txn_qty", qty)
    lot = lock_lot(conn, storage_lot_id)
    assert_lot_live(lot)
    lid = uuid.UUID(str(lot["storage_lot_id"]))
    if outgoing:
        balance = raw_balance(conn, lid)
        if balance - amount < 0:
            raise shortage_error(balance, amount)
    out = insert_txn(conn, lid, txn_type, amount, txn_date, reason, ctx.user_id, related_sales=related_sales_log_id)
    audit.record(conn, "inventory_txn", uuid.UUID(out["inventory_txn_id"]), "CREATE", None, out, reason, ctx.user_id,
                 actor_role(ctx))
    return out


# @trace FR-STORE-02
def record_outbound(
    conn: Connection, ctx: AuthzContext, storage_lot_id: uuid.UUID | str, qty: Decimal | float | int,
    txn_date: date, related_sales_log_id: uuid.UUID | str,
) -> dict[str, Any]:
    """Public (WO-409, a lot-allocated sale): an OUTBOUND event of ``qty`` (> 0) out of the lot, linked to the sale.
    409 with the shortage in the message when the balance would go negative or the lot is cancelled; 404 for an
    unknown lot. Runs in the caller's transaction; the sale's own checks (state, close period, permission) are the
    caller's."""
    return _write_sales_event(conn, ctx, storage_lot_id, "OUTBOUND", qty, txn_date, related_sales_log_id, None,
                              outgoing=True)


# @trace FR-STORE-02
def record_restore(
    conn: Connection, ctx: AuthzContext, storage_lot_id: uuid.UUID | str, qty: Decimal | float | int,
    txn_date: date, related_sales_log_id: uuid.UUID | str, reason: str,
) -> dict[str, Any]:
    """Public (WO-409, correction or cancel of a lot-allocated sale): an ADJUSTMENT of ``+qty`` that puts the stock
    back, linked to the sale, with a reason (ADR-0054)."""
    why = rules.parse_reason(reason)
    return _write_sales_event(conn, ctx, storage_lot_id, "ADJUSTMENT", qty, txn_date, related_sales_log_id, why,
                              outgoing=False)
