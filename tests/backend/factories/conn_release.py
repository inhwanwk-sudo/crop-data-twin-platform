"""Connection hygiene for one-process runs of the whole suite (QA-D-072).

Session fixtures of every test folder keep an engine and an admin connection until the end of the session, so a run of
``pytest tests/backend tests/qa`` piled up past PostgreSQL's ``max_connections``. Engines and admin connections made
through ``app.core.db.build_engine`` / ``app.db.conn.admin_connect`` are tracked here and released when the run moves
to another test folder group (folders run contiguously, so the previous group no longer needs them). Engines re-open
connections on demand; a released admin connection is never reused because its folder is finished.
Pools keep SQLAlchemy's 5 / 10 (``DB_POOL_SIZE`` / ``DB_MAX_OVERFLOW`` can lower them): a 2/2 cap deadlocked
the 6-thread race tests (barrier + pool wait), so release per folder group is the actual fix.
"""
from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any

_ENGINES: list[Any] = []
_ADMIN: list[Any] = []
_state: dict[str, str | None] = {"group": None, "patched": None}
ROOT = Path(__file__).resolve().parents[3]


def install() -> None:
    if _state["patched"]:
        return
    _state["patched"] = "1"
    from app.core import db as core_db
    from app.db import conn as db_conn

    orig_engine, orig_admin = core_db.build_engine, db_conn.admin_connect

    def build_engine(settings: Any) -> Any:
        eng = orig_engine(settings)
        _ENGINES.append(eng)
        return eng

    def admin_connect(schema: str | None = None) -> Any:
        c = orig_admin(schema)
        _ADMIN.append(c)
        return c

    core_db.build_engine = build_engine  # type: ignore[assignment]
    db_conn.admin_connect = admin_connect  # type: ignore[assignment]


def release_all() -> None:
    for e in _ENGINES:
        with contextlib.suppress(Exception):
            e.dispose()
    for c in _ADMIN:
        with contextlib.suppress(Exception):
            if not c.closed:
                c.close()
    _ENGINES.clear()
    _ADMIN.clear()


def enter(path: Path) -> None:
    """Call before each test: release the previous folder group's connections when the group changes."""
    try:
        rel = path.resolve().relative_to(ROOT).parts
    except ValueError:
        return
    # tests/qa shares session fixtures (qa_schema, world) across its files: one group for the whole folder.
    group = "/".join(rel[:4]) if rel[:3] == ("tests", "backend", "integration") else "/".join(rel[:2])
    if _state["group"] is not None and group != _state["group"]:
        release_all()
    _state["group"] = group
