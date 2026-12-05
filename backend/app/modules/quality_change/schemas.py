"""Request bodies of the quality grade-change API (API spec Extended v1.10 section 4; WO-406).

``extra="forbid"``: ``approval_status``, ``changed_by``, ``approved_by`` and the code texts are server-owned.
The approve body is optional: a ``comment`` (kept as the audit reason) and an ``expected_updated_at`` of the quality
test (checked only when sent, ADR-0059).
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
GradeType = Literal["OFFICIAL", "BUYER"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GradeChangeCreate(_Strict):
    grade_type: GradeType
    new_grade_detail_id: uuid.UUID
    reason: Reason


class ApproveBody(_Strict):
    comment: Reason | None = None
    expected_updated_at: datetime | None = None


class RejectBody(_Strict):
    reason: Reason
