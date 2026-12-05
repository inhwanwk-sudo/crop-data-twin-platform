"""Public services of the settlement module, the settlement approval queue and the module's guards (WO-306).

The approval queue of confirmed sales awaiting the settlement step is tested through ``settlement.pending_for_caller``
and, for the HTTP side, with the source registered into ``approvals.sources`` by the test itself: the registration in
``approvals/sources.py`` lives outside this work order's paths (RESULT-WO-306, shared-file change request).

@trace FR-SETTLE-01, FR-SETTLE-04, FR-SETTLE-05
"""

from __future__ import annotations

import re
import uuid
from decimal import Decimal
from pathlib import Path

import pytest
from confirm_tcmark import NOBODY, tc

ROOT = Path(__file__).resolve().parents[4] / "backend" / "app" / "modules" / "settlement"


def _targets(resp):
    return [i["target_id"] for i in resp.json()["items"]]


# ---- public services -----------------------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-01-02-IT")
def test_get_settlement_status_of_sale_settled_amount_and_scope(tc, settled, confirmed_sale, cancel_settlement, engine, world):
    from app.modules import settlement

    c, sale, st = settled(body={"commission_amount": 400000, "transport_cost_amount": 100000,
                                "other_deduction_amount": 0})
    _, sale2 = confirmed_sale(cycle=c)  # a second, still unsettled sale of the same cycle
    with engine.connect() as conn:
        got = settlement.get_settlement(conn, st["settlement_log_id"])
        assert got["settlement_log_id"] == st["settlement_log_id"] and got["approval_status"] == "CONFIRMED"
        assert Decimal(str(got["settlement_amount"])) == Decimal(2000000)
        assert settlement.settlement_status_of_sale(conn, sale["sales_log_id"]) == "CONFIRMED"
        assert settlement.settlement_status_of_sale(conn, sale2["sales_log_id"]) is None
        assert settlement.settled_amount(conn, c["crop_cycle_id"]) == Decimal(2000000)
        scope = settlement.get_settlement_scope(conn, st["settlement_log_id"])
        assert str(scope.farm_business_id) == str(world["fid"]) and scope.crop_cycle_id == c["crop_cycle_id"]
        assert str(scope.sales_log_id) == sale["sales_log_id"] and scope.approval_status == "CONFIRMED"
        assert str(scope.approved_by) == str(world["users"]["FARM_OWNER"]["app_user_id"])
        with pytest.raises(Exception) as exc:
            settlement.get_settlement(conn, NOBODY)
        assert getattr(exc.value, "status_code", None) == 404
        with pytest.raises(Exception) as exc2:
            settlement.get_settlement_scope(conn, "abc")
        assert getattr(exc2.value, "status_code", None) == 404
    assert cancel_settlement(st["settlement_log_id"]).status_code == 200
    with engine.connect() as conn:
        assert settlement.settlement_status_of_sale(conn, sale["sales_log_id"]) is None  # a cancelled one is not live
        assert settlement.settled_amount(conn, c["crop_cycle_id"]) == Decimal(0)


@tc("TC-FR-SETTLE-01-02-IT")
def test_settled_amount_ignores_pending_cancelled_settlements_and_cancelled_sales(
    tc, stocked, mk_sale, confirm, mk_settlement, rows, engine
):
    from app.modules import settlement

    c = stocked()
    ok = mk_sale(c)
    assert confirm(ok["sales_log_id"]).status_code == 200
    mk_settlement(ok["sales_log_id"], status="CONFIRMED", amount=700)
    pend = mk_sale(c)
    assert confirm(pend["sales_log_id"]).status_code == 200
    mk_settlement(pend["sales_log_id"], status="PENDING", amount=50)
    gone = mk_sale(c)
    mk_settlement(gone["sales_log_id"], status="CANCELLED", amount=9)
    with engine.connect() as conn:
        assert settlement.settled_amount(conn, c["crop_cycle_id"]) == Decimal(700)
        assert settlement.settled_amount(conn, c["crop_cycle_id"], include_pending=True) == Decimal(750)
        assert settlement.settlement_status_of_sale(conn, pend["sales_log_id"]) == "PENDING"


# ---- the queue of sales waiting for the settlement step --------------------------------------------------------------

@tc("TC-FR-SETTLE-01-01-IT")
def test_confirmed_sales_without_a_settlement_wait_for_somebody_other_than_the_confirmer(
    tc, stocked, mk_sale, confirm, settle, engine, world
):
    from app.core.permissions import authorize
    from app.modules import settlement

    c = stocked()
    s = mk_sale(c, role="FARM_MANAGER", sold_qty=200, unit_price_amount=2500)
    pending_sale = mk_sale(c)  # PENDING sales are not in the queue
    assert confirm(s["sales_log_id"], role="SALES_MANAGER").status_code == 200

    def items(role):
        u = uuid.UUID(str(world["users"][role]["app_user_id"]))
        with engine.connect() as conn:
            ctx = authorize(conn, u, "SETTLEMENT_CONFIRM", uuid.UUID(str(world["fid"])))
            return settlement.pending_for_caller(conn, ctx, crop_cycle_id=c["crop_cycle_id"])

    for role in ("FARM_OWNER", "ACCOUNT_MANAGER"):
        got = items(role)
        assert [i["target_id"] for i in got] == [s["sales_log_id"]], role
        it = got[0]
        assert it["type"] == "SETTLEMENT_CONFIRM" and it["crop_cycle_id"] == c["crop_cycle_id"]
        assert it["amount"] == 500_000 and it["title"] and it["requested_at"]
        assert it["requested_by"] == str(world["users"]["SALES_MANAGER"]["app_user_id"])
    assert items("SALES_MANAGER") == []  # his own confirmation: excluded (BMD-0017)
    assert pending_sale["sales_log_id"] not in [i["target_id"] for i in items("FARM_OWNER")]
    assert settle(s["sales_log_id"], role="FARM_OWNER").status_code == 201
    assert items("ACCOUNT_MANAGER") == []


@tc("TC-FR-SETTLE-01-01-IT")
def test_the_queue_is_visible_through_get_approvals_pending_once_the_source_is_registered(
    tc, stocked, mk_sale, confirm, settle, get_pending, monkeypatch, world
):
    from app.modules import settlement
    from app.modules.approvals import sources

    monkeypatch.setitem(sources._SOURCES, "SETTLEMENT_CONFIRM",
                        lambda conn, ctx, cycle: settlement.pending_for_caller(conn, ctx, crop_cycle_id=cycle))
    c = stocked()
    s = mk_sale(c, role="FARM_MANAGER", sold_qty=1000)
    assert confirm(s["sales_log_id"], role="SALES_MANAGER").status_code == 200
    q = {"crop_cycle_id": c["crop_cycle_id"], "type": "SETTLEMENT_CONFIRM"}
    r = get_pending(q, role="ACCOUNT_MANAGER")
    assert r.status_code == 200 and _targets(r) == [s["sales_log_id"]]
    item = r.json()["items"][0]
    assert set(item) >= {"type", "target_id", "title", "crop_cycle_id", "amount", "requested_at", "requested_by"}
    assert _targets(get_pending(q, role="SALES_MANAGER")) == []
    both = get_pending({"crop_cycle_id": c["crop_cycle_id"]}, role="FARM_OWNER")
    assert {i["type"] for i in both.json()["items"]} == {"SETTLEMENT_CONFIRM"}
    assert settle(s["sales_log_id"], role="ACCOUNT_MANAGER").status_code == 201
    assert _targets(get_pending(q, role="FARM_OWNER")) == []


@pytest.mark.parametrize("role", ["FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"])
@tc("TC-FR-SETTLE-01-05-IT")
def test_roles_without_any_sales_right_get_an_empty_approval_list(tc, role, get_pending):
    # WO-413 (ADR-0063 item 4, ADR-0180 section 3, QA-D-066): was ``r.status_code == 403 and "items" not in r.json()``
    r = get_pending(role=role)
    assert r.status_code == 200 and r.json()["items"] == []


@pytest.mark.parametrize("who", ["h_b", "h_lonely"])
@tc("TC-FR-SETTLE-01-05-IT")
def test_other_accounts_see_nothing_of_the_settlement_queue(tc, who, get_pending, world, stocked, mk_sale, confirm):
    c = stocked()
    s = mk_sale(c)
    assert confirm(s["sales_log_id"]).status_code == 200
    assert get_pending({"farm_business_id": str(world["fid"])}, headers=world[who]).status_code == 403
    r = get_pending({"type": "SETTLEMENT_CONFIRM"}, headers=world[who])
    assert r.status_code == 403 or r.json()["items"] == []


# ---- guards ---------------------------------------------------------------------------------------------------------

def test_the_module_imports_only_public_services_and_reads_no_extended_table():
    """PD-33: only ``__all__`` functions of earlier modules; NULL-safe (no Extended join)."""
    text = "\n".join(p.read_text(encoding="utf-8") for p in ROOT.glob("*.py"))
    assert not re.search(r"from app\.modules\.(?!settlement)\w+\.(router|repo|service|gates|rules|schemas)", text)
    assert not re.search(r"\bJOIN\s+(storage_lot|inventory_txn|sales_lot_allocation)", text, re.IGNORECASE)
    assert not re.search(r"^\s*(from|import)\s+app\.modules\.(profit|payment|close_period)", text, re.MULTILINE)


def test_the_settlement_routes_are_money_routes_with_the_idempotent_route_class():
    from app.core.idempotency import IdempotentRoute
    from app.modules.settlement import router as mod

    found = {}
    for r in mod.money.routes:
        found[(tuple(sorted(r.methods)), r.path)] = isinstance(r, IdempotentRoute)  # type: ignore[attr-defined]
    assert found[(("POST",), "/sales-logs/{sales_log_id}/settlement")] is True
    assert found[(("POST",), "/settlements/{settlement_log_id}/cancel")] is True
