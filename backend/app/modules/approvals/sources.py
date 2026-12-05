"""Sources of the unified approval list (ADR-0063; WO-305).

Each source is a read function ``(conn, ctx, crop_cycle_id) -> list[item]`` that returns only what the caller may
approve (his approval Permission and Data Scope decide, ADR-0041). Sources: sales confirmation (WO-305) and settlement
confirmation (WO-306, ``settlement.pending_for_caller``). Extension point: a later work order appends its public read
function to ``_SOURCES`` (quality, storage, pest-disease, reopen). This file is the single place that imports another
module's public package; never a submodule, never a non-predecessor.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext
from app.modules import close_period, pest_ai, quality_change, sales_confirm, settlement, storage_disposal

Source = Callable[[Connection, AuthzContext, str | None], list[dict[str, Any]]]

# ADR-0063 item 2: the six values of the ``type`` query. Types without a source yet answer with an empty list.
KNOWN_TYPES: tuple[str, ...] = (
    "SALES_CONFIRM", "SETTLEMENT_CONFIRM", "QUALITY_APPROVE", "STORAGE_APPROVE", "PEST_DISEASE_APPROVE",
    "CLOSE_PERIOD_REOPEN",
)


def _sales_confirm(conn: Connection, ctx: AuthzContext, crop_cycle_id: str | None) -> list[dict[str, Any]]:
    return sales_confirm.pending_for_caller(conn, ctx, crop_cycle_id=crop_cycle_id)


def _settlement_confirm(conn: Connection, ctx: AuthzContext, crop_cycle_id: str | None) -> list[dict[str, Any]]:
    return settlement.pending_for_caller(conn, ctx, crop_cycle_id=crop_cycle_id)


def _close_period_reopen(conn: Connection, ctx: AuthzContext, crop_cycle_id: str | None) -> list[dict[str, Any]]:
    return close_period.pending_reopen_for_caller(conn, ctx, crop_cycle_id=crop_cycle_id)


def _quality_approve(conn: Connection, ctx: AuthzContext, crop_cycle_id: str | None) -> list[dict[str, Any]]:
    return quality_change.pending_grade_changes_for_caller(conn, ctx, crop_cycle_id=crop_cycle_id)


def _storage_approve(conn: Connection, ctx: AuthzContext, crop_cycle_id: str | None) -> list[dict[str, Any]]:
    return storage_disposal.pending_disposals_for_caller(conn, ctx, crop_cycle_id=crop_cycle_id)


def _pest_disease_approve(conn: Connection, ctx: AuthzContext, crop_cycle_id: str | None) -> list[dict[str, Any]]:
    return pest_ai.pending_for_caller(conn, ctx, crop_cycle_id=crop_cycle_id)


_SOURCES: dict[str, Source] = {
    "SALES_CONFIRM": _sales_confirm, "SETTLEMENT_CONFIRM": _settlement_confirm,
    "CLOSE_PERIOD_REOPEN": _close_period_reopen, "QUALITY_APPROVE": _quality_approve,
    "STORAGE_APPROVE": _storage_approve, "PEST_DISEASE_APPROVE": _pest_disease_approve,
}


def source_types() -> tuple[str, ...]:
    """The types that have a source now."""
    return tuple(_SOURCES)


def collect(
    conn: Connection, ctx: AuthzContext, *, type_filter: str | None, crop_cycle_id: str | None
) -> list[dict[str, Any]]:
    """Items of the wanted source(s), oldest request first (ties by type and target)."""
    items: list[dict[str, Any]] = []
    for kind, fn in _SOURCES.items():
        if type_filter is None or type_filter == kind:
            items.extend(fn(conn, ctx, crop_cycle_id))
    return sorted(items, key=lambda i: (i["requested_at"] or "", i["type"], i["target_id"]))
