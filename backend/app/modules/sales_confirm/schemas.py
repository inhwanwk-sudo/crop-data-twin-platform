"""Request body of the sale confirmation (API spec Core v1.26 section 11; WO-305).

The spec lists no body for ``POST /sales-logs/{id}/confirm``. An optional ``comment`` (kept as the audit reason) is the
only accepted field (assumption in RESULT-WO-305); everything else is server-owned, so ``extra="forbid"``.
"""
from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

Comment = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ConfirmBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: Comment | None = None
