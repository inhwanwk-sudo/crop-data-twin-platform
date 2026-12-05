"""Request bodies of the equipment-usage API (API spec Core v1.26 section 8 DOM-08; WO-208).

``extra="forbid"``: ids, totals and server-owned columns are never taken from a body, and a PATCH can not change the
equipment code (ADR-0076: the code is the single source; a wrong machine is corrected to 0 and added again). The one
exception is ``equipment_name`` on POST: the API spec says it is not entered but filled from the code, so a typed
name is accepted and ignored. ``equipment_code_id`` is declared loosely: a missing or null value is a 422
(ADR-0076) and a value that is not a UUID is a 400, both judged by the service.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.equipment.rules import MAX_NUMBER

Text50 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Text200 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Quantity = Annotated[Decimal, Field(ge=0, lt=MAX_NUMBER, allow_inf_nan=False)]
Rate = Annotated[Decimal, Field(ge=0, lt=MAX_NUMBER, allow_inf_nan=False)]
Ownership = Literal["OWNED", "RENTED"]
Basis = Literal["HOUR", "AREA", "FLAT"]


def _no_bool(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("a number is required")
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExtraData(_Strict):
    """``extra_data`` of the spec: only the optional machine label (e.g. "1호기")."""

    unit_label: Text50 | None = None


class EquipmentCreate(_Strict):
    equipment_code_id: str | None = None
    equipment_name: Text200 | None = None  # ignored: the server fills the name from the code
    ownership_type: Ownership
    usage_hours: Quantity | None = None
    usage_area_m2: Quantity | None = None
    rate_basis: Basis | None = None
    unit_rate_amount: Rate | None = None
    extra_data: ExtraData | None = None

    @field_validator("usage_hours", "usage_area_m2", "unit_rate_amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)


class EquipmentPatch(_Strict):
    """Omitted = unchanged. ``ownership_type`` is a required value of a usage, so an explicit null is a 400 (the service
    checks it: the model alone cannot tell omitted from null). Hours, area, basis and rate may be set to null where the
    resulting row stays valid (RESULT-WO-208 section 5). ``reason`` is mandatory (ADR-0054 pattern B). Setting the
    quantities to 0 is the cancel correction."""

    ownership_type: Ownership | None = None
    usage_hours: Quantity | None = None
    usage_area_m2: Quantity | None = None
    rate_basis: Basis | None = None
    unit_rate_amount: Rate | None = None
    reason: Reason
    expected_updated_at: datetime | None = None

    @field_validator("usage_hours", "usage_area_m2", "unit_rate_amount", mode="before")
    @classmethod
    def _number(cls, v: Any) -> Any:
        return _no_bool(v)
