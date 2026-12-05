"""DDL file runner (PD-04, PD-21; WO-001).

Applies ``database/ddl/NNN_*.sql`` in number order (001, 004..025) into a temporary schema ``test_<8 hex>``.
The DDL files are never modified; this runner adapts them at read time:

* 001: lines for CREATE ROLE / CREATE DATABASE / \\connect / GRANT / ALTER DEFAULT PRIVILEGES /
  CREATE EXTENSION / ``CREATE SCHEMA IF NOT EXISTS public`` are skipped (roles, database and extensions
  already exist; tooling has no superuser). The skipped lines are reported.
* any other file containing such a line is refused (unexpected, needs a design review).
* top-level ``BEGIN;`` / ``COMMIT;`` lines are removed; each file runs as ONE transaction opened here
  (so files without BEGIN/COMMIT, 001 and 004~008, are atomic too, and no double BEGIN occurs).
* search_path is ``<schema>,public``. A catalog fingerprint of ``public`` is compared before commit; if a
  file would alter anything in public the transaction is rolled back and the run stops.
* history table ``schema_migrations(filename, sha256, applied_at)`` lives inside the temporary schema.

CLI: ``python -m app.db.migrate --schema test_xxxxxxxx [--create] [--upto N] [--force]``
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path
from typing import Any

from psycopg2 import sql  # type: ignore[import-untyped,unused-ignore]

from .conn import ROOT, admin_connect, create_schema_on, guard_schema, new_schema_name, schema_exists

DDL_DIR = ROOT / "database" / "ddl"
FILE_RE = re.compile(r"^(\d{3})_.*\.sql$")
SKIP_START = re.compile(
    r"^(CREATE\s+ROLE\b|CREATE\s+DATABASE\b|\\connect\b|GRANT\s|ALTER\s+DEFAULT\s+PRIVILEGES\b|CREATE\s+EXTENSION\b"
    r"|CREATE\s+SCHEMA\s+IF\s+NOT\s+EXISTS\s+public\b)",
    re.IGNORECASE,
)
TX_LINE = re.compile(r"^(BEGIN|COMMIT);\s*$", re.IGNORECASE)

PUBLIC_FINGERPRINT_SQL = """
SELECT md5(coalesce(string_agg(x, '|' ORDER BY x), '')) FROM (
  SELECT table_name||'.'||column_name||':'||data_type||':'||is_nullable||':'||coalesce(column_default,'') AS x
    FROM information_schema.columns WHERE table_schema='public'
  UNION ALL
  SELECT (SELECT relname FROM pg_class WHERE oid=conrelid)||':'||conname||':'||replace(pg_get_constraintdef(oid), 'public.', '')
    FROM pg_constraint WHERE connamespace='public'::regnamespace
  UNION ALL
  SELECT replace(indexdef, 'public.', '') FROM pg_indexes WHERE schemaname='public'
) s
"""


class MigrationError(RuntimeError):
    pass


def ddl_files(ddl_dir: Path | None = None) -> list[Path]:
    d = ddl_dir or DDL_DIR
    files = [p for p in d.iterdir() if FILE_RE.match(p.name)]
    return sorted(files, key=lambda p: p.name)


def file_number(p: Path) -> int:
    return int(FILE_RE.match(p.name).group(1))  # type: ignore[union-attr]


def sha256_of(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def prepare_sql(path: Path) -> tuple[str, list[tuple[int, str]]]:
    """Return (sql_to_run, skipped_lines[(line_no, text)]) for one DDL file."""
    lines = path.read_text(encoding="utf-8").splitlines()
    is_base = file_number(path) == 1
    out: list[str] = []
    skipped: list[tuple[int, str]] = []
    in_skipped_stmt = False
    for i, line in enumerate(lines, 1):
        if in_skipped_stmt or SKIP_START.match(line):
            if not is_base:
                raise MigrationError(f"{path.name}:{i}: unexpected environment statement: {line.strip()[:60]}")
            skipped.append((i, line))
            in_skipped_stmt = not line.rstrip().endswith(";") and not line.lstrip().startswith("\\")
            continue
        if TX_LINE.match(line):
            continue
        out.append(line)
    return "\n".join(out) + "\n", skipped


def create_schema(name: str) -> None:
    conn = admin_connect()
    try:
        create_schema_on(conn, guard_schema(name), comment="temporary test schema (WO-001 tooling)")
    finally:
        conn.close()


def _public_fingerprint(cur: Any) -> str:
    cur.execute(PUBLIC_FINGERPRINT_SQL)
    return cur.fetchone()[0]


def _ensure_history(cur: Any, schema: str) -> None:
    cur.execute(
        sql.SQL(
            "CREATE TABLE IF NOT EXISTS {}.schema_migrations (filename TEXT PRIMARY KEY, sha256 TEXT NOT NULL, "
            "applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
        ).format(sql.Identifier(schema))
    )


def apply_file(conn: Any, schema: str, path: Path, force: bool = False) -> dict:
    """Apply one file in a single transaction. Returns a result dict; never leaves a transaction open."""
    guard_schema(schema)
    res: dict = {"file": path.name, "sha256": sha256_of(path), "status": "", "skipped_lines": []}
    cur = conn.cursor()
    try:
        _ensure_history(cur, schema)
        conn.commit()
        cur.execute(
            sql.SQL("SELECT sha256 FROM {}.schema_migrations WHERE filename=%s").format(sql.Identifier(schema)),
            (path.name,),
        )
        row = cur.fetchone()
        conn.commit()
        if row and not force:
            if row[0] != res["sha256"]:
                res["status"] = "error_hash_changed"
                raise MigrationError(f"{path.name}: file changed since it was applied (SHA-256 differs)")
            res["status"] = "skipped"
            return res
        body, skipped = prepare_sql(path)
        res["skipped_lines"] = skipped
        before = _public_fingerprint(cur)
        cur.execute(body)
        after = _public_fingerprint(cur)
        if before != after:
            raise MigrationError(f"{path.name}: the file would change schema 'public'; rolled back")
        cur.execute(
            sql.SQL(
                "INSERT INTO {}.schema_migrations (filename, sha256) VALUES (%s, %s) "
                "ON CONFLICT (filename) DO UPDATE SET sha256 = EXCLUDED.sha256, applied_at = now()"
            ).format(sql.Identifier(schema)),
            (path.name, res["sha256"]),
        )
        conn.commit()
        res["status"] = "applied"
        return res
    except MigrationError:
        conn.rollback()
        if res["status"] == "":
            res["status"] = "error_rolled_back"
        res["error"] = str(sys.exc_info()[1])
        raise
    except Exception as e:  # noqa: BLE001  (psycopg2 errors: transaction aborted -> roll back the whole file)
        conn.rollback()
        res["status"] = "error_rolled_back"
        msg = getattr(e, "pgerror", None) or str(e)
        res["error"] = " ".join(str(msg).split())[:300]
        raise MigrationError(f"{path.name}: {res['error']}") from e
    finally:
        cur.close()


def apply_all(
    schema: str,
    upto: int | None = None,
    only: Any = None,
    force: bool = False,
    stop_on_error: bool = True,
    ddl_dir: Path | None = None,
) -> list[dict]:
    """Apply DDL files in number order. ``upto`` limits to numbers <= upto, ``only`` to a set of numbers."""
    guard_schema(schema)
    conn = admin_connect(schema)
    results: list[dict] = []
    try:
        if not schema_exists(conn, schema):
            raise MigrationError("target schema does not exist (use --create / create_schema first)")
        only_set = set(only) if only is not None else None
        for p in ddl_files(ddl_dir):
            n = file_number(p)
            if upto is not None and n > upto:
                continue
            if only_set is not None and n not in only_set:
                continue
            try:
                results.append(apply_file(conn, schema, p, force=force))
            except MigrationError as e:
                results.append({"file": p.name, "status": "error_rolled_back" if "changed since" not in str(e) else "error_hash_changed",
                                "error": str(e)[:300], "skipped_lines": []})
                if stop_on_error:
                    raise
        return results
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Apply database/ddl files into a temporary schema test_<8 hex>")
    ap.add_argument("--schema", required=True, help="target schema, must match ^test_[0-9a-f]{8}$")
    ap.add_argument("--create", action="store_true", help="create the schema first if it does not exist")
    ap.add_argument("--upto", type=int, help="apply only files numbered <= N")
    ap.add_argument("--force", action="store_true", help="re-apply files even if recorded in schema_migrations")
    args = ap.parse_args(argv)
    try:
        guard_schema(args.schema)
    except ValueError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    if args.create:
        conn = admin_connect()
        try:
            exists = schema_exists(conn, args.schema)
        finally:
            conn.close()
        if not exists:
            create_schema(args.schema)
    try:
        results = apply_all(args.schema, upto=args.upto, force=args.force)
    except MigrationError as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    for r in results:
        print(f"{r['status']:>16}  {r['file']}  skipped_lines={len(r['skipped_lines'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["apply_all", "apply_file", "create_schema", "ddl_files", "new_schema_name", "prepare_sql", "MigrationError"]
