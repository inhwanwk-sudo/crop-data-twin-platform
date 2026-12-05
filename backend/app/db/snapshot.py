"""farm_db public snapshot: base-table list and per-table row COUNT only (WO-001, the single allowed public access).

No row content is read. Usage: ``python -m app.db.snapshot`` prints ``table<TAB>count`` lines and the table total.
"""
from __future__ import annotations

from psycopg2 import sql  # type: ignore[import-untyped,unused-ignore]

from .conn import admin_connect


def public_snapshot() -> dict[str, int]:
    conn = admin_connect()
    try:
        conn.set_session(readonly=True)
        cur = conn.cursor()
        cur.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY 1"
        )
        names = [r[0] for r in cur.fetchall()]
        out: dict[str, int] = {}
        for t in names:
            cur.execute(sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(t)))
            out[t] = cur.fetchone()[0]
        cur.close()
        return out
    finally:
        conn.rollback()
        conn.close()


def main() -> int:
    snap = public_snapshot()
    for t, n in snap.items():
        print(f"{t}\t{n}")
    print(f"TABLES\t{len(snap)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
