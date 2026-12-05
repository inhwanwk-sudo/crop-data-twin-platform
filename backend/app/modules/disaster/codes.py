"""Disaster classification codes: cause and symptom checks (FR-DISASTER-04, FR-DISASTER-05; ADR-0038, ADR-0156 #7).

``DISASTER_TYPE`` is a two-level code list kept through the Core ``/code-details`` endpoints (no endpoint here): the
groups ``WEATHER`` and ``GROWTH_DAMAGE`` and the details FLOOD, DROUGHT, TYPHOON, HEAT (under WEATHER) and LODGING
(under GROWTH_DAMAGE). A log names a CAUSE (``disaster_detail_id``, any selectable detail) and may name a SYMPTOM
(``symptom_detail_id``, a selectable detail under ``GROWTH_DAMAGE``). Candidate codes (RICE-DISASTER-*) become formal
by a review-status change in code management and are then selectable like any other code.

Answers: a code id that does not exist is ``400 VALIDATION_FAILED`` (``invalid_reference``); an existing code that
may not be used here (other list, a group instead of a detail, not under GROWTH_DAMAGE, inactive or DEPRECATED) is
``422 UNPROCESSABLE`` (API spec Extended 0.0.9).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import UNPROCESSABLE, AppError, FieldError
from app.modules.disaster.rules import bad

CATEGORY_GROUP = "DISASTER_TYPE"
SYMPTOM_GROUP = "GROWTH_DAMAGE"


@dataclass(frozen=True)
class DisasterCode:
    detail_id: uuid.UUID
    code: str
    name: str
    group_code: str | None  # the parent (WEATHER / GROWTH_DAMAGE); None for a group itself


def _refuse(field: str, code: str, message: str) -> AppError:
    return AppError(UNPROCESSABLE, message, field_errors=[FieldError(field, code, message)])


def _load(conn: Connection, field: str, detail_id: uuid.UUID) -> DisasterCode:
    r = conn.execute(
        text(
            """SELECT d.detail_id, d.detail_code, d.detail_name, d.is_active, d.review_status, c.category_group,
                      c.is_active AS category_active, p.detail_code AS parent_code
                 FROM code_detail d JOIN code_category c ON c.category_id = d.category_id
                 LEFT JOIN code_detail p ON p.detail_id = d.parent_detail_id
                WHERE d.detail_id = :d"""
        ),
        {"d": detail_id},
    ).first()
    if r is None:
        raise bad(field, "invalid_reference", "존재하지 않는 코드입니다")
    if r.category_group != CATEGORY_GROUP:
        raise _refuse(field, "wrong_category", f"{CATEGORY_GROUP} 상세코드여야 합니다")
    if r.parent_code is None:
        raise _refuse(field, "group_not_allowed", "대분류가 아니라 상세코드를 골라야 합니다")
    if not r.is_active or not r.category_active or r.review_status == "DEPRECATED":
        raise _refuse(field, "not_selectable", "사용중지되었거나 DEPRECATED 코드는 신규 입력에 쓸 수 없습니다")
    return DisasterCode(uuid.UUID(str(r.detail_id)), r.detail_code, r.detail_name, r.parent_code)


# @trace FR-DISASTER-04, FR-DISASTER-05
def check_cause(conn: Connection, detail_id: uuid.UUID) -> DisasterCode:
    """The cause of a log: a selectable detail of ``DISASTER_TYPE``."""
    return _load(conn, "disaster_detail_id", detail_id)


# @trace FR-DISASTER-04, FR-DISASTER-05
def check_symptom(conn: Connection, detail_id: uuid.UUID) -> DisasterCode:
    """The symptom of a log: a selectable detail under ``GROWTH_DAMAGE`` (ADR-0156 #7), else 422."""
    code = _load(conn, "symptom_detail_id", detail_id)
    if code.group_code != SYMPTOM_GROUP:
        raise _refuse(
            "symptom_detail_id", "not_growth_damage", "피해증상은 생육장해(GROWTH_DAMAGE) 소속 코드여야 합니다"
        )
    return code
