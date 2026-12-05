"""Request bodies of the close-period API (API spec Core v1.26 section 14; WO-310). ``extra="forbid"``."""
from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from app.modules.close_period import rules

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CloseMonthly(_Strict):
    period_year_month: str

    @field_validator("period_year_month", mode="before")
    @classmethod
    def _ym(cls, v: Any) -> Any:
        return rules.parse_year_month(v)


class ReasonBody(_Strict):
    reason: Reason
