"""External data-source registry, Core part: ``GET/POST /data-sources`` (API spec Core v1.26 section 1; WO-102).

WO-410 (FR-DATASRC-01): POST now follows the Extended rules (``usage_scope``, ``checked_at``, ``restriction_note``
required, ``source_url`` an http(s) URL). ``GET/PATCH /data-sources/{id}`` live in ``data_source_ext``.

FR-MASTER-03: source, license type, checked date, allowed scope and restriction note are registered and listed.
``review_status`` defaults to ``PENDING_REVIEW`` (ADR-0056); a source is license-gated until someone moves it on, and
nothing here syncs data from any source (MVP: manual entry only, ADR-0002 / DATA_SOURCE_LICENSE_POLICY).

Reads need ``DATA_SOURCE_VIEW`` (FR-MASTER-03: "조회는 DATA_SOURCE_VIEW"), writes ``DATA_SOURCE_MANAGE``. Both are
platform-wide codes, so SYS_ADMIN needs no farm membership.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit
from app.core.permissions import AuthzContext, require_permission
from app.modules.auth.deps import auth_db

router = APIRouter(tags=["data-source"])

_manage = Depends(require_permission("DATA_SOURCE_MANAGE"))
_view = Depends(require_permission("DATA_SOURCE_VIEW"))
_db = Depends(auth_db)


class DataSourceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_org: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    license_type: str = Field(min_length=1)
    usage_scope: str = Field(min_length=1)  # required from Extended on (API spec Extended v1.10 section 7, WO-410)
    checked_at: date
    restriction_note: str = Field(min_length=1)
    review_status: Literal["PENDING_REVIEW", "RESTRICTED_USE", "APPROVED", "PROHIBITED"] = "PENDING_REVIEW"

    @field_validator("source_url")
    @classmethod
    def _http_url(cls, v: str) -> str:
        parts = urlsplit(v)
        if parts.scheme not in ("http", "https") or not parts.hostname or any(c.isspace() for c in v):
            raise ValueError("source_url must be an http(s) URL")
        return v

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


# @trace FR-MASTER-03
@router.get("/data-sources")
def list_data_sources(_ctx: AuthzContext = _view, conn: Connection = _db) -> dict[str, Any]:
    rows = conn.execute(text("SELECT * FROM data_source_registry ORDER BY source_org, source_name")).mappings()
    return {"items": [_json(dict(r)) for r in rows]}


# @trace FR-MASTER-03
@router.post("/data-sources", status_code=201)
def create_data_source(body: DataSourceCreate, ctx: AuthzContext = _manage, conn: Connection = _db) -> dict[str, Any]:
    new_id = conn.execute(
        text(
            """INSERT INTO data_source_registry (source_org, source_name, source_url, license_type, usage_scope,
                                                 checked_at, restriction_note, review_status)
               VALUES (:o, :n, :u, :l, :s, :c, :r, :rs) RETURNING source_id"""
        ),
        {"o": body.source_org, "n": body.source_name, "u": body.source_url, "l": body.license_type,
         "s": body.usage_scope, "c": body.checked_at, "r": body.restriction_note, "rs": body.review_status},
    ).scalar_one()
    after = dict(conn.execute(
        text("SELECT * FROM data_source_registry WHERE source_id = :i"), {"i": new_id}
    ).mappings().one())
    role = sorted(ctx.roles)[0] if ctx.roles else None
    audit.record(conn, "data_source_registry", new_id, "CREATE", None, after, None, ctx.user_id, role)
    conn.commit()
    return _json(after)
