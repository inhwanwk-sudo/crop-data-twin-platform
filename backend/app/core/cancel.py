"""Reason validation and the cancel / deactivate patterns (WO-005; ADR-0019, ADR-0054 A/B, ADR-0057).

There is no physical delete here by design. Every helper writes an ``audit_log`` row (action ``CANCEL``) in the
caller's transaction. The primary key is a UUID (audited in ``audit_log.entity_id``) or a string key such as
``crop_cycle.crop_cycle_id`` (audited in ``audit_log.entity_ref``, DDL 21 / ADR-0164; WO-201 widened the key type).
"""

# @trace FR-AUTH-25
from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit
from app.core.concurrency import check_ident
from app.core.errors import INVALID_STATE_TRANSITION, NOT_FOUND, VALIDATION_FAILED, AppError, FieldError

PkValue = uuid.UUID | str  # UUID -> audit_log.entity_id, string key -> audit_log.entity_ref (audit.split_entity_key)

CANCEL_COLUMNS = ("cancelled_at", "cancelled_by", "cancel_reason")


def _reason_error() -> AppError:
    return AppError(
        VALIDATION_FAILED,
        "reason is required",
        field_errors=[FieldError("reason", "required", "사유(reason)는 필수입니다")],
    )


def require_reason(body: Any) -> str:
    """Return the stripped ``reason`` of a dict or model; missing/blank/non-text is ``400 VALIDATION_FAILED``."""
    raw = body.get("reason") if isinstance(body, dict) else getattr(body, "reason", None)
    return _check_reason(raw)


def _check_reason(raw: Any) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise _reason_error()
    return raw.strip()


def _columns(conn: Connection, table: str) -> set[str]:
    rows = conn.execute(
        text(
            """SELECT column_name FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = :t"""
        ),
        {"t": table},
    )
    return {r[0] for r in rows}


def tables_with_cancel_columns(conn: Connection) -> set[str]:
    """Tables of the current schema that have all three DDL 3 cancel columns."""
    rows = conn.execute(
        text(
            """SELECT table_name FROM information_schema.columns
               WHERE table_schema = current_schema() AND column_name = ANY(:cols)
               GROUP BY table_name HAVING count(*) = :n"""
        ),
        {"cols": list(CANCEL_COLUMNS), "n": len(CANCEL_COLUMNS)},
    )
    return {r[0] for r in rows}


def _snapshot(conn: Connection, table: str, pk_column: str, pk_value: PkValue, *, lock: bool) -> dict[str, Any]:
    row = conn.execute(
        text(f'SELECT to_jsonb(t) FROM "{table}" t WHERE "{pk_column}" = :pk' + (" FOR UPDATE OF t" if lock else "")),
        {"pk": pk_value},
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    snap: dict[str, Any] = row[0]
    return snap


def _finish(
    conn: Connection, table: str, pk_column: str, pk_value: PkValue, before: dict[str, Any], sets: str,
    params: dict[str, Any], reason: str, actor_user: uuid.UUID, actor_role: str | None, cols: set[str],
) -> dict[str, Any]:
    if "updated_at" in cols:
        sets += ", updated_at = now()"
    conn.execute(text(f'UPDATE "{table}" SET {sets} WHERE "{pk_column}" = :pk'), {**params, "pk": pk_value})
    after = _snapshot(conn, table, pk_column, pk_value, lock=False)
    audit.record(conn, table, pk_value, "CANCEL", before, after, reason, actor_user, actor_role)
    return after


def cancel_with_columns(
    conn: Connection, table: str, pk_column: str, pk_value: PkValue, *, reason: str | None,
    actor_user: uuid.UUID, actor_role: str | None = None, touch_updated_by: bool = False,
) -> dict[str, Any]:
    """Pattern (b): set ``cancelled_at/by/cancel_reason`` (DDL 3 tables). Already cancelled is ``409``.
    ``touch_updated_by`` also stamps ``updated_by`` (tables whose editor column is part of the
    lock, e.g. ``payment_log``, QA-D-091)."""
    t, c = check_ident(table), check_ident(pk_column)
    why = _check_reason(reason)
    cols = _columns(conn, t)
    if not set(CANCEL_COLUMNS) <= cols:
        raise ValueError(f"{t} has no cancel columns")
    before = _snapshot(conn, t, c, pk_value, lock=True)
    if before.get("cancelled_at") is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 기록입니다. 취소는 되돌릴 수 없습니다.")
    stamp = ", updated_by = :actor" if touch_updated_by and "updated_by" in cols else ""
    return _finish(
        conn, t, c, pk_value, before,
        "cancelled_at = now(), cancelled_by = :actor, cancel_reason = :why" + stamp,
        {"actor": actor_user, "why": why}, why, actor_user, actor_role, cols,
    )


def deactivate(
    conn: Connection, table: str, pk_column: str, pk_value: PkValue, *, reason: str | None,
    actor_user: uuid.UUID, actor_role: str | None = None, active_column: str = "is_active",
) -> dict[str, Any]:
    """Pattern (a) for ``is_active`` tables: set the flag FALSE. Already inactive is ``409``."""
    t, c, a = check_ident(table), check_ident(pk_column), check_ident(active_column)
    why = _check_reason(reason)
    cols = _columns(conn, t)
    if a not in cols:
        raise ValueError(f"{t} has no {a} column")
    before = _snapshot(conn, t, c, pk_value, lock=True)
    if before.get(a) is not True:
        raise AppError(INVALID_STATE_TRANSITION, "이미 비활성화된 기록입니다.")
    return _finish(conn, t, c, pk_value, before, f'"{a}" = FALSE', {}, why, actor_user, actor_role, cols)


def cancel_with_status(
    conn: Connection, table: str, pk_column: str, pk_value: PkValue, *, status_column: str, to_status: str,
    allowed_from: Sequence[str], reason: str | None, actor_user: uuid.UUID, actor_role: str | None = None,
) -> dict[str, Any]:
    """Pattern (a) for status tables: move to ``to_status`` only from ``allowed_from``, else ``409``."""
    t, c, s = check_ident(table), check_ident(pk_column), check_ident(status_column)
    why = _check_reason(reason)
    cols = _columns(conn, t)
    if s not in cols:
        raise ValueError(f"{t} has no {s} column")
    before = _snapshot(conn, t, c, pk_value, lock=True)
    if before.get(s) not in allowed_from:
        raise AppError(INVALID_STATE_TRANSITION, f"현재 상태({before.get(s)})에서는 취소할 수 없습니다.")
    return _finish(conn, t, c, pk_value, before, f'"{s}" = :to_status', {"to_status": to_status}, why,
                   actor_user, actor_role, cols)
