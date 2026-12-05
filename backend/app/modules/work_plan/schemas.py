"""Request bodies of the work-plan API (API spec Core v1.26 section 4 DOM-04; WO-202).

``extra="forbid"`` everywhere: the id, the status and the cycle of an existing plan are server-owned (a plan never
moves to another cycle), the assignee changes only through ``/reassign`` (ADR-0051). Naming them in a body is a 400.
"""
from __future__ import annotations

import re
import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.work_plan.rules import MAX_YEAR, MIN_YEAR

CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")  # DDL 20 shape, path-safe

CycleIdStr = Annotated[str, StringConstraints(pattern=CYCLE_ID_RE.pattern)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Unit = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
Qty = Annotated[Decimal, Field(gt=0, lt=Decimal("1000000000000"), allow_inf_nan=False)]  # > 0
Money = Annotated[Decimal, Field(ge=0, lt=Decimal("1000000000000000"), allow_inf_nan=False)]  # KRW, >= 0


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


def _date_text(v: Any) -> Any:
    if not isinstance(v, str):  # pydantic would read an int as a unix timestamp
        raise ValueError("a date text YYYY-MM-DD is required")
    return v


def _year_range(v: date) -> date:
    if not MIN_YEAR <= v.year <= MAX_YEAR:
        raise ValueError(f"year must be {MIN_YEAR}..{MAX_YEAR}")
    return v


class PlanCreate(_Strict):
    crop_cycle_id: CycleIdStr
    work_code_id: uuid.UUID
    planned_date: date
    target_quantity: Qty
    target_unit: Unit | None = None
    expected_cost_amount: Money | None = None
    assignee_id: uuid.UUID | None = None

    @field_validator("target_quantity", "expected_cost_amount", mode="before")
    @classmethod
    def _numbers(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("planned_date", mode="before")
    @classmethod
    def _text_date(cls, v: Any) -> Any:
        return _date_text(v)

    @field_validator("planned_date")
    @classmethod
    def _range(cls, v: date) -> date:
        return _year_range(v)


class PlanPatch(_Strict):
    """Omitted = unchanged. ``planned_date`` and ``target_quantity`` are required values of a plan, so an explicit null
    is a 400 (the service checks it: the model alone cannot tell omitted from null). ``expected_cost_amount`` and
    ``target_unit`` may be cleared with null. ``reason`` is required by the service
    (ADR-0182 decision 1; 400 VALIDATION_FAILED when missing)."""

    planned_date: date | None = None
    target_quantity: Qty | None = None
    target_unit: Unit | None = None
    expected_cost_amount: Money | None = None
    reason: Reason | None = None

    @field_validator("target_quantity", "expected_cost_amount", mode="before")
    @classmethod
    def _numbers(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("planned_date", mode="before")
    @classmethod
    def _text_date(cls, v: Any) -> Any:
        return v if v is None else _date_text(v)

    @field_validator("planned_date")
    @classmethod
    def _range(cls, v: date | None) -> date | None:
        return v if v is None else _year_range(v)


class CancelBody(_Strict):
    reason: Reason


class ReassignBody(_Strict):
    new_assignee_id: uuid.UUID
    reason: Reason
