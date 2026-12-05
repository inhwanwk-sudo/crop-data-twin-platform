"""Orphan temporary-schema sweep (WO-001). Only names matching ^test_[0-9a-f]{8}$ are ever considered.

Default: list and report (exit 1 if any exist). ``--drop`` drops them (DROP SCHEMA ... CASCADE), but the
schema named by DEV_SCHEMA is kept unless ``--include-dev`` is given. Note: parallel work orders may own
live schemas; run ``--drop`` only when no other test session is running.
"""
from __future__ import annotations

import argparse
import os

from .conn import SCHEMA_RE, admin_connect, drop_schema, load_env


def list_test_schemas() -> list[str]:
    conn = admin_connect()
    try:
        cur = conn.cursor()
        cur.execute("SELECT nspname FROM pg_namespace WHERE nspname ~ '^test_[0-9a-f]{8}$' ORDER BY 1")
        names = [r[0] for r in cur.fetchall() if SCHEMA_RE.fullmatch(r[0])]
        cur.close()
        return names
    finally:
        conn.rollback()
        conn.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--drop", action="store_true")
    ap.add_argument("--include-dev", action="store_true", help="also drop the DEV_SCHEMA schema")
    args = ap.parse_args(argv)
    load_env()
    dev = os.environ.get("DEV_SCHEMA")
    names = list_test_schemas()
    if not args.drop:
        print(f"orphan test_* schemas: {len(names)}")
        for n in names:
            print(n)
        return 0 if not names else 1
    dropped = 0
    for n in names:
        if n == dev and not args.include_dev:
            print(f"kept (DEV_SCHEMA): {n}")
            continue
        drop_schema(n)
        dropped += 1
        print(f"dropped: {n}")
    print(f"dropped {dropped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
