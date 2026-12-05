"""Request bodies of the harvest API (API spec Core v1.26 section 11 DOM-09; WO-303).

``extra="forbid"``: the id, the author, the sync state, the crop cycle (of an existing row) and the cancel columns are
server-owned; naming them in a body is a 400. Required on create: crop cycle, harvest date, raw quantity (> 0,
FR-HARV-04) and moisture (the API table lists it without ``?``, TC-FR-HARV-01-02). PATCH is a partial update: an
omitted field is unchanged, an explicit null is a 400 for the required fields and clears an optional stage quantity
(the service checks this with ``model_fields_set``). The reason of a correction and of a cancellation is mandatory.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.harvest.rules import MAX_QTY, MAX_YEAR, MIN_YEAR

CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")  # DDL 20 shape, path-safe

CycleIdStr = Annotated[str, StringConstraints(pattern=CYCLE_ID_RE.pattern)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
# a reference to an uploaded weighing slip: an https URL or a relative storage key (no scheme, no parent step)
SlipRef = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
_SLIP_RE = re.compile(r"^(https://[^\s]+|[A-Za-z0-9][A-Za-z0-9_./\-]*)$")

Qty = Annotated[Decimal, Field(ge=0, lt=MAX_QTY, allow_inf_nan=False)]  # stages: >= 0
RawQty = Annotated[Decimal, Field(gt=0, lt=MAX_QTY, allow_inf_nan=False)]  # FR-HARV-04: > 0
Moisture = Annotated[Decimal, Field(ge=0, le=100, allow_inf_nan=False)]  # percent, closed range 0..100


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


def _text_date(v: Any) -> Any:
    if not isinstance(v, str):  # pydantic would read an int as a unix timestamp
        raise ValueError("a date text YYYY-MM-DD is required")
    if len(v) != 10:
        raise ValueError("a date text YYYY-MM-DD is required")
    return v


def _check_slip(v: str | None) -> str | None:
    if v is None:
        return None
    if ".." in v or not _SLIP_RE.match(v):
        raise ValueError("weighing_slip_photo_url must be an https URL or a relative storage key")
    return v


def _check_year(v: date) -> date:
    if not MIN_YEAR <= v.year <= MAX_YEAR:
        raise ValueError(f"year must be {MIN_YEAR}..{MAX_YEAR}")
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HarvestCreate(_Strict):
    crop_cycle_id: CycleIdStr
    harvest_date: date
    raw_harvest_qty: RawQty
    moisture_percent: Moisture
    dried_qty: Qty | None = None
    processed_qty: Qty | None = None
    marketable_qty: Qty | None = None
    non_marketable_qty: Qty | None = None
    weighing_slip_photo_url: SlipRef | None = None

    @field_validator("raw_harvest_qty", "moisture_percent", "dried_qty", "processed_qty", "marketable_qty",
                     "non_marketable_qty", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("harvest_date", mode="before")
    @classmethod
    def _date_text(cls, v: Any) -> Any:
        return _text_date(v)

    @field_validator("harvest_date")
    @classmethod
    def _range(cls, v: date) -> date:
        return _check_year(v)

    @field_validator("weighing_slip_photo_url")
    @classmethod
    def _slip(cls, v: str | None) -> str | None:
        return _check_slip(v)


class HarvestPatch(_Strict):
    harvest_date: date | None = None
    raw_harvest_qty: RawQty | None = None
    moisture_percent: Moisture | None = None
    dried_qty: Qty | None = None
    processed_qty: Qty | None = None
    marketable_qty: Qty | None = None
    non_marketable_qty: Qty | None = None
    weighing_slip_photo_url: SlipRef | None = None
    reason: Reason

    @field_validator("raw_harvest_qty", "moisture_percent", "dried_qty", "processed_qty", "marketable_qty",
                     "non_marketable_qty", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("harvest_date", mode="before")
    @classmethod
    def _date_text(cls, v: Any) -> Any:
        return None if v is None else _text_date(v)

    @field_validator("harvest_date")
    @classmethod
    def _range(cls, v: date | None) -> date | None:
        return None if v is None else _check_year(v)

    @field_validator("weighing_slip_photo_url")
    @classmethod
    def _slip(cls, v: str | None) -> str | None:
        return _check_slip(v)


class CancelBody(_Strict):
    reason: Reason
