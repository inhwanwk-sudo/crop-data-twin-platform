"""audit_log recorder (WO-005; API spec Core v1.26 section 0 correction rule, ADR-0020/0054/0058).

Writes through the caller's connection, so the audit row commits or rolls back with the business change.
DDL 21 (ADR-0164): the audited key goes to ``audit_log.entity_id`` when it is a UUID and to
``audit_log.entity_ref`` when it is a string key (e.g. ``crop_cycle.crop_cycle_id``); exactly one is filled.
"""

# @trace FR-AUTH-25
from __future__ import annotations

import json
import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

_ENTITY_RE = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_ACTION_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,31}$")
_EVENT_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,62}$")  # event-type names such as EXTERNAL_ID_VIEW (lookup records)


def to_jsonable(value: Any) -> Any:
    """Convert DB values (UUID, Decimal, datetime, ...) into JSON-safe values, recursively."""
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, float):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple | set | frozenset):
        return [to_jsonable(v) for v in value]
    return str(value)


def split_entity_key(entity_key: uuid.UUID | str) -> tuple[uuid.UUID | None, str | None]:
    """Return ``(entity_id, entity_ref)``: a UUID (or a string that is a canonical UUID) -> ``entity_id``,
    any other non-empty string -> ``entity_ref``. Exactly one side is set; anything else is a ValueError."""
    if isinstance(entity_key, uuid.UUID):
        return entity_key, None
    if isinstance(entity_key, str) and entity_key.strip():
        try:
            return uuid.UUID(entity_key), None
        except ValueError:
            return None, entity_key
    raise ValueError("entity key must be a UUID or a non-empty string key")


def record(
    conn: Connection,
    entity_type: str,
    entity_key: uuid.UUID | str,
    action_type: str,
    before: Any,
    after: Any,
    reason: str | None,
    actor_user: uuid.UUID,
    actor_role: str | None = None,
) -> uuid.UUID:
    """Insert one ``audit_log`` row in the caller's transaction and return its id.

    ``entity_type`` is the target table name; ``entity_key`` is its primary key (UUID -> ``entity_id``, string key such
    as ``crop_cycle_id`` -> ``entity_ref``); ``action_type`` is an upper-case code such as ``UPDATE``/``CANCEL``;
    ``actor_user`` is ``app_user.app_user_id``.
    """
    if not _ENTITY_RE.match(entity_type or ""):
        raise ValueError("entity_type must be a lower-case table name")
    if not _ACTION_RE.match(action_type or ""):
        raise ValueError("action_type must be an upper-case code such as UPDATE or CANCEL")
    entity_id, entity_ref = split_entity_key(entity_key)
    row = conn.execute(
        text(
            """INSERT INTO audit_log (entity_type, entity_id, entity_ref, action_type, before_value, after_value,
                                      reason, performed_by, actor_role)
               VALUES (:et, :eid, :eref, :at, CAST(:b AS jsonb), CAST(:a AS jsonb), :r, :u, :role)
               RETURNING audit_log_id"""
        ),
        {
            "et": entity_type,
            "eid": entity_id,
            "eref": entity_ref,
            "at": action_type,
            "b": None if before is None else json.dumps(to_jsonable(before), ensure_ascii=False),
            "a": None if after is None else json.dumps(to_jsonable(after), ensure_ascii=False),
            "r": reason,
            "u": actor_user,
            "role": actor_role,
        },
    ).scalar_one()
    result: uuid.UUID = row
    return result


def record_event(
    conn: Connection,
    event_type: str,
    entity_key: uuid.UUID | str,
    action_type: str,
    detail: Any,
    actor_user: uuid.UUID,
    actor_role: str | None = None,
) -> uuid.UUID:
    """Insert one ``audit_log`` row for an EVENT that is not a CRUD change of a table (WO-104b, FR-AUTH-14).

    ``event_type`` is an UPPER-case name (``EXTERNAL_ID_VIEW``, API spec Core v1.26 section 14) written to
    ``audit_log.entity_type``; ``record`` keeps accepting only lower-case table names, so the two kinds cannot be
    confused. ``entity_key`` follows the same UUID / string-key split as ``record``; ``detail`` goes to ``after_value``
    (ids and flags only, never the looked-up values); there is no before value and no reason. Same transaction as
    the caller's connection.
    """
    if not _EVENT_RE.match(event_type or ""):
        raise ValueError("event_type must be an upper-case event name such as EXTERNAL_ID_VIEW")
    if not _ACTION_RE.match(action_type or ""):
        raise ValueError("action_type must be an upper-case code such as VIEW")
    entity_id, entity_ref = split_entity_key(entity_key)
    new_id: uuid.UUID = conn.execute(
        text(
            """INSERT INTO audit_log (entity_type, entity_id, entity_ref, action_type, before_value, after_value,
                                      reason, performed_by, actor_role)
               VALUES (:et, :eid, :eref, :at, NULL, CAST(:a AS jsonb), NULL, :u, :role)
               RETURNING audit_log_id"""
        ),
        {
            "et": event_type, "eid": entity_id, "eref": entity_ref, "at": action_type,
            "a": None if detail is None else json.dumps(to_jsonable(detail), ensure_ascii=False),
            "u": actor_user, "role": actor_role,
        },
    ).scalar_one()
    return new_id
