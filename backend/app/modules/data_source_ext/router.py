"""``GET/PATCH /data-sources/{source_id}`` (API spec Extended v1.10 section 7; WO-410).

``POST``/``GET`` of the collection live in ``data_source`` (W1, same path). PATCH re-confirms the license: any of
``license_type``/``usage_scope``/``checked_at``/``restriction_note``/``review_status`` plus a mandatory ``reason``;
omitted fields stay as they are, an explicit null is 400. Before/after go to ``audit_log``.
``expected_updated_at`` is an
optional optimistic lock (this is not a money/approval API, ADR-0059).
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, cancel, concurrency
from app.core.errors import NOT_FOUND, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, require_permission
from app.modules.auth.deps import auth_db

router = APIRouter(tags=["data-source"])

_manage = Depends(require_permission("DATA_SOURCE_MANAGE"))
_view = Depends(require_permission("DATA_SOURCE_VIEW"))
_db = Depends(auth_db)

_CHANGEABLE = ("license_type", "usage_scope", "checked_at", "restriction_note", "review_status")


class DataSourcePatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    license_type: str | None = Field(default=None, min_length=1)
    usage_scope: str | None = Field(default=None, min_length=1)
    checked_at: date | None = None
    restriction_note: str | None = Field(default=None, min_length=1)
    review_status: Literal["PENDING_REVIEW", "RESTRICTED_USE", "APPROVED", "PROHIBITED"] | None = None
    reason: str | None = None
    expected_updated_at: datetime | None = None

    @field_validator("checked_at", mode="before")
    @classmethod
    def _date_or_datetime(cls, v: object) -> object:
        if isinstance(v, str) and "T" in v:  # an ISO datetime is accepted, only its date is stored
            try:
                return datetime.fromisoformat(v).date()
            except ValueError:
                return v
        return v


def _json(row: dict[str, Any]) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in row.items()}


def _source_id(raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError as exc:
        raise AppError(NOT_FOUND, "data source not found") from exc


def _get_row(conn: Connection, sid: uuid.UUID) -> dict[str, Any] | None:
    row = conn.execute(text("SELECT * FROM data_source_registry WHERE source_id = :i"), {"i": sid}).mappings().first()
    return dict(row) if row else None


# @trace FR-DATASRC-02
@router.get("/data-sources/{source_id}")
def get_data_source(source_id: str, _ctx: AuthzContext = _view, conn: Connection = _db) -> dict[str, Any]:
    row = _get_row(conn, _source_id(source_id))
    if row is None:
        raise AppError(NOT_FOUND, "data source not found")
    return _json(row)


# @trace FR-DATASRC-01
@router.patch("/data-sources/{source_id}")
def patch_data_source(
    source_id: str, body: DataSourcePatch, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    sid = _source_id(source_id)
    sent = body.model_fields_set
    nulls = [
        FieldError(k, "null_not_allowed", "null로 지울 수 없습니다")
        for k in _CHANGEABLE
        if k in sent and getattr(body, k) is None
    ]
    if nulls:
        raise AppError(VALIDATION_FAILED, "validation failed", field_errors=nulls)
    changes = {k: getattr(body, k) for k in _CHANGEABLE if k in sent}
    if not changes:
        raise AppError(
            VALIDATION_FAILED,
            "변경할 항목이 없습니다.",
            field_errors=[FieldError("license_type", "required", "변경할 항목을 하나 이상 보내세요")],
        )
    reason = cancel.require_reason(body)
    if body.expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "data_source_registry", "source_id", sid, body.expected_updated_at)
    else:
        conn.execute(text("SELECT 1 FROM data_source_registry WHERE source_id = :i FOR UPDATE"), {"i": sid})
    before = _get_row(conn, sid)
    if before is None:
        raise AppError(NOT_FOUND, "data source not found")
    sets = ", ".join(f"{k} = :{k}" for k in changes)
    conn.execute(
        text(f"UPDATE data_source_registry SET {sets}, updated_at = now() WHERE source_id = :_id"),
        {**changes, "_id": sid},
    )
    after = _get_row(conn, sid)
    role = sorted(ctx.roles)[0] if ctx.roles else None
    audit.record(conn, "data_source_registry", sid, "UPDATE", before, after, reason, ctx.user_id, role)
    conn.commit()
    return _json(after or {})
