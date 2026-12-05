"""Request bodies of the labor API (API spec Core v1.26 section 7 DOM-07; WO-207).

``extra="forbid"``: ids, cash / management figures, cancel columns and the effective end date of a new rate are never
taken from a body. ``labor_type`` and ``pay_basis`` are closed value lists; ``paid_yn`` must be a real boolean.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StrictBool, StringConstraints

from app.modules.labor.rules import MAX_NUMBER

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
PositiveNumber = Annotated[Decimal, Field(gt=0, lt=MAX_NUMBER, allow_inf_nan=False)]
ZeroOkNumber = Annotated[Decimal, Field(ge=0, lt=MAX_NUMBER, allow_inf_nan=False)]
LaborType = Literal["SELF", "FAMILY", "HIRED", "CONTRACTED"]
PayBasis = Literal["DAY", "JOB"]
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


def _iso_date(v: Any) -> Any:
    """Only a ``YYYY-MM-DD`` text is a date (an integer would otherwise be read as a timestamp)."""
    if isinstance(v, date) and not isinstance(v, datetime):
        return v
    if not isinstance(v, str) or not _ISO_DATE.match(v):
        raise ValueError("a date as YYYY-MM-DD is required")
    return date.fromisoformat(v)


IsoDate = Annotated[date, BeforeValidator(_iso_date)]
Number = BeforeValidator(_no_bool)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LaborCreate(_Strict):
    """One person (or crew line) on a work log. Either ``work_hours`` or ``work_days`` is needed (TC-FR-LABOR-01-07);
    hours are converted with the farm's hours per day when no days are given."""

    labor_type: LaborType
    paid_yn: StrictBool
    work_hours: Annotated[PositiveNumber, Number] | None = None
    work_days: Annotated[PositiveNumber, Number] | None = None
    unit_rate_amount: Annotated[ZeroOkNumber, Number] | None = None
    pay_basis: PayBasis | None = None
    worker_id: uuid.UUID | None = None


class LaborPatch(_Strict):
    """Omitted = unchanged. ``labor_type``, ``paid_yn``, ``pay_basis``, ``work_hours`` and ``work_days`` can not be
    cleared with null (the service checks it: the model alone cannot tell omitted from null). ``unit_rate_amount`` null
    means "read the standard rate again". ``reason`` is mandatory (ADR-0054 pattern B). Days or hours 0 cancel the
    row."""

    labor_type: LaborType | None = None
    paid_yn: StrictBool | None = None
    work_hours: Annotated[ZeroOkNumber, Number] | None = None
    work_days: Annotated[ZeroOkNumber, Number] | None = None
    unit_rate_amount: Annotated[ZeroOkNumber, Number] | None = None
    pay_basis: PayBasis | None = None
    reason: Reason
    expected_updated_at: datetime | None = None


class RateCreate(_Strict):
    farm_business_id: uuid.UUID | None = None
    labor_type: LaborType
    standard_daily_rate: Annotated[PositiveNumber, Number]
    effective_start_date: IsoDate
    reason: Reason | None = None


class RateEnd(_Strict):
    end_date: IsoDate | None = None
    reason: Reason
