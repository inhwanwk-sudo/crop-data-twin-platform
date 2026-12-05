"""W3 final gate (WO-329, qa): independent cross checks of the settlement list that WO-314 added after the W3 backend gate (ADR-0179) and of the
read-only guarantees around it. Real app + throwaway ``test_<hex>`` schema (PD-21; farm_db ``public`` is never read or written). No test here claims a
TC-ID (supporting evidence only, like ``test_w3_gate.py``).

* ``GET /farm-businesses/{id}/settlements`` keeps its SQL statement count flat in the number of settlements (QA charter: N+1, ADR-0179 "no N+1")
* its numbers are re-derived by hand from the requests (paid total = sum of the live payments, receivable = settlement - paid), a cancelled payment is
  not counted and a cancelled settlement is out of the default list (ADR-0057)
* the list is read-only: no Idempotency-Key needed, no row written (audit_log, settlement_log, payment_log unchanged)
* the roles without SETTLEMENT_VIEW (incl. SALES_MANAGER, QA-WO-329 design follow-up) answer 403 and no money key is in the body (FR-AUTH-04)
* a preparation account (FARM_STARTUP_PREP) is refused (FR-AUTH-06)
"""
from __future__ import annotations

import pytest
from test_w3_gate import W3, _count_queries, _open_periods, key, w3  # noqa: F401  (fixtures are re-used as they are)

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")

@pytest.fixture
def world(w3):  # noqa: F811  (the imported module fixture, requested by name)
    return w3


MONEY = {"settlement_amount", "paid_total", "receivable_amount", "over_amount", "sales_amount", "commission_amount", "transport_cost_amount",
         "other_deduction_amount"}


def _list(w: W3, who: str = "AM", **params):
    return w.req(who, "GET", f"/farm-businesses/{w.farm}/settlements", params=params or None)


def _walk(node, out: set[str]) -> set[str]:
    if isinstance(node, dict):
        for k, v in node.items():
            out.add(k)
            _walk(v, out)
    elif isinstance(node, list):
        for v in node:
            _walk(v, out)
    return out


def test_settlement_list_numbers_are_rederived_by_hand_and_cancelled_rows_stay_out(world: W3):
    """paid_total = sum of the live payments; receivable = settlement - paid; a cancelled payment is not counted; a cancelled settlement leaves the
    default list and comes back with include_cancelled (ADR-0057, ADR-0179)."""
    w = world
    cid, _sale, st = w.settled_chain(qty=1000, price=2500)  # 2,500,000 - 100,000 - 50,000 = 2,350,000
    sid = st["settlement_log_id"]
    assert float(st["settlement_amount"]) == 2350000
    p1 = w.money("FO", "POST", f"/settlements/{sid}/payments", {"paid_amount": 1000000, "paid_at": "2027-06-01", "payment_method": "계좌이체"})
    p2 = w.money("FO", "POST", f"/settlements/{sid}/payments", {"paid_amount": 500000, "paid_at": "2027-06-02", "payment_method": "계좌이체"})
    assert p1.status_code == 201 and p2.status_code == 201, (p1.text, p2.text)
    row = next(i for i in _list(w, crop_cycle_id=cid).json()["items"] if i["settlement_log_id"] == sid)
    assert (float(row["paid_total"]), float(row["receivable_amount"])) == (1500000, 850000)
    # cancel the 500,000 payment: it no longer counts
    pid = p2.json()["payment_log_id"]
    assert w.money("FO", "POST", f"/payments/{pid}/cancel", {"reason": "오입력"}).status_code in (200, 201)
    row = next(i for i in _list(w, crop_cycle_id=cid).json()["items"] if i["settlement_log_id"] == sid)
    assert (float(row["paid_total"]), float(row["receivable_amount"])) == (1000000, 1350000)
    # cancel the settlement (FARM_OWNER only): gone from the default list, present with include_cancelled / status=CANCELLED
    first = w.money("FO", "POST", f"/settlements/{sid}/cancel", {"reason": "재정산"})
    if first.status_code == 409:  # a settlement with a live payment is not cancellable: the rule's answer says so, the payment goes first
        assert "입금" in first.text, first.text
        assert w.money("FO", "POST", f"/payments/{p1.json()['payment_log_id']}/cancel", {"reason": "오입력"}).status_code in (200, 201)
        first = w.money("FO", "POST", f"/settlements/{sid}/cancel", {"reason": "재정산"})
    assert first.status_code in (200, 201), first.text
    assert sid not in {i["settlement_log_id"] for i in _list(w, crop_cycle_id=cid).json()["items"]}
    assert sid in {i["settlement_log_id"] for i in _list(w, crop_cycle_id=cid, include_cancelled="true").json()["items"]}
    assert sid in {i["settlement_log_id"] for i in _list(w, crop_cycle_id=cid, status="CANCELLED").json()["items"]}


def test_settlement_list_is_read_only_and_needs_no_idempotency_key(world: W3):
    w = world
    w.settled_chain(qty=100, price=2500)
    before = {t: w.one(f"SELECT COUNT(*) FROM {t}") for t in ("audit_log", "settlement_log", "payment_log", "sales_log")}
    for _ in range(3):
        r = w.client.get(f"/api/v1/farm-businesses/{w.farm}/settlements", headers=w.h["AM"])  # no Idempotency-Key
        assert r.status_code == 200, r.text
    after = {t: w.one(f"SELECT COUNT(*) FROM {t}") for t in before}
    assert after == before


def test_settlement_list_statement_count_is_flat_in_the_number_of_settlements(world: W3):
    """QA charter (N+1): 40 more settlements must not add statements (tolerance +1)."""
    w = world
    if not hasattr(w.app.state, "engine"):
        pytest.skip("engine is not exposed on app.state in this build")

    def hit():
        r = _list(w, limit=500)
        assert r.status_code == 200, r.text[:200]

    cid = w.cycle(marketable=1000000)
    for _ in range(2):
        s = w.sale(cid, qty=1, price=1000)
        assert w.money("SM", "POST", f"/sales-logs/{s['sales_log_id']}/confirm").status_code == 200
        assert w.money("AM", "POST", f"/sales-logs/{s['sales_log_id']}/settlement", {"commission_amount": 0, "transport_cost_amount": 0, "other_deduction_amount": 0}).status_code == 201
    small = _count_queries(w, hit)
    for _ in range(40):
        s = w.sale(cid, qty=1, price=1000)
        assert w.money("SM", "POST", f"/sales-logs/{s['sales_log_id']}/confirm").status_code == 200
        assert w.money("AM", "POST", f"/sales-logs/{s['sales_log_id']}/settlement", {"commission_amount": 0, "transport_cost_amount": 0, "other_deduction_amount": 0}).status_code == 201
    large = _count_queries(w, hit)
    assert large <= small + 1, f"settlement list statements {small} -> {large} for 40 more settlements"
    assert _list(w, limit=500).json()["total"] >= 42


@pytest.mark.parametrize("who", ["FM", "FW", "CO", "SM"])
def test_roles_without_settlement_view_get_403_and_no_money_key(world: W3, who: str):
    """SALES_MANAGER holds SETTLEMENT_CONFIRM but not SETTLEMENT_VIEW (seed): it is refused here — a design follow-up (QA-WO-329), asserted as it is."""
    r = _list(world, who)
    assert r.status_code == 403, r.text
    assert not (MONEY & _walk(r.json(), set()))


def test_preparation_account_is_refused_on_the_list(world: W3):
    r = world.client.get(f"/api/v1/farm-businesses/{world.prep_farm}/settlements", headers=world.h["PREP"])
    assert r.status_code == 403, r.text


def test_list_limit_is_capped_at_500(world: W3):
    assert _list(world, limit=501).status_code in (400, 422)
    assert _list(world, limit=500).status_code == 200
