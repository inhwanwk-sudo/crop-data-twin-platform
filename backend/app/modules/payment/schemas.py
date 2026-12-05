"""Request bodies of the payment API (API spec Core v1.26 section 12; WO-307).

``extra="forbid"``: settlement, cancel columns and audit fields are server-owned. ``paid_at`` takes ``YYYY-MM-DD`` or an
ISO datetime (the KST date is kept; ``payment_log.paid_at`` is a DATE). PATCH is a partial update (omitted = unchanged;
an explicit null of a column is a 400, checked in the service with ``model_fields_set``); the lock value is
``expected_updated_at`` (the case text calls it ``updated_at``; both names are accepted).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from app.modules.payment import rules

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Method = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Money = Annotated[Decimal, Field(gt=0, lt=rules.MAX_AMOUNT, allow_inf_nan=False)]
_KST = timezone(timedelta(hours=9))


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


def _to_date(v: Any) -> Any:
    if isinstance(v, datetime):
        d = (v.astimezone(_KST) if v.tzinfo else v).date()
    elif isinstance(v, date):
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
    if not rules.MIN_YEAR <= d.year <= rules.MAX_YEAR:
        raise ValueError(f"year must be {rules.MIN_YEAR}..{rules.MAX_YEAR}")
    return d


def _scale(v: Decimal | None) -> Decimal | None:
    if v is not None and not rules.has_money_scale(v):
        raise ValueError("at most 2 decimal places")
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PaymentCreate(_Strict):
    paid_amount: Money
    paid_at: date
    payment_method: Method
    reason: Reason | None = None  # optional here (the spec has none for the record); stored in the audit row

    @field_validator("paid_amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("paid_amount", mode="after")
    @classmethod
    def _cents(cls, v: Decimal) -> Decimal | None:
        return _scale(v)

    @field_validator("paid_at", mode="before")
    @classmethod
    def _day(cls, v: Any) -> Any:
        return _to_date(v)


class PaymentPatch(_Strict):
    expected_updated_at: datetime | None = None
    updated_at: datetime | None = None
    reason: Reason
    paid_amount: Money | None = None
    paid_at: date | None = None
    payment_method: Method | None = None

    @field_validator("paid_amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)

    @field_validator("paid_amount", mode="after")
    @classmethod
    def _cents(cls, v: Decimal | None) -> Decimal | None:
        return _scale(v)

    @field_validator("paid_at", mode="before")
    @classmethod
    def _day(cls, v: Any) -> Any:
        return None if v is None else _to_date(v)

    @model_validator(mode="after")
    def _one_lock_value(self) -> PaymentPatch:
        if self.expected_updated_at is not None and self.updated_at is not None \
                and self.expected_updated_at != self.updated_at:
            raise ValueError("expected_updated_at and updated_at differ")
        return self

    @property
    def lock_value(self) -> datetime | None:
        return self.expected_updated_at if self.expected_updated_at is not None else self.updated_at


class CancelBody(_Strict):
    reason: Reason
