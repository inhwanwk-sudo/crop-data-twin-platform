"""Environment-based settings (WO-002). Only variable NAMES appear here; values come from the environment/.env.

Secrets are excluded from ``repr`` and never put into error messages.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

REQUIRED_VARS = ("DATABASE_URL",)

# HS256 needs a key of at least 256 bits; 32 characters of a random token is the floor (QA-D-003, ADR-0081 #9).
JWT_MIN_KEY_LENGTH = 32


class ConfigError(RuntimeError):
    """Raised at start-up when a required environment variable is missing or empty."""


@dataclass(frozen=True)
class Settings:
    database_url: str = field(repr=False)
    dev_schema: str | None = None
    jwt_secret_key: str | None = field(default=None, repr=False)
    upload_root: str | None = None

    def validate_jwt_key(self) -> None:
        """Fail immediately when the signing key is missing or weak. The key value is never put in the message."""
        key = self.jwt_secret_key
        if not key:
            raise ConfigError(f"JWT_SECRET_KEY is missing; set a random key of {JWT_MIN_KEY_LENGTH}+ characters")
        if len(key) < JWT_MIN_KEY_LENGTH:
            raise ConfigError(f"JWT_SECRET_KEY is too short; at least {JWT_MIN_KEY_LENGTH} characters are required")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None, *, require_jwt_key: bool = False) -> Settings:
        """Build settings from *env* (default: process environment after loading ``.env`` without override)."""
        if env is None:
            import os

            from app.core.dbtools import conn_module

            conn_module().load_env()
            env = os.environ
        missing = [n for n in REQUIRED_VARS if not env.get(n)]
        if missing:
            raise ConfigError("missing required environment variable(s): " + ", ".join(missing))
        settings = cls(
            database_url=env["DATABASE_URL"],
            dev_schema=env.get("DEV_SCHEMA") or None,
            jwt_secret_key=env.get("JWT_SECRET_KEY") or None,
            upload_root=env.get("UPLOAD_ROOT") or None,
        )
        if require_jwt_key:
            settings.validate_jwt_key()
        return settings
