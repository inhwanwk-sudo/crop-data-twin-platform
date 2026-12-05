"""Standard error model (API spec Core v1.26 section 0.5.2, ADR-0058).

Body of every 4xx/5xx: ``{"error_code", "message", "field_errors": [{"field","code","message"}], "correlation_id"}``.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

VALIDATION_FAILED = "VALIDATION_FAILED"
PERMISSION_DENIED = "PERMISSION_DENIED"
NOT_FOUND = "NOT_FOUND"
CLOSED_PERIOD = "CLOSED_PERIOD"
INVALID_STATE_TRANSITION = "INVALID_STATE_TRANSITION"
CONCURRENT_UPDATE = "CONCURRENT_UPDATE"
IDEMPOTENCY_CONFLICT = "IDEMPOTENCY_CONFLICT"
INVALID_QUERY = "INVALID_QUERY"

# Codes and statuses listed in the approved spec (0.5.2). Nothing else may be added without a decision.
SPEC_ERROR_STATUS: dict[str, int] = {
    VALIDATION_FAILED: 400,
    PERMISSION_DENIED: 403,
    NOT_FOUND: 404,
    CLOSED_PERIOD: 409,
    INVALID_STATE_TRANSITION: 409,
    CONCURRENT_UPDATE: 409,
    IDEMPOTENCY_CONFLICT: 409,
    INVALID_QUERY: 400,
}

# Authentication codes: ADR-0081 (AUTH_INVALID, ACCOUNT_LOCKED, RATE_LIMITED, REFRESH_REUSED) and ADR-0160
# (AUTH_REQUIRED, TOKEN_EXPIRED), API spec Core v1.26 sections 0.5.2 and 14. Registered in WO-003 as a separate
# table so the frozen 8-code table above stays unchanged.
AUTH_INVALID = "AUTH_INVALID"
AUTH_REQUIRED = "AUTH_REQUIRED"
TOKEN_EXPIRED = "TOKEN_EXPIRED"
REFRESH_REUSED = "REFRESH_REUSED"
ACCOUNT_LOCKED = "ACCOUNT_LOCKED"
RATE_LIMITED = "RATE_LIMITED"
AUTH_ERROR_STATUS: dict[str, int] = {
    AUTH_INVALID: 401,
    AUTH_REQUIRED: 401,
    TOKEN_EXPIRED: 401,
    REFRESH_REUSED: 401,
    ACCOUNT_LOCKED: 423,
    RATE_LIMITED: 429,
}

# ADR-0165 (WO-103b): duplicate/conflict (409), unprocessable business rule (422), forced password change (403).
# A separate table keeps the frozen 8-code spec table unchanged.
CONFLICT = "CONFLICT"
UNPROCESSABLE = "UNPROCESSABLE"
PASSWORD_CHANGE_REQUIRED = "PASSWORD_CHANGE_REQUIRED"
ACCOUNT_ERROR_STATUS: dict[str, int] = {CONFLICT: 409, UNPROCESSABLE: 422, PASSWORD_CHANGE_REQUIRED: 403}

# PROVISIONAL (not in spec 0.5.2; reported as a design gap in RESULT-WO-002): the spec says every 5xx
# and every other 4xx uses the standard body but names no code for them.
INTERNAL_ERROR = "INTERNAL_ERROR"  # unhandled exception, 500
HTTP_ERROR = "HTTP_ERROR"  # any other framework HTTP error (e.g. 405), status preserved
PROVISIONAL_ERROR_STATUS: dict[str, int] = {INTERNAL_ERROR: 500}

_ALL = {**SPEC_ERROR_STATUS, **AUTH_ERROR_STATUS, **ACCOUNT_ERROR_STATUS, **PROVISIONAL_ERROR_STATUS}


def status_for(code: str) -> int:
    return _ALL[code]


@dataclass(frozen=True)
class FieldError:
    field: str
    code: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"field": self.field, "code": self.code, "message": self.message}


class AppError(Exception):
    """Raise from any handler/service; rendered as the standard error body."""

    def __init__(
        self,
        error_code: str,
        message: str,
        *,
        field_errors: list[FieldError] | None = None,
        status_code: int | None = None,
    ) -> None:
        if error_code not in _ALL and error_code != HTTP_ERROR:
            raise ValueError(f"unregistered error code: {error_code}")
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.field_errors = field_errors or []
        self.status_code = status_code if status_code is not None else _ALL.get(error_code, 500)


def error_body(
    error_code: str, message: str, correlation_id: str, field_errors: list[FieldError] | None = None
) -> dict[str, Any]:
    return {
        "error_code": error_code,
        "message": message,
        "field_errors": [fe.as_dict() for fe in (field_errors or [])],
        "correlation_id": correlation_id,
    }
