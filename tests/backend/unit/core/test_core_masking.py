"""Single masking rule for phone numbers and external identifiers (WO-105b, QA-D-037, ADR-0172 #4).

Raw input must never come back from a masking function: abnormal input (empty, short, None, non-digit) gets the
safe-side result.

@trace FR-AUTH-14
@trace FR-AUTH-08
"""
from __future__ import annotations

import pytest
from app.core.masking import mask_identifier, mask_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("01012345678", "010-****-5678"),
        ("010-1234-5678", "010-****-5678"),
        (None, None),
        ("", None),
        ("0101234567", "****"),  # 10 digits: not a stored form, fully hidden
        ("0101", "****"),  # short value is not echoed (the old otp rule returned it unmasked)
        ("123", "****"),
        ("abcd", "****"),  # no digits but not empty: hidden, never echoed
        ("   ", "****"),
        ("0101234567890123", "****"),
    ],
)
def test_mask_phone_single_rule(raw, expected):
    assert mask_phone(raw) == expected


@pytest.mark.parametrize("raw", ["0101", "01012", "0101234567", "abcd1234", "xx"])
def test_mask_phone_never_contains_the_raw_value(raw):
    out = mask_phone(raw)
    assert out is not None and raw not in out and "*" in out


@pytest.mark.parametrize(
    ("raw", "vt", "expected"),
    [
        ("123-45-67890", "FARM_BUSINESS_REG_NO", "***-**-*7890"),
        ("1234567890123", "RESIDENT_ID", "*************"),
        ("900101-1234567", "RESIDENT_ID", "******-*******"),
        ("1234567890", None, "******7890"),
        ("1234", "FARM_BUSINESS_REG_NO", "**34"),  # short: half kept
        ("ab", "FARM_BUSINESS_REG_NO", "*b"),
        ("a", None, "*"),
        ("---", None, "***"),  # nothing to hide, still visibly masked
        ("", None, ""),
        (None, None, None),
    ],
)
def test_mask_identifier_single_rule(raw, vt, expected):
    assert mask_identifier(raw, vt) == expected


@pytest.mark.parametrize(
    ("raw", "vt"),
    [("123-45-67890", "FARM_BUSINESS_REG_NO"), ("1234567890123", "RESIDENT_ID"), ("1234", None), ("abc*defgh12", None)],
)
def test_mask_identifier_is_idempotent_and_hides_a_partially_starred_value(raw, vt):
    once = mask_identifier(raw, vt)
    assert once is not None and mask_identifier(once, vt) == once


def test_a_value_with_a_stray_star_is_still_masked():
    # the old read-side shortcut ("contains * -> already masked") let this through raw
    assert mask_identifier("1234567*90", None) == "******7*90"
