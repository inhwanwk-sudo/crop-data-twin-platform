"""Production DDL 19~29 applier (user-approved 2026-12-05; deployment itself is NOT approved).

Modes (exactly one):
  --check   read-only preflight: connection facts, applied-state detection, row counts, DDL-20/29 guard queries.
  --backup  pg_dump -n public (custom format) into the backup dir + verification with pg_restore -l.
  --apply   apply database/ddl/019..029 one file at a time (each file carries its own BEGIN/COMMIT);
            stops at the first failure. Requires --backup to have been done in this run (same invocation order
            is enforced by the caller) and the flag --approved-2026-12-05.

Rules: connection strings, passwords and tokens are never printed or logged. Output is facts and counts only.
The connection uses TEST_DB_ADMIN_URL (farm_db_admin, owner of the public tables) loaded the same way as the tooling.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.db.conn import _connect  # noqa: E402  (tooling loader; never prints values)
from sqlalchemy.engine import make_url  # noqa: E402

DDL_DIR = ROOT / "database" / "ddl"
BACKUP_DIR = Path(os.environ.get("PROD_BACKUP_DIR", r"D:\WKS\backups"))
FILE_RE = re.compile(r"^(\d{3})_.*\.sql$")
FIRST, LAST = 19, 29
SKIP_RE = re.compile(r"^\s*(CREATE\s+ROLE|CREATE\s+DATABASE|\\connect|CREATE\s+EXTENSION|DROP\s+SCHEMA)\b", re.I | re.M)

# (label, SQL returning one boolean) — detects whether a DDL's footprint already exists
FOOTPRINT = [
    (19, "idempotency_key table", "SELECT to_regclass('public.idempotency_key') IS NOT NULL"),
    (20, "chk_crop_cycle_id_format", "SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='chk_crop_cycle_id_format')"),
    (21, "phone_otp table", "SELECT to_regclass('public.phone_otp') IS NOT NULL"),
    (22, "app_user.must_change_password", "SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name='app_user' AND column_name='must_change_password')"),
    (23, "FIELD_WORKER CODE_MASTER_VIEW", "SELECT EXISTS (SELECT 1 FROM role_permission rp JOIN permission p USING (permission_id) WHERE rp.role_code='FIELD_WORKER' AND p.permission_code='CODE_MASTER_VIEW')"),
    (24, "phone_otp.token_hash", "SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name='phone_otp' AND column_name='token_hash')"),
    (25, "notification_log.attempt_count", "SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name='notification_log' AND column_name='attempt_count')"),
    (26, "material_stock_txn.material_type", "SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name='material_stock_txn' AND column_name='material_type')"),
    (27, "input_usage.client_temp_id", "SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name='input_usage' AND column_name='client_temp_id')"),
    (28, "cost_log source index", "SELECT EXISTS (SELECT 1 FROM pg_indexes WHERE schemaname='public' AND tablename='cost_log' AND indexname ILIKE '%source%')"),
    (29, "payment_log.updated_at", "SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name='payment_log' AND column_name='updated_at')"),
]

NEW_TABLES = ["idempotency_key", "phone_otp"]


def conn():
    c = _connect("TEST_DB_ADMIN_URL", None)
    c.autocommit = True
    return c


def one(cur, sql_text):
    cur.execute(sql_text)
    return cur.fetchone()[0]


def ddl_files():
    out = []
    for p in sorted(DDL_DIR.iterdir()):
        m = FILE_RE.match(p.name)
        if m and FIRST <= int(m.group(1)) <= LAST:
            out.append((int(m.group(1)), p))
    return out


def preflight(c, verbose=True):
    cur = c.cursor()
    facts = {}
    cur.execute("SELECT current_database(), current_user, split_part(version(), ' ', 2)")
    db, user, ver = cur.fetchone()
    facts["database"], facts["role"], facts["pg_version"] = db, user, ver
    facts["public_base_tables"] = one(cur, "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'")
    facts["other_schemas"] = [r[0] for r in (cur.execute("SELECT nspname FROM pg_namespace WHERE nspname NOT LIKE 'pg\\_%' AND nspname <> 'information_schema' ORDER BY 1") or cur.fetchall())]
    applied = {}
    for n, label, q in FOOTPRINT:
        applied[n] = (label, bool(one(cur, q)))
    facts["footprint"] = {str(k): {"what": v[0], "present": v[1]} for k, v in applied.items()}
    # non-empty tables (names + counts only)
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY 1")
    names = [r[0] for r in cur.fetchall()]
    nonempty = {}
    for t in names:
        if t == "spatial_ref_sys":
            continue
        cur.execute(f'SELECT count(*) FROM public."{t}"')
        n = cur.fetchone()[0]
        if n:
            nonempty[t] = n
    facts["nonempty_tables"] = nonempty
    # guards
    g = {}
    g["market_risk_log_rows"] = one(cur, "SELECT count(*) FROM market_risk_log") if "market_risk_log" in names else None
    g["crop_cycle_id_format_violations"] = one(cur, "SELECT count(*) FROM crop_cycle WHERE crop_cycle_id !~ '^[0-9]{4}-[^-]+-[^-]+-[^-]+-[^-]+-[0-9]{4}$' OR cultivation_type LIKE '%-%'")
    g["field_code_hyphen"] = one(cur, "SELECT count(*) FROM field WHERE field_code LIKE '%-%'")
    g["variety_code_hyphen"] = one(cur, "SELECT count(*) FROM crop_variety WHERE variety_code LIKE '%-%'")
    g["crop_code_hyphen"] = one(cur, "SELECT count(*) FROM crop_master WHERE crop_code LIKE '%-%'")
    facts["guards"] = g
    cur.execute("SELECT has_table_privilege('farm_app_user','public.app_user','SELECT'), has_schema_privilege('farm_app_user','public','USAGE')")
    facts["app_user_can_select_public_app_user"], facts["app_user_schema_usage"] = cur.fetchone()
    cur.close()
    if verbose:
        print(json.dumps(facts, ensure_ascii=False, indent=2, default=str))
    return facts


def backup(c):
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    url = make_url(os.environ["TEST_DB_ADMIN_URL"])
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = BACKUP_DIR / f"farm_db_public_pre_ddl19-29_{stamp}.dump"
    env = dict(os.environ)
    env.update({"PGHOST": str(url.host), "PGPORT": str(url.port or 5432), "PGUSER": str(url.username),
                "PGPASSWORD": str(url.password), "PGDATABASE": str(url.database), "PGCLIENTENCODING": "UTF8"})
    pg_dump = os.environ.get("PG_DUMP", r"D:\WKS\PostgreSQL\15\bin\pg_dump.exe")
    pg_restore = os.environ.get("PG_RESTORE", r"D:\WKS\PostgreSQL\15\bin\pg_restore.exe")
    r = subprocess.run([pg_dump, "-n", "public", "-Fc", "-f", str(out)], env=env, capture_output=True, text=True)
    if r.returncode != 0:
        print("pg_dump FAILED rc=%s" % r.returncode)
        print((r.stderr or "")[-400:].replace(str(url.password), "***"))
        sys.exit(2)
    r2 = subprocess.run([pg_restore, "-l", str(out)], env=env, capture_output=True, text=True)
    entries = [ln for ln in r2.stdout.splitlines() if ln and not ln.startswith(";")]
    h = hashlib.sha256(out.read_bytes()).hexdigest()
    print(json.dumps({"backup_file": str(out), "bytes": out.stat().st_size, "sha256": h, "toc_entries": len(entries),
                      "restore_list_rc": r2.returncode}, ensure_ascii=False, indent=2))
    if r2.returncode != 0 or len(entries) < 100:
        print("backup verification FAILED")
        sys.exit(3)
    return out


def apply(c, only_missing=True):
    cur = c.cursor()
    results = []
    state = {n: bool(one(cur, q)) for n, _l, q in FOOTPRINT}
    for n, p in ddl_files():
        text = p.read_text(encoding="utf-8")
        if SKIP_RE.search(text):
            print(f"REFUSE {p.name}: contains role/database/extension/schema-drop statements")
            sys.exit(4)
        if only_missing and state.get(n):
            results.append({"ddl": n, "file": p.name, "status": "already-present(skipped)"})
            continue
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        try:
            cur.execute(text)
        except Exception as exc:  # report class + first line only; never connection data
            msg = str(exc).splitlines()[0][:300] if str(exc) else exc.__class__.__name__
            results.append({"ddl": n, "file": p.name, "status": "FAILED", "error": msg})
            print(json.dumps(results, ensure_ascii=False, indent=2))
            sys.exit(5)
        ok = bool(one(cur, dict((a, q) for a, _l, q in FOOTPRINT)[n]))
        results.append({"ddl": n, "file": p.name, "sha256": sha[:16], "status": "applied", "footprint_after": ok})
        if not ok:
            print(json.dumps(results, ensure_ascii=False, indent=2))
            print(f"footprint of DDL {n} not detected after apply — stopping")
            sys.exit(6)
    cur.close()
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return results


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--backup", action="store_true")
    g.add_argument("--apply", action="store_true")
    ap.add_argument("--approved-2026-12-05", action="store_true", help="required for --apply (user approval of DDL 19~29 on 2026-12-05)")
    a = ap.parse_args()
    c = conn()
    if a.check:
        preflight(c)
    elif a.backup:
        backup(c)
    else:
        if not a.approved_2026_12_05:
            print("--apply needs --approved-2026-12-05")
            sys.exit(1)
        apply(c)


if __name__ == "__main__":
    main()
