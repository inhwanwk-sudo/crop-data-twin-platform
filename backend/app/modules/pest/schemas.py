"""Request bodies of the pest-log API (API spec Extended v1.10 section 2; WO-402).

``extra="forbid"``: ``ai_response_id`` (set by the AI module only), the cancel columns and the creator are server-owned;
``crop_cycle_id`` is not part of PATCH (a log never moves to another cycle). PATCH is partial: an omitted field is
unchanged, an explicit null clears an optional field and is a 400 for a required one (checked in the service).
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.pest import rules

CycleIdStr = Annotated[str, StringConstraints(pattern=rules.CYCLE_ID_RE.pattern)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Severity = Literal["LOW", "MEDIUM", "HIGH"]
Area = Annotated[Decimal, Field(ge=0, lt=rules.MAX_AREA, allow_inf_nan=False)]
Action = Annotated[str, StringConstraints(strip_whitespace=True, max_length=rules.MAX_ACTION)]


def _text_date(v: Any) -> Any:
    if not isinstance(v, str) or len(v) != 10:  # pydantic would read an int as a unix timestamp
        raise ValueError("a date text YYYY-MM-DD is required")
    return v


def _check_year(v: date) -> date:
    if not rules.MIN_YEAR <= v.year <= rules.MAX_YEAR:
        raise ValueError(f"year must be {rules.MIN_YEAR}..{rules.MAX_YEAR}")
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("damaged_area_m2", mode="before", check_fields=False)
    @classmethod
    def _number(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError("a number is required")
        return v

    @field_validator("occurred_date", mode="before", check_fields=False)
    @classmethod
    def _date_text(cls, v: Any) -> Any:
        return None if v is None else _text_date(v)

    @field_validator("occurred_date", check_fields=False)
    @classmethod
    def _range(cls, v: date | None) -> date | None:
        return None if v is None else _check_year(v)


class PestCreate(_Strict):
    crop_cycle_id: CycleIdStr
    pest_detail_id: uuid.UUID
    occurred_date: date
    severity_level: Severity
    damaged_area_m2: Area | None = None
    action_taken: Action | None = None
    field_id: uuid.UUID | None = None
    work_log_id: uuid.UUID | None = None


class PestPatch(_Strict):
    reason: Reason
    pest_detail_id: uuid.UUID | None = None
    occurred_date: date | None = None
    severity_level: Severity | None = None
    damaged_area_m2: Area | None = None
    action_taken: Action | None = None
    field_id: uuid.UUID | None = None
    work_log_id: uuid.UUID | None = None
    expected_updated_at: datetime | None = None


class CancelBody(_Strict):
    reason: Reason
