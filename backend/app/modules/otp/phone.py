"""Phone number handling shared by OTP, sign-up and user search (ADR-0092 section 5, ADR-0093 section 4).

Stored form: digits only (``01012345678``), the form of ``app_user.phone_number`` (UNIQUE). Input may carry hyphens
(``010-1234-5678``). Masking lives in ``app.core.masking.mask_phone`` (ADR-0172 #4). A raw number is never logged.
"""
from __future__ import annotations

import re

_PHONE_RE = re.compile(r"^010-?(\d{4})-?(\d{4})$")


def normalize_phone(raw: str) -> str:
    """Return the digits-only form or raise ValueError (format: 010-XXXX-XXXX, hyphens optional)."""
    m = _PHONE_RE.fullmatch(raw.strip())
    if m is None:
        raise ValueError("휴대폰번호는 010-XXXX-XXXX 형식이어야 합니다")
    return "010" + m.group(1) + m.group(2)
