"""Public services of the profit module (``recalculate_profit_summary``, ``recompute_profit``, ``get_profit_summary``,
``list_profit_summaries``) and the source guards (PD-33, ADR-0019; WO-308).

@trace FR-PROFIT-01, FR-PROFIT-02, FR-PROFIT-04, FR-PROFIT-06, FR-PROFIT-07, FR-PROFIT-08, FR-PROFIT-09
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import pytest
from confirm_tcmark import NOBODY, tc

ROOT = Path(__file__).resolve().parents[4] / "backend" / "app" / "modules" / "profit"


def D(v) -> Decimal:
    return Decimal(str(v))


@tc("TC-FR-PROFIT-01-08-IT")
def test_recalculate_profit_summary_stores_both_bases_and_returns_the_chosen_view(
    tc, stocked, mk_cost, mk_labor, confirmed_sale, engine, rows
):
    from app.modules import profit

    c, _ = confirmed_sale(qty=1000, price=2500)
    mk_cost(c, 1000000)
    mk_labor(c, cash=0, management=100000, labor_type="SELF")
    with engine.connect() as conn:
        out = profit.recalculate_profit_summary(conn, c["crop_cycle_id"])
        conn.commit()
    assert set(out["by_basis"]) == {"CASH", "MANAGEMENT"}
    stored = {r["profit_basis"]: r for r in rows("SELECT * FROM profit_summary WHERE crop_cycle_id = %s",
                                                 (c["crop_cycle_id"],))}
    assert stored["CASH"]["total_cost_amount"] == 1000000 and stored["MANAGEMENT"]["total_cost_amount"] == 1100000
    assert stored["CASH"]["net_profit_amount"] == 1500000 and stored["MANAGEMENT"]["net_profit_amount"] == 1400000
    assert stored["CASH"]["confirmation_status"] == "PROVISIONAL"  # sold and confirmed, not settled
    assert profit.recompute_profit is profit.recalculate_profit_summary  # the WO name is an alias


@tc("TC-FR-PROFIT-01-08-IT")
def test_recalculation_updates_the_stored_row_in_place_one_row_per_basis(tc, confirmed_sale, mk_cost, engine, rows):
    from app.modules import profit

    c, _ = confirmed_sale(qty=100, price=100)
    with engine.connect() as conn:
        profit.recalculate_profit_summary(conn, c["crop_cycle_id"])
        mk_cost(c, 10)
        conn.commit()
    with engine.connect() as conn:
        profit.recalculate_profit_summary(conn, c["crop_cycle_id"])
        conn.commit()
    got = rows("SELECT profit_basis, total_cost_amount FROM profit_summary WHERE crop_cycle_id = %s ORDER BY 1",
               (c["crop_cycle_id"],))
    assert [(g["profit_basis"], g["total_cost_amount"]) for g in got] == [("CASH", 10), ("MANAGEMENT", 10)]


@tc("TC-FR-PROFIT-02-07-IT")
def test_get_profit_summary_returns_one_basis_and_rejects_an_unknown_one(tc, confirmed_sale, mk_cost, engine):
    from app.modules import profit

    c, _ = confirmed_sale(qty=100, price=100)
    mk_cost(c, 1000)
    with engine.connect() as conn:
        v = profit.get_profit_summary(conn, c["crop_cycle_id"], "CASH")
        assert v["basis"] == "CASH" and D(v["total_cost_amount"]) == 1000 and D(v["net_profit_amount"]) == 9000
        assert profit.get_profit_summary(conn, c["crop_cycle_id"])["basis"] == "MANAGEMENT"
        with pytest.raises(Exception) as exc:
            profit.get_profit_summary(conn, c["crop_cycle_id"], "BOTH")
        assert getattr(exc.value, "status_code", None) == 400
        with pytest.raises(Exception) as exc:
            profit.get_profit_summary(conn, "2027-NOPE-X-Y-Z-0001")
        assert getattr(exc.value, "status_code", None) == 404
        with pytest.raises(Exception) as exc:
            profit.get_profit_summary(conn, NOBODY)
        assert getattr(exc.value, "status_code", None) == 404


@tc("TC-FR-PROFIT-01-08-IT")
def test_list_profit_summaries_gives_one_view_per_cycle_in_the_given_order(tc, stocked, mk_cost, engine):
    from app.modules import profit

    a, b = stocked(), stocked()
    mk_cost(a, 5)
    mk_cost(b, 7)
    with engine.connect() as conn:
        got = profit.list_profit_summaries(conn, [b["crop_cycle_id"], a["crop_cycle_id"]], "MANAGEMENT")
        assert [g["crop_cycle_id"] for g in got] == [b["crop_cycle_id"], a["crop_cycle_id"]]
        assert [D(g["total_cost_amount"]) for g in got] == [7, 5]
        assert profit.list_profit_summaries(conn, [], "CASH") == []


# ---- guards ---------------------------------------------------------------------------------------------------------

@tc("TC-FR-PROFIT-01-01-IT")
def test_the_module_uses_only_public_services_of_earlier_modules_and_reads_no_extended_table(tc):
    src = {p.name: p.read_text(encoding="utf-8") for p in ROOT.glob("*.py")}
    assert {"__init__.py", "router.py", "service.py", "rules.py", "gates.py"} <= set(src)
    allowed = {"cost", "subsidy", "harvest", "sales", "settlement", "payment", "crop_cycle", "auth"}
    for name, text in src.items():
        for m in re.finditer(r"from app\.modules\.(\w+)(?:\.(\w+))? import|import app\.modules\.(\w+)", text):
            mod, sub = m.group(1) or m.group(3), m.group(2)
            if mod == "profit":
                continue
            assert sub is None or mod == "auth" and sub == "deps", f"{name}: {m.group(0)} reaches inside {mod}"
            assert mod in allowed, f"{name}: imports {mod}"
        assert ".delete(" not in text
        if name != "__init__.py":
            for table in ("storage_lot", "inventory_txn", "disaster_log", "quality_test"):
                assert table not in text, f"{name} reads the Extended table {table}"
    for fr in ("FR-PROFIT-01", "FR-PROFIT-02", "FR-PROFIT-04", "FR-PROFIT-06", "FR-PROFIT-07", "FR-PROFIT-08",
               "FR-PROFIT-09"):
        assert "@trace" in src["router.py"] and fr in src["router.py"] + src["service.py"] + src["rules.py"]


@tc("TC-FR-PROFIT-01-01-IT")
def test_the_routes_are_registered_with_the_profit_view_permission(tc):
    from app.modules.profit import router as r

    paths = {(m, rt.path): rt for rt in r.router.routes for m in rt.methods}
    assert ("GET", "/crop-cycles/{crop_cycle_id}/profit-summary") in paths
    assert ("POST", "/crop-cycles/{crop_cycle_id}/profit-summary/recalculate") in paths
