"""Reusable data-scope helpers for later WOs (FR-AUTH-02, ADR-0041/0108): which fields may the caller see.

ASSIGNED_FIELDS (FIELD_WORKER) = fields with a CURRENT ``field_assignment`` (``revoked_at IS NULL``) on one of
their crop
cycles; ALL_FARM roles see every field of the account. Thin wrappers over ``app.core.permissions`` so W2+ modules keep
one entry point (a request to move them to core is in RESULT-WO-107).
"""
from __future__ import annotations

import uuid

from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext, accessible_field_ids, ensure_field_access


def visible_field_ids(conn: Connection, ctx: AuthzContext) -> set[uuid.UUID] | None:
    """Field ids the caller may see, or None when the role sees the whole account."""
    return accessible_field_ids(conn, ctx)


def require_field_access(conn: Connection, ctx: AuthzContext, field_id: uuid.UUID) -> None:
    """403 unless the field is in the caller's account and, for ASSIGNED_FIELDS, currently assigned."""
    ensure_field_access(conn, ctx, field_id)
