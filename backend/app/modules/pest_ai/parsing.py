"""Read the model's JSON answer (ADR-0158 #4): summary, probable causes, checks, confidence.

``confidence`` HIGH/MEDIUM/LOW (or A/B/C) becomes the DDL value A/B/C. Anything unusable is an ``AdviceParseError``;
the caller retries once and then reports the advice as failed. A missing or unknown confidence is a parse failure, not a
guess: the answer must state how sure it is.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

_CONFIDENCE = {"HIGH": "A", "MEDIUM": "B", "LOW": "C", "A": "A", "B": "B", "C": "C"}
_FENCE_RE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$")
MAX_ITEMS, MAX_ITEM_LEN, MAX_SUMMARY_LEN = 20, 500, 2000


class AdviceParseError(ValueError):
    """The answer is not the agreed JSON shape."""


@dataclass(frozen=True)
class ParsedAdvice:
    summary: str
    probable_causes: list[str]
    checks: list[str]
    confidence_level: str

    def as_dict(self) -> dict[str, Any]:
        return {"summary": self.summary, "probable_causes": list(self.probable_causes), "checks": list(self.checks)}


def _text_list(value: Any, name: str) -> list[str]:
    if not isinstance(value, list) or len(value) > MAX_ITEMS:
        raise AdviceParseError(f"{name} must be a short list")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise AdviceParseError(f"{name} must hold text only")
        text = item.strip()
        if text:
            out.append(text[:MAX_ITEM_LEN])
    return out


def parse_advice(raw: str) -> ParsedAdvice:
    text = _FENCE_RE.sub("", (raw or "").strip()).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise AdviceParseError("no JSON object in the answer")
    try:
        data = json.loads(text[start:end + 1])
    except ValueError:
        raise AdviceParseError("the answer is not valid JSON") from None
    if not isinstance(data, dict):
        raise AdviceParseError("the answer is not a JSON object")
    summary = data.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise AdviceParseError("summary is missing")
    causes = _text_list(data.get("probable_causes"), "probable_causes")
    checks = _text_list(data.get("checks"), "checks")
    confidence = data.get("confidence")
    level = _CONFIDENCE.get(confidence.strip().upper()) if isinstance(confidence, str) else None
    if level is None:
        raise AdviceParseError("confidence is missing or unknown")
    return ParsedAdvice(summary.strip()[:MAX_SUMMARY_LEN], causes, checks, level)
