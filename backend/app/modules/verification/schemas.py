"""Request bodies of the verification endpoints (API spec Core v1.26 section 14)."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

VerificationType = Literal["FARM_BUSINESS_REG_NO", "BUSINESS_REG_NO", "CORP_REG_NO", "RESIDENT_ID", "SELF_DECLARATION"]
# identifier text: letters, digits and hyphens only (registration numbers); never echoed back unmasked
ExternalIdValue = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9A-Za-z-]{4,30}$")]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VerificationCreate(_Strict):
    verification_type: VerificationType
    external_id_value: ExternalIdValue


class VerificationReject(_Strict):
    reason: str | None = None  # required, checked by ``cancel.require_reason`` (field_errors[reason])
