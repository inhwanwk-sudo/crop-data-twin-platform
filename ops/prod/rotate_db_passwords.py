"""Rotate the passwords of the two project DB roles (farm_db_admin, farm_app_user) WITHOUT printing any secret.

Why: the old passwords were written in plain text in git history (database/ddl/001_create_tables.sql, ADR-0020 / G-16).
Before the repository is pushed anywhere, the old values must become useless.

Usage (from the repository root):
    python ops/prod/rotate_db_passwords.py --dry-run   # reports which .env variables would be updated (no change)
    python ops/prod/rotate_db_passwords.py             # rotates for real

What it does
1. Finds every variable in .env whose value is a PostgreSQL URL for farm_db_admin or farm_app_user.
2. Generates a new random password for each role (secrets.token_urlsafe).
3. Writes the complete new .env to .env.new first (git-ignored), so the new values are never lost if a later step fails.
4. Changes the passwords in the database (ALTER ROLE, farm_app_user first, then farm_db_admin).
5. Backs up .env to .env.bak-dbpw (git-ignored), replaces .env, removes .env.new.
6. Verifies that both roles can log in with the new passwords.
Prints status words only. Stop running dev servers/tests before and restart them afterwards.
"""
from __future__ import annotations

import argparse
import secrets
import shutil
import sys
from pathlib import Path

import psycopg2
from psycopg2 import sql
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / ".env"
ROLES = ("farm_db_admin", "farm_app_user")


def clean(v: str) -> str:
    return v.strip().strip('"').strip("'")


def parse_env(lines):
    hits = []  # (line_index, var, role)
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        v = clean(v)
        if not v.startswith(("postgresql", "postgres")) or "://" not in v:
            continue
        try:
            u = make_url(v)
        except Exception:
            continue
        if u.username in ROLES:
            hits.append((i, k.strip(), u.username))
    return hits


def connect(url_text: str):
    u = make_url(url_text)
    return psycopg2.connect(host=u.host, port=u.port, user=u.username, password=u.password, dbname=u.database,
                            client_encoding="UTF8", connect_timeout=8)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if not ENV.exists():
        print("FAIL: .env not found")
        return 1
    lines = ENV.read_text(encoding="utf-8").splitlines(keepends=True)
    hits = parse_env(lines)
    found_roles = sorted({r for _, _, r in hits})
    print("variables to update:", [(k, r) for _, k, r in hits])
    if set(found_roles) != set(ROLES):
        print("FAIL: need at least one URL for each role; found roles:", found_roles)
        return 1
    if a.dry_run:
        print("dry-run: nothing changed")
        return 0

    def value_of(idx):
        return clean(lines[idx].split("=", 1)[1])

    admin_idx = next(i for i, _, r in hits if r == "farm_db_admin")
    admin_url = value_of(admin_idx)
    new_pw = {r: secrets.token_urlsafe(24) for r in ROLES}

    # 1) compute the new .env first and keep it in .env.new
    new_lines = list(lines)
    for i, k, role in hits:
        nl = "\r\n" if lines[i].endswith("\r\n") else "\n"
        new_url = make_url(value_of(i)).set(password=new_pw[role]).render_as_string(hide_password=False)
        new_lines[i] = f"{k}={new_url}{nl}"
    (ROOT / ".env.new").write_text("".join(new_lines), encoding="utf-8")

    # 2) change the passwords in the database (admin last: it is the connection in use)
    conn = connect(admin_url)
    conn.autocommit = True
    cur = conn.cursor()
    for role in ("farm_app_user", "farm_db_admin"):
        cur.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(role), sql.Literal(new_pw[role])))
        print("password changed in database:", role)
    cur.close()
    conn.close()

    # 3) replace .env (backup first)
    shutil.copyfile(ENV, ROOT / ".env.bak-dbpw")
    ENV.write_text("".join(new_lines), encoding="utf-8")
    (ROOT / ".env.new").unlink()
    print("OK: .env updated (values not shown); backup: .env.bak-dbpw")

    ok = True
    for i, k, role in hits:
        try:
            line = ENV.read_text(encoding="utf-8").splitlines()[i]
            connect(clean(line.split("=", 1)[1])).close()
            print("login check", k, role, ": OK")
        except Exception as exc:
            ok = False
            print("login check", k, role, ": FAIL", type(exc).__name__)
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
