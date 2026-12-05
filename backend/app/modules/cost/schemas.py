"""Request bodies of the cost API (API spec Core v1.26 section 9; WO-301).

``extra="forbid"``: server-owned columns (origin, source, allocation group, subsidy type) and anything VAT-like are
refused with a 400, never silently taken (FR-COST-05: the amount is the total paid, no tax split). A body has no
``crop_cycle_id`` on PATCH: the cycle of a row never moves. Amounts are exact decimals with at most two places (nothing
is rounded on the way in, so no rounding rule is introduced); bool and NaN are refused.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr, StringConstraints, field_validator

from app.modules.cost.rules import MAX_AMOUNT

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Amount = Annotated[Decimal, Field(gt=0, lt=MAX_AMOUNT, max_digits=16, decimal_places=2, allow_inf_nan=False)]


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


def _no_blank(v: Any) -> Any:
    if isinstance(v, str) and not v.strip():
        raise ValueError("must not be blank")
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CostCreate(_Strict):
    """``cost_detail_code_id`` and ``equipment_code_id`` are declared as text: a value that is not a UUID is a 400
    judged by the service (like the equipment module), a UUID of nothing fitting is a 422."""

    crop_cycle_id: StrictStr
    cost_category: StrictStr
    cost_detail_code_id: StrictStr
    amount: Amount
    incurred_date: date
    recognition_basis: StrictStr | None = None
    equipment_code_id: StrictStr | None = None

    @field_validator("crop_cycle_id", "cost_category", "cost_detail_code_id", mode="before")
    @classmethod
    def _text(cls, v: Any) -> Any:
        return _no_blank(v)

    @field_validator("amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)


class CostPatch(_Strict):
    """Omitted = unchanged; an explicit null never clears anything (the service answers 400). ``reason`` is
    mandatory (ADR-0054 pattern B). ``expected_updated_at`` is optional here: ``/cost-logs/{id}`` is not on the API
    spec 0.5.3 list, so the lock applies when the client sends the version it read."""

    cost_detail_code_id: StrictStr | None = None
    amount: Amount | None = None
    incurred_date: date | None = None
    reason: Reason
    expected_updated_at: datetime | None = None

    @field_validator("amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)


class CostCancel(_Strict):
    reason: Reason
    expected_updated_at: datetime | None = None
