"""JWT signing-key strength at start-up (QA-D-003, ADR-0081 #9). No database."""
from __future__ import annotations

import pytest
from app.core.config import JWT_MIN_KEY_LENGTH, ConfigError, Settings

DB = {"DATABASE_URL": "postgresql://u:p@h/d"}


# @trace FR-AUTH-13
def test_strict_from_env_rejects_missing_key():
    with pytest.raises(ConfigError, match="JWT_SECRET_KEY"):
        Settings.from_env(DB, require_jwt_key=True)


# @trace FR-AUTH-13
def test_strict_from_env_rejects_weak_key_without_echoing_it():
    weak = "short-key-123"
    with pytest.raises(ConfigError) as e:
        Settings.from_env({**DB, "JWT_SECRET_KEY": weak}, require_jwt_key=True)
    assert weak not in str(e.value) and str(JWT_MIN_KEY_LENGTH) in str(e.value)


# @trace FR-AUTH-13
def test_strict_from_env_accepts_a_strong_key_and_default_mode_is_unchanged():
    key = "k" * JWT_MIN_KEY_LENGTH
    assert Settings.from_env({**DB, "JWT_SECRET_KEY": key}, require_jwt_key=True).jwt_secret_key == key
    assert Settings.from_env(DB).jwt_secret_key is None  # non-strict default (core tests rely on it)


# @trace FR-AUTH-13
def test_validate_method_on_instances():
    Settings(database_url="x", jwt_secret_key="k" * JWT_MIN_KEY_LENGTH).validate_jwt_key()
    for bad in (None, "", "k" * (JWT_MIN_KEY_LENGTH - 1)):
        with pytest.raises(ConfigError):
            Settings(database_url="x", jwt_secret_key=bad).validate_jwt_key()
