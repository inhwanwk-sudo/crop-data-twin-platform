"""The pest / disease classification code of a log (FR-PEST-04; ADR-0048, ADR-0156 #8).

``PEST_TYPE`` holds two major classes (DISEASE, PEST) and their detail codes (``ETC_DISEASE`` / ``ETC_PEST`` for what is
not listed). A log carries a DETAIL code: a code of another category, a major class or an unknown id is
``422 UNPROCESSABLE`` on ``pest_detail_id`` (WO-402). A provisional (DRAFT / REVIEWED) code is usable (a candidate code
turned official keeps its ``detail_code``); an inactive or DEPRECATED one is not.
"""
from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import UNPROCESSABLE, AppError, FieldError
from app.modules.pest import rules


def _unprocessable(code: str, message: str) -> AppError:
    return AppError(UNPROCESSABLE, message, field_errors=[FieldError("pest_detail_id", code, message)])


# @trace FR-PEST-04
def check_pest_detail(conn: Connection, detail_id: uuid.UUID) -> None:
    r = conn.execute(
        text(
            """SELECT d.is_active, d.review_status, d.parent_detail_id, c.category_group, c.is_active AS cat_active
                 FROM code_detail d JOIN code_category c ON c.category_id = d.category_id
                WHERE d.detail_id = :d"""
        ),
        {"d": detail_id},
    ).first()
    if r is None or r.category_group != rules.PEST_CATEGORY_GROUP:
        raise _unprocessable("invalid_reference", "병해충 분류(PEST_TYPE)의 상세 코드가 아닙니다")
    if r.parent_detail_id is None:
        raise _unprocessable("major_class_not_allowed", "병해·해충 대분류가 아니라 개별 병해충(상세 코드)을 선택하세요")
    if not r.is_active or not r.cat_active or r.review_status == "DEPRECATED":
        raise _unprocessable("inactive_code", "사용 중지된 병해충 코드입니다")
