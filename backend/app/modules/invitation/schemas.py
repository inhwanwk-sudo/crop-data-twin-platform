"""Request bodies of the invitation endpoints (API spec Core v1.26 section 14; FR-AUTH-11, FR-AUTH-24)."""
from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, StrictStr, field_validator

# Roles an invitation may offer. Assumption (RESULT-WO-106 section 5): the spec lists no set; SYS_ADMIN can never be
# obtained by an invitation (PD-27 #4) and FARM_OWNER is granted only through the role API (AUTH_ROLE_GRANT).
INVITABLE_ROLES = ("FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT")
# ADR-0169 #3 (QA-D-024): only FARM_OWNER (and SYS_ADMIN) may offer every invitable role; any other holder of
# ACCOUNT_INVITE (ACCOUNT_MANAGER) may offer these two only, so an invitation is no detour around AUTH_ROLE_GRANT.
LIMITED_INVITER_ROLES = ("FIELD_WORKER", "CONSULTANT")
FULL_INVITER_ROLES = ("FARM_OWNER", "SYS_ADMIN")
REASON_MAX = 500
_PHONE_RE = re.compile(r"^010-?(\d{4})-?(\d{4})$")


def normalize_phone(raw: str) -> str:
    m = _PHONE_RE.fullmatch(raw.strip())
    if m is None:
        raise ValueError("휴대폰번호는 010-XXXX-XXXX 형식이어야 합니다")
    return "010" + m.group(1) + m.group(2)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class InvitationCreate(_Strict):
    invited_phone_number: StrictStr
    invited_role_code: StrictStr

    @field_validator("invited_phone_number")
    @classmethod
    def _phone(cls, v: str) -> str:
        return normalize_phone(v)

    @field_validator("invited_role_code")
    @classmethod
    def _role(cls, v: str) -> str:
        if v not in INVITABLE_ROLES:
            raise ValueError("초대할 수 없는 역할입니다")
        return v


class DeclineBody(_Strict):
    # optional (ADR-0071 #1); when given it must be real text
    reason: StrictStr | None = None

    @field_validator("reason")
    @classmethod
    def _reason(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v or len(v) > REASON_MAX:
            raise ValueError(f"사유는 1~{REASON_MAX}자여야 합니다")
        return v


class CancelBody(_Strict):
    reason: object = None  # required; checked by ``cancel.require_reason`` so the error carries field_errors[reason]
