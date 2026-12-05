"""Request body of the subsidy API (API spec Core v1.26 section 9; WO-302).

``extra="forbid"``: server-owned columns (origin, group, basis, source) are refused with a 400. The spec body lists only
type, name and amount; ``crop_cycle_id`` is required because ``cost_log.crop_cycle_id`` is NOT NULL, and the incurred
date and the cost item an operating offset reduces are optional (RESULT-WO-302 design gaps). The name is free text
(ADR-0037), at most 200 characters.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr, StringConstraints, field_validator

from app.modules.subsidy.rules import NAME_MAX, TYPES

MAX_AMOUNT = Decimal("1000000000000")
CATEGORIES = ("MATERIAL", "LABOR", "EQUIPMENT", "POST_HARVEST", "LOGISTICS", "ETC")

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX)]
Amount = Annotated[Decimal, Field(gt=0, lt=MAX_AMOUNT, max_digits=16, decimal_places=2, allow_inf_nan=False)]


class SubsidyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crop_cycle_id: StrictStr
    subsidy_type_code: StrictStr
    subsidy_name: Name
    amount: Amount
    incurred_date: date | None = None
    cost_category: StrictStr | None = None
    cost_detail_code_id: StrictStr | None = None

    @field_validator("crop_cycle_id")
    @classmethod
    def _cycle(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank")
        return v

    @field_validator("subsidy_type_code")
    @classmethod
    def _type(cls, v: str) -> str:
        if v not in TYPES:
            raise ValueError(f"subsidy_type_code must be one of {', '.join(TYPES)}")
        return v

    @field_validator("amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError("a number is required")
        return v

    @field_validator("cost_category")
    @classmethod
    def _category(cls, v: str | None) -> str | None:
        if v is not None and v not in CATEGORIES:
            raise ValueError(f"cost_category must be one of {', '.join(CATEGORIES)}")
        return v
