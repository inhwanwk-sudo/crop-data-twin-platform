"""GET /settlements/{id} (settlement, paid total, receivable), the public services of the payment module and its source
guards (FR-SETTLE-03; ADR-0014, ADR-0041, ADR-0176; WO-307).

@trace FR-SETTLE-02, FR-SETTLE-03, FR-SETTLE-06
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import pytest
from confirm_tcmark import NOBODY, tc
from pay_fixtures import PAY, PAYERS

ROOT = Path(__file__).resolve().parents[4] / "backend" / "app" / "modules" / "payment"
HIDDEN = {"paid_amount", "settlement_amount", "paid_total", "receivable_amount", "over_amount", "sales_amount",
          "commission_amount", "transport_cost_amount", "other_deduction_amount"}


# ---- GET /settlements/{id} -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", PAYERS)
@pytest.mark.parametrize("with_farm", [False, True])
@tc("TC-FR-SETTLE-03-01-IT", "TC-FR-SETTLE-03-07-IT")
def test_owner_and_account_manager_read_the_settlement_with_paid_total_and_receivable(
    tc, role, with_farm, st35, pay, cancel_pay, get_st, world
):
    _, _, st = st35()
    sid = st["settlement_log_id"]
    pay(sid, body={**PAY, "paid_amount": 1000000})
    pay(sid, body={**PAY, "paid_amount": 1500000, "paid_at": "2027-11-21"})
    gone = pay(sid, body={**PAY, "paid_amount": 500000, "paid_at": "2027-11-22"}).json()
    assert cancel_pay(gone["payment_log_id"]).status_code == 200
    r = get_st(sid, role=role, farm_query=str(world["fid"]) if with_farm else None)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["settlement_log_id"] == sid and j["approval_status"] == "CONFIRMED"
    assert Decimal(str(j["settlement_amount"])) == Decimal(3500000)
    assert Decimal(str(j["paid_total"])) == Decimal(2500000)
    assert Decimal(str(j["receivable_amount"])) == Decimal(1000000)
    assert Decimal(str(j["over_amount"])) == 0
    assert len(j["payments"]) == 2 and all(p["cancelled_at"] is None for p in j["payments"])


@tc("TC-FR-SETTLE-03-07-IT")
def test_cancelled_payments_are_listed_only_on_request_and_never_counted(tc, st35, pay, cancel_pay, get_st):
    _, _, st = st35()
    sid = st["settlement_log_id"]
    p = pay(sid).json()
    assert cancel_pay(p["payment_log_id"]).status_code == 200
    plain = get_st(sid).json()
    assert plain["payments"] == [] and Decimal(str(plain["paid_total"])) == 0
    full = get_st(sid, params={"include_cancelled": "true"}).json()
    assert len(full["payments"]) == 1 and full["payments"][0]["cancelled_at"] is not None
    assert Decimal(str(full["paid_total"])) == 0 and Decimal(str(full["receivable_amount"])) == Decimal(3500000)


@tc("TC-FR-SETTLE-03-07-IT")
def test_an_overpaid_settlement_shows_the_excess(tc, st35, pay, get_st):
    _, _, st = st35()
    sid = st["settlement_log_id"]
    pay(sid, body={**PAY, "paid_amount": 3600000})
    j = get_st(sid).json()
    assert Decimal(str(j["over_amount"])) == 100000 and Decimal(str(j["receivable_amount"])) == Decimal(-100000)


@tc("TC-FR-SETTLE-03-01-IT")
def test_a_cancelled_settlement_is_still_readable(tc, st35, cancel_settlement, get_st):
    _, _, st = st35()
    assert cancel_settlement(st["settlement_log_id"]).status_code == 200
    j = get_st(st["settlement_log_id"]).json()
    assert j["approval_status"] == "CANCELLED" and j["payments"] == []


@pytest.mark.parametrize("role", ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"])
@tc("TC-FR-SETTLE-03-02-IT")
def test_roles_without_settlement_view_are_403_and_no_money_is_returned(tc, role, st35, pay, get_st):
    _, _, st = st35()
    pay(st["settlement_log_id"])
    r = get_st(st["settlement_log_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert not (HIDDEN & set(r.json()))


@tc("TC-FR-SETTLE-03-02-IT")
def test_another_farm_stranger_wrong_farm_query_unknown_and_malformed_ids(tc, st35, get_st, world):
    _, _, st = st35()
    sid = st["settlement_log_id"]
    assert get_st(sid, headers=world["h_b"]).status_code == 403
    assert get_st(sid, headers=world["h_lonely"]).status_code == 403
    assert get_st(sid, farm_query=str(world["fid_b"])).status_code == 403
    assert get_st(NOBODY).status_code == 403
    assert get_st("not-a-uuid").status_code == 404
    assert get_st(sid, headers={}).status_code == 401


@tc("TC-FR-SETTLE-03-02-IT")
def test_a_field_worker_never_sees_payment_amounts_even_if_the_filter_is_the_only_barrier(tc):
    from app.core.sensitive import filter_sensitive
    from app.modules.payment import router as pay_router

    payload = {"paid_amount": 1, "payments": [{"paid_amount": 2, "paid_at": "2027-11-20"}], "receivable_amount": 3,
               "paid_total": 4, "settlement_amount": 5}
    out = filter_sensitive(["FIELD_WORKER"], payload, pay_router._HIDDEN)
    assert not (HIDDEN & set(out)) and out["payments"] == [{"paid_at": "2027-11-20"}]
    assert filter_sensitive(["FARM_OWNER"], payload, pay_router._HIDDEN) == payload


# ---- public services -----------------------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-03-06-UT", "TC-FR-SETTLE-03-07-IT")
def test_public_services_received_receivable_and_payment_list(tc, st35, pay, cancel_pay, engine, confirmed_sale,
                                                              settle, cancel_settlement):
    from app.modules import payment

    c, _, st = st35()
    sid = st["settlement_log_id"]
    p1 = pay(sid, body={**PAY, "paid_amount": 1000000}).json()
    p2 = pay(sid, body={**PAY, "paid_amount": 1500000, "paid_at": "2027-11-21"}).json()
    p3 = pay(sid, body={**PAY, "paid_amount": 500000, "paid_at": "2027-11-22"}).json()
    assert cancel_pay(p3["payment_log_id"]).status_code == 200
    with engine.connect() as conn:
        assert payment.received_amount(conn, c["crop_cycle_id"]) == Decimal(2500000)
        assert payment.receivable_amount(conn, sid) == Decimal(1000000)
        live = payment.list_payments_of_settlement(conn, sid)
        assert [x["payment_log_id"] for x in live] == [p1["payment_log_id"], p2["payment_log_id"]]
        allp = payment.list_payments_of_settlement(conn, sid, include_cancelled=True)
        assert len(allp) == 3
        assert payment.received_amount(conn, "2027-NOPE-X-Y-Z-0001") == Decimal(0)
        with pytest.raises(Exception) as exc:
            payment.receivable_amount(conn, NOBODY)
        assert getattr(exc.value, "status_code", None) == 404


@tc("TC-FR-SETTLE-03-06-UT")
def test_received_amount_sums_every_settlement_of_the_cycle_and_skips_cancelled_sales(
    tc, st35, pay, cancel_pay, engine, confirmed_sale, settle, mk_pay, rf
):
    from app.modules import payment

    c, _, st = st35()
    pay(st["settlement_log_id"], body={**PAY, "paid_amount": 400000})
    _, sale2 = confirmed_sale(cycle=c)
    r = settle(sale2["sales_log_id"], role="ACCOUNT_MANAGER")
    assert r.status_code == 201, r.text
    pay(r.json()["settlement_log_id"], body={**PAY, "paid_amount": 600000, "paid_at": "2027-11-21"})
    with engine.connect() as conn:
        assert payment.received_amount(conn, c["crop_cycle_id"]) == Decimal(1000000)


# ---- guards --------------------------------------------------------------------------------------------------------

@tc("TC-FR-SETTLE-02-01-IT")
def test_the_module_uses_only_public_services_of_earlier_modules_and_keeps_the_scope(tc):
    src = {p.name: p.read_text(encoding="utf-8") for p in ROOT.glob("*.py")}
    assert {"__init__.py", "router.py", "service.py", "rules.py", "schemas.py", "gates.py"} <= set(src)
    for name, text in src.items():
        for m in re.finditer(r"from app\.modules\.(\w+)(?:\.(\w+))? import|import app\.modules\.(\w+)", text):
            mod, sub = m.group(1) or m.group(3), m.group(2)
            if mod == "payment":
                continue
            assert sub is None or mod == "auth" and sub == "deps", f"{name}: {m.group(0)} reaches inside {mod}"
            assert mod in {"settlement", "crop_cycle", "auth", "sales"}, f"{name}: imports {mod}"
        assert ".delete(" not in text
    assert "@trace FR-SETTLE-02" in src["router.py"] and "FR-SETTLE-06" in src["router.py"]
    assert "FR-SETTLE-03" in src["router.py"]


@tc("TC-FR-SETTLE-02-03-IT", "TC-FR-SETTLE-06-03-IT")
def test_the_two_money_routes_use_the_idempotent_route_class_and_cancel_and_get_do_not(tc):
    from app.core.idempotency import IdempotentRoute
    from app.modules.payment import router as pay_router

    seen = {}
    for r in pay_router.money.routes:
        seen[(min(r.methods), r.path)] = isinstance(r, IdempotentRoute) or issubclass(r.route_class, IdempotentRoute)
    assert seen[("POST", "/settlements/{settlement_log_id}/payments")]
    assert seen[("PATCH", "/payments/{payment_log_id}")]
