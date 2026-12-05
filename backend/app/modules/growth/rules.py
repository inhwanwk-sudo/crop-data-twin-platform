"""Pure rules of the growth module (FR-GROW-01..04; ADR-0056, ADR-0078, ADR-0150).

No database here. ``STAGE_REQUIRED`` is the ONE place of the stage table of ADR-0078. It is a PROVISIONAL standard
(proposal adopted before the official survey manual was checked, ADR-0078 section 4): when ADR-0078 is
revised, only this
constant (and ``RIPENING_STATUSES``) changes. Every parser takes a form text or a JSON value and answers
``400 VALIDATION_FAILED`` with a ``field_errors`` entry of the field name; the stage table and the ranges are reported
as ``Issue`` objects that the service turns into ``422`` (codes ``REQUIRED_BY_STAGE`` / ``OUT_OF_RANGE``).
"""
from __future__ import annotations

import json
import re
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.errors import VALIDATION_FAILED, AppError, FieldError

MAX_PHOTOS = 5  # ADR-0150: at most 5 per observation in total
MAX_PC_PHOTOS = 3  # ADR-0150: the PC channel takes at most 3
CHANNELS = ("MOBILE", "PC")
MAX_DESCRIPTION = 500
MAX_LEAF_COLOR = 100
MAX_EXTRA_BYTES = 4000
MIN_YEAR, MAX_YEAR = 2000, 2100
MAX_MEASURE = Decimal(10) ** 6  # exclusive upper bound of a height / count
DEFAULT_LIMIT = 100
MAX_LIMIT = 500

CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")  # DDL 20 shape, path-safe

MEASUREMENT_FIELDS = ("plant_height_cm", "tiller_count", "leaf_color", "heading_date", "heading_rate_pct",
                      "ripening_status", "lodging_yn")
NUMERIC_FIELDS = ("plant_height_cm", "tiller_count", "heading_rate_pct")

# ADR-0078 section 1 (provisional). Key = ``code_detail.detail_code`` of the GROWTH_STAGE list (DDL 18 seed).
STAGE_REQUIRED: dict[str, tuple[str, ...]] = {
    "RICE-STAGE-TILLERING": ("tiller_count",),
    "RICE-STAGE-PANICLE": ("plant_height_cm", "leaf_color"),
    "RICE-STAGE-HEADING": ("heading_date", "heading_rate_pct"),
    "RICE-STAGE-RIPENING": ("ripening_status", "lodging_yn"),
}
RIPENING_STATUSES = ("MILKY", "DOUGH", "RIPE")  # ADR-0078 section 2 (proposed values)
# lifecycle order of the seeded stages (display order only; it does not decide which stage needs what)
STAGE_ORDER = ("RICE-STAGE-PLAN", "RICE-STAGE-SEED", "RICE-STAGE-FIELD", "RICE-STAGE-TRANSPLANT", "RICE-STAGE-ROOTING",
               "RICE-STAGE-TILLERING", "RICE-STAGE-PANICLE", "RICE-STAGE-HEADING", "RICE-STAGE-RIPENING",
               "RICE-STAGE-HARVEST")

CREATE_FIELDS = frozenset({"crop_cycle_id", "work_log_id", "growth_stage_detail_id", "observed_date", "extra_data",
                           *MEASUREMENT_FIELDS})
PATCH_FIELDS = frozenset({"growth_stage_detail_id", "observed_date", "extra_data", *MEASUREMENT_FIELDS})
PATCH_CONTROL = frozenset({"reason", "expected_updated_at"})
NOT_NULL = frozenset({"growth_stage_detail_id", "observed_date"})  # an explicit null is a 400


@dataclass(frozen=True)
class Issue:
    """A business-rule violation of the values (422): field, code, message."""

    field: str
    code: str
    message: str


def bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def missing(field: str, label: str) -> AppError:
    return bad(field, "required", f"{label}({field})은(는) 필수입니다")


def is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def required_fields(stage_code: str | None) -> tuple[str, ...]:
    return STAGE_REQUIRED.get(stage_code or "", ())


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


def parse_decimal(field: str, raw: Any) -> Decimal:
    """A finite number (text or JSON number; a boolean is not a number). The range is a separate 422 rule."""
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
    return value


def parse_extra_data(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise bad("extra_data", "invalid_type", "extra_data 는 객체여야 합니다")
    if len(json.dumps(raw, ensure_ascii=False)) > MAX_EXTRA_BYTES:
        raise bad("extra_data", "too_long", f"extra_data 는 {MAX_EXTRA_BYTES}자 이하여야 합니다")
    method = raw.get("measure_method")
    if method is not None and not (isinstance(method, str) and len(method) <= 200):
        raise bad("extra_data", "invalid_measure_method", "measure_method 는 200자 이하의 글자여야 합니다")
    return raw


def parse_value(field: str, raw: Any) -> Any:
    """One non-null body value of a growth field (already known to be present). A blank ``leaf_color`` is ``None``."""
    if field in ("growth_stage_detail_id", "work_log_id"):
        return parse_uuid(field, raw)
    if field in ("observed_date", "heading_date"):
        return parse_date(field, raw)
    if field in NUMERIC_FIELDS:
        return parse_decimal(field, raw)
    if field == "leaf_color":
        if not isinstance(raw, str):
            raise bad(field, "invalid_type", "엽색(leaf_color)은 글자여야 합니다")
        value = raw.strip()
        if len(value) > MAX_LEAF_COLOR:
            raise bad(field, "too_long", f"엽색은 {MAX_LEAF_COLOR}자 이하여야 합니다")
        return value or None
    if field == "ripening_status":
        if not isinstance(raw, str) or raw not in RIPENING_STATUSES:
            allowed = ", ".join(RIPENING_STATUSES)
            raise bad(field, "invalid_choice", f"등숙상태(ripening_status)는 {allowed} 중 하나여야 합니다")
        return raw
    if field == "lodging_yn":
        if not isinstance(raw, bool):
            raise bad(field, "invalid_type", "도복여부(lodging_yn)는 true/false 여야 합니다")
        return raw
    if field == "extra_data":
        return parse_extra_data(raw)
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


def parse_channel(raw: Any) -> str:
    if is_blank(raw):
        raise missing("channel", "채널")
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


def parse_expected_updated_at(raw: Any) -> Any:
    from datetime import datetime

    if isinstance(raw, str):
        try:
            value = datetime.fromisoformat(raw.strip())
        except ValueError:
            value = None
        if value is not None and value.tzinfo is not None:
            return value
    raise bad("expected_updated_at", "invalid_datetime",
              "expected_updated_at 은(는) 시간대가 있는 ISO 시각이어야 합니다")


# ---- ADR-0056 / ADR-0078 rules over parsed values ---------------------------------------------------------------

def _present(value: Any) -> bool:
    return value is not None and not (isinstance(value, str) and not value.strip())


def has_measurement(values: Mapping[str, Any]) -> bool:
    """ADR-0056: at least one measured value. Zero and ``False`` count; null and blank text do not; ``extra_data``
    (the measuring method) is no measurement."""
    return any(_present(values.get(f)) for f in MEASUREMENT_FIELDS)


def measurement_error() -> AppError:
    msg = "측정값(초장·분얼수·엽색·출수일·출수율·등숙상태·도복여부)을 1개 이상 입력해야 합니다"
    return AppError(VALIDATION_FAILED, msg,
                    field_errors=[FieldError(f, "AT_LEAST_ONE_REQUIRED", msg) for f in MEASUREMENT_FIELDS])


def heading_rate_issue(value: Decimal | None) -> Issue | None:
    """ADR-0078: the heading rate is 0..100 (closed)."""
    if value is not None and (value < 0 or value > 100):
        return Issue("heading_rate_pct", "OUT_OF_RANGE", "출수율은 0~100 범위여야 합니다")
    return None


def range_issues(values: Mapping[str, Any]) -> list[Issue]:
    out: list[Issue] = []
    for f in ("plant_height_cm", "tiller_count"):
        v = values.get(f)
        if v is not None and (v < 0 or v >= MAX_MEASURE):
            out.append(Issue(f, "OUT_OF_RANGE", f"{f} 은(는) 0 이상 {MAX_MEASURE} 미만이어야 합니다"))
    rate = heading_rate_issue(values.get("heading_rate_pct"))
    if rate is not None:
        out.append(rate)
    return out


def stage_issues(stage_code: str | None, values: Mapping[str, Any]) -> list[Issue]:
    """ADR-0078 section 1: the items the stage requires and the observation lacks."""
    return [
        Issue(f, "REQUIRED_BY_STAGE", f"이 생육단계에서는 {f} 이(가) 필수입니다")
        for f in required_fields(stage_code) if not _present(values.get(f))
    ]
