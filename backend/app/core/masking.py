"""One masking rule for phone numbers and external identifiers (ADR-0172 #4, QA-D-037; FR-AUTH-08/14, ADR-0020/0030).

Replaces ``otp.phone.mask_phone``, ``invitation.schemas.mask_phone``, ``user_role.masking.mask_identifier`` and
``verification.masking.mask_for_storage``. Rule for abnormal input: the safe side wins and the raw value is never
returned.

* ``mask_phone``: ``None``/empty -> ``None``; exactly 11 digits (after dropping non-digits) -> ``010-****-5678``;
  anything else (short, long, non-digit) -> ``****``.
* ``mask_identifier``: ``None`` -> ``None``, empty -> empty. A resident number is hidden completely; other numbers keep
  their last 4 alphanumerics (half of a value with fewer than 8; ``*`` counts as a masked
  alphanumeric). Always applied, also to already masked text (a stray
  ``*`` is no proof of masking); applying it twice gives the same result. Separators stay; if nothing was hidden the
  result is all ``*``.
"""
from __future__ import annotations

import re

MASK_CHAR = "*"
RESIDENT_ID = "RESIDENT_ID"
_SAFE_PHONE = "****"


def mask_phone(stored: str | None) -> str | None:
    if not stored:
        return None
    digits = re.sub(r"\D", "", stored)
    if len(digits) == 11:
        return f"{digits[:3]}-****-{digits[7:]}"
    return _SAFE_PHONE


def mask_identifier(value: str | None, verification_type: str | None = None) -> str | None:
    if value is None or value == "":
        return value
    # an existing mask character counts as a masked alphanumeric, so masking twice changes nothing
    positions = [i for i, ch in enumerate(value) if ch.isalnum() or ch == MASK_CHAR]
    n = len(positions)
    keep = 0 if verification_type == RESIDENT_ID else (4 if n >= 8 else n // 2)
    hide = set(positions[: n - keep])
    out = "".join(MASK_CHAR if i in hide else ch for i, ch in enumerate(value))
    return out if MASK_CHAR in out else MASK_CHAR * len(out)
