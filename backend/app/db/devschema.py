"""Development-server schema (WO-001): ``python -m app.db.devschema create|drop|grant``.

``create`` makes ``test_<8 hex>`` with the admin account, applies DDL 001+004..025, then grants the application
account ``farm_app_user`` USAGE and table/sequence privileges on THAT schema only (never on public).
The schema name is printed; put it in the local, git-ignored ``.env`` as DEV_SCHEMA (the tool does not edit .env).

Grants (ADR-0019, TC-DB-06): SELECT/INSERT/UPDATE on all tables, USAGE/SELECT on sequences, and DELETE only on
``idempotency_key`` (ADR-0157 sweep). This is stricter than DDL 001's public grants (which include DELETE).
"""
from __future__ import annotations

import argparse
import os
import sys
from typing import Any

from psycopg2 import sql  # type: ignore[import-untyped,unused-ignore]

from .conn import admin_connect, drop_schema, guard_schema, load_env, new_schema_name, schema_exists
from .migrate import apply_all, create_schema

APP_ROLE = "farm_app_user"


def grant_app_user(conn: Any, schema: str) -> None:
    guard_schema(schema)
    cur = conn.cursor()
    s = sql.Identifier(schema)
    r = sql.Identifier(APP_ROLE)
    cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(s, r))
    cur.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA {} TO {}").format(s, r))
    cur.execute(sql.SQL("GRANT DELETE ON {}.idempotency_key TO {}").format(s, r))
    cur.execute(sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {} TO {}").format(s, r))
    cur.close()


def create_dev_schema() -> str:
    name = new_schema_name()
    create_schema(name)
    try:
        apply_all(name)
        conn = admin_connect(name)
        try:
            grant_app_user(conn, name)
            conn.commit()
        finally:
            conn.close()
    except Exception:
        drop_schema(name)
        raise
    return name


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["create", "drop", "grant"])
    ap.add_argument("--schema", help="for drop/grant; default DEV_SCHEMA")
    args = ap.parse_args(argv)
    load_env()
    if args.action == "create":
        try:
            name = create_dev_schema()
        except Exception as e:  # noqa: BLE001
            print(f"FAILED: {type(e).__name__}: {str(e)[:300]}", file=sys.stderr)
            return 1
        print(f"created {name}; set DEV_SCHEMA={name} in the local .env (git-ignored)")
        return 0
    target: str | None = args.schema or os.environ.get("DEV_SCHEMA")
    if not target:
        print("no schema given and DEV_SCHEMA is not set", file=sys.stderr)
        return 2
    name = target
    try:
        guard_schema(name)
    except ValueError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    if args.action == "drop":
        drop_schema(name)
        print(f"dropped {name}")
        return 0
    conn = admin_connect(name)
    try:
        if not schema_exists(conn, name):
            print("schema does not exist", file=sys.stderr)
            return 1
        grant_app_user(conn, name)
        conn.commit()
    finally:
        conn.close()
    print(f"granted on {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
