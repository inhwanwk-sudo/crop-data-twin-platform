"""Constants and small pure helpers of the AI pest-advice module (FR-PEST-02/03; ADR-0158/0103/0056, BMD-0014)."""
from __future__ import annotations

from typing import Any

FEATURE_CODE = "PEST_ADVICE"
APPROVE_TYPE = "PEST_DISEASE_APPROVE"  # ``type`` of the unified approval list (ADR-0063)

DRAFT = "DRAFT"
OFFICIAL_SOURCE_REQUIRED = "OFFICIAL_SOURCE_REQUIRED"
LOCAL_CENTER_REVIEW_REQUIRED = "LOCAL_CENTER_REVIEW_REQUIRED"
REVIEWED = "REVIEWED"
UNREVIEWED_STATUSES = (DRAFT, OFFICIAL_SOURCE_REQUIRED, LOCAL_CENTER_REVIEW_REQUIRED)
REVIEW_TARGETS = (OFFICIAL_SOURCE_REQUIRED, LOCAL_CENTER_REVIEW_REQUIRED, REVIEWED)  # API spec: no way back to DRAFT

# audit_log action codes. REQUEST / DONE / FAILED rows sit on the pest log and are the attempt trail the limits count.
ACT_REQUEST = "AI_ADVICE_REQUEST"
ACT_DONE = "AI_ADVICE_DONE"
ACT_FAILED = "AI_ADVICE_FAILED"
ACT_CREATE = "CREATE"
ACT_REVIEW = "REVIEW"

TAG_CODE = "UNREVIEWED_AGROCHEMICAL_VALUE"

# NFR-PEST-01: shown with every advice, from the server (the screen only renders it).
DISCLAIMER = (
    "이 내용은 AI가 만든 참고용 조언이며 확정 진단이나 방제 지시가 아닙니다. 농약·비료의 제품명·성분·용량·희석배율은 "
    "공식 자료 또는 농업기술센터의 확인을 거치기 전에는 확정값으로 사용하지 마세요."
)

MSG_UNAVAILABLE = (
    "지금은 AI 조언을 받을 수 없습니다. 병해충 기록은 그대로 저장되어 있습니다. 잠시 후 다시 시도해 "
    "주세요."
)
MSG_BUDGET = "AI 조언 사용 한도에 도달해 지금은 AI 조언을 받을 수 없습니다. 병해충 기록은 그대로 저장되어 있습니다."
BUDGET_NOTICE = "AI 조언 월 사용 한도에 도달해 호출을 중지했습니다. 설정을 확인해 주세요."

DEFAULT_LIMIT, MAX_LIMIT = 100, 500

LABEL_UNREVIEWED = "미검토 - 공식 자료 또는 농업기술센터 확인 전이라 확정값이 아닙니다"
LABEL_REVIEWED = "검토 완료"


def tag_view(tag: dict[str, Any], review_status: str) -> dict[str, Any]:
    """A stored tag as the API shows it: ``is_confirmed_value`` is true only after a REVIEWED review (FR-PEST-03)."""
    confirmed = review_status == REVIEWED
    return {
        "code": tag.get("code", TAG_CODE),
        "path": tag.get("path"),
        "kind": tag.get("kind"),
        "text": tag.get("text"),
        "is_confirmed_value": confirmed,
        "label": LABEL_REVIEWED if confirmed else LABEL_UNREVIEWED,
    }
