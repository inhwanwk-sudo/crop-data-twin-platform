"""Request bodies of the stock and safety-stock API (API spec Core v1.26 section 6 DOM-06; WO-206).

``extra="forbid"``: ids, the item key and server-owned columns are never taken from a body. ``material_type`` is plain
text here: empty or non-text is a 400, a text outside the four fixed values is judged by the service as 422 (ADR-0077).
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

MAX_NUMBER = Decimal("1000000000000")

Text20 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
Text200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
MaterialTypeText = Annotated[str, StringConstraints(min_length=1, max_length=50)]
CycleId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Qty = Annotated[Decimal, Field(gt=-MAX_NUMBER, lt=MAX_NUMBER, allow_inf_nan=False)]
NonNegative = Annotated[Decimal, Field(ge=0, lt=MAX_NUMBER, allow_inf_nan=False)]


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StockCreate(_Strict):
    farm_business_id: uuid.UUID
    material_type: MaterialTypeText
    material_name: Text200
    txn_type: Literal["PURCHASE", "INBOUND", "USAGE_DEDUCTION", "ADJUSTMENT", "DISPOSAL"]
    txn_qty: Qty
    unit: Text20
    unit_price_amount: NonNegative | None = None
    txn_date: date | None = None  # default: today (Asia/Seoul)
    reason: Reason | None = None  # mandatory for ADJUSTMENT (API spec section 0.0.x E)
    crop_cycle_id: CycleId | None = None  # PURCHASE only: the cycle the cash cost belongs to (ADR-0097 #3)

    @field_validator("txn_qty", "unit_price_amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)


class SafetyCreate(_Strict):
    farm_business_id: uuid.UUID
    material_type: MaterialTypeText
    material_name: Text200
    unit: Text20
    min_qty: NonNegative
    effective_start_date: date | None = None  # default: today (Asia/Seoul)

    @field_validator("min_qty", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)


class SafetyPatch(_Strict):
    """Only the minimum can change (the item key cannot); a new row replaces the open one (ADR-0054 pattern C)."""

    min_qty: NonNegative
    reason: Reason

    @field_validator("min_qty", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)
