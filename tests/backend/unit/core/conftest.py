"""Fixtures for core unit tests (WO-002). No database is touched here."""
from __future__ import annotations

import secrets

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture()
def settings() -> Settings:
    # Dummy, non-secret test values; the engine is never connected in unit tests. The signing key is random per
    # run because create_app validates it at start-up (QA-D-003).
    return Settings(
        database_url="postgresql://u:x@localhost:5432/none", dev_schema=None, jwt_secret_key=secrets.token_urlsafe(48)
    )


@pytest.fixture()
def make_client(settings: Settings):
    def _make(**kw) -> TestClient:
        raise_exc = kw.pop("raise_server_exceptions", True)
        app = create_app(settings=settings, **kw)
        return TestClient(app, raise_server_exceptions=raise_exc)

    return _make
