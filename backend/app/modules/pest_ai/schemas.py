"""Request bodies of the AI advice endpoints (API spec Extended v1.10 section 2; ADR-0103 #6).

Unknown keys are 400 (``extra="forbid"``); a missing or blank ``reason`` is 400. The rule
"``source_ref`` exactly when the
target status is REVIEWED" depends on two fields and is checked in the service (so the error names ``source_ref``).
No ``from __future__ import annotations``: pydantic must see real annotations.
"""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictStr, field_validator


def _nonblank(value: str) -> str:
    text = value.strip()
    if not text:
        raise ValueError("must not be blank")
    return text


class SourceRef(BaseModel):
    """ADR-0103 #6 / API G11: where the reviewer confirmed it (institution, document, date of confirmation)."""

    model_config = ConfigDict(extra="forbid")

    institution: StrictStr
    document_name: StrictStr
    confirmed_date: date

    @field_validator("institution", "document_name")
    @classmethod
    def _text(cls, value: str) -> str:
        text = _nonblank(value)
        if len(text) > 200:
            raise ValueError("too long")
        return text

    @field_validator("confirmed_date")
    @classmethod
    def _not_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("the confirmation date cannot be in the future")
        return value


class ReviewBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: Literal["OFFICIAL_SOURCE_REQUIRED", "LOCAL_CENTER_REVIEW_REQUIRED", "REVIEWED"]
    reason: StrictStr
    source_ref: SourceRef | None = None
    expected_updated_at: datetime | None = None

    @field_validator("reason")
    @classmethod
    def _reason(cls, value: str) -> str:
        text = _nonblank(value)
        if len(text) > 1000:
            raise ValueError("too long")
        return text


class FeedbackBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: StrictStr
    comment: StrictStr | None = None

    @field_validator("rating")
    @classmethod
    def _rating(cls, value: str) -> str:
        text = _nonblank(value)
        if len(text) > 40:
            raise ValueError("too long")
        return text

    @field_validator("comment")
    @classmethod
    def _comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if len(value) > 2000:
            raise ValueError("too long")
        return value.strip() or None

