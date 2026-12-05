"""Web-push dispatch of PENDING notifications with retries (FR-PLAN-06; ADR-0083, ADR-0086, ADR-0173, arch section 6).

One run (job ``notification_dispatch``, every 60 s, single run guaranteed by the advisory lock of ``worker.locking``)
takes the due rows (PENDING, ``next_attempt_at`` empty or past), sends each to every active device of the recipient and
records the result in the same transaction:

* at least one device accepted -> ``SENT`` (``sent_at``);
* otherwise the attempt failed: ``attempt_count`` + 1 and ``next_attempt_at`` per ``rules.retry_delay`` (1, 5, 15 min),
  ``FAILED`` after the last retry. No active device is a failed attempt too (``NO_ACTIVE_SUBSCRIPTION``): the user keeps
  15 minutes to subscribe, and the notification stays readable in the inbox either way;
* a device the push service reports as gone (404/410) is deactivated at once (ADR-0086 #3).

``last_error`` holds a short code only (never an endpoint or key). The whole run is one transaction: a crash before the
commit re-sends at most one batch (accepted; web push has no exactly-once).
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.integrations.webpush import PushTarget, WebPushSender
from app.modules.notification import rules

log = logging.getLogger(__name__)

BATCH_SIZE = 100
PUSH_TITLE = "영농경영플랫폼"
PUSH_URL = "/notifications"
NO_SUBSCRIPTION = "NO_ACTIVE_SUBSCRIPTION"
SEND_ERROR = "SEND_ERROR"


@dataclass
class DispatchResult:
    due: int = 0
    sent: int = 0
    retry: int = 0
    failed: int = 0


def _payload(notification_id: uuid.UUID, message: str) -> dict[str, Any]:
    return {"notification_id": str(notification_id), "title": PUSH_TITLE, "body": message, "url": PUSH_URL}


def _targets(conn: Connection, user_id: uuid.UUID | None) -> list[PushTarget]:
    if user_id is None:
        return []
    rows = conn.execute(
        text(
            """SELECT subscription_id, endpoint, p256dh_key, auth_key FROM push_subscription
                WHERE user_id = :u AND is_active ORDER BY created_at, subscription_id"""
        ),
        {"u": user_id},
    ).mappings()
    return [PushTarget(r["subscription_id"], r["endpoint"], r["p256dh_key"], r["auth_key"]) for r in rows]


def _fail(conn: Connection, nid: uuid.UUID, attempts: int, error: str, now: datetime, result: DispatchResult) -> None:
    delay = rules.retry_delay(attempts)
    if delay is None:
        conn.execute(
            text(
                """UPDATE notification_log SET delivery_status = 'FAILED', attempt_count = :a, next_attempt_at = NULL,
                          last_error = :e, updated_at = now() WHERE notification_id = :n"""
            ),
            {"a": attempts, "e": error, "n": nid},
        )
        result.failed += 1
        return
    conn.execute(
        text(
            """UPDATE notification_log SET attempt_count = :a, next_attempt_at = :t, last_error = :e, updated_at = now()
                WHERE notification_id = :n"""
        ),
        {"a": attempts, "t": now + delay, "e": error, "n": nid},
    )
    result.retry += 1


def dispatch_pending(
    conn: Connection, sender: WebPushSender, now: datetime, *, limit: int = BATCH_SIZE
) -> DispatchResult:
    """Send the due notifications. ``now`` is injected (tests, scheduler); nothing is committed here."""
    due = conn.execute(
        text(
            """SELECT notification_id, recipient_user_id, message, attempt_count FROM notification_log
                WHERE delivery_status = 'PENDING' AND channel = 'PUSH'
                  AND (next_attempt_at IS NULL OR next_attempt_at <= :now)
                ORDER BY created_at, notification_id LIMIT :lim FOR UPDATE SKIP LOCKED"""
        ),
        {"now": now, "lim": limit},
    ).mappings().all()
    result = DispatchResult(due=len(due))
    for n in due:
        nid, attempts = n["notification_id"], int(n["attempt_count"]) + 1
        targets = _targets(conn, n["recipient_user_id"])
        if not targets:
            _fail(conn, nid, attempts, NO_SUBSCRIPTION, now, result)
            continue
        payload = _payload(nid, n["message"] or "")
        accepted, error = False, SEND_ERROR
        for t in targets:
            try:
                out = sender.send(t, payload)
            except Exception as exc:  # noqa: BLE001 - a sender bug must not stop the batch; type name only
                log.warning("notification_dispatch sender error: %s", type(exc).__name__)
                error = SEND_ERROR
                continue
            if out.status == "OK":
                accepted = True
            else:
                error = out.error or SEND_ERROR
                if out.status == "GONE":  # ADR-0086 #3: row kept, only deactivated
                    conn.execute(
                        text("UPDATE push_subscription SET is_active = FALSE WHERE subscription_id = :s"),
                        {"s": t.subscription_id},
                    )
        if accepted:
            conn.execute(
                text(
                    """UPDATE notification_log SET delivery_status = 'SENT', sent_at = :now, attempt_count = :a,
                              next_attempt_at = NULL, last_error = NULL, updated_at = now()
                        WHERE notification_id = :n"""
                ),
                {"now": now, "a": attempts, "n": nid},
            )
            result.sent += 1
        else:
            _fail(conn, nid, attempts, error, now, result)
    log.info(
        "notification_dispatch due=%s sent=%s retry=%s failed=%s", result.due, result.sent, result.retry, result.failed
    )
    return result
