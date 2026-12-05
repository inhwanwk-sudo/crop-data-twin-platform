"""Request bodies of the consent API (API spec Core v1.26 section 14.1).

``extra="forbid"``: a body can never carry ``scope_type``/``scope_ref_id``/``terms_version``/``data_category`` (ADR-0154
keeps those hooks unused by the API until physical-AI work) or an actor/timestamp.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

DataUseScope = Literal["FARM_ONLY", "ANONYMOUS_STATISTICS_OPT_IN"]
# BMD-0021: physical-AI authority is NOT a consent type; only these two exist (API spec 14.1, FR-CONSENT-04).
ConsentType = Literal["ANONYMOUS_STATISTICS", "AI_TRAINING"]
CONSENT_TYPES: tuple[str, ...] = ("ANONYMOUS_STATISTICS", "AI_TRAINING")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DataPolicyPatch(_Strict):
    data_use_scope: DataUseScope
    reason: str | None = None  # required, checked with cancel.require_reason (400 field_errors[reason])


class ConsentBody(_Strict):
    consent_type: ConsentType
    reason: str | None = None  # optional in the spec (``reason?``)
