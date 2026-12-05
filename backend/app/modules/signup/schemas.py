"""POST /auth/signup body (API spec Core v1.26 section 14, ADR-0092 section 2, ADR-0090).

Only the listed fields are accepted. A role, ``primary_role_code``, farm or any other field is rejected with 400
(``extra="forbid"``), so a request can never choose its own role (PD-27 #4).
"""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictStr, field_validator

from app.modules.auth.schemas import USER_ID_PATTERN
from app.modules.otp.phone import normalize_phone

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 8
MAX_PASSWORD = 256


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: StrictStr = Field(pattern=USER_ID_PATTERN)
    username: StrictStr = Field(min_length=1, max_length=20)  # 1~20 characters (ADR-0092, proposal value)
    phone_number: StrictStr
    signup_token: StrictStr = Field(min_length=20, max_length=128, repr=False)  # from /auth/otp/verify (ADR-0169)
    password: StrictStr = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD, repr=False)
    email: StrictStr | None = Field(default=None, max_length=254)
    terms_agreed: Literal[True]  # a refusal (false) is a 400: signing up requires both mandatory consents
    privacy_agreed: Literal[True]
    marketing_agreed: StrictBool | None = None

    @field_validator("username")
    @classmethod
    def _username(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("사용자 이름을 입력하세요")
        return v

    @field_validator("phone_number")
    @classmethod
    def _phone(cls, v: str) -> str:
        return normalize_phone(v)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str | None) -> str | None:
        if v is None or v.strip() == "":
            return None
        v = v.strip()
        if not _EMAIL_RE.fullmatch(v):
            raise ValueError("이메일 형식이 맞지 않습니다")
        return v
