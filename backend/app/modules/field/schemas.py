"""Request bodies of the field API (API spec Core v1.26 section 2, ADR-0156 sections 1-3).

``extra="forbid"`` everywhere: ``field_code`` (server numbering, PD-30), ``farm_business_id`` of a PATCH and
``plot_code`` of
a plot PATCH are immutable, so naming them is a 400.
"""
from __future__ import annotations

import math
import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, field_validator, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
LoginId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{4,20}$")]  # app_user.user_id format (ADR-0090)
Area = Annotated[Decimal, Field(gt=0, lt=Decimal("1000000000"), allow_inf_nan=False)]
Drainage = Literal["GOOD", "FAIR", "POOR"]
Ownership = Literal["OWNED", "LEASED"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GeoPolygon(_Strict):
    """GeoJSON Polygon, WGS84 (the ``field.location`` column is ``geometry(Polygon, 4326)``)."""

    type: Literal["Polygon"]
    coordinates: list[list[list[float]]]

    @field_validator("coordinates")
    @classmethod
    def _rings(cls, v: list[list[list[float]]]) -> list[list[list[float]]]:
        if not v:
            raise ValueError("a polygon needs a ring")
        for ring in v:
            if len(ring) < 4 or ring[0] != ring[-1]:
                raise ValueError("a ring needs at least 4 positions and must be closed")
            for pos in ring:
                if len(pos) != 2 or not all(math.isfinite(x) for x in pos):
                    raise ValueError("a position is [longitude, latitude]")
                if not (-180 <= pos[0] <= 180 and -90 <= pos[1] <= 90):
                    raise ValueError("longitude/latitude out of range")
        return v


def _not_null(v: Any) -> Any:
    if v is None:
        raise ValueError("must not be null")
    return v


class FieldCreate(_Strict):
    farm_business_id: uuid.UUID | None = None  # the account is given in the query; a body copy must match
    name: Name
    location: GeoPolygon
    address: ShortText | None = None
    lot_number: ShortText | None = None
    area_m2: Area
    soil_type: ShortText
    irrigation_type: ShortText | None = None
    drainage_type: Drainage | None = None
    ownership_type: Ownership | None = None
    owner_id: LoginId | None = None  # default: the account representative (ADR-0094)


class FieldPatch(_Strict):
    name: Name | None = None
    location: GeoPolygon | None = None
    address: ShortText | None = None  # explicit null clears
    lot_number: ShortText | None = None
    drainage_type: Drainage | None = None
    ownership_type: Ownership | None = None
    owner_id: LoginId | None = None
    reason: str | None = None

    @field_validator("name", "location", "ownership_type", "owner_id", mode="before")
    @classmethod
    def _mandatory(cls, v: Any) -> Any:
        return _not_null(v)


class CancelBody(_Strict):
    reason: str | None = None


class PlotCreate(_Strict):
    plot_code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    plot_name: ShortText | None = None
    area_m2: Area


class PlotPatch(_Strict):
    plot_name: ShortText | None = None
    area_m2: Area | None = None
    reason: str | None = None

    @field_validator("area_m2", mode="before")
    @classmethod
    def _mandatory(cls, v: Any) -> Any:
        return _not_null(v)


Rent = Annotated[Decimal, Field(ge=0, lt=Decimal("1000000000000"), allow_inf_nan=False)]


class LeaseCreate(_Strict):
    lessor_name: Name
    contract_start_date: date
    contract_end_date: date  # mandatory (TC-FR-FIELD-04-15 basic proposal)
    rent_amount: Rent
    is_renewed: StrictBool = False

    @model_validator(mode="after")
    def _order(self) -> LeaseCreate:
        if self.contract_end_date < self.contract_start_date:
            raise ValueError("contract_end_date must not be before contract_start_date")
        return self


class LeasePatch(_Strict):
    is_renewed: StrictBool | None = None
    contract_end_date: date | None = None
    reason: str | None = None  # required by the service (QA-D-090 / ADR-0182 decision 1)

    @field_validator("is_renewed", "contract_end_date", mode="before")
    @classmethod
    def _mandatory(cls, v: Any) -> Any:
        return _not_null(v)


class AssignmentCreate(_Strict):
    app_user_id: uuid.UUID | None = None
    user_id: LoginId | None = None
    crop_cycle_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]

    @model_validator(mode="after")
    def _one_user(self) -> AssignmentCreate:
        if (self.app_user_id is None) == (self.user_id is None):
            raise ValueError("give exactly one of app_user_id and user_id")
        return self
