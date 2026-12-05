"""Request bodies for /auth/otp/* and /admin/otp-providers (API spec Core v1.26 section 14)."""
from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator, model_validator

from app.modules.otp.phone import normalize_phone


class _PhoneBody(BaseModel):
    phone_number: StrictStr

    @field_validator("phone_number")
    @classmethod
    def _phone(cls, v: str) -> str:
        return normalize_phone(v)  # digits only; ValueError -> 400 field_errors[phone_number]


class SendOtpRequest(_PhoneBody):
    pass


class VerifyOtpRequest(_PhoneBody):
    code: StrictStr = Field(pattern=r"^\d{6}$")


class ProviderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    provider_name: StrictStr = Field(min_length=1, max_length=100)
    entrusted_task: StrictStr | None = Field(default=None, min_length=1, max_length=200)
    entrustment_notice: StrictStr = Field(min_length=1, max_length=4000)
    notice_version: StrictStr = Field(min_length=1, max_length=40)
    effective_start_date: date


class ProviderPatch(BaseModel):
    # provider_name is not editable: a sender change is a new row. extra="forbid" turns it into a 400.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    entrustment_notice: StrictStr | None = Field(default=None, min_length=1, max_length=4000)
    notice_version: StrictStr | None = Field(default=None, min_length=1, max_length=40)
    effective_end_date: date | None = None
    reason: StrictStr = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def _something_changes(self) -> ProviderPatch:
        if self.entrustment_notice is None and self.notice_version is None and self.effective_end_date is None:
            raise ValueError("변경할 항목이 없습니다")
        return self
