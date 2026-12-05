"""Request bodies of the market-risk API (API spec Extended v1.10 section 8; WO-411).

``extra="forbid"``: the id, the author, the cancel columns, the record's own cycle/date (of an existing row) are
server-owned; naming them in a body is a 400. POST requires ``observed_date``, ``market_price``, ``price_source`` and
``price_source_id`` (ADR-0056: no market price without its source) plus ``crop_id`` unless a ``crop_cycle_id`` fixes the
crop. PATCH is a partial update (an omitted field is unchanged; an explicit null is a 400 for ``risk_level``,
``market_price`` and ``price_source_id`` and clears ``note`` / ``decision_action``); its ``reason`` is mandatory.
"""
from __future__ import annotations

import re
import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.market_risk.rules import MAX_AMOUNT

CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")  # DDL 20 shape, path-safe
MIN_YEAR, MAX_YEAR = 2000, 2100

CycleIdStr = Annotated[str, StringConstraints(pattern=CYCLE_ID_RE.pattern)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Price = Annotated[Decimal, Field(gt=0, lt=MAX_AMOUNT, allow_inf_nan=False)]  # a market price is positive
Amount = Annotated[Decimal, Field(ge=0, lt=MAX_AMOUNT, allow_inf_nan=False)]

RiskLevel = Literal["LOW", "MEDIUM", "HIGH"]
RiskType = Literal["PRICE_DROP", "PRICE_SURGE", "STORAGE_LOSS", "MARKET_SHORTAGE"]
DecisionAction = Literal["SELL_NOW", "HOLD_STORAGE", "PARTIAL_SALE", "REVIEW_CONTRACT"]


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


def _text_date(v: Any) -> Any:
    if not isinstance(v, str) or len(v) != 10:  # pydantic would read an int as a unix timestamp
        raise ValueError("a date text YYYY-MM-DD is required")
    return v


def _check_year(v: date) -> date:
    if not MIN_YEAR <= v.year <= MAX_YEAR:
        raise ValueError(f"year must be {MIN_YEAR}..{MAX_YEAR}")
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RiskCreate(_Strict):
    crop_cycle_id: CycleIdStr | None = None
    crop_id: uuid.UUID | None = None
    observed_date: date
    market_price: Price
    price_source: Text
    price_source_id: uuid.UUID
    internal_cost_per_kg: Amount | None = None
    target_price: Amount | None = None
    risk_type: RiskType | None = None
    risk_level: RiskLevel | None = None
    decision_action: DecisionAction | None = None
    note: Note | None = None

    @field_validator("market_price", "internal_cost_per_kg", "target_price", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("observed_date", mode="before")
    @classmethod
    def _date_text(cls, v: Any) -> Any:
        return _text_date(v)

    @field_validator("observed_date")
    @classmethod
    def _range(cls, v: date) -> date:
        return _check_year(v)


class RiskPatch(_Strict):
    risk_level: RiskLevel | None = None
    decision_action: DecisionAction | None = None
    note: Note | None = None
    market_price: Price | None = None
    price_source_id: uuid.UUID | None = None
    reason: Reason

    @field_validator("market_price", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)


class CancelBody(_Strict):
    reason: Reason
