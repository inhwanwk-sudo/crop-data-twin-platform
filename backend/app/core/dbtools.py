"""Late-bound access to the WO-001 DB tooling (``app.db.conn``).

Imported dynamically so core type-checking does not follow into the psycopg2-based tooling module,
which has no type stubs (``mypy backend/app/core`` is run from the repository root without a config file).
"""
from __future__ import annotations

import importlib
from typing import Any


def conn_module() -> Any:
    return importlib.import_module("app.db.conn")
