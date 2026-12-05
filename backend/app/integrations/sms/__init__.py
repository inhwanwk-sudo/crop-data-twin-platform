"""OTP text-message sender: an interface plus a development/test stub (FR-AUTH-27, ADR-0093, PD-12).

No SMS provider is chosen yet (ADR-0093 leaves the vendor open), so no real sender exists. The real adapter is a Gate 5
manual check. Its secrets will come from the environment ONLY, by these variable names: ``SMS_API_KEY`` and
``SMS_SENDER_NUMBER`` (never in the repository, logs or screens). ``APP_ENV`` selects the mode; in production the stub
is refused, so a deployment without a real adapter fails closed instead of silently dropping codes.

The stub keeps messages in memory only (``outbox``) and never logs the code.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

APP_ENV_VAR = "APP_ENV"
SMS_ENV_VARS = ("SMS_API_KEY", "SMS_SENDER_NUMBER")  # names only
_PRODUCTION_VALUES = frozenset({"production", "prod"})


class SmsConfigError(RuntimeError):
    """The configured sender mode is not allowed here (e.g. the stub in production)."""


class SmsSender(Protocol):
    def send_otp(self, phone_number: str, code: str, ttl_seconds: int) -> None:
        """Deliver *code* to *phone_number* (digits only). Raise on delivery failure."""
        ...


@dataclass(frozen=True)
class SentMessage:
    phone_number: str
    code: str
    ttl_seconds: int


@dataclass
class StubSmsSender:
    """Development/test sender: records the message in memory, sends nothing."""

    outbox: list[SentMessage] = field(default_factory=list)

    def send_otp(self, phone_number: str, code: str, ttl_seconds: int) -> None:
        self.outbox.append(SentMessage(phone_number, code, ttl_seconds))

    def last_code(self, phone_number: str) -> str:
        for msg in reversed(self.outbox):
            if msg.phone_number == phone_number:
                return msg.code
        raise LookupError("no message was sent to this number")


def build_sms_sender(env: Mapping[str, str]) -> SmsSender:
    """Pick the sender for *env*. Production never gets the stub; a real adapter does not exist yet (PD-12)."""
    if env.get(APP_ENV_VAR, "").strip().lower() in _PRODUCTION_VALUES:
        raise SmsConfigError("no real SMS sender is available: the stub is refused when APP_ENV is production")
    return StubSmsSender()
