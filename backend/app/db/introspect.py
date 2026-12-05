"""Catalog-based schema dump and row counts for one schema (WO-001: DROP/re-create/re-apply identity)."""
from __future__ import annotations

from typing import Any

from psycopg2 import sql  # type: ignore[import-untyped,unused-ignore]

from .conn import guard_schema

_DUMP_QUERIES = {
    "columns": """SELECT c.relname, a.attnum, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
                         pg_get_expr(d.adbin, d.adrelid), a.attgenerated
                    FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid JOIN pg_namespace n ON n.oid=c.relnamespace
                    LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum
                   WHERE n.nspname=%s AND c.relkind IN ('r','p') AND a.attnum>0 AND NOT a.attisdropped
                     AND c.relname <> 'schema_migrations' ORDER BY 1,2""",
    "constraints": """SELECT c.relname, con.conname, con.contype, pg_get_constraintdef(con.oid)
                        FROM pg_constraint con JOIN pg_class c ON c.oid=con.conrelid JOIN pg_namespace n ON n.oid=c.relnamespace
                       WHERE n.nspname=%s AND c.relname <> 'schema_migrations' ORDER BY 1,2""",
    "indexes": """SELECT tablename, indexname, replace(indexdef, schemaname || '.', '')
                    FROM pg_indexes WHERE schemaname=%s AND tablename <> 'schema_migrations' ORDER BY 1,2""",
    "comments": """SELECT c.relname, coalesce(a.attname,''), d.description
                     FROM pg_description d JOIN pg_class c ON c.oid=d.objoid JOIN pg_namespace n ON n.oid=c.relnamespace
                     LEFT JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum=d.objsubid AND d.objsubid>0
                    WHERE n.nspname=%s AND c.relname <> 'schema_migrations' ORDER BY 1,2""",
}


def schema_dump(conn: Any, schema: str) -> dict:
    """Normalized structural dump (no schema-name text in it) comparable across different temp schemas."""
    guard_schema(schema)
    cur = conn.cursor()
    out = {}
    for key, q in _DUMP_QUERIES.items():
        cur.execute(q, (schema,))
        out[key] = [tuple(r) for r in cur.fetchall()]
    cur.close()
    conn.rollback()
    return out


def row_counts(conn: Any, schema: str) -> dict[str, int]:
    guard_schema(schema)
    cur = conn.cursor()
    cur.execute(
        "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
        "WHERE n.nspname=%s AND c.relkind IN ('r','p') AND c.relname <> 'schema_migrations' ORDER BY 1",
        (schema,),
    )
    names = [r[0] for r in cur.fetchall()]
    counts = {}
    for t in names:
        cur.execute(sql.SQL("SELECT count(*) FROM {}.{}").format(sql.Identifier(schema), sql.Identifier(t)))
        counts[t] = cur.fetchone()[0]
    cur.close()
    conn.rollback()
    return counts
