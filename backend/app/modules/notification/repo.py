"""SQL of the notification module that is shared by the scan, the dispatcher and the public hook (FR-PLAN-06)."""
from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.modules.notification import rules


def is_active_user(conn: Connection, user_id: uuid.UUID) -> bool:
    return conn.execute(
        text("SELECT 1 FROM app_user WHERE app_user_id = :u AND is_active"), {"u": user_id}
    ).first() is not None


def create_notification(
    conn: Connection, *, recipient_user_id: uuid.UUID, trigger_domain: str, notification_type: str,
    related_entity_type: str | None, related_entity_id: uuid.UUID | None, message: str,
    field_id: uuid.UUID | None = None, related_data: dict[str, Any] | None = None, dedupe: bool = False,
) -> uuid.UUID | None:
    """Insert one PENDING push notification and return its id. The body must be business text only (ADR-0086 #5,
    FR-AUTH-04): a message with a money term is refused (``ValueError``, a programming error of the caller).

    ``dedupe=True`` skips silently (returns ``None``) when the row already exists for ``WORK_PLAN_OVERDUE``: the partial
    unique index ``uq_notification_overdue_once`` (DDL 25, ADR-0173) is the guarantee, so ``ON CONFLICT`` names the
    index predicate. Other notification types have no unique index; ``dedupe`` is then a no-op."""
    if rules.contains_financial_term(message):
        raise ValueError("a notification body must not contain amounts, costs or prices")
    params = {
        "r": recipient_user_id, "dom": trigger_domain, "nt": notification_type, "et": related_entity_type,
        "eid": related_entity_id, "f": field_id, "msg": message,
        "rd": None if related_data is None else json.dumps(related_data, ensure_ascii=False),
    }
    sql = """INSERT INTO notification_log (recipient_user_id, user_id, trigger_domain, notification_type,
                                           related_entity_type, related_entity_id, field_id, message, related_data,
                                           channel, delivery_status)
             VALUES (:r, :r, :dom, :nt, :et, :eid, :f, :msg, CAST(:rd AS jsonb), 'PUSH', 'PENDING')"""
    if dedupe and notification_type == rules.OVERDUE_TYPE:
        sql += """ ON CONFLICT (recipient_user_id, related_entity_type, related_entity_id, notification_type)
                   WHERE notification_type = 'WORK_PLAN_OVERDUE' DO NOTHING"""
    row = conn.execute(text(sql + " RETURNING notification_id"), params).first()
    return None if row is None else uuid.UUID(str(row[0]))
