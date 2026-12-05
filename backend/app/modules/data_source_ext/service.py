"""Public read/guard functions of the data-source registry (WO-410).

@trace FR-DATASRC-01, FR-DATASRC-02
"""
from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, VALIDATION_FAILED, AppError, FieldError

_COLUMNS = "source_id, source_org, source_name, license_type, usage_scope, restriction_note, review_status"


def _as_uuid(value: object) -> uuid.UUID | None:
    if isinstance(value, uuid.UUID):
        return value
    if isinstance(value, str):
        try:
            return uuid.UUID(value)
        except ValueError:
            return None
    return None


def _fetch(conn: Connection, source_id: object) -> dict[str, Any] | None:
    sid = _as_uuid(source_id)
    if sid is None:
        return None
    row = conn.execute(
        text(f"SELECT {_COLUMNS} FROM data_source_registry WHERE source_id = :i"), {"i": sid}
    ).mappings().first()
    return dict(row) if row else None


def source_badge(conn: Connection, source_id: object) -> dict[str, Any] | None:
    """Display summary of a source (name, license type, review status, allowed scope, restriction); None if unknown.

    Not a money field, so every role that sees the owning record may see it (FIELD_WORKER included).
    """
    row = _fetch(conn, source_id)
    if row is None:
        return None
    return {
        "source_id": str(row["source_id"]),
        "source_org": row["source_org"],
        "source_name": row["source_name"],
        "license_type": row["license_type"],
        "review_status": row["review_status"],
        "usage_scope": row["usage_scope"],
        "restriction_note": row["restriction_note"],
    }


def source_object(conn: Connection, source_id: object) -> dict[str, Any] | None:
    """The ``source`` object attached to records that use external data: exactly the four fixed keys."""
    badge = source_badge(conn, source_id)
    if badge is None:
        return None
    return {k: badge[k] for k in ("source_id", "source_name", "license_type", "review_status")}


def source_objects(conn: Connection, source_ids: Iterable[object]) -> dict[str, dict[str, Any] | None]:
    """QA-D-085 (WO-414): ``source_object`` for many ids in ONE statement. Keys are ``str(id)`` of every given id
    that is a valid uuid; an unknown id maps to ``None``; a malformed id is left out (callers use ``.get``)."""
    ids = {u for u in (_as_uuid(s) for s in source_ids) if u is not None}
    out: dict[str, dict[str, Any] | None] = {str(u): None for u in ids}
    if not ids:
        return out
    for row in conn.execute(
        text("SELECT source_id, source_name, license_type, review_status FROM data_source_registry "
             "WHERE source_id = ANY(CAST(:ids AS uuid[]))"), {"ids": [str(u) for u in ids]},
    ).mappings():
        out[str(row["source_id"])] = {
            "source_id": str(row["source_id"]), "source_name": row["source_name"],
            "license_type": row["license_type"], "review_status": row["review_status"],
        }
    return out


def assert_selectable(conn: Connection, source_id: object, field: str = "price_source_id") -> None:
    """A PROHIBITED source cannot be chosen for a new record (ADR-0002): 400 VALIDATION_FAILED on ``field``.

    An unknown (or malformed) id is 404 NOT_FOUND (assumption: no case fixes this; see RESULT-WO-410).
    """
    row = _fetch(conn, source_id)
    if row is None:
        raise AppError(NOT_FOUND, "data source not found")
    if row["review_status"] == "PROHIBITED":
        raise AppError(
            VALIDATION_FAILED,
            "사용 금지(PROHIBITED) 출처는 새 기록에 선택할 수 없습니다.",
            field_errors=[FieldError(field, "prohibited_source", "사용 금지 출처는 선택할 수 없습니다")],
        )
