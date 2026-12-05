"""Web-push sender: an interface, a development/test stub and the ``pywebpush`` adapter (ADR-0086, PD-12).

Keys come from the environment ONLY, by these variable NAMES: ``VAPID_PUBLIC_KEY``, ``VAPID_PRIVATE_KEY`` and
``VAPID_SUBJECT`` (a ``mailto:`` or ``https:`` contact). The private key never leaves this module: it is not part of any
repr, message, log line or API response (ADR-0086 #1). ``APP_ENV`` selects the mode; the stub exists for development
and tests only and is refused when ``APP_ENV`` is production. Nothing is configured means no sender at all
(``WebPushConfigError``), so a deployment without keys fails closed: the dispatcher then leaves notifications PENDING.

Errors of a push call are reduced to a short code (``HTTP_410``, ``SEND_ERROR``): exception text can contain the
subscription endpoint, which is a bearer secret of the device, so it is never stored or logged.
"""
from __future__ import annotations

import ipaddress
import json
import logging
import re
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol
from urllib.parse import urlsplit

log = logging.getLogger(__name__)

APP_ENV_VAR = "APP_ENV"
SENDER_MODE_VAR = "WEBPUSH_SENDER"
VAPID_PUBLIC_VAR = "VAPID_PUBLIC_KEY"
VAPID_PRIVATE_VAR = "VAPID_PRIVATE_KEY"
VAPID_SUBJECT_VAR = "VAPID_SUBJECT"
_PRODUCTION_VALUES = frozenset({"production", "prod"})
GONE_STATUSES = frozenset({404, 410})  # ADR-0086 #3: the push service says the subscription no longer exists
PUSH_TIMEOUT_SECONDS = 10.0
PUSH_TTL_SECONDS = 24 * 3600

Status = Literal["OK", "FAILED", "GONE"]

# ADR-0176 section 1 (QA-D-042): a subscription endpoint is a public https host NAME. The server never resolves it at
# registration; the sender checks the same rule again before it sends (a row written before the rule is not trusted).
_LEGACY_NUMERIC_HOST = re.compile(r"^(0x[0-9a-f]+|[0-9]+)(\.(0x[0-9a-f]+|[0-9]+))*$")
_HOST_NAME = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")
_INTERNAL_SUFFIXES = (".localhost", ".local", ".localdomain", ".internal", ".lan", ".home", ".corp", ".intranet",
                      ".private")


def is_allowed_push_endpoint(url: str) -> bool:
    """True only for ``https`` URLs whose host is a dotted public host name: no credentials, no ``localhost``, no IP
    literal (loopback, private, link-local or public, any notation), no single-label or internal-looking name."""
    if not isinstance(url, str) or not url or any(ch.isspace() for ch in url):
        return False
    try:
        parts = urlsplit(url)
        host = parts.hostname
        _ = parts.port  # raises on a malformed port
    except ValueError:
        return False
    if parts.scheme != "https" or not host or parts.username is not None or parts.password is not None:
        return False
    host = host.lower().rstrip(".")
    if host == "localhost" or host.endswith(_INTERNAL_SUFFIXES) or _LEGACY_NUMERIC_HOST.match(host):
        return False
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        return False
    return _HOST_NAME.match(host) is not None


class WebPushConfigError(RuntimeError):
    """The sender cannot be built here (missing configuration, or the stub in production). Names only, never values."""


@dataclass(frozen=True)
class PushTarget:
    """One device: the row id plus the three subscription values. Never log or echo this object's fields."""

    subscription_id: uuid.UUID
    endpoint: str = field(repr=False)
    p256dh_key: str = field(repr=False)
    auth_key: str = field(repr=False)


@dataclass(frozen=True)
class SendOutcome:
    status: Status
    error: str | None = None  # a short code, never exception text


class WebPushSender(Protocol):
    def send(self, target: PushTarget, payload: Mapping[str, Any]) -> SendOutcome:
        """Deliver *payload* (JSON-serialisable, business text only) to one device. Must not raise for a push-service
        refusal: report it in the outcome."""
        ...


@dataclass(frozen=True)
class VapidConfig:
    private_key: str = field(repr=False)
    public_key: str
    subject: str


@dataclass(frozen=True)
class SentMessage:
    target: PushTarget
    payload: Mapping[str, Any]

    @property
    def notification_id(self) -> uuid.UUID | None:
        raw = self.payload.get("notification_id")
        return uuid.UUID(str(raw)) if raw else None


@dataclass
class StubWebPushSender:
    """Development/test sender: records every attempt, sends nothing. ``outcomes`` maps an endpoint to ``"FAILED"`` or
    ``"GONE"``; every other endpoint succeeds."""

    outcomes: dict[str, str] = field(default_factory=dict)
    sent: list[SentMessage] = field(default_factory=list)

    def send(self, target: PushTarget, payload: Mapping[str, Any]) -> SendOutcome:
        self.sent.append(SentMessage(target, dict(payload)))
        what = self.outcomes.get(target.endpoint, "OK")
        if what == "GONE":
            return SendOutcome("GONE", "HTTP_410")
        if what == "FAILED":
            return SendOutcome("FAILED", "STUB_FAILURE")
        return SendOutcome("OK")


def _status_of(exc: BaseException) -> int | None:
    resp = getattr(exc, "response", None)
    code = getattr(resp, "status_code", None)
    return code if isinstance(code, int) else None


class PywebpushSender:
    """The real sender (``pywebpush``, VAPID). ``webpush_fn`` is injectable so tests never reach a network."""

    def __init__(self, config: VapidConfig, *, webpush_fn: Callable[..., Any] | None = None) -> None:
        self._config = config
        self._webpush_fn = webpush_fn

    def __repr__(self) -> str:
        return "PywebpushSender()"

    def _fn(self) -> Callable[..., Any]:
        if self._webpush_fn is not None:
            return self._webpush_fn
        from pywebpush import webpush  # type: ignore[import-untyped]

        return webpush

    def send(self, target: PushTarget, payload: Mapping[str, Any]) -> SendOutcome:
        if not is_allowed_push_endpoint(target.endpoint):  # second check, before any network use (ADR-0176 section 1)
            return SendOutcome("FAILED", "ENDPOINT_BLOCKED")
        try:
            self._fn()(
                subscription_info={"endpoint": target.endpoint,
                                   "keys": {"p256dh": target.p256dh_key, "auth": target.auth_key}},
                data=json.dumps(dict(payload), ensure_ascii=False),
                vapid_private_key=self._config.private_key,
                vapid_claims={"sub": self._config.subject},
                ttl=PUSH_TTL_SECONDS,
                timeout=PUSH_TIMEOUT_SECONDS,
            )
        except Exception as exc:  # noqa: BLE001 - reduced to a code; the text may hold the endpoint
            status = _status_of(exc)
            if status is not None:
                return SendOutcome("GONE" if status in GONE_STATUSES else "FAILED", f"HTTP_{status}")
            log.warning("web push failed: %s", type(exc).__name__)
            return SendOutcome("FAILED", "SEND_ERROR")
        return SendOutcome("OK")


def vapid_public_key(env: Mapping[str, str]) -> str | None:
    """The public key for ``GET /me/push-config`` (None when not configured); the only key ever given to clients."""
    value = (env.get(VAPID_PUBLIC_VAR) or "").strip()
    return value or None


def build_webpush_sender(env: Mapping[str, str]) -> WebPushSender:
    """Pick the sender for *env*; raises ``WebPushConfigError`` when none is allowed (fail closed)."""
    production = env.get(APP_ENV_VAR, "").strip().lower() in _PRODUCTION_VALUES
    if env.get(SENDER_MODE_VAR, "").strip().lower() == "stub":
        if production:
            raise WebPushConfigError("the web-push stub is refused when APP_ENV is production")
        return StubWebPushSender()
    names = (VAPID_PRIVATE_VAR, VAPID_PUBLIC_VAR, VAPID_SUBJECT_VAR)
    missing = [n for n in names if not (env.get(n) or "").strip()]
    if missing:
        raise WebPushConfigError("web push is not configured; missing: " + ", ".join(missing))
    return PywebpushSender(
        VapidConfig(env[VAPID_PRIVATE_VAR].strip(), env[VAPID_PUBLIC_VAR].strip(), env[VAPID_SUBJECT_VAR].strip())
    )


__all__ = [
    "GONE_STATUSES", "PushTarget", "PywebpushSender", "SendOutcome", "SentMessage", "StubWebPushSender",
    "VapidConfig", "WebPushConfigError", "WebPushSender", "build_webpush_sender", "vapid_public_key",
]
