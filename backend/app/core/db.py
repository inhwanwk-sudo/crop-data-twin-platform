"""SQLAlchemy Core engine and request-scoped transaction (WO-002, ADR-0088, PD-21).

The engine connects as the application account (DATABASE_URL) with
``search_path=<DEV_SCHEMA>,public``. Without a valid DEV_SCHEMA nothing connects (no public fallback).
Creating the engine does not open a connection.
"""
from __future__ import annotations

import os
from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection, Engine

from app.core.config import Settings
from app.core.dbtools import conn_module


def _env_int(name: str, default: int) -> int:
    """Pool bound from the environment (defaults are SQLAlchemy's own 5 / 10); a bad value falls back to the default."""
    try:
        return max(0, int(os.environ.get(name, default)))
    except ValueError:
        return default


def build_engine(settings: Settings) -> Engine:
    options: str = conn_module().app_search_path_options({"DEV_SCHEMA": settings.dev_schema or ""})
    return create_engine(
        settings.database_url, connect_args={"options": options}, pool_pre_ping=True,
        pool_size=_env_int("DB_POOL_SIZE", 5), max_overflow=_env_int("DB_MAX_OVERFLOW", 10),  # QA-D-072: bounded pool
    )


def get_engine(request: Request) -> Engine:
    """Lazily build and cache the engine on app.state (first DB-using request)."""
    state = request.app.state
    if getattr(state, "engine", None) is None:
        state.engine = build_engine(state.settings)
    engine: Engine = state.engine
    return engine


def db_conn(request: Request) -> Iterator[Connection]:
    """FastAPI dependency: one transaction per request. Commit on success, rollback on any exception."""
    with get_engine(request).begin() as conn:
        yield conn
