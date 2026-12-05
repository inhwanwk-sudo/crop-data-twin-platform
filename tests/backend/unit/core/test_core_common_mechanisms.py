"""WO-005 unit tests: reason validation, period helper, JSON conversion and start-up key validation (QA-D-003)."""
from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest


class _Body:
    def __init__(self, reason):
        self.reason = reason


@pytest.mark.parametrize("body", [{}, {"reason": None}, {"reason": ""}, {"reason": "   \t\n"}, {"reason": 5}])
def test_require_reason_rejects_missing_blank_or_non_text(body):
    from app.core.cancel import require_reason
    from app.core.errors import AppError

    with pytest.raises(AppError) as e:
        require_reason(body)
    assert e.value.status_code == 400 and e.value.error_code == "VALIDATION_FAILED"
    assert [fe.field for fe in e.value.field_errors] == ["reason"]


def test_require_reason_accepts_dict_and_object_and_strips():
    from app.core.cancel import require_reason

    assert require_reason({"reason": "  오입력 정정 "}) == "오입력 정정"
    assert require_reason(_Body("x")) == "x"


def test_require_reason_rejects_object_without_reason_attribute():
    from app.core.cancel import require_reason
    from app.core.errors import AppError

    with pytest.raises(AppError):
        require_reason(object())


def test_to_jsonable_handles_uuid_decimal_datetime_date_and_nesting():
    from app.core.audit import to_jsonable

    u = uuid.uuid4()
    out = to_jsonable({"u": u, "d": Decimal("1.50"), "t": datetime(2026, 1, 2, 3, 4, tzinfo=UTC), "x": date(2026, 1, 2),
                       "l": [u, {"n": None}]})
    assert out["u"] == str(u) and out["d"] == 1.5 and out["x"] == "2026-01-02" and out["l"][0] == str(u)
    assert out["t"].startswith("2026-01-02T03:04")


def test_period_helper_formats_and_validates():
    from app.core.close_guard import year_month_of

    assert year_month_of("2026-10") == "2026-10"
    assert year_month_of(date(2026, 3, 9)) == "2026-03"
    assert year_month_of(datetime(2026, 12, 31, 23, 0, tzinfo=UTC)) == "2026-12"
    for bad in ("2026-00", "2026-13", "26-10", "2026/10", ""):
        with pytest.raises(ValueError):
            year_month_of(bad)


# ---- QA-D-003: start-up wiring -----------------------------------------------------------------------------
def test_create_app_fails_at_startup_without_signing_key(settings):
    from app.core.config import ConfigError
    from app.main import create_app

    with pytest.raises(ConfigError):
        create_app(settings=replace(settings, jwt_secret_key=None))


def test_create_app_fails_at_startup_with_weak_key_and_never_echoes_it(settings):
    from app.core.config import ConfigError
    from app.main import create_app

    weak = "short-weak-key"
    with pytest.raises(ConfigError) as e:
        create_app(settings=replace(settings, jwt_secret_key=weak))
    assert weak not in str(e.value)


def test_create_app_starts_with_a_strong_key(settings):
    from app.main import create_app

    assert create_app(settings=settings).state.settings.jwt_secret_key == settings.jwt_secret_key


# ---- audit key split (DDL 21, ADR-0164): UUID -> entity_id, string key -> entity_ref -----------------------------
def test_split_entity_key_uuid_goes_to_entity_id():
    from app.core.audit import split_entity_key

    u = uuid.uuid4()
    assert split_entity_key(u) == (u, None)
    assert split_entity_key(str(u)) == (u, None)


def test_split_entity_key_text_goes_to_entity_ref():
    from app.core.audit import split_entity_key

    ref = "2026-F00001-RICE-V00001-TRANSPLANT_GENERAL-0001"
    assert split_entity_key(ref) == (None, ref)


@pytest.mark.parametrize("bad", [None, "", "  ", 7, b"x", 1.5])
def test_split_entity_key_rejects_empty_or_other_types(bad):
    from app.core.audit import split_entity_key

    with pytest.raises(ValueError):
        split_entity_key(bad)  # type: ignore[arg-type]
