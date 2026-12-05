"""Inbox, push configuration and push subscriptions (FR-PLAN-06; ADR-0052, ADR-0086, ADR-0019).

The service never commits (the router does). Everything here works on the caller's own rows: there is no Permission
code for these endpoints (API spec Core v1.26 section 15 "본인 것만"). A foreign or unknown id is the same 404, so the
response tells nothing about other users' rows.

Subscription values (endpoint, keys) are bearer secrets of a device: they are stored in ``push_subscription`` and are
never returned, logged or put in an audit row. A device is released with ``is_active = false`` (no physical delete,
ADR-0019; ADR-0086 #3).
"""
from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import masking
from app.core.errors import NOT_FOUND, AppError
from app.integrations.webpush import vapid_public_key

INBOX_COLUMNS = (
    "notification_id, trigger_domain, notification_type, related_entity_type, related_entity_id, field_id, "
    "occurred_at, message, related_data, delivery_status, read_at, sent_at, resolved"
)
MAX_LIMIT = 200
DEFAULT_LIMIT = 50


def _json(row: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in row.items():
        if isinstance(v, uuid.UUID):
            out[k] = str(v)
        elif hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


def _uuid(raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(raw))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


# ---- inbox ----------------------------------------------------------------------------------------------------------

def _inbox_row(row: Any) -> dict[str, Any]:
    out = _json(row)
    out["is_read"] = row["read_at"] is not None
    return out


def list_notifications(
    conn: Connection, user_id: uuid.UUID, *, unread_only: bool = False, limit: int = DEFAULT_LIMIT, offset: int = 0
) -> list[dict[str, Any]]:
    """The user's own notifications, newest first (``trigger_domain`` tells WORK_PLAN from MARKET_RISK)."""
    rows = conn.execute(
        text(
            f"""SELECT {INBOX_COLUMNS} FROM notification_log
                 WHERE recipient_user_id = :u AND (NOT :unread OR read_at IS NULL)
                 ORDER BY occurred_at DESC, notification_id LIMIT :lim OFFSET :off"""
        ),
        {"u": user_id, "unread": unread_only, "lim": limit, "off": offset},
    ).mappings()
    return [_inbox_row(r) for r in rows]


def mark_read(conn: Connection, user_id: uuid.UUID, notification_id: str) -> dict[str, Any]:
    """``delivery_status = 'READ'`` and ``read_at`` (first read time is kept). Another user's row is 404."""
    nid = _uuid(notification_id)
    owned = conn.execute(
        text("SELECT 1 FROM notification_log WHERE notification_id = :n AND recipient_user_id = :u FOR UPDATE"),
        {"n": nid, "u": user_id},
    ).first()
    if owned is None:
        raise AppError(NOT_FOUND, "resource not found")
    conn.execute(
        text(
            """UPDATE notification_log
                  SET delivery_status = 'READ', read_at = COALESCE(read_at, now()), updated_at = now(),
                      updated_by = :u
                WHERE notification_id = :n"""
        ),
        {"n": nid, "u": user_id},
    )
    row = conn.execute(
        text(f"SELECT {INBOX_COLUMNS} FROM notification_log WHERE notification_id = :n"), {"n": nid}
    ).mappings().one()
    return _inbox_row(row)


# ---- push configuration ---------------------------------------------------------------------------------------------

def get_push_config(env: Mapping[str, str]) -> dict[str, Any]:
    """Only the public VAPID key (None when not configured). The private key is never read here (ADR-0086 #1)."""
    return {"vapid_public_key": vapid_public_key(env)}


# ---- push subscriptions ---------------------------------------------------------------------------------------------

def _label(endpoint: str) -> str:
    """A coarse, non-secret label of the push service (its host); the full endpoint is a secret of the device."""
    host = urlsplit(endpoint).hostname or ""
    return host or masking.mask_identifier(endpoint) or ""


def _sub_row(row: Any) -> dict[str, Any]:
    return {
        "subscription_id": str(row["subscription_id"]),
        "push_service": _label(row["endpoint"]),
        "is_active": row["is_active"],
        "created_at": row["created_at"].isoformat(),
    }


def register_subscription(
    conn: Connection, user_id: uuid.UUID, *, endpoint: str, p256dh_key: str, auth_key: str
) -> tuple[dict[str, Any], bool]:
    """One row per device (``endpoint`` is unique). A known endpoint is taken over by the caller, re-activated and its
    keys refreshed: a browser that switches accounts must stop pushing the previous user's notifications. Returns
    the row and whether it is new."""
    row = conn.execute(
        text(
            """INSERT INTO push_subscription (user_id, endpoint, p256dh_key, auth_key, is_active)
               VALUES (:u, :e, :p, :a, TRUE)
               ON CONFLICT (endpoint) DO UPDATE
                  SET user_id = EXCLUDED.user_id, p256dh_key = EXCLUDED.p256dh_key, auth_key = EXCLUDED.auth_key,
                      is_active = TRUE
               RETURNING subscription_id, endpoint, is_active, created_at, (xmax = 0) AS inserted"""
        ),
        {"u": user_id, "e": endpoint, "p": p256dh_key, "a": auth_key},
    ).mappings().one()
    return _sub_row(row), bool(row["inserted"])


def list_subscriptions(conn: Connection, user_id: uuid.UUID) -> list[dict[str, Any]]:
    """The caller's own active devices (the DDL keeps no device name or last-use time: a reported design gap)."""
    rows = conn.execute(
        text(
            """SELECT subscription_id, endpoint, is_active, created_at FROM push_subscription
                WHERE user_id = :u AND is_active ORDER BY created_at, subscription_id"""
        ),
        {"u": user_id},
    ).mappings()
    return [_sub_row(r) for r in rows]


def deactivate_subscription(conn: Connection, user_id: uuid.UUID, subscription_id: str) -> None:
    """Release one of the caller's own devices (``is_active = false``; idempotent). Foreign or unknown id: 404."""
    sid = _uuid(subscription_id)
    row = conn.execute(
        text("SELECT 1 FROM push_subscription WHERE subscription_id = :s AND user_id = :u"), {"s": sid, "u": user_id}
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    conn.execute(text("UPDATE push_subscription SET is_active = FALSE WHERE subscription_id = :s"), {"s": sid})
