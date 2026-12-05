"""Request body of the photo cancel (API spec Core v1.26 section 5, ADR-0087). The upload is multipart (see router)."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class PhotoCancel(BaseModel):
    """``reason`` is checked by ``core.cancel.require_reason`` (missing, blank or non-text -> 400 with field_errors)."""

    model_config = ConfigDict(extra="forbid")

    reason: Any = None
