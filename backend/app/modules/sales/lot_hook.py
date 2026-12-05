"""Extension point for lot-allocated sales (ADR-0055, ADR-0180 #1; WO-409).

The Core ``sales`` module must not import an Extended module. A cycle with a live ``storage_lot`` sells through lot
allocation only; the Extended module ``sales_lot`` registers its handler here when its package is imported (the app
imports every ``modules/<name>/router.py``, so the handler is registered in every running app). Without a handler a
sale that needs lot allocation is refused with 422, so the Core behaves safely on its own.

The handler works in the caller's transaction on the caller's ``Connection`` and never commits. The sales service has
already done the Core checks (permission, closing lock, cycle state, channel, order, duplicate guard) before it calls.
"""
from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Protocol

from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext


@dataclass(frozen=True)
class LotAllocationRequest:
    """One requested allocation: ``allocated_qty`` of the sale taken from ``storage_lot_id``."""

    storage_lot_id: uuid.UUID
    allocated_qty: Decimal


class LotModeHandler(Protocol):
    def on_create(
        self, conn: Connection, ctx: AuthzContext, *, sales_log_id: uuid.UUID, crop_cycle_id: str, sold_qty: Decimal,
        sold_at: date, allocations: Sequence[LotAllocationRequest],
    ) -> list[dict[str, Any]]:
        """Validate and write the allocation rows and the OUTBOUND events of a new sale; return the allocations."""

    def on_update(
        self, conn: Connection, ctx: AuthzContext, *, sales_log_id: uuid.UUID, crop_cycle_id: str, sold_qty: Decimal,
        sold_at: date, allocations: Sequence[LotAllocationRequest] | None, reason: str,
    ) -> tuple[list[dict[str, Any]], bool]:
        """Bring the allocations of a PENDING sale to the target (``None`` = keep them; ``sold_qty`` must still match);
        write only the differences. Returns the allocations and whether any lot changed."""

    def on_cancel(
        self, conn: Connection, ctx: AuthzContext, *, sales_log_id: uuid.UUID, crop_cycle_id: str, sold_at: date,
        reason: str,
    ) -> list[dict[str, Any]]:
        """Put the allocated stock back (ADJUSTMENT +) of a cancelled sale; the allocation rows stay as history."""

    def allocations(self, conn: Connection, sales_log_id: uuid.UUID) -> list[dict[str, Any]]:
        """The allocations of a sale, API-shaped."""

    def has_allocations(self, conn: Connection, sales_log_id: uuid.UUID) -> bool:
        """True when the sale has allocation rows (also after a cancel)."""


_handler: LotModeHandler | None = None


def register_lot_mode(handler: LotModeHandler | None) -> None:
    """Install (or, with ``None``, remove) the lot-mode handler. Called by ``sales_lot`` when its package loads."""
    global _handler
    _handler = handler


def get_lot_mode() -> LotModeHandler | None:
    return _handler
