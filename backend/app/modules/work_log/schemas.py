"""Request bodies of the work-log API (API spec Core v1.26 section 5 DOM-05; WO-203).

``extra="forbid"``: the id, the author, the sync state and the cancel columns are server-owned (ADR-0018/0045); naming
them in a body is a 400. Required: crop cycle, work code, work date (the 1-minute mobile budget, ADR-0009).
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, field_validator

from app.modules.work_log.rules import MAX_EXTRA_DATA_CHARS, MAX_YEAR, MIN_YEAR

CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")  # DDL 20 shape, path-safe

CycleIdStr = Annotated[str, StringConstraints(pattern=CYCLE_ID_RE.pattern)]
Details = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
TempId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
Unit = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
Qty = Annotated[Decimal, Field(ge=0, lt=Decimal("1000000000000"), allow_inf_nan=False)]  # >= 0


class WorkLogCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crop_cycle_id: CycleIdStr
    work_code_id: uuid.UUID
    log_date: date
    work_plan_id: uuid.UUID | None = None
    is_exception_work: StrictBool = False
    complete_plan: StrictBool = False
    details: Details | None = None
    category: Category | None = None
    actual_qty: Qty | None = None
    actual_unit: Unit | None = None
    client_temp_id: TempId | None = None
    extra_data: dict[str, Any] | None = None

    @field_validator("actual_qty", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError("a number is required")
        return v

    @field_validator("log_date", mode="before")
    @classmethod
    def _text_date(cls, v: Any) -> Any:
        if not isinstance(v, str):  # pydantic would read an int as a unix timestamp
            raise ValueError("a date text YYYY-MM-DD is required")
        return v

    @field_validator("log_date")
    @classmethod
    def _range(cls, v: date) -> date:
        if not MIN_YEAR <= v.year <= MAX_YEAR:
            raise ValueError(f"year must be {MIN_YEAR}..{MAX_YEAR}")
        return v

    @field_validator("extra_data")
    @classmethod
    def _small(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        if v is not None and len(json.dumps(v, ensure_ascii=False, default=str)) > MAX_EXTRA_DATA_CHARS:
            raise ValueError(f"extra_data must be at most {MAX_EXTRA_DATA_CHARS} characters as JSON")
        return v
