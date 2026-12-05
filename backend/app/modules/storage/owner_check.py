"""Owner check of ``GET /files/{file_id}`` for the evidence photos of a stock event (FR-STORE-02; WO-407, WO-408).

``evidence_photo`` serves two parents; the disaster module owns the table's single check and delegates the
``inventory_txn`` rows to the check registered here (``register_evidence_target_check``, RESULT-WO-404 section 5-3).
The caller must hold ``STORAGE_VIEW`` in the lot's account and, under ASSIGNED_FIELDS (FIELD_WORKER), be assigned to the
lot's crop cycle (ADR-0168). The photos of a cancelled lot stay viewable (ADR-0019). WO-408 must NOT register a second
check (one per target: a second call is a ``ValueError``).
"""
from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, AppError
from app.core.permissions import authorize
from app.modules.crop_cycle import ensure_cycle_access
from app.modules.disaster import register_evidence_target_check
from app.modules.storage import service


def stock_evidence_owner_check(conn: Connection, user_id: uuid.UUID, photo_row: Mapping[str, Any]) -> bool:
    txn_id = photo_row.get("inventory_txn_id")
    if txn_id is None:
        return False
    lot_id = conn.execute(
        text("SELECT storage_lot_id FROM inventory_txn WHERE inventory_txn_id = :t"), {"t": txn_id}
    ).scalar()
    if lot_id is None:
        return False
    try:
        scope = service.get_lot_scope(conn, lot_id)
        if scope.farm_business_id is None:
            return False
        ctx = authorize(conn, user_id, "STORAGE_VIEW", scope.farm_business_id)
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
    except AppError as exc:
        if exc.error_code in (PERMISSION_DENIED, NOT_FOUND):
            return False
        raise
    return True


def register_stock_evidence_check() -> None:
    """Idempotent: a second call (module reload) is a no-op when the check is already registered."""
    try:
        register_evidence_target_check("inventory_txn", stock_evidence_owner_check)
    except ValueError:
        pass
