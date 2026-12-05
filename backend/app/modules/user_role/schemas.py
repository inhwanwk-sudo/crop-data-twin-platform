"""Request bodies of the role endpoints (API spec Core v1.26 section 14; FR-AUTH-01)."""
from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict

RoleCode = Literal[
    "SYS_ADMIN", "FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"
]
DataScopeCode = Literal["ALL_FARM", "ASSIGNED_FIELDS", "SALES_DATA", "FINANCIAL_DATA", "READ_ONLY"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RoleGrantBody(_Strict):
    role_code: RoleCode
    farm_business_id: uuid.UUID
    # API spec change log (AF-15) calls it required, the endpoint table and the cases do not and no column stores it
    # (the scope of a role is the ADR-0041 seed). Accepted optionally and only checked against the role's seeded scope.
    data_scope_code: DataScopeCode | None = None


class RoleRevokeBody(_Strict):
    # required; checked by ``cancel.require_reason`` so the error carries field_errors[reason]
    reason: str | None = None
