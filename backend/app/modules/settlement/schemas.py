"""Request bodies of the settlement API (API spec Core v1.26 section 12; WO-306).

``extra="forbid"``: status, approver and the sale of a settlement are server-owned. ``settlement_amount`` is accepted
only because the earlier spec versions and the case examples still send it; it is never read (the server computes it,
TC-FR-SETTLE-01-08), but a non-numeric value is still a 400.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.settlement import rules

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Money = Annotated[Decimal, Field(ge=0, lt=rules.MAX_AMOUNT, allow_inf_nan=False)]
_AMOUNTS = ("commission_amount", "transport_cost_amount", "other_deduction_amount")


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SettlementCreate(_Strict):
    commission_amount: Money
    transport_cost_amount: Money
    other_deduction_amount: Money
    settlement_amount: Annotated[Decimal, Field(allow_inf_nan=False)] | None = None  # ignored (server computed)

    @field_validator(*_AMOUNTS, "settlement_amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator(*_AMOUNTS, mode="after")
    @classmethod
    def _scale(cls, v: Decimal) -> Decimal:
        if not rules.has_money_scale(v):
            raise ValueError("at most 2 decimal places")
        return v


class CancelBody(_Strict):
    reason: Reason
