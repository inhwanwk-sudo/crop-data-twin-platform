"""Connection helpers for DB tooling (WO-001, ADR-0088, PD-21).

Rules enforced here:
- Only schemas named ``test_<8 hex>`` may be created, migrated, granted on or dropped by tooling.
- Connections always use ``search_path=<schema>,public`` so extension functions resolve from public.
- Connection strings and passwords are never printed or logged.
"""
from __future__ import annotations

import os
import re
import secrets
from pathlib import Path
from typing import Any

import psycopg2  # type: ignore[import-untyped,unused-ignore]
from psycopg2 import sql  # type: ignore[import-untyped,unused-ignore]
from sqlalchemy.engine import make_url

SCHEMA_RE = re.compile(r"^test_[0-9a-f]{8}$")
ROOT = Path(__file__).resolve().parents[3]


class SchemaNameError(ValueError):
    pass


def guard_schema(name: str) -> str:
    """Return *name* if it matches ^test_[0-9a-f]{8}$, otherwise refuse (public etc. are always refused)."""
    if not isinstance(name, str) or not SCHEMA_RE.fullmatch(name):
        raise SchemaNameError("schema name must match ^test_[0-9a-f]{8}$")
    return name


def new_schema_name() -> str:
    return "test_" + secrets.token_hex(4)


def load_env() -> None:
    """Load ROOT/.env into os.environ without overriding existing variables (values are never printed)."""
    p = ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _connect(var: str, schema: str | None) -> Any:
    load_env()
    raw = os.environ.get(var)
    if not raw:
        raise RuntimeError(f"environment variable {var} is not set")
    url = make_url(raw)
    kwargs: dict[str, Any] = dict(
        host=url.host, port=url.port, user=url.username, password=url.password, dbname=url.database,
        client_encoding="UTF8",
    )
    if schema is not None:
        kwargs["options"] = f"-c search_path={guard_schema(schema)},public"
    try:
        return psycopg2.connect(**{k: v for k, v in kwargs.items() if v is not None})
    except UnicodeDecodeError as exc:
        # QA-D-072: a server error message in a non-UTF-8 locale (cp949 "too many clients" ...) cannot be decoded by
        # libpq's client encoding; report the failure instead of the decoding error. No connection detail is echoed.
        raise RuntimeError(
            f"DB connection failed (server message is not UTF-8; check max_connections / lc_messages): {var}"
        ) from exc


def admin_connect(schema: str | None = None) -> Any:
    """Connect with TEST_DB_ADMIN_URL (farm_db_admin). With *schema*, search_path=<schema>,public."""
    return _connect("TEST_DB_ADMIN_URL", schema)


def app_connect(schema: str) -> Any:
    """Connect as the application account (DATABASE_URL) bound to a guarded temporary schema only."""
    return _connect("DATABASE_URL", schema)


class DevSchemaMissing(RuntimeError):
    pass


def app_search_path_options(env: dict | None = None) -> str:
    """libpq ``options`` for the dev server engine: ``-c search_path=<DEV_SCHEMA>,public``.

    No public fallback: without DEV_SCHEMA any DB-using development feature must refuse to start.
    """
    load_env()
    e = os.environ if env is None else env
    name = e.get("DEV_SCHEMA")
    if not name:
        raise DevSchemaMissing("DEV_SCHEMA is not set; DB-backed development features refuse to start (no public fallback)")
    return f"-c search_path={guard_schema(name)},public"


def schema_exists(conn: Any, name: str) -> bool:
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", (name,))
    ok = cur.fetchone() is not None
    cur.close()
    return ok


def create_schema_on(conn: Any, name: str, comment: str | None = None) -> None:
    guard_schema(name)
    cur = conn.cursor()
    cur.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
    if comment:
        cur.execute(sql.SQL("COMMENT ON SCHEMA {} IS %s").format(sql.Identifier(name)), (comment,))
    cur.close()
    conn.commit()


def drop_schema(name: str) -> None:
    """DROP SCHEMA <name> CASCADE through the admin account. Guarded by the name pattern."""
    guard_schema(name)
    conn = admin_connect()
    try:
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(name)))
        cur.close()
    finally:
        conn.close()
