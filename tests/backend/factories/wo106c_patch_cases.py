"""Shared driver for the corrected PATCH cases (qa 2026-11-19, WO-106c; PD-07 / ADR-0166 partial update).

Case text (TC-FR-MASTER-01-05/-10/-12, 02-05, 05-02, 07-03, FIELD-02-02, 03-02, 04-03): from a normal body
  1. omit the fields one at a time          -> 2xx, the omitted field keeps its value (a body with no field: 2xx, no change)
  2. put a format/range violation per field -> 400 VALIDATION_FAILED, the field is in field_errors, nothing changes
  3. put an explicit null per field         -> 400 VALIDATION_FAILED, the field is in field_errors, nothing changes
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any


def check_patch_case(
    client: Any,
    headers: dict[str, str],
    *,
    make: Callable[[int], dict],
    url: Callable[[dict], str],
    normal: Callable[[int], dict],
    bad: dict[str, Any],
    snapshot: Callable[[dict], Any],
    params: dict[str, str] | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """``make(i)`` creates a fresh resource (its JSON is the "before" view); ``normal(i)`` is a valid PATCH body whose
    values all differ from the created ones; ``snapshot(res)`` returns the stored row (compared before/after).
    ``extra`` is added to every request body only (never compared): WO-436 passes ``{"reason": ...}`` for the corrections
    that require one (ADR-0182 decision 1); the default leaves every other caller unchanged."""
    n = 0
    add = extra or {}
    fields = list(normal(0))

    # 1. omit one field at a time (a fresh resource each time) and finally every field
    for omitted in fields:
        n += 1
        res = make(n)
        body = {k: v for k, v in normal(n).items() if k != omitted}
        r = client.patch(url(res), json={**body, **add}, headers=headers, params=params)
        assert 200 <= r.status_code < 300, (omitted, r.status_code, r.text)
        out = r.json()
        assert out[omitted] == res[omitted], f"omitted field {omitted} must keep its value"
        for k, v in body.items():
            assert out[k] == v, (k, out[k], v)  # the other fields were applied
    n += 1
    res = make(n)
    before = snapshot(res)
    r = client.patch(url(res), json={**add}, headers=headers, params=params)
    assert 200 <= r.status_code < 300, r.text
    assert {k: r.json()[k] for k in fields} == {k: res[k] for k in fields}
    after = snapshot(res)
    assert _strip(after) == _strip(before)

    # 2. format / range violations, 3. explicit null: 400 and no change
    attempts = [(f, v) for f, v in bad.items()] + [(f, None) for f in fields]
    for field, value in attempts:
        n += 1
        res = make(n)
        before = snapshot(res)
        r = client.patch(url(res), json={field: value, **add}, headers=headers, params=params)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (field, value, r.text)
        assert field in {fe["field"] for fe in r.json()["field_errors"]}, (field, value, r.json())
        assert _strip(snapshot(res)) == _strip(before), (field, value)


def _strip(row: Any) -> Any:
    """A no-op PATCH may touch the audit columns; compare the business columns only."""
    if isinstance(row, list):
        return [_strip(r) for r in row]
    if isinstance(row, dict):
        return {k: v for k, v in row.items() if k not in ("updated_at", "updated_by")}
    return row
