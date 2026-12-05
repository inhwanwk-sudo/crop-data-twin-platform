"""Find agrochemical / fertiliser claims in an advice text (FR-PEST-03, ADR-0158 #4).

A claim is a dose or dilution figure with its unit (``1000배``, ``100 L``, ``3kg``, ``10a당``) or a
formulation / ingredient
word (``수화제``, ``유효성분``, ``희석``). The match is a heuristic by design: the prompt forbids products
and doses, the
disclaimer is always shown, and anything found here is routed to OFFICIAL_SOURCE_REQUIRED and shown
as unreviewed. A bare
product name with none of these cues cannot be recognised without a product list (none is
approved); that residual risk is
covered by the always-on disclaimer, not by this check (see RESULT-WO-403).
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

_DOSE = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:배액|배|a당|ha당|ppm|mg|kg|그램|리터|㎖|ℓ|cc|mL|ml|(?:L|g)(?![A-Za-z]))", re.IGNORECASE
)
_FORMULATION = re.compile(
    r"액상수화제|수화제|미탁제|캡슐현탁제|수용제|훈증제|유제|입제|분제|액제|유효성분|성분명|제품명|살포량|희석"
)
KIND_DOSE, KIND_FORMULATION = "DOSE", "FORMULATION"


def _texts(advice: Mapping[str, Any]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    summary = advice.get("summary")
    if isinstance(summary, str):
        out.append(("summary", summary))
    for name in ("probable_causes", "checks"):
        items = advice.get(name)
        if isinstance(items, list):
            out.extend((f"{name}[{i}]", t) for i, t in enumerate(items) if isinstance(t, str))
    return out


def find_agrochemical_values(advice: Mapping[str, Any]) -> list[dict[str, str]]:
    """``[{"path", "kind", "text"}]`` for every claim; empty when the advice has none."""
    found: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for path, text in _texts(advice):
        for kind, pattern in ((KIND_DOSE, _DOSE), (KIND_FORMULATION, _FORMULATION)):
            for match in pattern.finditer(text):
                snippet = match.group(0).strip()
                if (path, snippet) not in seen:
                    seen.add((path, snippet))
                    found.append({"path": path, "kind": kind, "text": snippet})
    return found
