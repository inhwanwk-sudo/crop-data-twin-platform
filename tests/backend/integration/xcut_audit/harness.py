"""Environment and catalogue binding of the WO-501 sweep (FR-AUTH-05, FR-AUTH-25).

``Env`` puts one farm's rows in place (row factory, never public data), calls an endpoint as any role of farm A and reads
the database back. ``catalog()`` reads ``docs/traceability/test_cases.csv`` (the case SSOT) so every TC-ID of the two FRs is
bound to its endpoint by data, and ``test_catalog_binding`` fails when the code and the catalogue drift apart.
"""
from __future__ import annotations

import csv
import datetime as dt
import re
import uuid
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[4]
CASES = ROOT / "docs" / "traceability" / "test_cases.csv"
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


_EXTRA = re.compile(r"^(GET|POST|PATCH|PUT|DELETE) (\S+) — \[보강:(\w+)\]")


def catalog(fr: str = "FR-AUTH-25") -> dict[tuple[str, str], dict[str, str]]:
    """{(METHOD, path): {type: tc_id}} of the ORIGINAL endpoint cases of one FR (the 23-endpoint catalogue)."""
    out: dict[tuple[str, str], dict[str, str]] = {}
    with CASES.open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["Req_ID"] != fr or r["Layer"] != "BE" or _EXTRA.match(r["Title"]):
                continue
            m = re.match(r"^(GET|POST|PATCH|PUT|DELETE) (\S+) ", r["Title"])
            key = (m.group(1), m.group(2)) if m else ("", r["Title"])
            out.setdefault(key, {})[r["Type"]] = r["TC_ID"]
    return out


def extras(fr: str = "FR-AUTH-25") -> dict[tuple[str, str, str], str]:
    """{(METHOD, path, TAG): tc_id} of the WO-501 addition cases (title form ``METHOD path — [보강:TAG] ...``)."""
    out: dict[tuple[str, str, str], str] = {}
    with CASES.open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["Req_ID"] != fr or r["Layer"] != "BE":
                continue
            m = _EXTRA.match(r["Title"])
            if m:
                out[(m.group(1), m.group(2), m.group(3))] = r["TC_ID"]
    return out


def be_case_ids(*frs: str) -> list[str]:
    ids = []
    with CASES.open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["Req_ID"] in frs and r["Layer"] == "BE":
                ids.append(r["TC_ID"])
    return ids


def key() -> str:
    return "w5-" + uuid.uuid4().hex


def jbody(resp) -> Any:
    try:
        return resp.json()
    except ValueError:
        return None


def field_names(resp) -> set[str]:
    b = jbody(resp)
    return {fe["field"] for fe in (b or {}).get("field_errors", [])} if isinstance(b, dict) else set()


def err(resp) -> str | None:
    b = jbody(resp)
    return b.get("error_code") if isinstance(b, dict) else None


class Env:
    """One farm (A) with a member per role, row helpers and a caller. Built once per session."""

    def __init__(self, client, world, rf, rows, admin, mk_cycle, seed, lock_month):
        self.client, self.world, self.rf, self.rows, self.admin = client, world, rf, rows, admin
        self.mk_cycle, self.seed, self._lock = mk_cycle, seed, lock_month
        self.fid = world["fid"]
        self._codes: dict[tuple[str, str], str] = {}

    # ---- identities ----
    def user(self, role: str) -> dict:
        return self.world["users"][role]

    def uid(self, role: str):
        return self.user(role)["app_user_id"]

    def headers(self, role: str, idem: bool = False, idem_key: str | None = None) -> dict[str, str]:
        h = dict(self.world["h"][role])
        if idem:
            h["Idempotency-Key"] = idem_key or key()
        return h

    # ---- data ----
    def cycle(self, status: str = "IN_PROGRESS") -> dict:
        from factories.memberships import assign_field

        c = self.mk_cycle(status=status)
        assign_field(self.admin, self.user("FIELD_WORKER"), c["crop_cycle_id"])
        return c

    def code(self, group: str, detail_code: str) -> str:
        k = (group, detail_code)
        if k not in self._codes:
            r = self.rows(
                """SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                    WHERE c.category_group = %s AND d.detail_code = %s""", (group, detail_code))
            self._codes[k] = str(r[0]["detail_id"])
        return self._codes[k]

    def lock_month(self, ym: str):
        return self._lock(ym)

    def drop_locks(self) -> None:
        self.rows("DELETE FROM close_period WHERE farm_business_id = %s", (self.fid,))

    # ---- calling ----
    def call(self, method: str, path: str, role: str | None, json: Any = None, *, idem: bool = False,
             idem_key: str | None = None, params: dict | None = None, headers: dict | None = None):
        h = dict(headers) if headers is not None else ({} if role is None else self.headers(role))
        if idem:
            h["Idempotency-Key"] = idem_key or key()
        kw: dict[str, Any] = {} if json is None else {"json": json}
        return self.client.request(method, path, headers=h, params=params, **kw)

    def one(self, sql: str, params: tuple = ()) -> dict | None:
        r = self.rows(sql, params)
        return r[0] if r else None

    def count(self, table: str, where: str = "TRUE", params: tuple = ()) -> int:
        return int(self.rows(f"SELECT count(*) AS n FROM {table} WHERE {where}", params)[0]["n"])

    def audits(self, entity_type: str, entity_id) -> list[dict]:
        return self.rows("SELECT * FROM audit_log WHERE entity_type = %s AND (entity_id = %s OR entity_ref = %s) "
                         "ORDER BY performed_at, audit_log_id", (entity_type, str(entity_id), str(entity_id)))

    def snapshot(self, table: str, pk_col: str, pk) -> dict | None:
        return self.one(f"SELECT to_jsonb(t) AS j FROM {table} t WHERE {pk_col} = %s", (pk,))["j"] if self.one(
            f"SELECT 1 AS x FROM {table} WHERE {pk_col} = %s", (pk,)) else None


@pytest.fixture(scope="session")
def seed():
    import route_lint as L

    return L.read_seed()


@pytest.fixture(scope="session")
def env(client, world, rf, rows, admin, mk_cycle, seed, lock_month) -> Env:
    return Env(client, world, rf, rows, admin, mk_cycle, seed, lock_month)


def allowed_roles(env: Env, *codes: str) -> list[str]:
    """Roles the permission seed lets through for the codes (the Permission map, not the catalogue wording)."""
    from test_permission_matrix import expected_allowed

    ok = expected_allowed(env.seed, frozenset(codes))
    return [r for r in ROLES if r in ok]


def denied_roles(env: Env, *codes: str) -> list[str]:
    ok = set(allowed_roles(env, *codes))
    return [r for r in ROLES if r not in ok]


TODAY = dt.date.today
