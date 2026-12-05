"""The dashboard reads with a constant number of statements and writes nothing (ADR-0183; WO-438; QA-D-100, QA-D-101).

Added beside the W3 dashboard tests, which stay untouched. Three guarantees:
* the batch figures equal, cycle for cycle and basis for basis, the profit view of ``GET /crop-cycles/{id}/profit-summary``
  (cost inclusion table of ADR-0098, subsidy 3-way split, labor cash, material CASH/MANAGEMENT, settlements, payments);
* the number of SQL statements of ``GET /dashboard/metrics`` and of the worker view does not grow with the cycle count
  (20 -> 200 cycles), and none of them is an INSERT, UPDATE or DELETE;
* ``profit_summary`` is not touched by a dashboard read (row count and ``calculated_at`` unchanged).

@trace FR-PROFIT-03, FR-PROFIT-05
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import event

YEAR_FIELDS = ("total_cost_amount", "total_sales_amount", "other_income_amount", "asset_investment_amount",
               "net_profit_amount", "settled_amount", "received_amount", "confirmation_status")


def D(v) -> Decimal:
    return Decimal(str(v))


def _rich_scene(build_scene, rf, mk_cost, mk_subsidy, mk_sale, rows):
    """The standard scene plus every special row of the profit rules: three subsidy types (one cancelled), CASH and
    MANAGEMENT material rows, depreciation, labor cash, a pending sale and a cancelled one."""
    s = build_scene()
    mk_subsidy(s.a, "OPERATING_OFFSET", 120000)
    mk_subsidy(s.a, "INCOME_OFFSET", 80000)
    mk_subsidy(s.a, "ASSET_INVESTMENT", 500000)
    mk_subsidy(s.a, "OPERATING_OFFSET", 999, cancelled=True)
    mk_cost(s.b, 40000, basis="CASH", category="MATERIAL")
    mk_cost(s.b, 30000, basis="MANAGEMENT", category="MATERIAL")
    dep = rows("SELECT d.detail_id FROM code_detail d JOIN code_category k USING (category_id) "
               "WHERE d.detail_code = 'DEPRECIATION_COST' LIMIT 1")[0]["detail_id"]
    mk_cost(s.c, 55000, category="EQUIPMENT", cost_detail_code_id=dep)
    mk_cost(s.c, 12345, category="LABOR", source_table="labor_usage")
    log = rf.insert("work_log", crop_cycle_id=s.a["crop_cycle_id"], log_date=date(2027, 5, 3))
    rf.insert("labor_usage", work_log_id=log["work_log_id"], labor_type="HIRED", work_days=2,
              cash_cost_amount=160000, management_cost_amount=160000)
    mk_sale(s.b, role="FARM_MANAGER", sold_qty=10, unit_price_amount=1000)  # PENDING
    return s


def test_wo438_batch_figures_equal_the_profit_view_on_both_bases(
    build_scene, rf, mk_cost, mk_subsidy, mk_sale, rows, engine, world
):
    from app.modules.dashboard import service
    from app.modules.profit import get_profit_summary

    s = _rich_scene(build_scene, rf, mk_cost, mk_subsidy, mk_sale, rows)
    ids = [c["crop_cycle_id"] for c in (s.a, s.b, s.c)]
    for basis in ("CASH", "MANAGEMENT"):
        with engine.connect() as conn:
            got = service._summaries(conn, ids, basis)
            for cid in ids:
                want = get_profit_summary(conn, cid, basis)
                for k in YEAR_FIELDS:
                    if k == "confirmation_status":
                        assert got[cid][k] == want[k], (basis, cid, k)
                    else:
                        assert D(got[cid][k]) == D(want[k]), (basis, cid, k, got[cid][k], want[k])
            conn.rollback()  # the profit view stores its rows; this test needs none of them


def test_wo438_the_dashboard_totals_follow_the_profit_view_of_the_cycles(
    build_scene, rf, mk_cost, mk_subsidy, mk_sale, rows, get_dash, get_profit
):
    s = _rich_scene(build_scene, rf, mk_cost, mk_subsidy, mk_sale, rows)
    for basis in ("CASH", "MANAGEMENT"):
        totals = get_dash({"period": str(s.year), "basis": basis}).json()["totals"]
        views = [get_profit(c["crop_cycle_id"], params={"basis": basis}).json() for c in (s.a, s.b, s.c)]
        for key, src in (("total_cost_amount", "total_cost_amount"), ("total_sales_amount", "total_sales_amount"),
                         ("net_profit_amount", "net_profit_amount"), ("other_income_amount", "other_income_amount"),
                         ("asset_investment_amount", "asset_investment_amount"),
                         ("settled_amount", "settled_amount"), ("received_amount", "received_amount")):
            assert D(totals[key]) == sum((D(v[src]) for v in views), Decimal(0)), (basis, key)
    assert get_dash({"period": str(s.year)}).json()["approvals"]["pending_sales_confirm_count"] == 1


class _Counter:
    def __init__(self, engine):
        self.engine, self.sql = engine, []

    def _on(self, conn, cursor, statement, parameters, context, executemany):
        self.sql.append(statement.lstrip().split(None, 1)[0].upper())

    def __enter__(self):
        event.listen(self.engine, "before_cursor_execute", self._on)
        return self

    def __exit__(self, *exc):
        event.remove(self.engine, "before_cursor_execute", self._on)

    @property
    def writes(self):
        return [w for w in self.sql if w in ("INSERT", "UPDATE", "DELETE")]


def _extra_cycles(rf, mk_cyc, mk_cost, world, field_row, year, n):
    for i in range(n):
        crop = rf.insert("crop_master", name=f"성능작물-{year}-{uuid.uuid4().hex[:6]}")
        cyc = mk_cyc(field_row, crop, year, stock=False)
        mk_cost(cyc, 1000 + i)


def test_wo438_statement_count_is_constant_and_the_read_writes_nothing(
    build_scene, rf, mk_cyc, mk_cost, mk_subsidy, mk_sale, rows, engine, world
):
    from app.core.permissions import authorize
    from app.modules.dashboard import build_metrics

    s = _rich_scene(build_scene, rf, mk_cost, mk_subsidy, mk_sale, rows)
    owner = world["users"]["FARM_OWNER"]
    farm = uuid.UUID(str(world["fid"]))
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()

    def measure(scope: str):
        with engine.connect() as conn:
            ctx = authorize(conn, uuid.UUID(str(owner["app_user_id"])), "PROFIT_VIEW", farm)
            with _Counter(engine) as c:
                out = build_metrics(conn, ctx, farm, scope, s.year, "MANAGEMENT", today=today)
            conn.rollback()
        return len(c.sql), c.writes, out["cycle_count"]

    before = rows("SELECT count(*) AS n, max(calculated_at) AS m FROM profit_summary")[0]
    _extra_cycles(rf, mk_cyc, mk_cost, world, s.field1, s.year, 17)  # 3 + 17 = 20 cycles
    n20, writes20, cycles20 = measure("field")
    _extra_cycles(rf, mk_cyc, mk_cost, world, s.field1, s.year, 180)  # 200 cycles
    n200, writes200, cycles200 = measure("field")
    after = rows("SELECT count(*) AS n, max(calculated_at) AS m FROM profit_summary")[0]
    assert (cycles20, cycles200) == (20, 200)
    with engine.connect() as conn:  # reference only: what the per-cycle profit read costs (the former dashboard path)
        from app.modules.profit import list_profit_summaries

        old_ids = [r["crop_cycle_id"] for r in rows("SELECT crop_cycle_id FROM crop_cycle WHERE season_year = %s "
                                                    "AND status <> 'CANCELLED'", (s.year,))]
        with _Counter(engine) as old:
            list_profit_summaries(conn, old_ids, "MANAGEMENT")
        conn.rollback()
    print(f"WO438_STATEMENTS cycles=20:{n20} cycles=200:{n200} former_profit_loop_200={len(old.sql)}")
    assert n20 == n200, f"statements grow with the cycles: {n20} -> {n200}"
    assert n200 <= 40, n200
    assert writes20 == [] and writes200 == [], "a dashboard read must not write"
    assert (before["n"], before["m"]) == (after["n"], after["m"]), "profit_summary must stay untouched"


def test_wo438_worker_view_statement_count_is_constant(build_scene, rf, mk_cyc, mk_cost, engine, world):
    from app.core.permissions import authorize
    from app.modules.dashboard import worker_dashboard

    s = build_scene()
    fm = world["users"]["FARM_MANAGER"]
    farm = uuid.UUID(str(world["fid"]))

    def measure():
        with engine.connect() as conn:
            ctx = authorize(conn, uuid.UUID(str(fm["app_user_id"])), "WORK_LOG_VIEW", farm)
            with _Counter(engine) as c:
                worker_dashboard(conn, ctx, farm, s.year)
            conn.rollback()
        return len(c.sql), c.writes

    _extra_cycles(rf, mk_cyc, mk_cost, world, s.field1, s.year, 17)
    n20, w20 = measure()
    _extra_cycles(rf, mk_cyc, mk_cost, world, s.field1, s.year, 180)
    n200, w200 = measure()
    assert n20 == n200 and w20 == [] and w200 == []


def test_wo438_profit_summary_endpoint_still_stores(build_scene, get_profit, rows):
    """Decision 2 of ADR-0183: the stored copy is written by the profit endpoint only."""
    s = build_scene()
    assert get_profit(s.a["crop_cycle_id"]).status_code == 200
    got = rows("SELECT count(*) AS n FROM profit_summary WHERE crop_cycle_id = %s", (s.a["crop_cycle_id"],))[0]["n"]
    assert got == 2  # CASH and MANAGEMENT
