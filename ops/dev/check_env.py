"""Environment check (WO-000). Prints PASS/FAIL only; never prints env values or DSNs.

DB rules: farm_db public data is never read or written. Only catalog queries
(pg_extension, privilege functions) and a throwaway schema test_<random> are used.
"""
from __future__ import annotations

import importlib
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_ENV = ["DATABASE_URL", "TEST_DB_ADMIN_URL"]
MODULES = [
    "fastapi", "sqlalchemy", "psycopg2", "pytest", "httpx", "pydantic",
    "argon2", "jwt", "apscheduler", "multipart", "PIL", "pillow_heif", "freezegun",
]
rows: list[tuple[str, bool, str]] = []


def rec(name: str, ok: bool, note: str = "") -> None:
    rows.append((name, ok, note))


def load_dotenv() -> None:
    p = ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def first_line(cmd: list[str]) -> str | None:
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        out = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, timeout=60, shell=False)
        return (out.stdout or out.stderr).strip().splitlines()[0] if (out.stdout or out.stderr).strip() else ""
    except Exception as e:  # noqa: BLE001
        return f"error:{type(e).__name__}"


def check_tools() -> None:
    v = sys.version_info
    rec("python>=3.12", v >= (3, 12), f"{v.major}.{v.minor}.{v.micro}")
    for name, cmd in [("node", ["node", "--version"]), ("npm", ["npm", "--version"]),
                      ("psql", ["psql", "--version"]), ("ruff", ["ruff", "--version"]),
                      ("mypy", ["mypy", "--version"])]:
        out = first_line(cmd)
        rec(name, bool(out) and not out.startswith("error"), out or "not found")
    psql = first_line(["psql", "--version"]) or ""
    rec("psql major 15", "15." in psql, psql)
    fe = ROOT / "frontend"
    for tool in ("playwright", "vitest"):
        exe = fe / "node_modules" / ".bin" / (tool + (".cmd" if os.name == "nt" else ""))
        rec(f"frontend:{tool}", exe.exists(), "installed" if exe.exists() else "not installed")


def check_chromium() -> None:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ms-playwright"
    else:
        base = Path.home() / ".cache" / "ms-playwright"
    ok = base.exists() and any(base.glob("chromium-*"))
    rec("playwright chromium browser dir", ok, "found" if ok else "not found")


def check_modules() -> None:
    for m in MODULES:
        try:
            importlib.import_module(m)
            rec(f"import {m}", True)
        except Exception as e:  # noqa: BLE001
            rec(f"import {m}", False, type(e).__name__)


def check_env_vars() -> None:
    for n in REQUIRED_ENV:
        rec(f"env {n} set", bool(os.environ.get(n)), "set" if os.environ.get(n) else "missing")


def check_db() -> None:
    try:
        import psycopg2
    except Exception:  # noqa: BLE001
        rec("db checks", False, "psycopg2 unavailable")
        return
    admin = os.environ.get("TEST_DB_ADMIN_URL")
    if admin:
        try:
            conn = psycopg2.connect(admin)
            conn.autocommit = True
            cur = conn.cursor()
            cur.execute("select extname from pg_extension e join pg_namespace n on n.oid=e.extnamespace "
                        "where n.nspname='public'")
            exts = {r[0] for r in cur.fetchall()}
            for x in ("postgis", "uuid-ossp"):
                rec(f"extension {x} in public", x in exts)
            cur.execute("select current_setting('server_version')")
            rec("server 15.x", cur.fetchone()[0].startswith("15."))
            cur.execute("select rolsuper from pg_roles where rolname=current_user")
            rec("admin is not superuser (expected)", cur.fetchone()[0] is False)
            schema = "test_" + secrets.token_hex(6)
            try:
                cur.execute(f'CREATE SCHEMA "{schema}"')
                rec("admin CREATE SCHEMA test_<rand>", True)
            except Exception as e:  # noqa: BLE001
                rec("admin CREATE SCHEMA test_<rand>", False, type(e).__name__)
            finally:
                try:
                    cur.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
                    cur.execute("select count(*) from pg_namespace where nspname=%s", (schema,))
                    rec("temp schema dropped", cur.fetchone()[0] == 0)
                except Exception as e:  # noqa: BLE001
                    rec("temp schema dropped", False, type(e).__name__)
            conn.close()
        except Exception as e:  # noqa: BLE001
            rec("admin connect", False, type(e).__name__)
    app = os.environ.get("DATABASE_URL")
    if app:
        try:
            conn = psycopg2.connect(app)
            conn.autocommit = True
            cur = conn.cursor()
            cur.execute("select has_database_privilege(current_user, current_database(), 'CREATE')")
            rec("app user cannot CREATE schema", cur.fetchone()[0] is False)
            conn.close()
        except Exception as e:  # noqa: BLE001
            rec("app connect", False, type(e).__name__)


def main() -> int:
    load_dotenv()
    check_tools()
    check_chromium()
    check_modules()
    check_env_vars()
    check_db()
    w = max(len(r[0]) for r in rows)
    for name, ok, note in rows:
        print(f"{name.ljust(w)}  {'PASS' if ok else 'FAIL'}  {note}")
    failed = [r for r in rows if not r[1]]
    print(f"\n{len(rows) - len(failed)}/{len(rows)} PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
