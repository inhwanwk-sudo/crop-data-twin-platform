"""Request bodies of the cost-allocation API (API spec Core v1.26 sections 9 and E; WO-302).

``extra="forbid"``: server-owned columns (origin, group id, subsidy type, source) are refused with a 400, never silently
taken. ``allocation_basis`` is also read from ``basis`` (the wording of the case catalog). Amounts
are exact decimals with at most two places; bool and NaN are refused. The per-cycle amounts (``allocated_amounts``)
are optional: without them the server splits the total by the basis (API spec E asks for them; the case catalog
posts only the target list).
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    StrictStr,
    StringConstraints,
    field_validator,
)

from app.modules.cost_allocation.rules import BASES, MAX_AMOUNT

CATEGORIES = ("MATERIAL", "LABOR", "EQUIPMENT", "POST_HARVEST", "LOGISTICS", "ETC")
RECOGNITION_BASES = ("CASH", "MANAGEMENT")

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Amount = Annotated[Decimal, Field(gt=0, lt=MAX_AMOUNT, max_digits=16, decimal_places=2, allow_inf_nan=False)]
ShareAmount = Annotated[Decimal, Field(ge=0, lt=MAX_AMOUNT, max_digits=16, decimal_places=2, allow_inf_nan=False)]
BASIS_ALIASES = AliasChoices("allocation_basis", "basis")


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AllocatedAmount(_Strict):
    crop_cycle_id: StrictStr
    amount: ShareAmount

    @field_validator("amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)


def _check_targets(v: list[str] | None, minimum: int) -> list[str] | None:
    if v is None:
        return v
    if any(not t.strip() for t in v):
        raise ValueError("a target must not be blank")
    if len(set(v)) != len(v):
        raise ValueError("a target cycle is listed twice")
    if len(v) < minimum:
        raise ValueError(f"at least {minimum} target crop cycle(s) are required")
    return v


def _check_basis(v: str) -> str:
    if v not in BASES:
        raise ValueError(f"allocation_basis must be one of {', '.join(BASES)}")
    return v


class AllocationCreate(_Strict):
    cost_category: StrictStr
    cost_detail_code_id: StrictStr
    amount: Amount
    allocation_basis: StrictStr = Field(validation_alias=BASIS_ALIASES)
    target_crop_cycle_ids: list[StrictStr]
    incurred_date: date | None = None
    recognition_basis: StrictStr | None = None
    allocated_amounts: list[AllocatedAmount] | None = None

    @field_validator("cost_category")
    @classmethod
    def _category(cls, v: str) -> str:
        if v not in CATEGORIES:
            raise ValueError(f"cost_category must be one of {', '.join(CATEGORIES)}")
        return v

    @field_validator("cost_detail_code_id")
    @classmethod
    def _detail(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank")
        return v

    @field_validator("amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("allocation_basis")
    @classmethod
    def _basis(cls, v: str) -> str:
        return _check_basis(v)

    @field_validator("target_crop_cycle_ids")
    @classmethod
    def _targets(cls, v: list[str]) -> list[str]:
        return _check_targets(v, 2) or []

    @field_validator("recognition_basis")
    @classmethod
    def _recognition(cls, v: str | None) -> str | None:
        if v is not None and v not in RECOGNITION_BASES:
            raise ValueError("recognition_basis must be CASH or MANAGEMENT")
        return v


class AllocationUpdate(_Strict):
    """Re-allocation of a whole group. Omitted ``target_crop_cycle_ids`` = the current targets stay; the cost item, the
    date and the recognition basis of the group are not changeable here. ``reason`` and the version read are mandatory
    (ADR-0054, API spec 0.5.3)."""

    amount: Amount
    allocation_basis: StrictStr = Field(validation_alias=BASIS_ALIASES)
    target_crop_cycle_ids: list[StrictStr] | None = None
    allocated_amounts: list[AllocatedAmount] | None = None
    reason: Reason
    expected_updated_at: datetime

    @field_validator("amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("allocation_basis")
    @classmethod
    def _basis(cls, v: str) -> str:
        return _check_basis(v)

    @field_validator("target_crop_cycle_ids")
    @classmethod
    def _targets(cls, v: list[str] | None) -> list[str] | None:
        return _check_targets(v, 1)


class AllocationCancel(_Strict):
    reason: Reason
    expected_updated_at: datetime | None = None
