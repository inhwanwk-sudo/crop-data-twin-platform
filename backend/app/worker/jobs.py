"""The jobs the worker runs (ADR-0083, arch section 6).

``invitation_expiry_sweep`` (WO-106b) daily 03:00, ``idempotency_key_sweep`` (WO-007) daily 03:30,
``overdue_plan_alert`` (WO-211, FR-PLAN-06) daily 06:00 and ``notification_dispatch`` (WO-211, ADR-0086) every 60
seconds; all Asia/Seoul and each under its own advisory lock (``locking.run_locked``). The two notification jobs
only call the public functions of ``app.modules.notification``. Without web-push configuration the dispatch job
does nothing (fail closed, PD-12).
"""
from __future__ import annotations

import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.engine import Connection

from app.worker.registry import JobRegistry

log = logging.getLogger(__name__)

TIMEZONE = "Asia/Seoul"
RESERVED_JOB_NAMES: tuple[str, ...] = ()  # WO-211 registered the last two reserved names

SweepFn = Callable[[Connection], Any]


def _load_idempotency_sweep() -> SweepFn:
    """Resolve WO-006's ``app.core.idempotency.sweep(conn, now)`` at run time (the module may not exist yet)."""
    import importlib

    try:
        module = importlib.import_module("app.core.idempotency")
    except ImportError as e:  # depends on WO-006 delivery
        raise RuntimeError("app.core.idempotency is not available (WO-006)") from e
    real_sweep = module.sweep  # sweep(conn, now) -> removed row count (WO-006)

    def sweep(conn: Connection) -> Any:
        return real_sweep(conn, datetime.now(UTC))

    return sweep


def make_idempotency_sweep(sweep_fn: SweepFn | None) -> Callable[[Connection], Any]:
    """Wrap the sweep so the job logs how many expired rows were removed (ADR-0157: 48 h retention)."""

    def handler(conn: Connection) -> Any:
        fn = sweep_fn if sweep_fn is not None else _load_idempotency_sweep()
        removed = fn(conn)
        log.info("idempotency_key_sweep removed=%s", removed)
        return removed

    return handler


def make_invitation_expiry_sweep(expire_fn: Callable[..., Any] | None = None) -> Callable[[Connection], Any]:
    """Job body of ``invitation_expiry_sweep``: PENDING invitations past ``expires_at`` become EXPIRED, the same result
    as the judgement made when an invitation is acted on (ADR-0072). ``run_locked`` commits when the handler returns."""

    def handler(conn: Connection) -> Any:
        fn = expire_fn
        if fn is None:
            from app.modules.invitation.service import expire_invitations

            fn = expire_invitations
        expired = fn(conn)
        log.info("invitation_expiry_sweep expired=%s", expired)
        return expired

    return handler


def make_overdue_plan_alert(scan_fn: Callable[..., Any] | None = None) -> Callable[[Connection], Any]:
    """Job body of ``overdue_plan_alert`` (FR-PLAN-06): overdue plans become DELAYED and the assignee gets one
    notification (DDL 25 unique index). ``run_locked`` commits when the handler returns."""

    def handler(conn: Connection) -> Any:
        fn = scan_fn
        if fn is None:
            from app.modules.notification import scan_overdue_plans

            fn = scan_overdue_plans
        return fn(conn, datetime.now(UTC))

    return handler


def _default_webpush_sender() -> Any:
    from app.integrations.webpush import build_webpush_sender

    return build_webpush_sender(os.environ)


def make_notification_dispatch(sender_factory: Callable[[], Any] | None = None) -> Callable[[Connection], Any]:
    """Job body of ``notification_dispatch`` (ADR-0086): send due notifications, retry 1/5/15 minutes, then FAILED. The
    sender is built per run; when none is allowed (no VAPID configuration, stub in production) the run is skipped and
    every row stays PENDING (fail closed)."""

    def handler(conn: Connection) -> Any:
        from app.integrations.webpush import WebPushConfigError
        from app.modules.notification import dispatch_pending

        try:
            sender = (sender_factory or _default_webpush_sender)()
        except WebPushConfigError as exc:
            log.warning("notification_dispatch skipped: %s", exc)
            return None
        return dispatch_pending(conn, sender, datetime.now(UTC))

    return handler


def build_registry(
    *,
    sweep_fn: SweepFn | None = None,
    invitation_expire_fn: Callable[..., Any] | None = None,
    overdue_scan_fn: Callable[..., Any] | None = None,
    webpush_sender_factory: Callable[[], Any] | None = None,
) -> JobRegistry:
    reg = JobRegistry()
    reg.register("invitation_expiry_sweep", make_invitation_expiry_sweep(invitation_expire_fn), hour=3, minute=0)
    reg.register("idempotency_key_sweep", make_idempotency_sweep(sweep_fn), hour=3, minute=30)
    reg.register("overdue_plan_alert", make_overdue_plan_alert(overdue_scan_fn), hour=6, minute=0)
    reg.register_interval("notification_dispatch", make_notification_dispatch(webpush_sender_factory), seconds=60)
    return reg
