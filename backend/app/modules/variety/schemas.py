"""Request bodies of the variety endpoints (API spec Core v1.26 section 1; FR-MASTER-02)."""
from __future__ import annotations

from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

Confidence = Literal["A", "B", "C"]
# DEPRECATED is reached only through POST /varieties/{id}/cancel (it is the "usage ended" marker)
OpenStatus = Literal["DRAFT", "REVIEWED", "APPROVED"]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    NOT_NULL: ClassVar[tuple[str, ...]] = ()

    @field_validator("*", mode="before")
    @classmethod
    def _reject_null(cls, v: object, info: ValidationInfo) -> object:
        if v is None and info.field_name in cls.NOT_NULL:
            raise ValueError("must not be null")
        return v


class VarietyCreate(_Body):
    variety_code: str = Field(min_length=1)
    variety_name: str = Field(min_length=1)
    confidence_level: Confidence
    review_status: OpenStatus
    attributes: dict[str, Any]


class VarietyUpdate(_Body):
    variety_code: str | None = Field(default=None, min_length=1)
    variety_name: str | None = Field(default=None, min_length=1)
    confidence_level: Confidence | None = None
    review_status: OpenStatus | None = None
    attributes: dict[str, Any] | None = None
    NOT_NULL: ClassVar[tuple[str, ...]] = (
        "variety_code", "variety_name", "confidence_level", "review_status", "attributes",
    )


class CancelBody(_Body):
    reason: str | None = None
