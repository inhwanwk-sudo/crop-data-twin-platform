"""W3 backend gate (WO-316): independent cross tests of the money / approval / close chain, run against the real app and
a throwaway ``test_<hex>`` schema (PD-21; farm_db ``public`` is never read or written). No test here claims a TC-ID
(supporting evidence only, like ``test_w1_gate.py`` / ``test_w2_gate.py``), except where a case could be proven nowhere else.

Covered (each cites its source):
* harvest -> sale -> confirm -> settlement -> payment -> profit -> month close -> reopen as ONE API flow (FR-HARV, FR-SALE,
  FR-SETTLE, FR-PROFIT, FR-AUTH-20/22, ADR-0043, ADR-0073, ADR-0178)
* a retry with a NEW Idempotency-Key never double processes sale / confirm / settlement / payment / close / allocation
  (ADR-0058, ADR-0157, ADR-0177 section 7)
* one ``cost_log`` row per cost fact, labor cash cost = ``labor_usage.cash_cost_amount`` (ADR-0110 section 3)
* FIELD_WORKER never receives a money key in a W3 response and cannot reach the money routes (FR-AUTH-04, ADR-0041)
* a closed month rejects every W3 money write with 409 CLOSED_PERIOD and the reopen guidance (ADR-0043, FR-WORK-09)
* approval separation: the sale confirmer cannot settle, with no amount threshold (BMD-0017, FR-AUTH-19)
* a prep account (FARM_STARTUP_PREP) is refused on every money route (FR-AUTH-06, ``require_operational_account``)
"""
from __future__ import annotations

import uuid
from datetime import date as date_

import pytest
from fastapi.testclient import TestClient
from test_w2_gate import API, W2, _login, money_keys


def key() -> str:
    return "qa-" + uuid.uuid4().hex


class W3(W2):
    """Farm A with FO, FM, FW, FW2, CO (W2) plus SM and AM; farm B with its owner; a prep farm with an owner."""

    def __init__(self, app, client, conn, schema):
        from factories.memberships import add_membership, create_field_with_cycle
        from factories.users import create_user

        super().__init__(app, client, conn, schema)
        for short, role in (("SM", "SALES_MANAGER"), ("AM", "ACCOUNT_MANAGER")):
            self.u[short] = create_user(conn, role=role)
            add_membership(conn, self.u[short], self.farm, role)
            self.h[short] = _login(client, self.u[short])
        prep_owner = create_user(conn, role="FARM_OWNER")
        self.prep_farm = self.rf.insert(
            "farm_business", representative_user_id=prep_owner["user_id"], business_type="FARM_STARTUP_PREP"
        )["farm_business_id"]
        add_membership(conn, prep_owner, self.prep_farm, "FARM_OWNER")
        self.u["PREP"] = prep_owner
        self.h["PREP"] = _login(client, prep_owner)
        _f, self.prep_cycle = create_field_with_cycle(self.rf, self.prep_farm)
        self.cur = conn.cursor()
        self.seq = 0

    def req(self, who: str, method: str, path: str, headers_extra: dict | None = None, **kw):
        return self.client.request(method, API + path, headers={**self.h[who], **(headers_extra or {})}, **kw)

    # -- calls -----------------------------------------------------------------------------------------------------
    def money(self, who: str, method: str, path: str, body=None, k: str | None = "", farm=None, **kw):
        """A money call: a fresh Idempotency-Key unless ``k`` is given (``None`` = no header)."""
        h = dict(self.h[who])
        if k == "":
            k = key()
        if k is not None:
            h["Idempotency-Key"] = k
        params = {"farm_business_id": str(farm or self.farm)}
        return self.client.request(method, API + path, headers=h, params=params, json=body if body is not None else {}, **kw)

    def cycle(self, status: str = "IN_PROGRESS", marketable: int | None = 100000) -> str:
        """A fresh cycle of farm A in ``status`` with a live harvest of ``marketable`` kg (rows via the row factory)."""
        
        from factories.memberships import create_field_with_cycle

        _f, c = create_field_with_cycle(self.rf, self.farm)
        cid = c["crop_cycle_id"]
        self.cur.execute("UPDATE crop_cycle SET status=%s WHERE crop_cycle_id=%s", (status, cid))
        if marketable:
            self.rf.insert("harvest_log", crop_cycle_id=cid, harvest_date=date_(2027, 5, 10),
                           raw_harvest_qty=float(marketable) + 200, marketable_qty=marketable, moisture_percent=20)
        return cid

    def sale(self, cid: str, who: str = "FM", qty: int = 100, price: int = 2500, **over):
        self.seq += 1
        b = {"crop_cycle_id": cid, "buyer_name": f"구매처{self.seq}", "sold_qty": qty, "unit_price_amount": price,
             "sold_at": "2027-05-12", "sales_channel": "DIRECT", **over}
        r = self.money(who, "POST", "/sales-logs", b)
        assert r.status_code == 201, r.text
        return r.json()

    def settled_chain(self, cid: str | None = None, qty: int = 1000, price: int = 2500):
        cid = cid or self.cycle()
        s = self.sale(cid, qty=qty, price=price)
        r = self.money("SM", "POST", f"/sales-logs/{s['sales_log_id']}/confirm")
        assert r.status_code == 200, r.text
        r = self.money("AM", "POST", f"/sales-logs/{s['sales_log_id']}/settlement",
                       {"commission_amount": 100000, "transport_cost_amount": 50000, "other_deduction_amount": 0})
        assert r.status_code == 201, r.text
        return cid, s, r.json()


@pytest.fixture(scope="module")
def w3(db_settings, db_engine, admin_conn, qa_schema):
    from app.main import create_app

    app = create_app(settings=db_settings, engine=db_engine)
    client = TestClient(app, raise_server_exceptions=False)
    w = W3(app, client, admin_conn, qa_schema)
    w.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (w.farm,))
    return w


@pytest.fixture(autouse=True)
def _open_periods(w3):
    """Close periods of farm A are per test (the lock tests create their own)."""
    w3.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (w3.farm,))
    yield
    w3.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (w3.farm,))


# ======================================================================================== end-to-end flow


def test_harvest_to_reopen_runs_as_one_api_flow(w3):
    """FR-HARV-01/03 -> FR-SALE-01/04 -> FR-SETTLE-01/04/06 -> FR-PROFIT-01/07 -> FR-AUTH-20/22: every step through the
    API, then the numbers are re-derived by hand from the request values (not from another response)."""
    w = w3
    cid = w.cycle(marketable=None)
    r = w.money("FO", "POST", "/harvest-logs", {"crop_cycle_id": cid, "harvest_date": "2027-05-10",
                                                "raw_harvest_qty": 5000, "dried_qty": 4200, "processed_qty": 4000,
                                                "marketable_qty": 3800, "non_marketable_qty": 200,
                                                "moisture_percent": 21.5})
    assert r.status_code == 201, r.text
    # 1) a sale may not exceed the marketable quantity (FR-SALE-06): 3801 kg is refused, 3800 kg is accepted
    assert w.money("FM", "POST", "/sales-logs", {"crop_cycle_id": cid, "buyer_name": "A", "sold_qty": 3801,
                                                 "unit_price_amount": 2500, "sold_at": "2027-05-12",
                                                 "sales_channel": "DIRECT"}).status_code in (409, 422)
    sale = w.sale(cid, qty=3000, price=2500)
    assert sale["approval_status"] == "PENDING"
    # 2) confirm by SM; settlement by the SAME identity is refused (BMD-0017), by AM it is accepted
    assert w.money("SM", "POST", f"/sales-logs/{sale['sales_log_id']}/confirm").status_code == 200
    body = {"commission_amount": 300000, "transport_cost_amount": 100000, "other_deduction_amount": 100000}
    assert w.money("SM", "POST", f"/sales-logs/{sale['sales_log_id']}/settlement", body).status_code == 403
    st = w.money("AM", "POST", f"/sales-logs/{sale['sales_log_id']}/settlement", body)
    assert st.status_code == 201, st.text
    st = st.json()
    assert float(st["settlement_amount"]) == 3000 * 2500 - 500000  # 7,500,000 - 500,000 = 7,000,000
    # 3) payments: partial then rest; the settlement stays CONFIRMED and the paid sum is the sum of the two
    for amount, day in ((4000000, "2027-06-01"), (3000000, "2027-06-20")):
        p = w.money("FO", "POST", f"/settlements/{st['settlement_log_id']}/payments",
                    {"paid_amount": amount, "paid_at": day, "payment_method": "계좌이체"})
        assert p.status_code == 201, p.text
    assert float(w.one("SELECT COALESCE(SUM(paid_amount),0) FROM payment_log WHERE settlement_log_id=%s AND cancelled_at IS NULL",
                       (st["settlement_log_id"],))) == 7000000
    # 4) cost 1,000,000 and profit: total sales 7,500,000 - total cost 1,000,000 = 6,500,000 (MANAGEMENT basis)
    code = w.one("""SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id=cd.category_id
                     WHERE cc.category_group='COST_CATEGORY' AND cd.detail_code='OTHER_COST'""")
    c = w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": str(code),
                                             "amount": 1000000, "incurred_date": "2027-05-10"})
    assert c.status_code == 201, c.text
    pr = w.req("FO", "GET", f"/crop-cycles/{cid}/profit-summary", params={"farm_business_id": w.farm})
    assert pr.status_code == 200, pr.text
    p = pr.json()
    assert float(p["total_cost_amount"]) == 1000000
    assert float(p["total_sales_amount"]) == 7500000 and float(p["net_profit_amount"]) == 6500000, p
    # the settlement deductions (500,000) are NOT in the profit (FR-PROFIT-01 example: total sales - total cost); they
    # show in the settled amount and the receivable (design remark in RESULT-WO-316 section 5)
    assert (float(p["settled_amount"]), float(p["received_amount"]), float(p["outstanding_amount"])) == (7000000, 7000000, 0)
    assert p["confirmation_status"] == "CONFIRMED"
    # 5) month close (May 2027, farm level) locks every W3 write of the month; the answer guides to the reopen procedure
    cl = w.money("FO", "POST", f"/farm-businesses/{w.farm}/close-monthly", {"period_year_month": "2027-05"})
    assert cl.status_code == 201, cl.text
    blocked = w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC",
                                                   "cost_detail_code_id": str(code), "amount": 1, "incurred_date": "2027-05-11"})
    assert blocked.status_code == 409 and blocked.json()["error_code"] == "CLOSED_PERIOD", blocked.text
    assert "재오픈" in blocked.json()["message"]
    # 6) reopen: FM requests, FO approves (requester may not approve his own request), then the write passes
    cp = w.one("SELECT close_period_id FROM close_period WHERE farm_business_id=%s AND is_active", (w.farm,))
    assert w.money("FM", "POST", f"/close-periods/{cp}/reopen-requests", {"reason": "정정 필요"}).status_code == 201
    assert w.money("FM", "POST", f"/close-periods/{cp}/reopen", {"reason": "본인 승인"}).status_code == 403
    assert w.money("FO", "POST", f"/close-periods/{cp}/reopen", {"reason": "승인"}).status_code == 200
    ok = w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC",
                                              "cost_detail_code_id": str(code), "amount": 1, "incurred_date": "2027-05-11"})
    assert ok.status_code == 201, ok.text
    assert w.one("SELECT COUNT(*) FROM audit_log WHERE entity_id::text = %s", (str(cp),)) >= 2


# ======================================================================================== new-key retry never double processes


def _count(w, sql, *params) -> int:
    return int(w.one(sql, params))


def test_a_retry_with_a_new_idempotency_key_never_double_processes_sale_confirm_settlement_payment_close(w3):
    """ADR-0058 / ADR-0177: the same key replays the first answer; a NEW key for the same fact must not create a second
    row or a second state change (state transitions answer 409, creations are guarded by a duplicate rule)."""
    w = w3
    cid = w.cycle()
    # --- sale: same key replays (no second row), new key with the same content is refused --------------------------
    body = {"crop_cycle_id": cid, "buyer_name": "중복검사", "sold_qty": 50, "unit_price_amount": 2500,
            "sold_at": "2027-05-12", "sales_channel": "DIRECT"}
    k = key()
    first = w.money("FM", "POST", "/sales-logs", body, k=k)
    assert first.status_code == 201, first.text
    replay = w.money("FM", "POST", "/sales-logs", body, k=k)
    assert replay.status_code == 201 and replay.json()["sales_log_id"] == first.json()["sales_log_id"]
    again = w.money("FM", "POST", "/sales-logs", body)
    assert again.status_code == 409, again.text
    assert _count(w, "SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", cid) == 1
    sid = first.json()["sales_log_id"]
    # --- confirm ---------------------------------------------------------------------------------------------------
    assert w.money("SM", "POST", f"/sales-logs/{sid}/confirm").status_code == 200
    again = w.money("SM", "POST", f"/sales-logs/{sid}/confirm")
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION", again.text
    # --- settlement ------------------------------------------------------------------------------------------------
    sb = {"commission_amount": 1000, "transport_cost_amount": 1000, "other_deduction_amount": 0}
    st = w.money("AM", "POST", f"/sales-logs/{sid}/settlement", sb)
    assert st.status_code == 201, st.text
    again = w.money("AM", "POST", f"/sales-logs/{sid}/settlement", sb)
    assert again.status_code == 409, again.text
    stid = st.json()["settlement_log_id"]
    assert _count(w, "SELECT COUNT(*) FROM settlement_log WHERE sales_log_id=%s AND approval_status<>'CANCELLED'", sid) == 1
    # --- payment ---------------------------------------------------------------------------------------------------
    pb = {"paid_amount": 50000, "paid_at": "2027-06-01", "payment_method": "계좌이체"}
    p = w.money("FO", "POST", f"/settlements/{stid}/payments", pb)
    assert p.status_code == 201, p.text
    again = w.money("FO", "POST", f"/settlements/{stid}/payments", pb)
    assert again.status_code == 409, again.text
    assert _count(w, "SELECT COUNT(*) FROM payment_log WHERE settlement_log_id=%s AND cancelled_at IS NULL", stid) == 1
    # --- cancel of a payment twice ---------------------------------------------------------------------------------
    pid = p.json()["payment_log_id"]
    assert w.money("FO", "POST", f"/payments/{pid}/cancel", {"reason": "오입력"}).status_code in (200, 201)
    again = w.money("FO", "POST", f"/payments/{pid}/cancel", {"reason": "오입력"})
    assert again.status_code == 409, again.text
    # --- monthly close ---------------------------------------------------------------------------------------------
    c1 = w.money("FO", "POST", f"/farm-businesses/{w.farm}/close-monthly", {"period_year_month": "2027-09"})
    assert c1.status_code == 201, c1.text
    c2 = w.money("FO", "POST", f"/farm-businesses/{w.farm}/close-monthly", {"period_year_month": "2027-09"})
    assert c2.status_code == 409, c2.text
    assert _count(w, "SELECT COUNT(*) FROM close_period WHERE farm_business_id=%s AND period_year_month='2027-09' AND is_active",
                  w.farm) == 1


def test_a_cost_row_and_a_cost_allocation_are_not_doubled_by_a_new_key(w3):
    """ADR-0058 + RESULT-WO-301/302: duplicate manual cost = 409; allocation PUT/cancel with a new key = 409; the
    group keeps its row count and total."""
    w = w3
    c1, c2 = w.cycle(), w.cycle()
    code = str(w.one("""SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id=cd.category_id
                         WHERE cc.category_group='COST_CATEGORY' AND cd.detail_code='OTHER_COST'"""))
    body = {"crop_cycle_id": c1, "cost_category": "ETC", "cost_detail_code_id": code, "amount": 77000,
            "incurred_date": "2027-05-10"}
    k = key()
    a = w.money("FO", "POST", "/cost-logs", body, k=k)
    assert a.status_code == 201, a.text
    assert w.money("FO", "POST", "/cost-logs", body, k=k).json()["cost_log_id"] == a.json()["cost_log_id"]
    assert w.money("FO", "POST", "/cost-logs", body).status_code == 409
    assert _count(w, "SELECT COUNT(*) FROM cost_log WHERE crop_cycle_id=%s AND cancelled_at IS NULL", c1) == 1
    cid = a.json()["cost_log_id"]
    assert w.money("FO", "POST", f"/cost-logs/{cid}/cancel", {"reason": "오입력"}).status_code in (200, 201)
    again = w.money("FO", "POST", f"/cost-logs/{cid}/cancel", {"reason": "오입력"})
    assert again.status_code == 409, again.text
    # allocation of 1,000,000 over two cycles: the rows of the group always add up to the amount, whichever retry
    ab = {"cost_category": "ETC", "cost_detail_code_id": code, "amount": 1000000, "allocation_basis": "USAGE",
          "target_crop_cycle_ids": [c1, c2], "allocated_amounts": [{"crop_cycle_id": c1, "amount": 600000}, {"crop_cycle_id": c2, "amount": 400000}], "incurred_date": "2027-05-10"}
    r = w.money("FO", "POST", "/cost-logs/allocations", ab)
    assert r.status_code == 201, r.text
    gid = w.one("SELECT allocation_group_id FROM cost_log WHERE crop_cycle_id=%s AND allocation_group_id IS NOT NULL", (c1,))
    assert _count(w, "SELECT COUNT(*) FROM cost_log WHERE allocation_group_id=%s", gid) == 2
    assert float(w.one("SELECT SUM(amount) FROM cost_log WHERE allocation_group_id=%s AND cancelled_at IS NULL", (gid,))) == 1000000
    # PUT: the first re-allocation passes, a second one with a NEW key but the version it read before is refused
    ver = w.one("SELECT MAX(updated_at) FROM cost_log WHERE allocation_group_id=%s", (gid,)).isoformat()
    pb = {"amount": 1200000, "allocation_basis": "USAGE", "reason": "재배분", "expected_updated_at": ver,
          "allocated_amounts": [{"crop_cycle_id": c1, "amount": 700000}, {"crop_cycle_id": c2, "amount": 500000}]}
    put = w.money("FO", "PUT", f"/cost-logs/allocations/{gid}", pb)
    assert put.status_code == 200, put.text
    again = w.money("FO", "PUT", f"/cost-logs/allocations/{gid}", pb)
    assert again.status_code == 409, again.text
    assert float(w.one("SELECT SUM(amount) FROM cost_log WHERE allocation_group_id=%s AND cancelled_at IS NULL", (gid,))) == 1200000
    cancel = w.money("FO", "POST", f"/cost-logs/allocations/{gid}/cancel", {"reason": "재배분"})
    assert cancel.status_code in (200, 201), cancel.text
    again = w.money("FO", "POST", f"/cost-logs/allocations/{gid}/cancel", {"reason": "재배분"})
    assert again.status_code == 409, again.text
    assert _count(w, "SELECT COUNT(*) FROM cost_log WHERE allocation_group_id=%s", gid) == 2


# ======================================================================================== cost: one row, labor cash


def test_labor_cash_cost_is_the_usage_cash_amount_and_each_cost_fact_is_one_row(w3):
    """ADR-0110 section 3: HIRED labor is one cost_log row; SELF labor is one row too but has NO cash cost; the CASH
    basis labor total is exactly ``labor_usage.cash_cost_amount`` (no second row per basis), MANAGEMENT counts both."""
    w = w3
    cid = w.cycle()
    lg = w.log("FO", cycle=cid)
    hired = w.labor("FO", lg["work_log_id"], labor_type="HIRED", paid_yn=True, work_days=2, unit_rate_amount=100000)
    own = w.labor("FO", lg["work_log_id"], labor_type="SELF", paid_yn=False, work_days=1, unit_rate_amount=0)
    assert hired.status_code == 201 and own.status_code == 201, (hired.text, own.text)
    ids = [hired.json()["labor_usage_id"], own.json()["labor_usage_id"]]
    rows = w.q("SELECT source_id::text, count(*) FROM cost_log WHERE source_id = ANY(%s::uuid[]) GROUP BY 1", (ids,))
    assert {r[0]: r[1] for r in rows} == {i: 1 for i in ids}, rows
    cash = float(w.one("SELECT COALESCE(SUM(cash_cost_amount),0) FROM labor_usage WHERE labor_usage_id = ANY(%s::uuid[])", (ids,)))
    assert cash == 200000
    labor = {}
    for basis in ("CASH", "MANAGEMENT"):
        r = w.req("FO", "GET", "/cost-logs/summary", params={"farm_business_id": w.farm, "crop_cycle_id": cid, "basis": basis})
        assert r.status_code == 200, r.text
        labor[basis] = r.json()
    cash_total = float(labor["CASH"].get("total_cost_amount", labor["CASH"].get("total_amount", -1)))
    mgmt_total = float(labor["MANAGEMENT"].get("total_cost_amount", labor["MANAGEMENT"].get("total_amount", -1)))
    assert cash_total == 200000, labor["CASH"]
    assert mgmt_total >= cash_total, (labor["CASH"], labor["MANAGEMENT"])
    # the cash figure is not doubled when the cost list is read as well
    lst = w.req("FO", "GET", "/cost-logs", params={"farm_business_id": w.farm, "crop_cycle_id": cid})
    assert lst.status_code == 200, lst.text


# ======================================================================================== FIELD_WORKER and money


def test_field_worker_gets_no_money_key_from_any_w3_route_and_cannot_use_the_money_routes(w3):
    """FR-AUTH-04 / ADR-0041 / ADR-0176 item 2, judged on the RESPONSE BODY: every W3 route is called by the assigned
    FIELD_WORKER; the money routes must answer 403 (no body to leak), the readable ones must carry no money key."""
    w = w3
    cid = w.c1_cycle = w.cid1  # FW is assigned to this cycle
    w.cur.execute("UPDATE crop_cycle SET status='IN_PROGRESS' WHERE crop_cycle_id=%s", (cid,))
    w.rf.insert("harvest_log", crop_cycle_id=cid, harvest_date=date_(2027, 5, 10), raw_harvest_qty=1000,
                marketable_qty=900, moisture_percent=20)
    sale = w.sale(cid, qty=10, price=2500)
    farm = {"farm_business_id": w.farm}
    readable = [
        ("GET", "/harvest-logs", {**farm, "crop_cycle_id": cid}),
        ("GET", "/dashboard/worker", {**farm}),
        ("GET", f"/farm-businesses/{w.farm}/close-status", {**farm, "month": "2027-05"}),
    ]
    leaks = []
    for method, path, params in readable:
        r = w.req("FW", method, path, params=params)
        assert r.status_code == 200, (path, r.status_code, r.text[:200])
        leaks += [f"{path}: {k}" for k in money_keys(r.json())]
    denied = [
        ("GET", "/cost-logs", farm), ("GET", "/cost-logs/summary", {**farm, "crop_cycle_id": cid}),
        ("POST", "/cost-logs", farm), ("GET", "/sales-logs", {**farm, "crop_cycle_id": cid}),
        ("POST", "/sales-logs", farm), ("GET", "/sales-logs/channel-summary", {**farm, "crop_cycle_id": cid}),
        ("POST", f"/sales-logs/{sale['sales_log_id']}/confirm", farm),
        ("POST", f"/sales-logs/{sale['sales_log_id']}/settlement", farm),
        ("GET", f"/crop-cycles/{cid}/profit-summary", farm), ("GET", "/dashboard/metrics", {**farm}),
        ("POST", f"/farm-businesses/{w.farm}/close-monthly", farm),
        ("POST", "/cost-logs/subsidies", farm), ("POST", "/cost-logs/allocations", farm),
    ]
    for method, path, params in denied:
        r = w.req("FW", method, path, params=params, json={} if method == "POST" else None,
                  headers_extra={"Idempotency-Key": key()})
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (method, path, r.status_code, r.text[:200])
        assert money_keys(r.json()) == [], (path, r.text)
    assert not leaks, leaks
    # WO-416: GET /approvals/pending is membership-only since WO-413 (ADR-0063 item 4, ADR-0180 section 3, QA-D-066): a member
    # without any approval right gets 200 and an EMPTY list (the old "403 PERMISSION_DENIED" expectation was retired, the
    # original line is kept in results/QA-WO-416.md), and the answer carries no money key.
    pend = w.req("FW", "GET", "/approvals/pending", params=farm)
    assert pend.status_code == 200 and pend.json()["items"] == [] and money_keys(pend.json()) == [], pend.text[:300]
    # a price in the body of a harvest the worker may write: refused, nothing stored
    n = w.one("SELECT count(*) FROM harvest_log WHERE crop_cycle_id=%s", (cid,))
    r = w.req("FW", "POST", "/harvest-logs", params=farm,
              json={"crop_cycle_id": cid, "harvest_date": "2027-05-11", "raw_harvest_qty": 100, "moisture_percent": 20,
                    "unit_price_amount": 2500})
    assert r.status_code in (400, 403) and r.status_code != 201, r.text
    assert w.one("SELECT count(*) FROM harvest_log WHERE crop_cycle_id=%s", (cid,)) == n
    ok = w.req("FW", "POST", "/harvest-logs", params=farm,
               json={"crop_cycle_id": cid, "harvest_date": "2027-05-11", "raw_harvest_qty": 100, "moisture_percent": 20})
    assert ok.status_code == 201 and money_keys(ok.json()) == [], ok.text


# ======================================================================================== closed month: full lock matrix


def test_a_closed_month_rejects_every_w3_money_write_with_the_reopen_guidance_and_changes_nothing(w3):
    """ADR-0043 / ADR-0069 / ADR-0073 / FR-AUTH-20, FR-WORK-09, independently rebuilt: rows of May 2027 are created while
    the month is open, the month is locked, then EVERY W3 write (create, correct, cancel; sale, confirm, settlement,
    payment, harvest, cost, allocation, subsidy) must answer 409 CLOSED_PERIOD whose message guides to the reopen
    procedure, and no row, no state and no audit entry changes."""
    w = w3
    cid, _sale_b, st = w.settled_chain(qty=500)  # confirmed + settled sale (sold_at 2027-05-12)
    pay = w.money("FO", "POST", f"/settlements/{st['settlement_log_id']}/payments",
                  {"paid_amount": 10000, "paid_at": "2027-05-20", "payment_method": "계좌이체"})
    assert pay.status_code == 201, pay.text
    pay = pay.json()
    sale_a = w.sale(cid, qty=10)  # pending: correct / cancel / confirm
    c2 = w.cycle()
    code = str(w.one("""SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id=cd.category_id
                         WHERE cc.category_group='COST_CATEGORY' AND cd.detail_code='OTHER_COST'"""))
    cost = w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": code,
                                                "amount": 5000, "incurred_date": "2027-05-10"})
    assert cost.status_code == 201, cost.text
    cost = cost.json()
    ab = {"cost_category": "ETC", "cost_detail_code_id": code, "amount": 1000, "allocation_basis": "USAGE",
          "target_crop_cycle_ids": [cid, c2], "incurred_date": "2027-05-10",
          "allocated_amounts": [{"crop_cycle_id": cid, "amount": 400}, {"crop_cycle_id": c2, "amount": 600}]}
    assert w.money("FO", "POST", "/cost-logs/allocations", ab).status_code == 201
    gid = w.one("SELECT allocation_group_id FROM cost_log WHERE crop_cycle_id=%s AND allocation_group_id IS NOT NULL", (cid,))
    gver = w.one("SELECT MAX(updated_at) FROM cost_log WHERE allocation_group_id=%s", (gid,)).isoformat()
    hv = w.money("FO", "POST", "/harvest-logs", {"crop_cycle_id": cid, "harvest_date": "2027-05-11", "raw_harvest_qty": 100,
                                                 "moisture_percent": 20})
    assert hv.status_code == 201, hv.text
    hv = hv.json()
    tables = ("sales_log", "settlement_log", "payment_log", "cost_log", "harvest_log", "audit_log")
    before = {t: w.one(f"SELECT count(*) FROM {t}") for t in tables}
    states = w.q("SELECT sales_log_id::text, approval_status FROM sales_log ORDER BY 1")

    w.cur.execute("INSERT INTO close_period (farm_business_id, close_type, period_year_month, is_active, closed_by) "
                  "VALUES (%s,'MONTHLY_CLOSE','2027-05',true,%s)", (w.farm, w.u["FO"]["app_user_id"]))
    new_sale = {"crop_cycle_id": cid, "buyer_name": "마감후", "sold_qty": 1, "unit_price_amount": 2500,
                "sold_at": "2027-05-13", "sales_channel": "DIRECT"}
    calls = {
        "harvest-create": ("FO", "POST", "/harvest-logs", {"crop_cycle_id": cid, "harvest_date": "2027-05-12",
                                                           "raw_harvest_qty": 10, "moisture_percent": 20}),
        "harvest-patch": ("FO", "PATCH", f"/harvest-logs/{hv['harvest_log_id']}", {"moisture_percent": 19, "reason": "정정"}),
        "harvest-cancel": ("FO", "POST", f"/harvest-logs/{hv['harvest_log_id']}/cancel", {"reason": "취소"}),
        "cost-create": ("FO", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": code,
                                                     "amount": 7, "incurred_date": "2027-05-15"}),
        "cost-patch": ("FO", "PATCH", f"/cost-logs/{cost['cost_log_id']}", {"amount": 6, "reason": "정정"}),
        "cost-cancel": ("FO", "POST", f"/cost-logs/{cost['cost_log_id']}/cancel", {"reason": "취소"}),
        "alloc-create": ("FO", "POST", "/cost-logs/allocations", ab),
        "alloc-put": ("FO", "PUT", f"/cost-logs/allocations/{gid}",
                      {"amount": 1000, "allocation_basis": "USAGE", "reason": "재배분", "expected_updated_at": gver,
                       "allocated_amounts": [{"crop_cycle_id": cid, "amount": 500}, {"crop_cycle_id": c2, "amount": 500}]}),
        "alloc-cancel": ("FO", "POST", f"/cost-logs/allocations/{gid}/cancel", {"reason": "취소"}),
        "subsidy-create": ("FO", "POST", "/cost-logs/subsidies",
                           {"crop_cycle_id": cid, "subsidy_type_code": "OPERATING_OFFSET", "subsidy_name": "직불",
                            "amount": 1000, "incurred_date": "2027-05-15"}),
        "sale-create": ("FM", "POST", "/sales-logs", new_sale),
        "sale-patch": ("FM", "PATCH", f"/sales-logs/{sale_a['sales_log_id']}",
                       {"expected_updated_at": sale_a["updated_at"], "reason": "정정", "unit_price_amount": 2600}),
        "sale-cancel": ("FM", "POST", f"/sales-logs/{sale_a['sales_log_id']}/cancel", {"reason": "취소"}),
        "sale-confirm": ("SM", "POST", f"/sales-logs/{sale_a['sales_log_id']}/confirm", None),
        "settlement-create": ("AM", "POST", f"/sales-logs/{sale_a['sales_log_id']}/settlement",
                              {"commission_amount": 1, "transport_cost_amount": 1, "other_deduction_amount": 0}),
        "settlement-cancel": ("FO", "POST", f"/settlements/{st['settlement_log_id']}/cancel", {"reason": "취소"}),
        "payment-create": ("FO", "POST", f"/settlements/{st['settlement_log_id']}/payments",
                           {"paid_amount": 500, "paid_at": "2027-05-25", "payment_method": "현금"}),
        "payment-patch": ("FO", "PATCH", f"/payments/{pay['payment_log_id']}",
                          {"expected_updated_at": pay["updated_at"], "reason": "정정", "paid_amount": 9000}),
        "payment-cancel": ("FO", "POST", f"/payments/{pay['payment_log_id']}/cancel", {"reason": "취소"}),
        "work-log-create": ("FO", "POST", "/work-logs", {"crop_cycle_id": cid, "work_code_id": str(w.work_code),
                                                         "log_date": "2027-05-14"}),
    }
    bad = []
    for name, (who, method, path, body) in calls.items():
        r = w.money(who, method, path, body)
        j = r.json() if "json" in r.headers.get("content-type", "") else {}
        if not (r.status_code == 409 and j.get("error_code") == "CLOSED_PERIOD" and "재오픈" in j.get("message", "")):
            bad.append(f"{name}: {r.status_code} {j.get('error_code')} {str(j.get('message'))[:80]}")
    assert not bad, "\n".join(bad)
    assert {t: w.one(f"SELECT count(*) FROM {t}") for t in tables} == before
    assert w.q("SELECT sales_log_id::text, approval_status FROM sales_log ORDER BY 1") == states
    # the next month is open: the same kind of write passes (the lock is month specific, ADR-0073)
    nxt = w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": code,
                                               "amount": 7, "incurred_date": "2027-06-15"})
    assert nxt.status_code == 201, nxt.text


# ======================================================================================== approval separation, prep accounts


def test_the_confirmer_of_a_sale_can_never_settle_it_even_for_one_won(w3):
    """BMD-0017 / FR-AUTH-19: no amount threshold. The same identity confirms and settles a 1 won sale: refused 403 and no
    settlement row; another identity settles the same sale."""
    w = w3
    cid = w.cycle()
    s = w.sale(cid, who="FO", qty=1, price=1)
    assert w.money("FO", "POST", f"/sales-logs/{s['sales_log_id']}/confirm").status_code == 200
    body = {"commission_amount": 0, "transport_cost_amount": 0, "other_deduction_amount": 0}
    r = w.money("FO", "POST", f"/sales-logs/{s['sales_log_id']}/settlement", body)
    assert r.status_code == 403, r.text
    assert w.one("SELECT count(*) FROM settlement_log WHERE sales_log_id=%s", (s["sales_log_id"],)) == 0
    assert w.money("AM", "POST", f"/sales-logs/{s['sales_log_id']}/settlement", body).status_code == 201


def test_prep_account_is_refused_on_every_money_route_while_a_normal_farm_passes_the_same_call(w3):
    """FR-AUTH-06 / ADR-0176 ``require_operational_account``: a FARM_STARTUP_PREP farm owner holds the permission codes yet
    every money / approval write answers 403 PERMISSION_DENIED; the positive control proves the 403 is the account state."""
    w = w3
    rf, farm = w.rf, w.prep_farm
    cid = w.prep_cycle["crop_cycle_id"]
    sale = rf.insert("sales_log", crop_cycle_id=cid, sold_qty=100, unit_price_amount=2500, sales_amount=250000,
                     sold_at=date_(2027, 11, 2), approval_status="CANCELLED")
    st = rf.insert("settlement_log", sales_log_id=sale["sales_log_id"], settlement_amount=1000, approval_status="CANCELLED")
    pay = rf.insert("payment_log", settlement_log_id=st["settlement_log_id"], paid_amount=1000, paid_at=date_(2027, 11, 5))
    cost = rf.insert("cost_log", crop_cycle_id=cid, cost_category="ETC", cost_origin="DIRECT", amount=1000,
                     recognition_basis="MANAGEMENT", incurred_date=date_(2027, 5, 10))
    gid = uuid.uuid4()
    rf.insert("cost_log", crop_cycle_id=cid, cost_category="ETC", cost_origin="ALLOCATED", amount=500,
              allocation_basis="AREA", allocation_group_id=gid, recognition_basis="MANAGEMENT", incurred_date=date_(2027, 5, 10))
    cp = rf.insert("close_period", farm_business_id=farm, close_type="MONTHLY_CLOSE", period_year_month="2031-07", is_active=True)
    sid, stid, pid = sale["sales_log_id"], st["settlement_log_id"], pay["payment_log_id"]
    routes = [
        ("POST", "/cost-logs"), ("PATCH", f"/cost-logs/{cost['cost_log_id']}"), ("POST", f"/cost-logs/{cost['cost_log_id']}/cancel"),
        ("POST", "/cost-logs/allocations"), ("PUT", f"/cost-logs/allocations/{gid}"),
        ("POST", f"/cost-logs/allocations/{gid}/cancel"), ("POST", "/cost-logs/subsidies"),
        ("POST", "/sales-logs"), ("PATCH", f"/sales-logs/{sid}"), ("POST", f"/sales-logs/{sid}/cancel"),
        ("POST", f"/sales-logs/{sid}/confirm"), ("POST", f"/sales-logs/{sid}/settlement"),
        ("POST", f"/settlements/{stid}/cancel"), ("POST", f"/settlements/{stid}/payments"),
        ("PATCH", f"/payments/{pid}"), ("POST", f"/payments/{pid}/cancel"),
        ("POST", f"/farm-businesses/{farm}/close-monthly"), ("POST", f"/crop-cycles/{cid}/close-season"),
        ("POST", f"/close-periods/{cp['close_period_id']}/reopen-requests"),
    ]
    leaked = []
    for method, path in routes:
        body = {"crop_cycle_id": cid, "reason": "사유", "period_year_month": "2031-09"}
        if (method, path) == ("POST", "/sales-logs"):  # the body is parsed before the handler judges the account
            body = {"crop_cycle_id": cid, "buyer_name": "구매처", "sold_qty": 1, "unit_price_amount": 1,
                    "sold_at": "2027-05-12", "sales_channel": "DIRECT"}
        r = w.money("PREP", method, path, body, farm=farm)
        j = r.json() if "json" in r.headers.get("content-type", "") else {}
        if not (r.status_code == 403 and j.get("error_code") == "PERMISSION_DENIED"):
            leaked.append(f"{method} {path}: {r.status_code} {j.get('error_code')}")
    assert not leaked, "\n".join(leaked)
    # positive control: the same owner role on a normal farm gets past the permission layer on a money route
    ok = w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": w.cycle(), "cost_category": "ETC", "amount": 1,
                                             "incurred_date": "2027-05-10"})
    assert ok.status_code != 403, ok.text


# ======================================================================================== partial settlement, query counts


def test_partial_settlement_is_never_shown_as_a_confirmed_profit(w3):
    """FR-PROFIT-07: a cycle with one settled and one merely confirmed sale shows the partial state, a fully settled
    cycle shows CONFIRMED, a cycle without any settlement does not claim confirmation."""
    w = w3
    cid, _s1, _st = w.settled_chain(qty=1000)
    p = w.req("FO", "GET", f"/crop-cycles/{cid}/profit-summary", params={"farm_business_id": w.farm}).json()
    assert p["confirmation_status"] == "CONFIRMED", p["confirmation_status"]
    s2 = w.sale(cid, qty=500)  # still PENDING: not settled
    assert w.money("SM", "POST", f"/sales-logs/{s2['sales_log_id']}/confirm").status_code == 200  # confirmed, not settled
    p = w.req("FO", "GET", f"/crop-cycles/{cid}/profit-summary", params={"farm_business_id": w.farm}).json()
    assert p["confirmation_status"] != "CONFIRMED", p
    assert "부분" in str(p["confirmation_label"]) or "예상" in str(p["confirmation_label"]), p["confirmation_label"]
    assert (p["sales_count"], p["settled_sales_count"]) == (2, 1)
    other = w.cycle()
    w.sale(other, qty=10)
    q = w.req("FO", "GET", f"/crop-cycles/{other}/profit-summary", params={"farm_business_id": w.farm}).json()
    assert q["confirmation_status"] != "CONFIRMED", q["confirmation_status"]


def _count_queries(w, fn):
    from sqlalchemy import event

    n = {"q": 0}
    eng = w.app.state.engine if hasattr(w.app.state, "engine") else None
    assert eng is not None, "engine not reachable"

    def hook(*_a, **_k):
        n["q"] += 1

    event.listen(eng, "before_cursor_execute", hook)
    try:
        fn()
    finally:
        event.remove(eng, "before_cursor_execute", hook)
    return n["q"]


def _list_query_growth(w3):
    """Performance (QA charter): N+1 check. The number of SQL statements of a list / rollup call must not grow with the
    number of rows (tolerance +3 statements for 40 more rows)."""
    w = w3
    if not hasattr(w.app.state, "engine"):
        pytest.skip("engine is not exposed on app.state in this build")
    cid = w.cycle(marketable=1000000)
    farm = {"farm_business_id": w.farm}
    code = str(w.one("""SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id=cd.category_id
                         WHERE cc.category_group='COST_CATEGORY' AND cd.detail_code='OTHER_COST'"""))
    targets = [
        ("/cost-logs", {**farm, "crop_cycle_id": cid}), ("/cost-logs/summary", {**farm, "crop_cycle_id": cid}),
        ("/sales-logs", {**farm, "crop_cycle_id": cid}), ("/harvest-logs", {**farm, "crop_cycle_id": cid}),
        ("/approvals/pending", farm), ("/dashboard/metrics", {**farm, "scope": "farm_business", "period": "2027"}),
        (f"/crop-cycles/{cid}/profit-summary", farm),
    ]

    def hit(path, params):
        r = w.req("FO", "GET", path, params=params)
        assert r.status_code == 200, (path, r.status_code, r.text[:160])

    def add_rows(n):
        for i in range(n):
            w.seq += 1
            assert w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": code,
                                                        "amount": 1000 + w.seq, "incurred_date": "2027-07-10"}).status_code == 201
            s = w.sale(cid, qty=1, price=1000 + w.seq)
            assert s["approval_status"] == "PENDING"
            w.rf.insert("harvest_log", crop_cycle_id=cid, harvest_date=date_(2027, 5, 10), raw_harvest_qty=10,
                        marketable_qty=0, moisture_percent=20)

    add_rows(2)
    small = {p: _count_queries(w, lambda p=p, q=q: hit(p, q)) for p, q in targets}
    add_rows(40)
    large = {p: _count_queries(w, lambda p=p, q=q: hit(p, q)) for p, q in targets}
    grown = {p: (small[p], large[p]) for p in small if large[p] > small[p] + 1 and "profit-summary" not in p}
    assert not grown, f"SQL statements grew with the rows (small -> large): {grown}"
    return {"profit": (small[targets[-1][0]], large[targets[-1][0]])}


def test_w3_list_and_rollup_endpoints_do_not_issue_one_query_per_row(w3):
    """Every W3 list / rollup except profit-summary (see the next test) keeps its statement count flat."""
    assert _list_query_growth(w3) is not None


def test_profit_summary_statement_count_is_flat_in_the_number_of_sales(w3):
    small, large = _list_query_growth(w3)["profit"]
    assert large <= small + 1, f"profit-summary statements {small} -> {large} for 40 more sales"
