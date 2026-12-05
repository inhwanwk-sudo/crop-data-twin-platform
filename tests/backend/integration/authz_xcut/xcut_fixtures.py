"""Resources and helpers of the cross-cutting authorization tests (WO-311; FR-AUTH-03, 04, 12, 19).

Built on the world of ``confirm_fixtures`` (farm A with a member per role, farm B, a prep farm). ``resources(farm)``
returns REAL rows of that farm in a state where a probe with an empty body changes nothing (cancelled sale, cancelled
settlement, in-progress cycle ...), so every guarded route can be called by every role: the permission layer decides first,
and an allowed role then meets a 400/404/409 and never a mutation.
"""

from __future__ import annotations

import datetime as dt
import re
import uuid
from typing import Any

import pytest

# ---- money keys ------------------------------------------------------------------------------------------------------
# Any response key that carries a price, an amount, a cost, a profit or a rate of money. FIELD_WORKER must never read one
# (FR-AUTH-04, ADR-0041, ADR-0176 section 2). Keys listed in MONEY_FREE name a kind of price, not a value.
MONEY_KEY = re.compile(
    r"(price|cost|amount|profit|revenue|income|subsid|daily_rate|unit_rate|rate_pct|paid|outstanding|receiv|settled"
    r"|deduction|commission|payment)"
)
MONEY_FREE: frozenset[str] = frozenset(
    {
        "unit_price_type",  # ACTUAL / STANDARD: a pricing mode, not a value
        "pay_basis", "rate_basis", "unit_rate_basis",
        "payment_method",  # text label of a payment, not an amount
        "heading_rate_pct",  # QA-D-081 (WO-414): growth survey heading rate (percent of plants), matched by rate_pct, not money
    }
)


def walk_keys(node: Any, path: str = "") -> list[tuple[str, Any]]:
    """Every (path, value) of every dict key at any depth."""
    out: list[tuple[str, Any]] = []
    if isinstance(node, dict):
        for k, v in node.items():
            p = f"{path}.{k}" if path else str(k)
            out.append((p, v))
            out += walk_keys(v, p)
    elif isinstance(node, list | tuple):
        for i, v in enumerate(node):
            out += walk_keys(v, f"{path}[{i}]")
    return out


def _is_money_key(name: str) -> bool:
    """A key that carries a price, an amount, a cost, a profit or a rate. Identifier references (``cost_log_id``,
    ``cost_log_ids``) and yes/no flags (``paid_yn``) name no value and are not money."""
    if name in MONEY_FREE or name.endswith(("_id", "_ids", "_yn")):
        return False
    return MONEY_KEY.search(name) is not None


def money_paths(node: Any) -> list[str]:
    """Paths of the keys that look like money (value is ignored: a null price key is still a leaked key)."""
    return [p for p, _v in walk_keys(node) if _is_money_key(p.rsplit(".", 1)[-1].split("[")[0])]


def body_of(resp) -> Any:
    try:
        return resp.json()
    except ValueError:
        return None


def is_denied(resp) -> bool:
    b = body_of(resp)
    return resp.status_code == 403 and isinstance(b, dict) and b.get("error_code") == "PERMISSION_DENIED"


def key() -> str:
    return "xk-" + uuid.uuid4().hex


# ---- expected permission outcome (the seed is the only source) ---------------------------------------------------------

def expected_allowed(seed, codes) -> set[str]:
    """Roles the server must let through the permission layer: the seed grants every code; READ_ONLY roles only VIEW."""
    from test_permission_matrix import expected_allowed as _ea  # tests/qa, read only

    return _ea(seed, frozenset(codes))


@pytest.fixture(scope="session")
def seed():
    import route_lint as L

    return L.read_seed()


# ---- route table ----

W3_MODULES = (
    "cost", "cost_allocation", "subsidy", "harvest", "sales", "sales_confirm", "settlement", "payment", "profit",
    "dashboard", "close_period", "approvals",
)


def routes_with_module(app) -> list[tuple[Any, str]]:
    """[(RouteInfo, python module of the endpoint)] for every registered API route."""
    import route_lint as L

    mods: dict[tuple[str, str], str] = {}

    def visit(route) -> None:
        flatten = getattr(route, "effective_route_contexts", None)
        items = list(flatten()) if callable(flatten) else [route]
        for item in items:
            methods = getattr(item, "methods", None)
            path = getattr(item, "path", "")
            if not methods or not path.startswith("/api/"):
                continue
            original = getattr(item, "original_route", item)
            endpoint = getattr(original, "endpoint", None) or getattr(item, "endpoint", None)
            for m in methods:
                mods[(m, path)] = getattr(endpoint, "__module__", "?")

    for r in app.routes:
        visit(r)
    return [(ri, mods.get((ri.method, ri.path), "?")) for ri in L.iter_routes(app)]


def module_name(py_module: str) -> str:
    m = re.match(r"app\.modules\.([a-z_0-9]+)", py_module)
    return m.group(1) if m else py_module


# ---- resources ----

@pytest.fixture(scope="session")
def resources(rf, world, mk_cycle, rows, admin):
    """resources('A'|'B'|'PREP') -> {param name: real id} of one farm, plus ``farm`` and ``cycle`` entries."""

    cache: dict[str, dict[str, Any]] = {}

    def _r(farm: str = "A") -> dict[str, Any]:
        if farm in cache:
            return cache[farm]
        fid = {"A": world["fid"], "B": world["fid_b"], "PREP": world["prep_farm"]["farm_business_id"]}[farm]
        cyc = mk_cycle(farm=farm)
        cid = cyc["crop_cycle_id"]
        if farm == "A":  # ASSIGNED_FIELDS: the field worker reaches this cycle, so only the seed decides the probes
            from factories.memberships import assign_field

            assign_field(admin, world["users"]["FIELD_WORKER"], cid)
        harvest = rf.insert("harvest_log", crop_cycle_id=cid, harvest_date=dt.date(2027, 5, 10),
                            raw_harvest_qty=1200, marketable_qty=1000, moisture_percent=20)
        sale = rf.insert("sales_log", crop_cycle_id=cid, sold_qty=100, unit_price_amount=2500, sales_amount=250000,
                         sold_at=dt.date(2027, 11, 2), approval_status="CANCELLED")
        st = rf.insert("settlement_log", sales_log_id=sale["sales_log_id"], settlement_amount=1000,
                       approval_status="CANCELLED")
        pay = rf.insert("payment_log", settlement_log_id=st["settlement_log_id"], paid_amount=1000,
                        paid_at=dt.date(2027, 11, 5))
        cost = rf.insert("cost_log", crop_cycle_id=cid, cost_category="ETC", cost_origin="DIRECT", amount=1000,
                         recognition_basis="MANAGEMENT", incurred_date=dt.date(2027, 5, 10))
        gid = uuid.uuid4()
        rf.insert("cost_log", crop_cycle_id=cid, cost_category="ETC", cost_origin="ALLOCATED", amount=500,
                  allocation_basis="AREA", allocation_group_id=gid, recognition_basis="MANAGEMENT",
                  incurred_date=dt.date(2027, 5, 10))
        out = {
            "farm_business_id": fid, "crop_cycle_id": cid, "harvest_log_id": harvest["harvest_log_id"],
            "sales_log_id": sale["sales_log_id"], "settlement_log_id": st["settlement_log_id"],
            "payment_log_id": pay["payment_log_id"], "cost_log_id": cost["cost_log_id"],
            "allocation_group_id": gid,
            "farm": fid, "cycle": cyc,
        }
        cache[farm] = out
        return out

    def with_cp(farm: str = "A") -> dict[str, Any]:
        """The resources plus a live ``close_period_id`` (the world deletes farm A's close periods after every test, so
        the row is looked up and re-created on demand)."""
        out = _r(farm)
        cur = admin.cursor()
        cur.execute("SELECT 1 FROM close_period WHERE close_period_id = %s", (out.get("close_period_id"),))
        if cur.fetchone() is None:
            out["close_period_id"] = rf.insert("close_period", farm_business_id=out["farm"],
                                               close_type="MONTHLY_CLOSE", period_year_month="2031-07",
                                               is_active=True)["close_period_id"]
        cur.close()
        return out

    _r.with_cp = with_cp  # type: ignore[attr-defined]
    return _r


def fill_path(path: str, ids: dict[str, Any]) -> str | None:
    """Substitute every ``{param}``; None when a parameter has no resolver."""
    names = re.findall(r"\{([^}]+)\}", path)
    if any(n not in ids for n in names):
        return None
    for n in names:
        path = path.replace("{" + n + "}", str(ids[n]))
    return path


def call(client, method: str, path: str, headers: dict, farm=None, json=None):
    h = dict(headers)
    h["Idempotency-Key"] = key()
    params = {"farm_business_id": str(farm)} if farm else None
    return client.request(method, path, params=params, headers=h, json={} if json is None else json)


@pytest.fixture(scope="session")
def other_cost_code(rows):
    return str(rows(
        """SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
            WHERE cc.category_group = 'COST_CATEGORY' AND cd.detail_code = 'OTHER_COST'""")[0]["detail_id"])
