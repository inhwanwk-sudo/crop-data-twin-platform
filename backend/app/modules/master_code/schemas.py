"""Request bodies of the master-code endpoints (API spec Core v1.26 section 1).

Every model forbids unknown fields, so an attempt to change an immutable value (``detail_code``, ``category_group`` ...)
is a ``400 VALIDATION_FAILED`` naming that field. An explicit ``null`` for a NOT NULL column is a 400 too (QA-D-008).
"""
from __future__ import annotations

import uuid
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

ReviewStatus = Literal["DRAFT", "REVIEWED", "APPROVED", "DEPRECATED"]
Text = Field(min_length=1)
OptText = Field(default=None, min_length=1)


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    NOT_NULL: ClassVar[tuple[str, ...]] = ()  # NOT NULL columns: an explicit null is a 400

    @field_validator("*", mode="before")
    @classmethod
    def _reject_null(cls, v: object, info: ValidationInfo) -> object:
        if v is None and info.field_name in cls.NOT_NULL:
            raise ValueError("must not be null")
        return v


class CategoryCreate(_Body):
    category_group: str = Text
    category_code: str = Text
    category_name: str = Text
    description: str | None = None


class CategoryUpdate(_Body):  # category_group / category_code are immutable (ADR-0112/0113)
    category_name: str | None = OptText
    description: str | None = None
    is_active: bool | None = None
    reason: str | None = None  # required when is_active=false

    NOT_NULL: ClassVar[tuple[str, ...]] = ("category_name", "is_active")


class DetailCreate(_Body):
    category_id: uuid.UUID
    parent_detail_id: uuid.UUID | None = None
    detail_code: str = Text
    detail_name: str = Text


class DetailUpdate(_Body):  # detail_code (and category/parent) are immutable (FR-MASTER-05)
    detail_name: str | None = OptText
    review_status: ReviewStatus | None = None
    is_active: bool | None = None
    reason: str | None = None  # required when is_active=false

    NOT_NULL: ClassVar[tuple[str, ...]] = ("detail_name", "review_status", "is_active")


class CropCreate(_Body):
    crop_code: str = Text
    category_detail_id: uuid.UUID
    name: str = Text


class CropUpdate(_Body):
    crop_code: str | None = OptText
    category_detail_id: uuid.UUID | None = None
    name: str | None = OptText

    NOT_NULL: ClassVar[tuple[str, ...]] = ("crop_code", "category_detail_id", "name")


class CancelBody(_Body):
    reason: str | None = None


class WorkCodeCreate(_Body):
    work_code: str = Text
    work_area_detail_id: uuid.UUID
    growth_stage_detail_id: uuid.UUID
    work_name: str = Text


class WorkCodeUpdate(_Body):  # is_active=false is the deactivation (API spec 0.0.x B-02): reason required
    work_code: str | None = OptText
    work_area_detail_id: uuid.UUID | None = None
    growth_stage_detail_id: uuid.UUID | None = None
    work_name: str | None = OptText
    is_active: bool | None = None
    reason: str | None = None

    NOT_NULL: ClassVar[tuple[str, ...]] = (
        "work_code", "work_area_detail_id", "growth_stage_detail_id", "work_name", "is_active",
    )
