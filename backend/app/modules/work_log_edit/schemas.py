"""Request bodies of the work-log correction API (API spec Core v1.26 section 5 DOM-05; WO-209).

``extra="forbid"``: the author, the date, the sync state and the quantity are not editable here (ADR-0045, ADR-0148);
naming them is a 400. PATCH is a partial update: an omitted field is unchanged, an explicit null is a 400 (the service
checks it with ``model_fields_set``: the model alone cannot tell omitted from null). The reason is the case-text name
``reason``; the API spec calls it ``change_reason``: both are read, and the two together must agree.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

MAX_EXTRA_DATA_CHARS = 10_000  # same bound as the create body (work_log.rules)

Details = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WorkLogPatch(_Strict):
    details: Details | None = None
    category: Category | None = None
    extra_data: dict[str, Any] | None = None
    reason: Reason | None = None
    change_reason: Reason | None = None
    expected_updated_at: datetime | None = None

    @field_validator("extra_data")
    @classmethod
    def _small(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        if v is not None and len(json.dumps(v, ensure_ascii=False, default=str)) > MAX_EXTRA_DATA_CHARS:
            raise ValueError(f"extra_data must be at most {MAX_EXTRA_DATA_CHARS} characters as JSON")
        return v


class CancelBody(_Strict):
    reason: Reason
    expected_updated_at: datetime | None = None


class ResolveBody(_Strict):
    resolution: Literal["KEEP_LOCAL", "KEEP_SERVER"]
    reason: Reason | None = None  # optional (ADR-0148, ADR-0176 section 4); a blank text is still a 400
    expected_updated_at: datetime | None = None
