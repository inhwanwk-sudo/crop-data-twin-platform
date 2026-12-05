"""Pure rules of the pest module (FR-PEST-01; ADR-0048, ADR-0056, ADR-0103, ADR-0150).

No database here. ``build_ai_context`` is the whitelist of what may leave the server in an AI advice request.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any

from app.core.errors import VALIDATION_FAILED, AppError, FieldError

SEVERITY_LEVELS = ("LOW", "MEDIUM", "HIGH")  # ADR-0056, DB CHECK
MAX_PHOTOS = 5  # ADR-0150: 5 live photos in total per log
MAX_PC_PHOTOS = 3  # ADR-0150: the PC channel takes at most 3
CHANNELS = ("MOBILE", "PC")
MAX_DESCRIPTION = 500
MAX_ACTION = 2000
MIN_YEAR, MAX_YEAR = 2000, 2100
MAX_AREA = Decimal(10) ** 9  # m2, exclusive
DEFAULT_LIMIT = 100
MAX_LIMIT = 500
PEST_CATEGORY_GROUP = "PEST_TYPE"

CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")  # DDL 20 shape, path-safe

# ADR-0103 section 1: the only items an AI advice request may carry, in this order. The growth stage is filled by the
# caller (WO-403, from the growth module); this module has no growth data, so it is None here.
AI_KEYS = ("crop_code", "growth_stage_code", "pest_code", "severity_level", "occurred_month", "damaged_area_m2")


def bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def missing(field: str, label: str) -> AppError:
    return bad(field, "required", f"{label}({field})은(는) 필수입니다")


def is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def parse_channel(raw: Any) -> str:
    if is_blank(raw):
        raise missing("channel", "채널")
    if not isinstance(raw, str) or raw not in CHANNELS:
        raise bad("channel", "invalid_choice", "채널(channel)은 MOBILE 또는 PC여야 합니다")
    return raw


def parse_description(raw: Any) -> str:
    if is_blank(raw):
        raise missing("description", "설명")
    if not isinstance(raw, str):
        raise bad("description", "invalid_type", "설명(description)은 글자여야 합니다")
    value = raw.strip()
    if len(value) > MAX_DESCRIPTION:
        raise bad("description", "too_long", f"설명은 {MAX_DESCRIPTION}자 이하여야 합니다")
    return value


def _month(value: Any) -> str | None:
    if isinstance(value, date):
        return f"{value.year:04d}-{value.month:02d}"
    return None


def _number(value: Any) -> float | int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return float(value)
    return value if isinstance(value, int | float) else None


def build_ai_context(facts: dict[str, Any]) -> dict[str, Any]:
    """The AI-request view of a pest log: exactly ``AI_KEYS`` and nothing else (ADR-0103; ADR-0158 section 3).

    ``facts`` may hold anything (a row, a joined record); every other key (field and cycle identifiers, coordinates,
    the action text, photos, user keys) is dropped by construction because values are copied one by one, never by
    serialising the record. A missing value is ``None`` so the key set never varies. The area is the plain number; the
    band that is actually sent is made by the AI module.
    """
    return {
        "crop_code": _text(facts.get("crop_code")),
        "growth_stage_code": _text(facts.get("growth_stage_code")),
        "pest_code": _text(facts.get("pest_code")),
        "severity_level": facts.get("severity_level") if facts.get("severity_level") in SEVERITY_LEVELS else None,
        "occurred_month": _month(facts.get("occurred_date")),
        "damaged_area_m2": _number(facts.get("damaged_area_m2")),
    }


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None
