"""Request bodies of the material-usage API (API spec Core v1.26 section 6 DOM-06; WO-205).

``extra="forbid"``: ids, totals, the detail code and server-owned columns are never taken from a body, and a PATCH can
not change the item or its class (API spec: "자재 품목·유형은 수정 불가"). ``material_type`` is a plain text here: an
empty or non-text value is a 400, a text outside the four fixed values is judged by the service as 422 (ADR-0077).
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints, field_validator

from app.modules.material_usage.rules import MAX_NUMBER

Text20 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
Text50 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Text100 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Text200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
PositiveQty = Annotated[Decimal, Field(gt=0, lt=MAX_NUMBER, allow_inf_nan=False)]
ZeroOkQty = Annotated[Decimal, Field(ge=0, lt=MAX_NUMBER, allow_inf_nan=False)]
Price = Annotated[Decimal, Field(ge=0, lt=MAX_NUMBER, allow_inf_nan=False)]
PriceType = Literal["ACTUAL", "STANDARD"]


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FertilizerDetail(_Strict):
    """``fertilizer_detail`` columns (DDL 1): NPK ratio text, application method, amount per area."""

    npk_ratio: Text50 | None = None
    application_method: Text100 | None = None
    application_amount_per_area: ZeroOkQty | None = None

    @field_validator("application_amount_per_area", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)


class PesticideDetail(_Strict):
    """``pesticide_detail`` columns (DDL 1): target pest, active ingredient, pre-harvest interval, dilution ratio."""

    target_pest: Text100 | None = None
    active_ingredient: Text100 | None = None
    phi_days: Annotated[StrictInt, Field(ge=0, le=365)] | None = None
    dilution_ratio: Text50 | None = None


class MaterialCreate(_Strict):
    material_type: Annotated[str, StringConstraints(min_length=1, max_length=50)]
    material_name: Text200
    quantity: PositiveQty
    unit: Text20
    unit_price_type: PriceType
    unit_price_amount: Price | None = None
    fertilizer_detail: FertilizerDetail | None = None
    pesticide_detail: PesticideDetail | None = None

    @field_validator("quantity", "unit_price_amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)


class MaterialPatch(_Strict):
    """Omitted = unchanged. ``quantity``, ``unit`` and ``unit_price_type`` are required values of a usage, so an
    explicit null is a 400 (the service checks it: the model alone cannot tell omitted from null).
    ``unit_price_amount`` may be cleared with null. ``reason`` is mandatory (ADR-0054 pattern B). ``quantity`` 0 is
    the cancel correction."""

    quantity: ZeroOkQty | None = None
    unit: Text20 | None = None
    unit_price_type: PriceType | None = None
    unit_price_amount: Price | None = None
    reason: Reason
    expected_updated_at: datetime | None = None

    @field_validator("quantity", "unit_price_amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)
