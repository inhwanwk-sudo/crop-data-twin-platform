"""Helpers of the AI pest-advice tests (WO-403): TC-IDs in the pytest name plus trace marks (CONVENTION section 2).

Nothing in these tests calls a network: the LLM is always a stub, and an autouse guard (conftest) fails any test that
tries to open a socket.
"""
from __future__ import annotations

import json
import re

import pytest

API = "/api/v1"
LOGS = f"{API}/pest-logs"
AI = f"{API}/ai-responses"
NOBODY = "00000000-0000-4000-8000-000000000000"
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
VIEW_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "CONSULTANT")  # PEST_DISEASE_VIEW (DDL 18 seed)
DENIED_VIEW = ("SALES_MANAGER", "ACCOUNT_MANAGER", "SYS_ADMIN")
REVIEW_ROLES = ("FARM_OWNER", "FARM_MANAGER")  # PEST_DISEASE_APPROVE (CONSULTANT excluded, ADR-0056)
DENIED_REVIEW = ("FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN")
SOURCE_REF = {"institution": "무안군농업기술센터", "document_name": "병해충 방제 지침", "confirmed_date": "2026-11-01"}
ALLOWED_DATA_KEYS = {"crop_code", "growth_stage_code", "pest_code", "severity_level", "occurred_month",
                     "damaged_area_band"}

CLEAN_REPLY = json.dumps({
    "summary": "잎에 병반이 보여 도열병일 가능성을 의심해 볼 수 있습니다.",
    "probable_causes": ["다습한 환경", "질소 과다"],
    "checks": ["이삭목과 잎 병반의 모양을 현장에서 다시 확인하세요", "가까운 농업기술센터에 문의하세요"],
    "confidence": "MEDIUM",
}, ensure_ascii=False)
DOSE_REPLY = json.dumps({
    "summary": "도열병 가능성이 높습니다.",
    "probable_causes": ["다습한 환경"],
    "checks": ["트리사이클라졸 수화제를 1000배로 희석해 10a당 100L 살포하세요"],
    "confidence": "HIGH",
}, ensure_ascii=False)


def tc(*tc_ids: str):
    """``@tc("TC-FR-PEST-02-03-IT")`` runs the test once per case id (the id appears in the test name)."""

    def deco(fn):
        frs = sorted({m.group(1) for t in tc_ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def login(client, user: dict) -> dict[str, str]:
    r = client.post(f"{API}/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def field_errors(resp) -> set[str]:
    return {fe["field"] for fe in resp.json().get("field_errors", [])}


def string_leaves(value) -> list[str]:
    """Every string in a nested structure, keys included."""
    out: list[str] = []
    if isinstance(value, dict):
        for k, v in value.items():
            out.append(str(k))
            out.extend(string_leaves(v))
    elif isinstance(value, list | tuple):
        for v in value:
            out.extend(string_leaves(v))
    elif isinstance(value, str):
        out.append(value)
    return out
