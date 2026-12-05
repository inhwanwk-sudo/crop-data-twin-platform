"""Request/response bodies for /auth (API spec Core v1.26 section 14, ADR-0090)."""
from __future__ import annotations

from pydantic import BaseModel, Field

# ADR-0090 / DDL 010 chk_app_user_user_id_format: lowercase letters and digits, 4-20 characters
USER_ID_PATTERN = r"^[a-z0-9]{4,20}$"


class LoginRequest(BaseModel):
    user_id: str = Field(pattern=USER_ID_PATTERN)
    # No minimum other than non-empty: the 8-character rule applies when a password is set, not when it is checked.
    password: str = Field(min_length=1, max_length=256)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256, repr=False)
    new_password: str = Field(min_length=8, max_length=256, repr=False)  # 8+ characters (ADR-0165 #2)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=512)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=512)


class MeUser(BaseModel):
    app_user_id: str
    user_id: str
    display_name: str
    status: str
    must_change_password: bool = False
    primary_role_code: str  # ADR-0170 #3: display aid only, never used to decide a permission


class MeMembership(BaseModel):
    farm_business_id: str
    farm_name: str
    business_type: str  # ADR-0179 #2: account type (read only); FARM_STARTUP_PREP = preparation account
    role_code: str
    data_scope: str
    permissions: list[str]


class MeResponse(BaseModel):
    user: MeUser
    memberships: list[MeMembership]
    global_permissions: list[str] = []  # ADR-0171 #1: SYS_ADMIN platform-wide codes, else empty


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int
    must_change_password: bool = False
