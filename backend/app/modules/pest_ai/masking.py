"""What may leave the server: the six ADR-0103 items, serialised one by one, and the last check before sending
(ADR-0158 #3, ADR-0103).

``build_payload`` never serialises a record: it copies exactly the whitelisted items out of the context handed over by
``pest.pest_context_for_ai`` (+ the growth stage). ``check_payload`` is the second lock: any key
outside the whitelist or
any value shaped like a phone number, resident number, UUID, coordinate, cycle id, e-mail or long
number cancels the call.
A rejection names the kind of problem, never the offending value (it must not reach a log).
"""
from __future__ import annotations

import re
import secrets
from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from app.modules.pest_ai import limits, prompts

# ADR-0103 #1: crop, growth stage, pest code, severity, month of occurrence, damaged-area band.
DATA_KEYS: tuple[str, ...] = (
    "crop_code", "growth_stage_code", "pest_code", "severity_level", "occurred_month", "damaged_area_band",
)
TOP_KEYS = frozenset({"request_no", "prompt_version", "system", "data", "max_tokens"})

_AREA_BANDS: tuple[tuple[float, str], ...] = (
    (100, "UNDER_100"), (500, "100_TO_500"), (1000, "500_TO_1000"), (5000, "1000_TO_5000"),
)
AREA_OVER = "OVER_5000"

_REQUEST_NO_RE = re.compile(r"^R[0-9a-f]{12}$")
_FORBIDDEN_VALUE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("phone", re.compile(r"(?<!\d)0\d{1,2}[-\s.]?\d{3,4}[-\s.]?\d{4}(?!\d)")),
    ("resident_number", re.compile(r"(?<!\d)\d{6}[-\s]?[1-8]\d{6}(?!\d)")),
    ("uuid", re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")),
    ("coordinate", re.compile(r"-?\d{1,3}\.\d{3,}\s*[,/ ]\s*-?\d{1,3}\.\d{3,}")),
    ("crop_cycle_id", re.compile(r"\d{4}-[^\s-]+-[^\s-]+-[^\s-]+-[^\s-]+-\d{4}")),
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")),
    ("long_number", re.compile(r"\d{9,}")),
)


class PayloadRejected(ValueError):
    """The outgoing payload failed the final check; the call is cancelled."""


def new_request_no() -> str:
    """A fresh temporary request number (ADR-0103): random, not UUID-shaped, linkable only through our own log."""
    return "R" + secrets.token_hex(6)


def area_band(damaged_area_m2: float | Decimal | int | None) -> str | None:
    """The damaged area as a band code (ADR-0103: a band, never the number)."""
    if damaged_area_m2 is None:
        return None
    value = float(damaged_area_m2)
    for upper, code in _AREA_BANDS:
        if value < upper:
            return code
    return AREA_OVER


def build_payload(context: Mapping[str, Any], *, request_no: str) -> dict[str, Any]:
    """The request body for the model. Items that are unknown (no growth record, no area) are simply left out."""
    values: dict[str, Any] = {
        "crop_code": context.get("crop_code"),
        "growth_stage_code": context.get("growth_stage_code"),
        "pest_code": context.get("pest_code"),
        "severity_level": context.get("severity_level"),
        "occurred_month": context.get("occurred_month"),
        "damaged_area_band": area_band(context.get("damaged_area_m2")),
    }
    data = {key: str(values[key]) for key in DATA_KEYS if values[key] is not None}
    return {
        "request_no": request_no,
        "prompt_version": prompts.PROMPT_VERSION,
        "system": prompts.SYSTEM_PROMPT,
        "data": data,
        "max_tokens": limits.MAX_TOKENS,
    }


def _scan(kind_of: str, text: str) -> None:
    for kind, pattern in _FORBIDDEN_VALUE_PATTERNS:
        if pattern.search(text):
            raise PayloadRejected(f"the {kind_of} carries a value shaped like a {kind}")


def check_payload(payload: Mapping[str, Any]) -> None:
    """Raise ``PayloadRejected`` unless the payload is exactly the whitelist shape with clean values."""
    extra = set(payload) - TOP_KEYS
    if extra:
        raise PayloadRejected("the payload has a key outside the allowed list")
    request_no = payload.get("request_no")
    if not isinstance(request_no, str) or not _REQUEST_NO_RE.match(request_no):
        raise PayloadRejected("the request number is not a temporary request number")
    data = payload.get("data")
    if not isinstance(data, Mapping):
        raise PayloadRejected("the payload has no data block")
    if set(data) - set(DATA_KEYS):
        raise PayloadRejected("the data block has a key outside the allowed items")
    for value in data.values():
        if not isinstance(value, str):
            raise PayloadRejected("a data item is not a plain string")
        _scan("data item", value)
    for name in ("system", "prompt_version"):
        text = payload.get(name)
        if text is not None:
            if not isinstance(text, str):
                raise PayloadRejected(f"{name} is not text")
            _scan(name, text)
