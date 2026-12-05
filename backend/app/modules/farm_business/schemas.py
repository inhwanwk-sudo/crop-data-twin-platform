"""Request bodies of the farm business API (API spec Core v1.26 section 14, ADR-0156 section 9).

``extra="forbid"`` everywhere: a body can never carry a role, ``primary_role_code`` or ``is_active`` (PD-27 #4).
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

BusinessType = Literal[
    "INDIVIDUAL_FARMER", "INDIVIDUAL_BUSINESS_FARMER", "CORPORATE_FARM", "JOINT_FARMING_ORG", "FARM_STARTUP_PREP"
]
FormalBusinessType = Literal["INDIVIDUAL_FARMER", "INDIVIDUAL_BUSINESS_FARMER", "CORPORATE_FARM", "JOINT_FARMING_ORG"]
PREP_TYPE = "FARM_STARTUP_PREP"
VerificationStatus = Literal["PENDING", "APPROVED", "REJECTED"]

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
LoginId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{4,20}$")]  # app_user.user_id format (ADR-0090)
LaborHours = Annotated[Decimal, Field(ge=1, le=24, allow_inf_nan=False, max_digits=5, decimal_places=2)]  # DDL 5


class Location(BaseModel):
    """WGS84 point. The API spec names ``location`` without a shape; this object is the conservative choice."""

    model_config = ConfigDict(extra="forbid")
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FarmBusinessCreate(_Strict):
    business_name: Name
    business_type: BusinessType
    location: Location | None = None
    labor_hours_per_day: LaborHours | None = None
    # the creator is the representative (ADR-0094); naming him is allowed, naming anybody else is a 400 in the service
    representative_user_id: LoginId | None = None


class FarmBusinessPatch(_Strict):
    business_name: Name | None = None
    business_type: BusinessType | None = None
    location: Location | None = None  # explicit null clears it
    labor_hours_per_day: LaborHours | None = None
    representative_user_id: LoginId | None = None
    reason: str | None = None
    expected_updated_at: datetime | None = None  # optional optimistic lock (ADR-0059 requires it only for money APIs)

    @field_validator("business_name", "business_type", "labor_hours_per_day", "representative_user_id", mode="before")
    @classmethod
    def _not_null(cls, v: object) -> object:  # these are NOT NULL / mandatory attributes: an explicit null is a 400
        if v is None:
            raise ValueError("must not be null")
        return v


class FarmBusinessConvert(_Strict):
    business_type: FormalBusinessType
    reason: str | None = None
