"""Optimistic lock on ``updated_at`` (WO-005; ADR-0058/0059: money and approval APIs only)."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import CONCURRENT_UPDATE, NOT_FOUND, VALIDATION_FAILED, AppError, FieldError

IDENT_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def check_ident(name: str) -> str:
    if not isinstance(name, str) or not IDENT_RE.match(name):
        raise ValueError("invalid SQL identifier")
    return name


def assert_unmodified(
    conn: Connection, table: str, pk_column: str, pk_value: Any, expected_updated_at: datetime | None
) -> datetime:
    """Lock the row (``FOR UPDATE``) and compare ``updated_at`` with the value the client read.

    A missing expected value is ``400``; a missing row ``404``; a different value ``409 CONCURRENT_UPDATE``.
    Returns the current ``updated_at``. Call it inside the write transaction, before the UPDATE.
    """
    t, c = check_ident(table), check_ident(pk_column)
    if expected_updated_at is None:
        raise AppError(
            VALIDATION_FAILED,
            "expected_updated_at is required",
            field_errors=[FieldError("expected_updated_at", "required", "수정 기준 시각(updated_at)이 필요합니다")],
        )
    current = conn.execute(
        text(f'SELECT updated_at FROM "{t}" WHERE "{c}" = :pk FOR UPDATE'), {"pk": pk_value}
    ).first()
    if current is None:
        raise AppError(NOT_FOUND, "resource not found")
    if current[0] != expected_updated_at:
        raise AppError(
            CONCURRENT_UPDATE,
            "다른 사용자가 먼저 수정했습니다. 최신 내용을 다시 조회한 뒤 수정하세요.",
        )
    value: datetime = current[0]
    return value
