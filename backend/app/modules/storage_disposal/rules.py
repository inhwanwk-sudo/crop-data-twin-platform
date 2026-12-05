"""Pure parsing and rules of the stock disposal module (FR-STORE-04; ADR-0056, ADR-0104, ADR-0106, ADR-0150).

No database here. Values arrive as JSON values or form text; every parser answers ``400 VALIDATION_FAILED`` with a
``field_errors`` entry of the field name. A disposal quantity is stored POSITIVE (the type gives the sign) and counts
against the stock only once ``approval_status`` is ``APPROVED`` (ADR-0056).
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from app.core.errors import VALIDATION_FAILED, AppError, FieldError

SEOUL = ZoneInfo("Asia/Seoul")
MIN_YEAR, MAX_YEAR = 2000, 2100
MAX_QTY = Decimal(10) ** 9  # kg, exclusive
MAX_REASON = 500
MAX_DESCRIPTION = 500
MAX_PHOTOS = 5  # ADR-0106: at least 1 at registration, at most 5 in total
MAX_PC_PHOTOS = 3  # ADR-0150: the PC channel takes at most 3
CHANNELS = ("MOBILE", "PC")
DEFAULT_CHANNEL = "MOBILE"

# the keys a request may carry (anything else is a 400; a money key of ``storage.MONEY_FIELDS`` sent by a FIELD_WORKER
# is a 403 first, ADR-0176 #2)
CREATE_FIELDS = frozenset({"txn_qty", "txn_date", "reason", "channel"})
APPROVE_FIELDS = frozenset({"comment", "expected_updated_at"})
REJECT_FIELDS = frozenset({"reason"})
PENDING_TYPE = "STORAGE_APPROVE"  # the ``type`` of the unified approval list (``approvals.sources.KNOWN_TYPES``)


def bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def missing(field: str, label: str) -> AppError:
    return bad(field, "required", f"{label}({field})은(는) 필수입니다")


def is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def fmt_qty(value: Decimal) -> str:
    """A quantity as plain text without trailing zeros (``0.5``, ``100``) for messages."""
    return format(value.normalize(), "f")


def parse_date(field: str, raw: Any) -> date:
    """``YYYY-MM-DD`` or an ISO date-time (the day it names in Korean time); anything else is a 400."""
    if isinstance(raw, datetime):
        raw = raw.isoformat()
    if isinstance(raw, date):
        value: date | None = raw
    elif isinstance(raw, str):
        text = raw.strip()
        value = None
        try:
            if len(text) == 10:
                value = date.fromisoformat(text)
            elif len(text) > 10:
                moment = datetime.fromisoformat(text)
                value = (moment.astimezone(SEOUL) if moment.tzinfo is not None else moment).date()
        except ValueError:
            value = None
    else:
        value = None
    if value is not None and MIN_YEAR <= value.year <= MAX_YEAR:
        return value
    raise bad(field, "invalid_date", f"{field} 은(는) YYYY-MM-DD 날짜여야 합니다({MIN_YEAR}~{MAX_YEAR}년)")


def parse_qty(field: str, raw: Any) -> Decimal:
    """A positive quantity: a JSON number or numeric text, finite, below ``MAX_QTY``. A boolean is not a number."""
    value: Decimal | None = None
    if isinstance(raw, bool):
        value = None
    elif isinstance(raw, int | float | Decimal):
        value = Decimal(str(raw))
    elif isinstance(raw, str):
        try:
            value = Decimal(raw.strip())
        except InvalidOperation:
            value = None
    if value is None or not value.is_finite():
        raise bad(field, "invalid_number", f"{field} 은(는) 숫자여야 합니다")
    if value <= 0:
        raise bad(field, "out_of_range", f"{field} 은(는) 0보다 큰 수여야 합니다")
    if value >= MAX_QTY:
        raise bad(field, "out_of_range", f"{field} 은(는) {MAX_QTY} 미만이어야 합니다")
    return value


def parse_text(field: str, raw: Any, maximum: int, label: str) -> str:
    """A text given on purpose: a string, not blank, at most ``maximum`` characters."""
    if not isinstance(raw, str) or not raw.strip():
        raise bad(field, "blank", f"{label}({field})은(는) 비워 둘 수 없습니다")
    value = raw.strip()
    if len(value) > maximum:
        raise bad(field, "too_long", f"{label}({field})은(는) {maximum}자 이하여야 합니다")
    return value


def parse_reason(raw: Any) -> str:
    if is_blank(raw):
        raise missing("reason", "사유")
    return parse_text("reason", raw, MAX_REASON, "사유")


def parse_description(raw: Any) -> str:
    if is_blank(raw):
        raise missing("description", "설명")
    return parse_text("description", raw, MAX_DESCRIPTION, "설명")


def parse_channel(raw: Any, *, required: bool) -> str:
    if is_blank(raw):
        if required:
            raise missing("channel", "채널")
        return DEFAULT_CHANNEL
    if not isinstance(raw, str) or raw not in CHANNELS:
        raise bad("channel", "invalid_choice", "채널(channel)은 MOBILE 또는 PC여야 합니다")
    return raw


def parse_expected_updated_at(raw: Any) -> datetime:
    if isinstance(raw, str):
        try:
            value = datetime.fromisoformat(raw.strip())
        except ValueError:
            value = None
        if value is not None and value.tzinfo is not None:
            return value
    raise bad(
        "expected_updated_at", "invalid_datetime", "expected_updated_at 은(는) 시간대가 있는 ISO 시각이어야 합니다"
    )


def parse_uuid_text(raw: Any) -> uuid.UUID | None:
    try:
        return raw if isinstance(raw, uuid.UUID) else uuid.UUID(str(raw))
    except ValueError:
        return None


def unknown_fields(given: Any, allowed: frozenset[str]) -> None:
    extra = sorted(str(k) for k in given if k not in allowed)
    if extra:
        raise AppError(
            VALIDATION_FAILED, "알 수 없는 필드가 있습니다",
            field_errors=[
                FieldError(k, "unknown_field", f"{k} 은(는) 이 요청에서 쓸 수 없는 필드입니다") for k in extra
            ],
        )
