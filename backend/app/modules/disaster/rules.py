"""Pure parsing and limits of the disaster module (FR-DISASTER-01; ADR-0104, ADR-0150, ADR-0156 #7).

No database here. Values arrive as text (multipart form) or as JSON values (PATCH body); every parser takes either and
answers ``400 VALIDATION_FAILED`` with a ``field_errors`` entry of the field name.
"""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.errors import VALIDATION_FAILED, AppError, FieldError

MAX_PHOTOS = 5  # ADR-0104 #4: at least 1 at registration, at most 5 in total
MAX_PC_PHOTOS = 3  # ADR-0150: the PC channel takes at most 3
CHANNELS = ("MOBILE", "PC")
DEFAULT_CHANNEL = "MOBILE"  # DDL 14 default; the photo endpoint itself requires the channel
MAX_DESCRIPTION = 500
MIN_YEAR, MAX_YEAR = 2000, 2100
MAX_AREA = Decimal(10) ** 9  # m2, exclusive
MAX_AMOUNT = Decimal(10) ** 13  # KRW, exclusive
DEFAULT_LIMIT = 100
MAX_LIMIT = 500

CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")  # DDL 20 shape, path-safe

# Money fields of this module: removed from a FIELD_WORKER response, a 403 when a FIELD_WORKER sends them (ADR-0176
#2).
MONEY_FIELDS: frozenset[str] = frozenset(
    {"estimated_loss_amount", "total_estimated_loss_amount", "disaster_estimated_loss_amount"}
)

CREATE_FIELDS = frozenset({"crop_cycle_id", "field_id", "disaster_detail_id", "symptom_detail_id", "start_date",
                           "end_date", "damaged_area_m2", "estimated_loss_amount", "channel"})
PATCH_FIELDS = frozenset({"field_id", "disaster_detail_id", "symptom_detail_id", "start_date", "end_date",
                          "damaged_area_m2", "estimated_loss_amount"})
PATCH_CONTROL = frozenset({"reason", "expected_updated_at"})
NOT_NULL = frozenset({"field_id", "disaster_detail_id", "start_date", "damaged_area_m2"})  # an explicit null is a 400


def bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def missing(field: str, label: str) -> AppError:
    return bad(field, "required", f"{label}({field})은(는) 필수입니다")


def is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def parse_uuid(field: str, raw: Any) -> uuid.UUID:
    if isinstance(raw, str):
        try:
            return uuid.UUID(raw.strip())
        except ValueError:
            pass
    raise bad(field, "invalid_uuid", f"{field} 은(는) UUID 형식이어야 합니다")


def parse_cycle_id(field: str, raw: Any) -> str:
    if isinstance(raw, str) and CYCLE_ID_RE.match(raw.strip()):
        return raw.strip()
    raise bad(field, "invalid_value", f"{field} 형식이 올바르지 않습니다")


def parse_date(field: str, raw: Any) -> date:
    """A text ``YYYY-MM-DD`` (a JSON number or a datetime text is not a date here)."""
    if isinstance(raw, str) and len(raw.strip()) == 10:
        try:
            value = date.fromisoformat(raw.strip())
        except ValueError:
            value = None
        if value is not None and MIN_YEAR <= value.year <= MAX_YEAR:
            return value
    raise bad(field, "invalid_date", f"{field} 은(는) YYYY-MM-DD 날짜여야 합니다({MIN_YEAR}~{MAX_YEAR}년)")


def parse_decimal(field: str, raw: Any, *, maximum: Decimal) -> Decimal:
    """A number >= 0 and < ``maximum``. Text or a JSON number; a boolean is not a number."""
    value: Decimal | None = None
    if isinstance(raw, bool):
        value = None
    elif isinstance(raw, int | float):
        value = Decimal(str(raw))
    elif isinstance(raw, str):
        try:
            value = Decimal(raw.strip())
        except InvalidOperation:
            value = None
    if value is None or not value.is_finite():
        raise bad(field, "invalid_number", f"{field} 은(는) 숫자여야 합니다")
    if value < 0 or value >= maximum:
        raise bad(field, "out_of_range", f"{field} 은(는) 0 이상 {maximum} 미만이어야 합니다")
    return value


def parse_channel(raw: Any, *, required: bool) -> str:
    if is_blank(raw):
        if required:
            raise missing("channel", "채널")
        return DEFAULT_CHANNEL
    if not isinstance(raw, str) or raw not in CHANNELS:
        raise bad("channel", "invalid_choice", "채널(channel)은 MOBILE 또는 PC여야 합니다")
    return raw


def parse_description(raw: Any) -> str:
    if is_blank(raw):
        raise missing("description", "설명")
    assert isinstance(raw, str)
    value = raw.strip()
    if len(value) > MAX_DESCRIPTION:
        raise bad("description", "too_long", f"설명은 {MAX_DESCRIPTION}자 이하여야 합니다")
    return value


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


def parse_value(field: str, raw: Any) -> Any:
    """One body value of a log field (create form or PATCH body), already known to be non-null."""
    if field in ("disaster_detail_id", "symptom_detail_id", "field_id"):
        return parse_uuid(field, raw)
    if field in ("start_date", "end_date"):
        return parse_date(field, raw)
    if field == "damaged_area_m2":
        return parse_decimal(field, raw, maximum=MAX_AREA)
    if field == "estimated_loss_amount":
        return parse_decimal(field, raw, maximum=MAX_AMOUNT)
    raise ValueError(field)  # pragma: no cover - callers pass known names only


def unknown_fields(given: Any, allowed: frozenset[str]) -> None:
    extra = sorted(str(k) for k in given if k not in allowed)
    if extra:
        raise AppError(
            VALIDATION_FAILED, "알 수 없는 필드가 있습니다",
            field_errors=[
                FieldError(k, "unknown_field", f"{k} 은(는) 이 요청에서 쓸 수 없는 필드입니다") for k in extra
            ],
        )


def order_issue(start: date | None, end: date | None) -> bool:
    """True when the period is reversed (the end is before the start; the same day is a one-day disaster)."""
    return start is not None and end is not None and end < start
