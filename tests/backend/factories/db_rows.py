"""Catalog-driven row factory for schema tests (WO-001; DB fixtures only).

Fills every NOT NULL column that has no default; required single-column foreign keys are satisfied by
recursively inserting parent rows. Text columns with an `IN (...)` CHECK get the first allowed literal.
Works only inside the temporary schema it is given (search_path is already set by the connection).
"""
from __future__ import annotations

import datetime as dt
import itertools
import re
import uuid
from decimal import Decimal

import psycopg2.extras
from psycopg2 import sql

_counter = itertools.count(1)

# columns whose CHECK is a regex (not an IN list) get a hand-made valid value
COLUMN_HOOKS = {
    ("app_user", "user_id"): lambda n: f"user{n:06d}",
    # DDL 20 (ADR-0159): component codes have no hyphen; crop_cycle_id has a fixed 6-part format
    ("field", "field_code"): lambda n: f"F{n:05d}",
    ("crop_variety", "variety_code"): lambda n: f"V{n:05d}",
    ("crop_master", "crop_code"): lambda n: f"C{n:05d}",
    ("crop_cycle", "cultivation_type"): lambda n: "TRANSPLANT_GENERAL",
    ("crop_cycle", "crop_cycle_id"): lambda n: f"2026-F{n:05d}-RICE-V{n:05d}-TRANSPLANT_GENERAL-{n % 10000:04d}",
}


class RowFactory:
    def __init__(self, conn, schema: str):
        self.conn = conn
        self.schema = schema
        self._meta: dict[str, dict] = {}

    # ---- catalog -------------------------------------------------------------------------
    def meta(self, table: str) -> dict:
        if table in self._meta:
            return self._meta[table]
        cur = self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(
            """SELECT a.attnum, a.attname, t.typname, a.attnotnull, a.atthasdef, a.attgenerated
                 FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
                 JOIN pg_namespace n ON n.oid=c.relnamespace JOIN pg_type t ON t.oid=a.atttypid
                WHERE n.nspname=%s AND c.relname=%s AND a.attnum>0 AND NOT a.attisdropped ORDER BY a.attnum""",
            (self.schema, table),
        )
        cols = {r["attname"]: r for r in cur.fetchall()}
        cur.execute(
            """SELECT con.contype, con.conkey, con.confkey, rc.relname AS ref_table,
                      pg_get_constraintdef(con.oid) AS def
                 FROM pg_constraint con JOIN pg_class c ON c.oid=con.conrelid
                 JOIN pg_namespace n ON n.oid=c.relnamespace LEFT JOIN pg_class rc ON rc.oid=con.confrelid
                WHERE n.nspname=%s AND c.relname=%s AND con.contype IN ('f','c')""",
            (self.schema, table),
        )
        by_num = {c["attnum"]: c["attname"] for c in cols.values()}
        fks: dict[str, tuple[str, str]] = {}
        checks: dict[str, str] = {}
        for r in cur.fetchall():
            if r["contype"] == "f" and len(r["conkey"]) == 1:
                ref_cols = self._col_names(r["ref_table"])
                fks[by_num[r["conkey"][0]]] = (r["ref_table"], ref_cols[r["confkey"][0]])
            elif r["contype"] == "c" and len(r["conkey"]) == 1:
                checks[by_num[r["conkey"][0]]] = r["def"]
        cur.close()
        self._meta[table] = {"cols": cols, "fks": fks, "checks": checks}
        return self._meta[table]

    def _col_names(self, table: str) -> dict[int, str]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT a.attnum, a.attname FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
                 JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname=%s AND c.relname=%s AND a.attnum>0 AND NOT a.attisdropped""",
            (self.schema, table),
        )
        out = dict(cur.fetchall())
        cur.close()
        return out

    # ---- values --------------------------------------------------------------------------
    def _dummy(self, table: str, col: dict):
        name, typ = col["attname"], col["typname"]
        n = next(_counter)
        hook = COLUMN_HOOKS.get((table, name))
        if hook:
            return hook(n)
        check = self.meta(table)["checks"].get(name)
        if typ in ("text", "varchar", "bpchar"):
            if check:
                m = re.search(r"'([^']*)'::", check)
                if m:
                    return m.group(1)
            return f"{name}-{n}"
        if typ == "uuid":
            return str(uuid.uuid4())
        if typ in ("int2", "int4", "int8"):
            return 1
        if typ == "numeric":
            return Decimal(1)
        if typ == "bool":
            return True
        if typ == "date":
            return dt.date(2026, 1, 1)
        if typ in ("timestamptz", "timestamp"):
            return dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
        if typ in ("jsonb", "json"):
            return psycopg2.extras.Json({})
        if typ == "bytea":
            return b"x"
        if typ == "inet":
            return "127.0.0.1"
        if typ == "geometry":
            return sql.SQL("ST_GeomFromText('POINT(126.4 34.99)', 4326)")
        raise NotImplementedError(f"no dummy for {table}.{name} ({typ})")

    def insert(self, table: str, **over):
        """Insert one valid row (parents created as needed); returns the row as a dict."""
        m = self.meta(table)
        values: dict[str, object] = {}
        for name, col in m["cols"].items():
            if name in over:
                values[name] = over[name]
            elif col["attgenerated"] or col["atthasdef"] or not col["attnotnull"]:
                continue
            elif name in m["fks"]:
                ref_table, ref_col = m["fks"][name]
                values[name] = self.insert(ref_table)[ref_col]
            else:
                values[name] = self._dummy(table, col)
        unknown = set(over) - set(m["cols"])
        assert not unknown, f"{table} has no columns {unknown}"
        if not values:
            stmt = sql.SQL("INSERT INTO {} DEFAULT VALUES RETURNING *").format(sql.Identifier(table))
            params: list = []
        else:
            cols = list(values)
            ph = [v if isinstance(v, sql.Composable) else sql.Placeholder() for v in values.values()]
            params = [v for v in values.values() if not isinstance(v, sql.Composable)]
            stmt = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING *").format(
                sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, cols)), sql.SQL(", ").join(ph)
            )
        cur = self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(stmt, params)
        row = dict(cur.fetchone())
        cur.close()
        return row
