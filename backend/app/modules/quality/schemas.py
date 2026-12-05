"""Request bodies of the quality-test API (API spec Extended v1.10 section 4; WO-405).

``extra="forbid"``: ``graded_by``, ``approved_by`` and the cancel columns are server-owned, and ``inspection_org`` /
``certificate_no`` (API spec 0.0.7 C) have no column in DDL 001~028 so they are refused instead of silently dropped
(RESULT-WO-405 design gap). PATCH is partial: an omitted field is unchanged, an explicit null clears an optional rate
and is a 400 for the required ``test_date`` / ``moisture_percent``. The grade fields are *declared* on PATCH only so the
service can answer 422 (grades change only through the change-request flow, ADR-0054 extension, WO-406).
"""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")  # DDL 20 shape, path-safe
MIN_YEAR, MAX_YEAR = 2000, 2100

CycleIdStr = Annotated[str, StringConstraints(pattern=CYCLE_ID_RE.pattern)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Rate = Annotated[Decimal, Field(ge=0, le=100, allow_inf_nan=False)]  # percent, closed range 0..100

GRADE_FIELDS = ("official_grade_detail_id", "buyer_grade_detail_id")
RATE_FIELDS = ("moisture_percent", "defect_rate", "marketable_rate", "whole_grain_rate")


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


def _text_date(v: Any) -> Any:
    if not isinstance(v, str) or len(v) != 10:  # pydantic would read an int as a unix timestamp
        raise ValueError("a date text YYYY-MM-DD is required")
    return v


def _check_year(v: date) -> date:
    if not MIN_YEAR <= v.year <= MAX_YEAR:
        raise ValueError(f"year must be {MIN_YEAR}..{MAX_YEAR}")
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator(*RATE_FIELDS, mode="before", check_fields=False)
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)


class QualityCreate(_Strict):
    harvest_log_id: uuid.UUID
    crop_cycle_id: CycleIdStr
    test_date: date
    moisture_percent: Rate
    official_grade_detail_id: uuid.UUID | None = None
    buyer_grade_detail_id: uuid.UUID | None = None
    defect_rate: Rate | None = None
    marketable_rate: Rate | None = None
    whole_grain_rate: Rate | None = None

    @field_validator("test_date", mode="before")
    @classmethod
    def _date_text(cls, v: Any) -> Any:
        return _text_date(v)

    @field_validator("test_date")
    @classmethod
    def _range(cls, v: date) -> date:
        return _check_year(v)


class QualityPatch(_Strict):
    reason: Reason
    test_date: date | None = None
    moisture_percent: Rate | None = None
    defect_rate: Rate | None = None
    marketable_rate: Rate | None = None
    whole_grain_rate: Rate | None = None
    expected_updated_at: datetime | None = None
    official_grade_detail_id: Any = None  # declared only to be refused with 422
    buyer_grade_detail_id: Any = None

    @field_validator("test_date", mode="before")
    @classmethod
    def _date_text(cls, v: Any) -> Any:
        return None if v is None else _text_date(v)

    @field_validator("test_date")
    @classmethod
    def _range(cls, v: date | None) -> date | None:
        return None if v is None else _check_year(v)


class CancelBody(_Strict):
    reason: Reason
