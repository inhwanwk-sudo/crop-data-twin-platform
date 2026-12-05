"""Request bodies of the sales API (API spec Core v1.26 section 11; WO-304).

``extra="forbid"``: status, amount, approver, author and cycle of an existing row are server-owned. PATCH is a partial
update (omitted = unchanged; an explicit null of a required field is a 400, checked in the service with
``model_fields_set``). ``sold_at`` takes ``YYYY-MM-DD`` or an ISO datetime (the KST date is kept).
"""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.sales.rules import MAX_QTY, MAX_YEAR, MIN_YEAR

CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")
CycleIdStr = Annotated[str, StringConstraints(pattern=CYCLE_ID_RE.pattern)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
ChannelName = Annotated[str, StringConstraints(max_length=100)]
Qty = Annotated[Decimal, Field(gt=0, lt=MAX_QTY, allow_inf_nan=False)]
Money = Annotated[Decimal, Field(ge=0, lt=MAX_QTY, allow_inf_nan=False)]
_KST = timezone(timedelta(hours=9))


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


def _to_date(v: Any) -> Any:
    if isinstance(v, date) and not isinstance(v, datetime):
        d = v
    elif isinstance(v, str):
        try:
            if len(v) == 10:
                d = date.fromisoformat(v)
            else:
                dt = datetime.fromisoformat(v)
                d = (dt.astimezone(_KST) if dt.tzinfo else dt).date()
        except ValueError:
            raise ValueError("a date YYYY-MM-DD or an ISO datetime is required") from None
    else:
        raise ValueError("a date YYYY-MM-DD or an ISO datetime is required")
    if not MIN_YEAR <= d.year <= MAX_YEAR:
        raise ValueError(f"year must be {MIN_YEAR}..{MAX_YEAR}")
    return d


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AllocationIn(_Strict):
    """One lot allocation of a sale (API spec Extended section 6, FR-SALE-03; handled by ``sales_lot``)."""

    storage_lot_id: uuid.UUID
    allocated_qty: Qty

    @field_validator("allocated_qty", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)


Allocations = Annotated[list[AllocationIn], Field(max_length=200)]


class SalesLogCreate(_Strict):
    crop_cycle_id: CycleIdStr
    sales_order_id: Annotated[str, StringConstraints(pattern=r"^[0-9a-fA-F-]{36}$")] | None = None
    sold_qty: Qty
    unit_price_amount: Money
    buyer_name: Name
    sales_channel: str
    sales_channel_name: ChannelName | None = None
    sold_at: date
    quality_grade_detail_id: uuid.UUID | None = None  # ADR-0055: grade-based unit price, optional in every mode
    allocations: Allocations | None = None  # FR-SALE-03 lot mode (a cycle with a live lot needs it)

    @field_validator("sold_qty", "unit_price_amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("sold_at", mode="before")
    @classmethod
    def _day(cls, v: Any) -> Any:
        return _to_date(v)


class SalesLogPatch(_Strict):
    expected_updated_at: datetime
    reason: Reason
    sold_qty: Qty | None = None
    unit_price_amount: Money | None = None
    buyer_name: Name | None = None
    sales_channel: str | None = None
    sales_channel_name: ChannelName | None = None
    sold_at: date | None = None
    allocations: Allocations | None = None  # FR-SALE-03: the target allocations of a lot-mode sale (omitted = keep)

    @field_validator("sold_qty", "unit_price_amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("sold_at", mode="before")
    @classmethod
    def _day(cls, v: Any) -> Any:
        return None if v is None else _to_date(v)


class CancelBody(_Strict):
    reason: Reason


class SalesOrderCreate(_Strict):
    crop_cycle_id: CycleIdStr
    buyer_name: Name
    ordered_qty: Qty
    order_price_amount: Money
    order_date: date | None = None

    @field_validator("ordered_qty", "order_price_amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("order_date", mode="before")
    @classmethod
    def _day(cls, v: Any) -> Any:
        return None if v is None else _to_date(v)
