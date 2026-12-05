"""Request bodies of the crop-cycle API (API spec Core v1.26 section 3, ADR-0042/0050/0156/0159).

``extra="forbid"`` everywhere: the id, the sequence, the status, the plot code and the account are server-owned or
immutable identity attributes, so naming them in a body is a 400 (FR-CYCLE-08).
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints, ValidationInfo, field_validator

Status = Literal["PLANNED", "IN_PROGRESS", "HARVESTED", "SETTLED", "CLOSED", "CANCELLED", "FAILED"]
CultivationType = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Area = Annotated[Decimal, Field(gt=0, lt=Decimal("1000000000"), allow_inf_nan=False)]
Qty = Annotated[Decimal, Field(gt=0, lt=Decimal("1000000000000"), allow_inf_nan=False)]  # kg, > 0
Money = Annotated[Decimal, Field(ge=0, lt=Decimal("1000000000000000"), allow_inf_nan=False)]  # KRW, >= 0

MIN_YEAR, MAX_YEAR = 2000, 2100


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


class CycleCreate(_Strict):
    field_id: uuid.UUID
    field_plot_id: uuid.UUID | None = None
    season_year: Annotated[StrictInt, Field(ge=MIN_YEAR, le=MAX_YEAR)]
    crop_id: uuid.UUID
    variety_id: uuid.UUID
    cultivation_type: CultivationType
    planned_start_date: date | None = None
    end_date: date | None = None
    cultivation_area_m2: Area | None = None
    target_harvest_qty: Qty | None = None
    target_revenue_amount: Money | None = None

    @field_validator("cultivation_area_m2", "target_harvest_qty", "target_revenue_amount", mode="before")
    @classmethod
    def _numbers(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("end_date")
    @classmethod
    def _ordered(cls, v: date | None, info: ValidationInfo) -> date | None:
        start = info.data.get("planned_start_date")
        if v is not None and start is not None and v < start:
            raise ValueError("end_date must not be before planned_start_date")
        return v


class CyclePatch(_Strict):
    """Targets only (API spec: ``target_harvest_qty``, ``target_revenue_amount``). Omitted = unchanged, explicit null
    clears a target ('목표 미설정')."""

    target_harvest_qty: Qty | None = None
    target_revenue_amount: Money | None = None
    reason: Annotated[str, StringConstraints(max_length=1000)] | None = None

    @field_validator("target_harvest_qty", "target_revenue_amount", mode="before")
    @classmethod
    def _numbers(cls, v: Any) -> Any:
        return _no_bool(v)


class TransitionBody(_Strict):
    new_status: Status
    reason: Reason
