"""Fixtures of the dashboard tests (WO-309; FR-PROFIT-03, FR-PROFIT-05). Built on the worlds of ``confirm_fixtures`` /
``settle_fixtures`` / ``pay_fixtures`` / ``profit_fixtures``. Every scene uses its own season year, so the roll-up of one
test never sees the cycles of another (the world is shared by the session). Sales, settlements and payments come from
their APIs / the row factory; the dashboard only reads."""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from datetime import date

import pytest

URL = "/api/v1/dashboard/metrics"
VIEWERS = ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER"]  # PROFIT_VIEW (Permission map v1.12)
DENIED = ["FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"]
SCOPES = ["field", "crop", "farm_business"]
_UNSET = object()

# a key that carries money, sales or profit (anything a FIELD_WORKER must never read)
_MONEY_WORDS = ("amount", "profit", "sales", "price", "paid", "settled", "received", "outstanding", "income", "cost")


def all_keys(node) -> set[str]:
    """Every dict key at any depth."""
    out: set[str] = set()
    if isinstance(node, dict):
        for k, v in node.items():
            out.add(k)
            out |= all_keys(v)
    elif isinstance(node, list | tuple):
        for v in node:
            out |= all_keys(v)
    return out


def money_keys(node) -> set[str]:
    return {k for k in all_keys(node) if any(w in k for w in _MONEY_WORDS)}


@pytest.fixture(scope="session")
def fresh_year():
    counter = itertools.count(2200)
    return lambda: next(counter)


@pytest.fixture(scope="session")
def get_dash(client, world):
    """get_dash(params=None, role='FARM_OWNER', farm=<own account>, headers=None) -> response. ``farm=None`` leaves the
    account out of the query."""

    def _g(params: dict | None = None, role: str = "FARM_OWNER", farm=_UNSET, headers: dict | None = None):
        q = dict(params or {})
        if farm is _UNSET:
            q["farm_business_id"] = str(world["fid"])
        elif farm is not None:
            q["farm_business_id"] = farm
        return client.get(URL, params=q or None, headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def mk_cyc(rf, world):
    """mk_cyc(field, crop, year, status='IN_PROGRESS', farm='A', stock=True) -> crop_cycle row of that season year (the
    identity of a cycle cannot be changed afterwards); ``stock`` adds a live harvest so a sale can be registered."""

    def _c(field_row: dict, crop: dict, year: int, status: str = "IN_PROGRESS", farm: str = "A", stock: bool = True):
        fid = world["fid"] if farm == "A" else world["fid_b"]
        cyc = rf.insert("crop_cycle", farm_business_id=fid, field_id=field_row["field_id"], crop_id=crop["crop_id"],
                        season_year=year, status=status)
        if stock:
            rf.insert("harvest_log", crop_cycle_id=cyc["crop_cycle_id"], harvest_date=date(2027, 5, 10),
                      raw_harvest_qty=100200, marketable_qty=100000, moisture_percent=20)
        return cyc

    return _c


@dataclass
class Scene:
    year: int
    field1: dict
    field2: dict
    crop_x: dict
    crop_y: dict
    a: dict  # field1 / crop X: confirmed + settled sale 2,500,000 (settlement 2,000,000), 600,000 received, cost 1,000,000
    b: dict  # field1 / crop Y: confirmed sale 2,000,000 (not settled), cost 500,000
    c: dict  # field2 / crop X: no sale, cost 200,000 (+ one cancelled cost of 777 that must not count)
    d: dict  # field2 / crop X: CANCELLED cycle with a cost of 9,999,999 (out of every figure)
    other: dict = field(default_factory=dict)  # farm B cycle of the same year with a settled sale
    cycles: list = field(default_factory=list)

    @property
    def ids(self) -> list[str]:
        return [x["crop_cycle_id"] for x in (self.a, self.b, self.c)]


@pytest.fixture()
def build_scene(rf, world, fresh_year, settled, confirmed_sale, mk_cost, mk_pay, mk_cyc):
    """build_scene() -> Scene (see ``Scene``); every call uses a new season year."""

    def _b() -> Scene:
        year = fresh_year()
        fid = world["fid"]
        f1 = rf.insert("field", farm_business_id=fid, name=f"필지1-{year}")
        f2 = rf.insert("field", farm_business_id=fid, name=f"필지2-{year}")
        cx = rf.insert("crop_master", name=f"작물X-{year}")
        cy = rf.insert("crop_master", name=f"작물Y-{year}")
        a = mk_cyc(f1, cx, year)
        _c, _sale, st = settled(cycle=a, qty=1000, price=2500)
        mk_cost(a, 1000000)
        mk_pay(st["settlement_log_id"], amount=600000)
        b = mk_cyc(f1, cy, year)
        confirmed_sale(cycle=b, qty=1000, price=2000)
        mk_cost(b, 500000)
        c = mk_cyc(f2, cx, year, stock=False)
        mk_cost(c, 200000)
        mk_cost(c, 777, cancelled=True)
        d = mk_cyc(f2, cx, year, status="CANCELLED", stock=False)
        mk_cost(d, 9999999)
        fb = rf.insert("field", farm_business_id=world["fid_b"])
        other = mk_cyc(fb, cx, year, farm="B")
        mk_cost(other, 123456)
        return Scene(year, f1, f2, cx, cy, a, b, c, d, other)

    return _b
