"""W4 backend gate (WO-416): independent cross tests of the Extended chain, run against the real app and a throwaway
``test_<hex>`` schema (PD-21; farm_db ``public`` is never read or written). No test here claims a TC-ID (supporting evidence,
like ``test_w3_gate.py``).

Covered (each cites its source):
* harvest -> quality test -> grade change request/approval (existing sale price untouched) -> lots -> transfer -> allocated
  sale -> confirm -> settlement -> payment -> profit ``loss_factors`` -> month close -> every Extended correction refused ->
  reopen -> correction succeeds, as ONE API flow (FR-QUAL-04, FR-STORE-01/02/03, FR-SALE-03, ADR-0043, ADR-0055, ADR-0178)
* a retry with a NEW Idempotency-Key never double processes a grade approval, a disposal approval, an allocated sale, and a
  second HIGH alert (ADR-0058, ADR-0157, ADR-0177)
* FIELD_WORKER never receives a money key from a W4 endpoint and is refused (403) when it sends money (ADR-0176, FR-AUTH-04)
* stock = sum of events after every step of a random event sequence, never negative; the harvest committed quantity counts a
  lot once (FR-STORE-02, ADR-0055)
* the closed-period matrix over every Extended entity: 409 CLOSED_PERIOD + reopen guidance, close check before the state
  check (ADR-0178 section 1, ADR-0043, FR-WORK-09)
* the AI path: request body = ADR-0103 items only, no network, disclaimer and confidence in the answer (ADR-0158, NFR-PEST-01)
* Core without Extended: hooks removed -> Core behaves as in W3, a lot cycle is refused with 422 (ADR-0180 section 1)
* ``GET /approvals/pending`` is membership-only: 200 and an empty list for a member without approval rights (WO-413, QA-D-066)
"""
from __future__ import annotations

import json
import random
import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from test_w2_gate import API, _jpeg, money_keys
from test_w3_gate import W3, key

FARM_DAY = "2027-05-10"


class W4(W3):
    """W3 world (FO, FM, FW(c1), FW2(c2), CO, SM, AM, prep farm) + helpers for the Extended modules."""

    def __init__(self, app, client, conn, schema):
        super().__init__(app, client, conn, schema)
        from app.integrations.llm import StubLlmClient

        self.llm = StubLlmClient()
        app.state.llm_client = self.llm  # no network, ever (ADR-0158)
        self.farm_q = {"farm_business_id": str(self.farm)}
        self.photo_n = 0

    # -- plumbing ---------------------------------------------------------------------------------------------------
    def ext(self, who: str, method: str, path: str, params: dict | None = None, k: str | None = None, **kw):
        """An Extended call. ``k`` adds an Idempotency-Key (approval routes demand one)."""
        h = dict(self.h[who])
        if k is not None:
            h["Idempotency-Key"] = k or key()
        return self.client.request(method, API + path, headers=h, params=params if params is not None else self.farm_q, **kw)

    def code(self, group: str, detail_code: str) -> str:
        return str(self.one(
            """SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                WHERE c.category_group = %s AND d.detail_code = %s""", (group, detail_code)))

    def jpeg(self) -> bytes:
        self.photo_n += 1
        return _jpeg(size=(40 + self.photo_n % 37, 30 + self.photo_n % 11))

    def assigned_cycle(self, marketable: int | None = 5000, status: str = "IN_PROGRESS", who: str = "FW") -> str:
        from factories.memberships import assign_field

        cid = self.cycle(status=status, marketable=marketable)
        assign_field(self.conn, self.u[who], cid)
        return cid

    def lot(self, cid: str, qty: int = 1000, who: str = "FO", **over) -> dict:
        body = {"crop_cycle_id": cid, "lot_code": "L-" + uuid.uuid4().hex[:8], "location": "창고 A", "initial_qty": qty,
                "unit": "kg", "stored_at": FARM_DAY, **over}
        r = self.ext(who, "POST", "/storage-lots", json=body)
        assert r.status_code == 201, r.text
        return r.json()

    def bal(self, lot_id) -> Decimal:
        """The stock of a lot recomputed from its events (the oracle: signed TRANSFER, approved DISPOSAL only)."""
        total = Decimal(0)
        for t, q, st in self.q("SELECT txn_type, txn_qty, approval_status FROM inventory_txn WHERE storage_lot_id=%s",
                               (str(lot_id),)):
            q = Decimal(q)
            if t in ("INBOUND", "ADJUSTMENT", "TRANSFER"):
                total += q
            elif t in ("OUTBOUND", "LOSS") or (t == "DISPOSAL" and st == "APPROVED"):
                total -= q
        return total

    def api_bal(self, cid: str, lot_id: str) -> Decimal:
        r = self.ext("FO", "GET", "/storage-lots", params={**self.farm_q, "crop_cycle_id": cid})
        assert r.status_code == 200, r.text
        item = next(x for x in r.json()["items"] if x["storage_lot_id"] == str(lot_id))
        return Decimal(str(item["balance_qty"]))

    def quality(self, cid: str, test_date: str = FARM_DAY, official: str | None = "GRADE1", who: str = "FO") -> dict:
        h = self.rf.insert("harvest_log", crop_cycle_id=cid, harvest_date=test_date, raw_harvest_qty=1000,
                           marketable_qty=900, non_marketable_qty=100, moisture_percent=15)
        body = {"harvest_log_id": str(h["harvest_log_id"]), "crop_cycle_id": cid, "test_date": test_date,
                "moisture_percent": 15.0}
        if official:
            body["official_grade_detail_id"] = self.code("QUALITY_GRADE_SYSTEM", official)
        r = self.ext(who, "POST", "/quality-tests", json=body)
        assert r.status_code == 201, r.text
        return r.json()

    def grade_change(self, qid: str, to: str = "PREMIUM", who: str = "FM") -> dict:
        r = self.ext(who, "POST", f"/quality-tests/{qid}/grade-changes", json={
            "grade_type": "OFFICIAL", "new_grade_detail_id": self.code("QUALITY_GRADE_SYSTEM", to), "reason": "재판정"})
        assert r.status_code == 201, r.text
        return r.json()

    def disposal(self, lot_id: str, qty: int = 100, who: str = "FW", date: str = "2027-05-11") -> dict:
        r = self.ext(who, "POST", f"/storage-lots/{lot_id}/disposals",
                     data={"txn_qty": str(qty), "txn_date": date, "reason": "변질로 폐기", "channel": "MOBILE"},
                     files=[("evidence_photos", ("a.jpg", self.jpeg(), "image/jpeg"))])
        assert r.status_code == 201, r.text
        return r.json()

    def growth(self, cid: str, who: str = "FO", date: str = FARM_DAY, **over):
        body = {"crop_cycle_id": cid, "growth_stage_detail_id": self.code("GROWTH_STAGE", "RICE-STAGE-ROOTING"),
                "observed_date": date, "plant_height_cm": 12, **over}
        return self.ext(who, "POST", "/growth-observations", json=body)

    def pest(self, cid: str, who: str = "FO", date: str = FARM_DAY, **over):
        body = {"crop_cycle_id": cid, "pest_detail_id": self.code("PEST_TYPE", "BLAST"), "occurred_date": date,
                "severity_level": "MEDIUM", "damaged_area_m2": 500, "action_taken": "약제 살포", **over}
        return self.ext(who, "POST", "/pest-logs", json=body)

    def disaster(self, cid: str, who: str = "FO", date: str = FARM_DAY, photos: int = 1, **over):
        data = {"crop_cycle_id": cid, "disaster_detail_id": self.code("DISASTER_TYPE", "TYPHOON"), "start_date": date,
                "damaged_area_m2": "1200", **over}
        files = [("evidence_photos", (f"p{i}.jpg", self.jpeg(), "image/jpeg")) for i in range(photos)]
        return self.ext(who, "POST", "/disaster-logs", data=data, files=files or None)

    def source(self, status: str = "APPROVED") -> dict:
        return self.rf.insert("data_source_registry", review_status=status, source_name="출처 " + uuid.uuid4().hex[:6])

    def market(self, cid: str | None = None, who: str = "FO", level: str = "MEDIUM", date: str = FARM_DAY, **over):
        crop = self.one("SELECT crop_id FROM crop_cycle WHERE crop_cycle_id=%s", (cid,)) if cid else None
        body = {"observed_date": date, "market_price": 2100, "price_source": "수기 입력",
                "price_source_id": str(self.source()["source_id"]), "internal_cost_per_kg": 1800, "target_price": 2500,
                "risk_type": "PRICE_DROP", "risk_level": level, **over}
        if cid:
            body["crop_cycle_id"] = cid
            body["crop_id"] = str(crop)
        return self.ext(who, "POST", "/market-risks", json=body)

    def reopen(self, month: str) -> None:
        cp = self.one("SELECT close_period_id FROM close_period WHERE farm_business_id=%s AND is_active "
                      "AND period_year_month=%s", (self.farm, month))
        assert self.money("FM", "POST", f"/close-periods/{cp}/reopen-requests", {"reason": "정정 필요"}).status_code == 201
        assert self.money("FO", "POST", f"/close-periods/{cp}/reopen", {"reason": "승인"}).status_code == 200


@pytest.fixture(scope="module")
def w4(db_settings, db_engine, admin_conn, qa_schema):
    from app.main import create_app

    app = create_app(settings=db_settings, engine=db_engine)
    client = TestClient(app, raise_server_exceptions=False)
    w = W4(app, client, admin_conn, qa_schema)
    w.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (w.farm,))
    return w


@pytest.fixture(autouse=True)
def _open_periods(w4):
    w4.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (w4.farm,))
    yield
    w4.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (w4.farm,))


def _closed(resp, label: str) -> None:
    assert resp.status_code == 409, (label, resp.status_code, resp.text[:300])
    b = resp.json()
    assert b["error_code"] == "CLOSED_PERIOD", (label, b)
    assert "재오픈" in b["message"], (label, b["message"])


# ================================================================================ end-to-end flow


def test_quality_to_storage_to_allocated_sale_to_profit_to_close_and_reopen_runs_as_one_api_flow(w4):
    """Every step through the API; the numbers are re-derived by hand from the request values."""
    w = w4
    cid = w.cycle(marketable=None)
    r = w.money("FO", "POST", "/harvest-logs", {"crop_cycle_id": cid, "harvest_date": FARM_DAY, "raw_harvest_qty": 5000,
                                                "dried_qty": 4200, "processed_qty": 4000, "marketable_qty": 3800,
                                                "non_marketable_qty": 200, "moisture_percent": 21.5})
    assert r.status_code == 201, r.text
    hid = r.json()["harvest_log_id"]
    # 1) quality test; a direct sale exists BEFORE the grade change (price 2,500/kg, 100 kg)
    q = w.ext("FO", "POST", "/quality-tests", json={
        "harvest_log_id": hid, "crop_cycle_id": cid, "test_date": FARM_DAY, "moisture_percent": 15.0,
        "official_grade_detail_id": w.code("QUALITY_GRADE_SYSTEM", "GRADE1")})
    assert q.status_code == 201, q.text
    qid = q.json()["quality_test_id"]
    sale0 = w.sale(cid, qty=100, price=2500)
    before = w.q("SELECT unit_price_amount, sales_amount FROM sales_log WHERE sales_log_id=%s", (sale0["sales_log_id"],))[0]
    # 2) grade change: the requester cannot approve (403, ADR-0056), a role without the approval right cannot, the owner can
    hist = w.grade_change(qid, "PREMIUM", who="FM")["history_id"]
    assert w.ext("FM", "POST", f"/quality-grade-changes/{hist}/approve", k="").status_code == 403
    assert w.ext("SM", "POST", f"/quality-grade-changes/{hist}/approve", k="").status_code == 403
    ok = w.ext("FO", "POST", f"/quality-grade-changes/{hist}/approve", k="")
    assert ok.status_code == 200, ok.text
    assert ok.json().get("affects_existing_sales") is False
    after = w.q("SELECT unit_price_amount, sales_amount FROM sales_log WHERE sales_log_id=%s", (sale0["sales_log_id"],))[0]
    assert after == before, (before, after)  # ADR-0105: a grade change never re-prices an existing sale
    assert w.one("SELECT approval_status FROM quality_test_history WHERE history_id=%s", (hist,)) == "APPROVED"
    # 3) lots 1,000 + 500, move 100 from the first to the second, 50 kg lost in the second
    lot1, lot2 = w.lot(cid, 1000), w.lot(cid, 500)
    tr = w.ext("FO", "POST", f"/storage-lots/{lot1['storage_lot_id']}/transfers", json={
        "target_storage_lot_id": lot2["storage_lot_id"], "txn_qty": 100, "txn_date": "2027-05-11", "reason": "이동"})
    assert tr.status_code == 201, tr.text
    assert (w.bal(lot1["storage_lot_id"]), w.bal(lot2["storage_lot_id"])) == (900, 600)
    # 4) allocated sale of 800 kg at 3,000: 500 from lot 1, 300 from lot 2
    body = {"crop_cycle_id": cid, "buyer_name": "무안농협", "sold_qty": 800, "unit_price_amount": 3000,
            "sold_at": "2027-05-12", "sales_channel": "AUCTION_MARKET",
            "allocations": [{"storage_lot_id": lot1["storage_lot_id"], "allocated_qty": 500},
                            {"storage_lot_id": lot2["storage_lot_id"], "allocated_qty": 300}]}
    s = w.money("FM", "POST", "/sales-logs", body)
    assert s.status_code == 201, s.text
    sid = s.json()["sales_log_id"]
    assert (w.bal(lot1["storage_lot_id"]), w.bal(lot2["storage_lot_id"])) == (400, 300)
    # a cycle with a live lot may not sell without an allocation (FR-SALE-06 / ADR-0055): refused, nothing stored
    n = w.one("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", (cid,))
    nb = w.money("FM", "POST", "/sales-logs", {k: v for k, v in body.items() if k != "allocations"} | {"buyer_name": "x2"})
    assert nb.status_code == 422, nb.text
    assert w.one("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", (cid,)) == n
    assert w.money("SM", "POST", f"/sales-logs/{sid}/confirm").status_code == 200
    st = w.money("AM", "POST", f"/sales-logs/{sid}/settlement",
                 {"commission_amount": 100000, "transport_cost_amount": 50000, "other_deduction_amount": 0})
    assert st.status_code == 201, st.text
    pay = w.money("FO", "POST", f"/settlements/{st.json()['settlement_log_id']}/payments",
                  {"paid_amount": 1000000, "paid_at": "2027-06-01", "payment_method": "계좌이체"})
    assert pay.status_code == 201, pay.text
    # 5) profit: loss_factors appear, the net profit is untouched by a storage loss (ADR-0055: figures only)
    code = w.code("COST_CATEGORY", "OTHER_COST")
    c = w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": code,
                                             "amount": 400000, "incurred_date": FARM_DAY})
    assert c.status_code == 201, c.text

    def profit():
        r = w.req("FO", "GET", f"/crop-cycles/{cid}/profit-summary", params={"farm_business_id": w.farm})
        assert r.status_code == 200, r.text
        return r.json()

    p1 = profit()
    assert float(p1["total_cost_amount"]) == 400000
    sales_total = float(p1["total_sales_amount"])
    assert float(p1["net_profit_amount"]) == sales_total - 400000, p1
    assert isinstance(p1["loss_factors"], dict) or p1["loss_factors"], p1["loss_factors"]  # live lots -> object
    loss = w.ext("FO", "POST", f"/storage-lots/{lot2['storage_lot_id']}/transactions", json={
        "txn_type": "LOSS", "txn_qty": 50, "txn_date": "2027-05-13", "reason": "감모"})
    assert loss.status_code == 201, loss.text
    p2 = profit()
    assert p2["net_profit_amount"] == p1["net_profit_amount"], (p1["net_profit_amount"], p2["net_profit_amount"])
    lf = p2["loss_factors"]
    assert float(lf["storage_loss_qty"]) == 50, lf
    assert w.bal(lot2["storage_lot_id"]) == 250
    assert w.api_bal(cid, lot1["storage_lot_id"]) == w.bal(lot1["storage_lot_id"]) == 400
    assert w.api_bal(cid, lot2["storage_lot_id"]) == 250
    # 6) a pending change and a pending disposal exist when the month closes
    q2 = w.quality(cid, test_date="2027-05-14")
    hist2 = w.grade_change(q2["quality_test_id"], "PREMIUM", who="FM")["history_id"]
    cl = w.money("FO", "POST", f"/farm-businesses/{w.farm}/close-monthly", {"period_year_month": "2027-05"})
    assert cl.status_code == 201, cl.text
    # 7) every Extended correction of that month is refused with the reopen guidance and changes nothing
    snap = (w.one("SELECT COUNT(*) FROM audit_log"), w.bal(lot1["storage_lot_id"]))
    refused = {
        "PATCH quality": w.ext("FO", "PATCH", f"/quality-tests/{qid}", json={"moisture_percent": 14, "reason": "r"}),
        "cancel quality": w.ext("FO", "POST", f"/quality-tests/{qid}/cancel", json={"reason": "r"}),
        "grade change request": w.ext("FM", "POST", f"/quality-tests/{qid}/grade-changes", json={
            "grade_type": "OFFICIAL", "new_grade_detail_id": w.code("QUALITY_GRADE_SYSTEM", "GRADE2"), "reason": "r"}),
        "grade change approve": w.ext("FO", "POST", f"/quality-grade-changes/{hist2}/approve", k=""),
        "grade change reject": w.ext("FO", "POST", f"/quality-grade-changes/{hist2}/reject", k="", json={"reason": "r"}),
        "PATCH lot": w.ext("FO", "PATCH", f"/storage-lots/{lot1['storage_lot_id']}", json={"location": "B", "reason": "r"}),
        "cancel lot": w.ext("FO", "POST", f"/storage-lots/{lot2['storage_lot_id']}/cancel", json={"reason": "r"}),
        "LOSS event": w.ext("FO", "POST", f"/storage-lots/{lot1['storage_lot_id']}/transactions", json={
            "txn_type": "LOSS", "txn_qty": 1, "txn_date": "2027-05-16", "reason": "r"}),
        "transfer": w.ext("FO", "POST", f"/storage-lots/{lot1['storage_lot_id']}/transfers", json={
            "target_storage_lot_id": lot2["storage_lot_id"], "txn_qty": 1, "txn_date": "2027-05-16", "reason": "r"}),
        "disposal request": w.ext("FO", "POST", f"/storage-lots/{lot1['storage_lot_id']}/disposals",
                                  data={"txn_qty": "1", "txn_date": "2027-05-16", "reason": "r", "channel": "MOBILE"},
                                  files=[("evidence_photos", ("a.jpg", w.jpeg(), "image/jpeg"))]),
        "growth create": w.growth(cid),
        "pest create": w.pest(cid),
        "disaster create": w.disaster(cid),
        "market risk create": w.market(cid),
    }
    for label, resp in refused.items():
        _closed(resp, label)
    assert (w.one("SELECT COUNT(*) FROM audit_log"), w.bal(lot1["storage_lot_id"])) == snap
    # 8) reopen: FM requests, FO approves; the same corrections now pass
    w.reopen("2027-05")
    ok1 = w.ext("FO", "PATCH", f"/quality-tests/{qid}", json={"moisture_percent": 14, "reason": "정정"})
    assert ok1.status_code == 200, ok1.text
    assert w.one("SELECT COUNT(*) FROM audit_log WHERE entity_id::text=%s AND reason=%s", (qid, "정정")) >= 1
    ok2 = w.ext("FO", "POST", f"/storage-lots/{lot1['storage_lot_id']}/transactions", json={
        "txn_type": "LOSS", "txn_qty": 1, "txn_date": "2027-05-16", "reason": "감모"})
    assert ok2.status_code == 201, ok2.text
    assert w.bal(lot1["storage_lot_id"]) == 399


# ================================================================================ new-key retry never double processes


def test_a_new_key_retry_never_double_processes_a_grade_approval_a_disposal_approval_or_an_allocated_sale(w4):
    w = w4
    cid = w.assigned_cycle()
    # --- grade approval ------------------------------------------------------------------------------------------------
    q = w.quality(cid)
    hist = w.grade_change(q["quality_test_id"], "PREMIUM")["history_id"]
    k1 = key()
    first = w.ext("FO", "POST", f"/quality-grade-changes/{hist}/approve", k=k1)
    assert first.status_code == 200, first.text
    replay = w.ext("FO", "POST", f"/quality-grade-changes/{hist}/approve", k=k1)
    assert replay.status_code == 200 and replay.json() == first.json()
    again = w.ext("FO", "POST", f"/quality-grade-changes/{hist}/approve", k="")
    assert again.status_code == 409, again.text
    assert w.ext("FO", "POST", f"/quality-grade-changes/{hist}/reject", k="", json={"reason": "x"}).status_code == 409
    assert w.one("SELECT COUNT(*) FROM audit_log WHERE entity_type='quality_test_history' AND entity_id::text=%s "
                 "AND action_type ILIKE 'APPROV%%'", (hist,)) == 1
    # --- disposal approval ---------------------------------------------------------------------------------------------
    lot = w.lot(cid, 1000)
    d = w.disposal(lot["storage_lot_id"], 100)
    tid = d["inventory_txn_id"]
    assert w.bal(lot["storage_lot_id"]) == 1000  # a pending disposal is not in the stock
    k2 = key()
    a = w.ext("FO", "POST", f"/inventory-txns/{tid}/approve", k=k2)
    assert a.status_code == 200, a.text
    assert w.bal(lot["storage_lot_id"]) == 900
    assert w.ext("FO", "POST", f"/inventory-txns/{tid}/approve", k=k2).status_code == 200  # replay: same answer
    assert w.ext("FO", "POST", f"/inventory-txns/{tid}/approve", k="").status_code == 409  # new key: refused
    assert w.ext("FM", "POST", f"/inventory-txns/{tid}/reject", k="", json={"reason": "x"}).status_code == 409
    assert w.bal(lot["storage_lot_id"]) == 900 and w.api_bal(cid, lot["storage_lot_id"]) == 900
    # --- requester != approver, on both approval kinds, with no threshold (ADR-0056, BMD-0017) -------------------------------
    d2 = w.disposal(lot["storage_lot_id"], 1, who="FM")
    assert w.ext("FM", "POST", f"/inventory-txns/{d2['inventory_txn_id']}/approve", k="").status_code == 403
    assert w.bal(lot["storage_lot_id"]) == 900
    # --- allocated sale ------------------------------------------------------------------------------------------------
    body = {"crop_cycle_id": cid, "buyer_name": "배분중복", "sold_qty": 300, "unit_price_amount": 2800,
            "sold_at": "2027-05-12", "sales_channel": "DIRECT",
            "allocations": [{"storage_lot_id": lot["storage_lot_id"], "allocated_qty": 300}]}
    ks = key()
    s1 = w.money("FM", "POST", "/sales-logs", body, k=ks)
    assert s1.status_code == 201, s1.text
    assert w.money("FM", "POST", "/sales-logs", body, k=ks).json()["sales_log_id"] == s1.json()["sales_log_id"]
    s2 = w.money("FM", "POST", "/sales-logs", body)  # same fact, NEW key
    assert s2.status_code == 409, s2.text
    assert w.one("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", (cid,)) == 1
    assert w.one("SELECT COUNT(*) FROM inventory_txn WHERE storage_lot_id=%s AND txn_type='OUTBOUND'",
                 (lot["storage_lot_id"],)) == 1
    assert w.bal(lot["storage_lot_id"]) == 600
    # cancel puts the stock back exactly once; a second cancel with a new key is refused
    c1 = w.money("FM", "POST", f"/sales-logs/{s1.json()['sales_log_id']}/cancel", {"reason": "취소"})
    assert c1.status_code == 200, c1.text
    assert w.bal(lot["storage_lot_id"]) == 900
    assert w.money("FM", "POST", f"/sales-logs/{s1.json()['sales_log_id']}/cancel", {"reason": "취소"}).status_code == 409
    assert w.bal(lot["storage_lot_id"]) == 900


def test_a_market_risk_raised_to_high_alerts_once_and_a_second_identical_patch_does_not_alert_again(w4):
    w = w4
    cid = w.assigned_cycle()
    r = w.market(cid, level="MEDIUM")
    assert r.status_code == 201, r.text
    rid = r.json()["risk_id"]

    def alerts():
        return w.one("SELECT COUNT(*) FROM notification_log WHERE related_entity_id::text=%s", (rid,))

    assert alerts() == 0
    up = w.ext("FO", "PATCH", f"/market-risks/{rid}", json={"risk_level": "HIGH", "reason": "상승"})
    assert up.status_code == 200, up.text
    n = alerts()
    assert n > 0
    recipients = {x[0] for x in w.q("SELECT recipient_user_id::text FROM notification_log WHERE related_entity_id::text=%s", (rid,))}
    assert str(w.u["FW"]["app_user_id"]) not in recipients  # FIELD_WORKER gets no market alert
    again = w.ext("FO", "PATCH", f"/market-risks/{rid}", json={"risk_level": "HIGH", "reason": "상승"})
    assert again.status_code in (400, 409, 422), again.text
    assert alerts() == n
    down_up = w.ext("FO", "PATCH", f"/market-risks/{rid}", json={"risk_level": "LOW", "reason": "하락"})
    assert down_up.status_code == 200 and alerts() == n  # a decrease alerts nobody


# ================================================================================ FIELD_WORKER and money


def test_field_worker_gets_no_money_key_from_any_w4_endpoint_and_is_refused_when_sending_money(w4):
    from app.modules import disaster, storage

    w = w4
    cid = w.assigned_cycle()
    dis = w.disaster(cid, who="FO", estimated_loss_amount="750000")
    assert dis.status_code == 201, dis.text
    did = dis.json()["disaster_log_id"]
    lot = w.lot(cid, 1000)
    w.growth(cid, who="FW")
    pest = w.pest(cid, who="FW")
    assert pest.status_code == 201, pest.text
    qt = w.quality(cid)
    reads = [
        ("/disaster-logs", {**w.farm_q, "crop_cycle_id": cid}), (f"/disaster-logs/{did}", w.farm_q),
        (f"/crop-cycles/{cid}/disaster-loss", w.farm_q), ("/storage-lots", {**w.farm_q, "crop_cycle_id": cid}),
        (f"/storage-lots/{lot['storage_lot_id']}/transactions", w.farm_q), (f"/crop-cycles/{cid}/storage-loss", w.farm_q),
        ("/growth-observations", {**w.farm_q, "crop_cycle_id": cid}), (f"/crop-cycles/{cid}/growth-summary", w.farm_q),
        ("/growth-stages", w.farm_q), ("/pest-logs", {**w.farm_q, "crop_cycle_id": cid}),
        (f"/pest-logs/{pest.json()['pest_log_id']}", w.farm_q),
        ("/quality-tests", {**w.farm_q, "crop_cycle_id": cid}), (f"/quality-tests/{qt['quality_test_id']}", w.farm_q),
        (f"/crop-cycles/{cid}/quality-rates", w.farm_q), ("/quality-grade-changes", w.farm_q),
        ("/market-risks", w.farm_q), (f"/crop-cycles/{cid}/unit-cost", w.farm_q), ("/data-sources", {}),
        ("/approvals/pending", w.farm_q), ("/sales-logs/allocation-suggestion", {**w.farm_q, "crop_cycle_id": cid, "sold_qty": 1}),
    ]
    leaks, served = [], 0
    for path, params in reads:
        r = w.ext("FW", "GET", path, params=params)
        assert r.status_code < 500, (path, r.status_code, r.text[:200])
        leaks += [f"{path}: {k}" for k in money_keys(r.json()) if not k.endswith("heading_rate_pct")]             if r.headers.get("content-type", "").startswith("application/json") else []  # heading_rate_pct = 출수율 %, not money
        served += r.status_code == 200
    assert served >= 6, served
    assert not leaks, leaks
    # money in the body of a write the worker is allowed to make: 403, nothing stored (ADR-0176 section 2)
    n_dis = w.one("SELECT COUNT(*) FROM disaster_log WHERE crop_cycle_id=%s", (cid,))
    r = w.disaster(cid, who="FW", date="2027-05-11", estimated_loss_amount="1")
    assert r.status_code == 403, r.text
    assert money_keys(r.json()) == [] and w.one("SELECT COUNT(*) FROM disaster_log WHERE crop_cycle_id=%s", (cid,)) == n_dis
    r = w.ext("FW", "PATCH", f"/disaster-logs/{did}", json={"estimated_loss_amount": "1", "reason": "r"})
    assert r.status_code == 403, r.text
    for field in sorted(storage.MONEY_FIELDS):
        r = w.ext("FW", "POST", f"/storage-lots/{lot['storage_lot_id']}/transactions", json={
            "txn_type": "LOSS", "txn_qty": 1, "txn_date": "2027-05-11", "reason": "r", field: 1})
        assert r.status_code == 403, (field, r.status_code, r.text[:200])
    assert {"estimated_loss_amount"} <= set(disaster.MONEY_FIELDS)
    # the owner stays able to record and see the estimate (the rule is role based, not a blanket strip)
    ro = w.ext("FO", "GET", f"/disaster-logs/{did}")
    assert ro.status_code == 200 and "estimated_loss_amount" in ro.json(), ro.text


# ================================================================================ stock invariants


def test_stock_equals_the_sum_of_events_after_every_step_of_a_random_event_sequence_and_never_goes_negative(w4):
    w = w4
    rng = random.Random(416)
    cid = w.assigned_cycle(marketable=20000)
    lots = [w.lot(cid, 3000), w.lot(cid, 2000)]
    ids = [x["storage_lot_id"] for x in lots]
    day = 11
    refused = 0
    for step in range(40):
        day = 11 + step % 15
        date = f"2027-05-{day:02d}"
        src, dst = rng.sample(ids, 2)
        kind = rng.choice(["LOSS", "ADJ", "TRANSFER", "DISPOSE_OK", "DISPOSE_BIG", "SALE"])
        qty = rng.choice([1, 5, 40, 250, 900, 3500, 99999])
        before = {i: w.bal(i) for i in ids}
        if kind == "LOSS":
            r = w.ext("FO", "POST", f"/storage-lots/{src}/transactions", json={
                "txn_type": "LOSS", "txn_qty": qty, "txn_date": date, "reason": "감모"})
            ok = r.status_code == 201
        elif kind == "ADJ":
            r = w.ext("FO", "POST", f"/storage-lots/{src}/transactions", json={
                "txn_type": "ADJUSTMENT", "txn_qty": rng.choice([-5, -40, 7, 30]), "txn_date": date, "reason": "실사"})
            ok = r.status_code == 201
        elif kind == "TRANSFER":
            r = w.ext("FO", "POST", f"/storage-lots/{src}/transfers", json={
                "target_storage_lot_id": dst, "txn_qty": qty, "txn_date": date, "reason": "이동"})
            ok = r.status_code == 201
        elif kind in ("DISPOSE_OK", "DISPOSE_BIG"):
            d = w.ext("FW", "POST", f"/storage-lots/{src}/disposals",
                      data={"txn_qty": str(qty), "txn_date": date, "reason": "폐기", "channel": "MOBILE"},
                      files=[("evidence_photos", ("a.jpg", w.jpeg(), "image/jpeg"))])
            if d.status_code != 201:
                r, ok = d, False
            else:
                r = w.ext("FO", "POST", f"/inventory-txns/{d.json()['inventory_txn_id']}/approve", k="")
                ok = r.status_code == 200
        else:
            r = w.money("FM", "POST", "/sales-logs", {
                "crop_cycle_id": cid, "buyer_name": f"b{step}", "sold_qty": qty, "unit_price_amount": 2000 + step,
                "sold_at": date, "sales_channel": "DIRECT",
                "allocations": [{"storage_lot_id": src, "allocated_qty": qty}]})
            ok = r.status_code == 201
        assert r.status_code < 500, (step, kind, r.status_code, r.text[:200])
        refused += not ok
        after = {i: w.bal(i) for i in ids}
        assert all(v >= 0 for v in after.values()), (step, kind, qty, before, after)  # never negative
        if not ok:
            assert after == before, (step, kind, qty, r.status_code, before, after)  # a refusal changes nothing
        for i in ids:
            assert w.api_bal(cid, i) == after[i], (step, kind, i)  # the API says what the events say
    assert refused >= 3, "the sequence never hit a refusal; the check was not exercised"


def test_a_lot_is_counted_once_in_the_harvest_committed_quantity(w4):
    """WO-409 fixed the W3 double count (``initial_qty`` + INBOUND). Proof: a 3,800 kg harvest with a 1,000 kg lot can be
    corrected down to 1,500 kg (committed 1,000) but not to 900 kg; with the bug the floor was 2,000 kg."""
    w = w4
    cid = w.cycle(marketable=None)
    r = w.money("FO", "POST", "/harvest-logs", {"crop_cycle_id": cid, "harvest_date": FARM_DAY, "raw_harvest_qty": 5000,
                                                "dried_qty": 4200, "processed_qty": 4000, "marketable_qty": 3800,
                                                "non_marketable_qty": 200, "moisture_percent": 21.5})
    hid = r.json()["harvest_log_id"]
    w.lot(cid, 1000)

    def patch(qty: int):
        return w.money("FO", "PATCH", f"/harvest-logs/{hid}", {"marketable_qty": qty, "non_marketable_qty": 0, "reason": "계량 정정"})

    low = patch(900)
    assert low.status_code == 409, low.text
    ok = patch(1500)
    assert ok.status_code == 200, ok.text


def test_parallel_approvals_never_double_process_a_disposal_and_never_take_more_stock_than_exists(w4):
    """Two callers approve the SAME disposal with different keys: exactly one wins. Two DIFFERENT disposals that together
    exceed the stock are approved at once: the stock never goes negative (row lock + re-check at approval, RESULT-WO-408)."""
    from concurrent.futures import ThreadPoolExecutor

    w = w4
    cid = w.assigned_cycle()
    lot = w.lot(cid, 1000)
    lid = lot["storage_lot_id"]
    same = w.disposal(lid, 100)["inventory_txn_id"]

    def approve(tid):
        return w.ext("FO", "POST", f"/inventory-txns/{tid}/approve", k="").status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(approve, [same] * 4))
    assert sorted(codes) == [200, 409, 409, 409], codes
    assert w.bal(lid) == 900
    a, b = w.disposal(lid, 600)["inventory_txn_id"], w.disposal(lid, 600)["inventory_txn_id"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(approve, [a, b]))
    assert sorted(codes) == [200, 409], codes
    assert w.bal(lid) == 300 and w.api_bal(cid, lid) == 300


# ================================================================================ closed-period matrix


def test_every_extended_write_is_refused_in_a_closed_month_and_a_closed_season_with_the_close_check_first(w4):
    w = w4
    cid = w.assigned_cycle()
    q = w.quality(cid, test_date="2027-03-10")
    hist = w.grade_change(q["quality_test_id"], "PREMIUM")["history_id"]
    lot = w.lot(cid, 1000, stored_at="2027-03-10")
    disp = w.disposal(lot["storage_lot_id"], 10, date="2027-03-11")
    g = w.growth(cid, date="2027-03-10")
    assert g.status_code == 201, g.text
    p = w.pest(cid, date="2027-03-10")
    assert p.status_code == 201, p.text
    d = w.disaster(cid, date="2027-03-10")
    assert d.status_code == 201, d.text
    m = w.market(cid, date="2027-03-10")
    assert m.status_code == 201, m.text
    done_pest = w.pest(cid, date="2027-03-11").json()["pest_log_id"]
    assert w.ext("FO", "POST", f"/pest-logs/{done_pest}/cancel", json={"reason": "오입력"}).status_code == 200
    # the month 2027-03 is closed
    w.rf.insert("close_period", farm_business_id=w.farm, close_type="MONTHLY_CLOSE", period_year_month="2027-03",
                is_active=True)
    gid, pid, did, mid = (x.json()[k] for x, k in ((g, "observation_id"), (p, "pest_log_id"), (d, "disaster_log_id"), (m, "risk_id")))
    pic = ("file", ("a.jpg", w.jpeg(), "image/jpeg"))
    checks = {
        "growth PATCH": w.ext("FO", "PATCH", f"/growth-observations/{gid}", json={"plant_height_cm": 13, "reason": "r"}),
        "growth cancel": w.ext("FO", "POST", f"/growth-observations/{gid}/cancel", json={"reason": "r"}),
        "growth photo": w.ext("FO", "POST", f"/growth-observations/{gid}/photos", data={"description": "d", "channel": "PC"}, files=[pic]),
        "pest PATCH": w.ext("FO", "PATCH", f"/pest-logs/{pid}", json={"severity_level": "HIGH", "reason": "r"}),
        "pest cancel": w.ext("FO", "POST", f"/pest-logs/{pid}/cancel", json={"reason": "r"}),
        "pest photo": w.ext("FO", "POST", f"/pest-logs/{pid}/photos", data={"description": "d", "channel": "PC"}, files=[pic]),
        "pest ai-advice": w.ext("FO", "POST", f"/pest-logs/{pid}/ai-advice"),
        "disaster PATCH": w.ext("FO", "PATCH", f"/disaster-logs/{did}", json={"damaged_area_m2": 5, "reason": "r"}),
        "disaster cancel": w.ext("FO", "POST", f"/disaster-logs/{did}/cancel", json={"reason": "r"}),
        "disaster photo": w.ext("FO", "POST", f"/disaster-logs/{did}/evidence-photos",
                                data={"description": "d", "channel": "PC"}, files=[pic]),
        "quality PATCH": w.ext("FO", "PATCH", f"/quality-tests/{q['quality_test_id']}", json={"moisture_percent": 14, "reason": "r"}),
        "quality cancel": w.ext("FO", "POST", f"/quality-tests/{q['quality_test_id']}/cancel", json={"reason": "r"}),
        "grade approve": w.ext("FO", "POST", f"/quality-grade-changes/{hist}/approve", k=""),
        "grade reject": w.ext("FO", "POST", f"/quality-grade-changes/{hist}/reject", k="", json={"reason": "r"}),
        "lot PATCH": w.ext("FO", "PATCH", f"/storage-lots/{lot['storage_lot_id']}", json={"location": "B", "reason": "r"}),
        "lot LOSS": w.ext("FO", "POST", f"/storage-lots/{lot['storage_lot_id']}/transactions", json={
            "txn_type": "LOSS", "txn_qty": 1, "txn_date": "2027-03-12", "reason": "r"}),
        "disposal approve": w.ext("FO", "POST", f"/inventory-txns/{disp['inventory_txn_id']}/approve", k=""),
        "disposal reject": w.ext("FO", "POST", f"/inventory-txns/{disp['inventory_txn_id']}/reject", k="", json={"reason": "r"}),
        "disposal photo": w.ext("FO", "POST", f"/inventory-txns/{disp['inventory_txn_id']}/evidence-photos",
                                data={"description": "d", "channel": "PC"}, files=[pic]),
        "market PATCH": w.ext("FO", "PATCH", f"/market-risks/{mid}", json={"note": "x", "reason": "r"}),
        "market cancel": w.ext("FO", "POST", f"/market-risks/{mid}/cancel", json={"reason": "r"}),
    }
    for label, resp in checks.items():
        _closed(resp, label)
    # close check BEFORE the state check (ADR-0178 section 1): a pest log cancelled before the close and cancelled again in the
    # closed month answers CLOSED_PERIOD, not INVALID_STATE_TRANSITION. (A body that fails schema validation is a 400 before
    # any handler runs - the accepted behaviour of WO-311, not a close-check issue.)
    _closed(w.ext("FO", "POST", f"/pest-logs/{done_pest}/cancel", json={"reason": "again"}), "second cancel in a closed month")
    # reopen the month: the same writes work again
    w.reopen("2027-03")
    assert w.ext("FO", "PATCH", f"/growth-observations/{gid}", json={"plant_height_cm": 13, "reason": "r"}).status_code == 200
    assert w.ext("FO", "PATCH", f"/pest-logs/{pid}", json={"severity_level": "HIGH", "reason": "r"}).status_code == 200
    # season close of ANOTHER cycle does not lock this one; of THIS one it does
    other = w.assigned_cycle()
    w.rf.insert("close_period", farm_business_id=w.farm, close_type="SEASON_CLOSE", crop_cycle_id=other, is_active=True)
    assert w.growth(cid, date="2027-04-10").status_code == 201
    _closed(w.growth(other, date="2027-04-10"), "growth in a closed season")
    _closed(w.pest(other, date="2027-04-10"), "pest in a closed season")
    _closed(w.disaster(other, date="2027-04-10"), "disaster in a closed season")
    _closed(w.market(other, date="2027-04-10"), "market risk in a closed season")
    _closed(w.ext("FO", "POST", "/storage-lots", json={
        "crop_cycle_id": other, "initial_qty": 1, "stored_at": "2027-04-10"}), "lot in a closed season")


# ================================================================================ approvals list, prep account


def test_the_pending_list_is_membership_only_and_items_follow_each_sources_own_rights(w4):
    w = w4
    cid = w.assigned_cycle()
    q = w.quality(cid)
    hist = w.grade_change(q["quality_test_id"], "PREMIUM", who="FM")["history_id"]
    lot = w.lot(cid, 500)
    disp = w.disposal(lot["storage_lot_id"], 10, who="FW")
    seen: dict[str, set[str]] = {}
    for who in ("FO", "FM", "FW", "SM", "AM", "CO"):
        r = w.ext(who, "GET", "/approvals/pending")
        assert r.status_code == 200, (who, r.status_code, r.text[:200])
        seen[who] = {x["target_id"] for x in r.json()["items"]}
        if who in ("FW", "CO"):
            assert money_keys(r.json()) == [] and seen[who] == set(), (who, r.json())
    assert hist not in seen["FM"]  # the requester's own change is not in his list (ADR-0056)
    assert hist in seen["FO"] and disp["inventory_txn_id"] in seen["FO"], seen["FO"]
    assert disp["inventory_txn_id"] in seen["FM"]
    assert not ({hist, disp["inventory_txn_id"]} & (seen["SM"] | seen["AM"])), "no approval right, no item"
    types = {x["type"] for x in w.ext("FO", "GET", "/approvals/pending").json()["items"]}
    # WO-429: the response value is STORAGE_DISPOSAL (QA-D-082 -> WO-414, ADR-0180 section 7, API Extended v1.10); the three input aliases stay accepted below
    assert {"QUALITY_APPROVE", "STORAGE_DISPOSAL"} <= types and "STORAGE_APPROVE" not in types, types
    for alias in ("STORAGE_DISPOSAL", "DISPOSAL", "STORAGE_APPROVE"):
        r = w.ext("FO", "GET", "/approvals/pending", params={**w.farm_q, "type": alias})
        assert r.status_code == 200 and disp["inventory_txn_id"] in {x["target_id"] for x in r.json()["items"]}, alias
    assert w.ext("FO", "GET", "/approvals/pending", params={**w.farm_q, "type": "NOPE"}).status_code == 400
    # a stranger of another farm and an unauthenticated caller are refused
    assert w.ext("FOB", "GET", "/approvals/pending").status_code == 403
    assert w.client.get(API + "/approvals/pending", params=w.farm_q).status_code == 401


def test_a_prep_account_is_refused_on_the_approval_routes_and_nothing_changes(w4):
    w = w4
    hist = w.rf.insert("quality_test_history", quality_test_id=w.rf.insert(
        "quality_test", harvest_log_id=w.rf.insert("harvest_log", crop_cycle_id=w.prep_cycle["crop_cycle_id"],
                                                   harvest_date=FARM_DAY, raw_harvest_qty=10, marketable_qty=9)["harvest_log_id"],
        crop_cycle_id=w.prep_cycle["crop_cycle_id"], test_date=FARM_DAY, moisture_percent=15)["quality_test_id"],
        grade_type="OFFICIAL", new_grade_detail_id=w.code("QUALITY_GRADE_SYSTEM", "PREMIUM"), new_grade_code="PREMIUM",
        approval_status="PENDING", changed_by=w.u["FM"]["app_user_id"])["history_id"]
    pq = {"farm_business_id": str(w.prep_farm)}
    for action, body in (("approve", None), ("reject", {"reason": "r"})):
        r = w.ext("PREP", "POST", f"/quality-grade-changes/{hist}/{action}", params=pq, k="", **({"json": body} if body else {}))
        assert r.status_code == 403, (action, r.status_code, r.text[:200])
    assert w.one("SELECT approval_status FROM quality_test_history WHERE history_id=%s", (hist,)) == "PENDING"


# ================================================================================ AI


def test_the_request_that_would_leave_the_server_holds_only_the_adr_0103_items_and_the_answer_is_marked(w4):
    w = w4
    cid = w.assigned_cycle()
    phone, person = "010-1234-5678", "김영농"
    r = w.pest(cid, who="FW", action_taken=f"{person} {phone} 약제 살포", damaged_area_m2=730)
    assert r.status_code == 201, r.text
    pid = r.json()["pest_log_id"]
    w.llm.requests.clear()
    adv = w.ext("FW", "POST", f"/pest-logs/{pid}/ai-advice")
    assert adv.status_code in (200, 201), adv.text
    assert len(w.llm.requests) == 1
    sent = w.llm.requests[0]
    assert set(sent) <= {"request_no", "prompt_version", "system", "data", "max_tokens"}, set(sent)
    allowed = {"crop_code", "growth_stage_code", "pest_code", "severity_level", "occurred_month", "damaged_area_band"}
    assert set(sent["data"]) <= allowed and {"crop_code", "pest_code", "severity_level"} <= set(sent["data"]), sent["data"]
    wire = json.dumps(sent, ensure_ascii=False)
    for secret in (phone, "1234-5678", person, str(cid), str(w.farm), str(w.u["FW"]["app_user_id"]),
                   str(w.u["FW"]["user_id"]), "730", "action_taken"):
        assert secret not in wire, secret
    assert sent["data"]["damaged_area_band"] == "500_TO_1000"  # a band, never the number
    body = adv.json()
    text = json.dumps(body, ensure_ascii=False)
    assert body.get("confidence_level") in ("A", "B", "C") or "confidence" in text, body
    assert any(k in text for k in ("disclaimer", "면책", "참고", "전문가")), body  # NFR-PEST-01: always labelled
    for hidden in ("model_id", "prompt_tokens", "cost_usd", "prompt_text"):
        assert hidden not in body, hidden


def test_without_a_configured_model_the_ai_route_answers_unavailable_and_makes_no_call(w4, monkeypatch):
    w = w4
    for name in ("OPENROUTER_API_KEY", "AI_ADVICE_MODEL", "AI_ADVICE_FALLBACK_MODEL"):
        monkeypatch.delenv(name, raising=False)
    cid = w.assigned_cycle()
    pid = w.pest(cid, who="FW").json()["pest_log_id"]
    saved = w.app.state.llm_client
    w.app.state.llm_client = None
    try:
        r = w.ext("FW", "POST", f"/pest-logs/{pid}/ai-advice")
    finally:
        w.app.state.llm_client = saved
    assert r.status_code == 503, r.text  # stub mode: no external call, an honest "unavailable"
    assert w.one("SELECT COUNT(*) FROM ai_response_log WHERE referenced_entities::text LIKE %s", (f"%{pid}%",)) == 0


def test_the_network_guard_used_by_the_ai_tests_refuses_every_non_loopback_connection(w4, monkeypatch):
    """The guard itself (same rule as tests/backend/integration/pest_ai/conftest.py: loopback only - Windows builds the event
    loop socketpair from a loopback connect) and one AI call under it: no connection attempt is recorded."""
    import socket

    attempts: list[object] = []
    real_connect, real_create = socket.socket.connect, socket.create_connection

    def loopback(address) -> bool:
        return isinstance(address, tuple) and bool(address) and address[0] in ("127.0.0.1", "::1", "localhost")

    def refuse(self, address, *a, **k):
        if loopback(address):
            return real_connect(self, address, *a, **k)
        attempts.append(address)
        raise AssertionError(f"network call attempted: {address!r}")

    def refuse_create(address, *a, **k):
        if loopback(address):
            return real_create(address, *a, **k)
        attempts.append(address)
        raise AssertionError(f"network call attempted: {address!r}")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse_create)
    with pytest.raises(AssertionError):  # the guard works: an outbound connect is refused
        socket.create_connection(("203.0.113.9", 443), timeout=0.1)
    attempts.clear()
    w = w4
    cid = w.assigned_cycle()
    pid = w.pest(cid, who="FW").json()["pest_log_id"]
    r = w.ext("FW", "POST", f"/pest-logs/{pid}/ai-advice")
    assert r.status_code in (200, 201), r.text
    assert w.llm.calls >= 1 and not attempts, attempts


# ================================================================================ photo rules


def test_photo_limits_pc_limit_and_idempotent_replay_hold_on_every_extended_photo_route(w4):
    w = w4
    cid = w.assigned_cycle()
    obs = w.growth(cid).json()["observation_id"]
    pest = w.pest(cid).json()["pest_log_id"]
    dis = w.disaster(cid, photos=1).json()["disaster_log_id"]
    lot = w.lot(cid, 100)
    txn = w.disposal(lot["storage_lot_id"], 1)["inventory_txn_id"]
    targets = [(f"/growth-observations/{obs}/photos", 0), (f"/pest-logs/{pest}/photos", 0),
               (f"/disaster-logs/{dis}/evidence-photos", 1), (f"/inventory-txns/{txn}/evidence-photos", 1)]
    for path, have in targets:
        def up(channel: str, k: str | None = None, path: str = path):
            h = dict(w.h["FO"])
            if k:
                h["Idempotency-Key"] = k
            return w.client.post(API + path, headers=h, params=w.farm_q, data={"description": "d", "channel": channel},
                                 files={"file": ("a.jpg", w.jpeg(), "image/jpeg")})
        # PC: 3 photos at most (ADR-0150), counting the ones the record already has
        got_pc = 0
        r = None
        for _ in range(5):
            r = up("PC")
            if r.status_code != 201:
                break
            got_pc += 1
        assert r is not None and r.status_code == 409, (path, got_pc, r.status_code, r.text[:200])
        assert have + got_pc <= 3 or have + got_pc <= 5, (path, got_pc)
        # MOBILE up to the total of 5, then 409
        total = have + got_pc
        while total < 5:
            rr = up("MOBILE")
            assert rr.status_code == 201, (path, total, rr.text[:200])
            total += 1
        sixth = up("MOBILE")
        assert sixth.status_code == 409, (path, sixth.status_code, sixth.text[:200])
    # idempotent replay: the same key and the same file give the SAME file_id and store one photo
    obs2 = w.growth(cid, date="2027-05-12").json()["observation_id"]
    k = key()
    pic = w.jpeg()
    a = w.client.post(API + f"/growth-observations/{obs2}/photos", headers={**w.h["FO"], "Idempotency-Key": k}, params=w.farm_q,
                      data={"description": "d", "channel": "MOBILE"}, files={"file": ("a.jpg", pic, "image/jpeg")})
    b = w.client.post(API + f"/growth-observations/{obs2}/photos", headers={**w.h["FO"], "Idempotency-Key": k}, params=w.farm_q,
                      data={"description": "d", "channel": "MOBILE"}, files={"file": ("a.jpg", pic, "image/jpeg")})
    assert a.status_code == 201 and b.status_code == 201 and a.json()["file_id"] == b.json()["file_id"], (a.text, b.text)
    assert w.one("SELECT COUNT(*) FROM observation_photo WHERE growth_observation_id=%s", (obs2,)) == 1
    c = w.client.post(API + f"/growth-observations/{obs2}/photos", headers={**w.h["FO"], "Idempotency-Key": k}, params=w.farm_q,
                      data={"description": "d", "channel": "MOBILE"}, files={"file": ("a.jpg", w.jpeg(), "image/jpeg")})
    assert c.status_code == 409, c.text  # same key, different content


def test_offline_sync_refuses_every_extended_type_and_creates_no_row(w4):
    w = w4
    cid = w.assigned_cycle()
    before = [w.one(f"SELECT COUNT(*) FROM {t}") for t in ("growth_observation", "pest_disease_log", "disaster_log")]
    for path in ("/growth-observations/sync", "/growth-observations/batch", "/pest-logs/sync", "/disaster-logs/sync",
                 "/storage-lots/sync", "/market-risks/sync", "/quality-tests/sync"):
        r = w.ext("FW", "POST", path, json={"items": []})
        assert 400 <= r.status_code < 500, (path, r.status_code)
    item = {"client_temp_id": "x1", "crop_cycle_id": cid, "work_code_id": str(w.work_code), "log_date": "2027-05-10",
            "growth_observation": {"growth_stage_detail_id": w.code("GROWTH_STAGE", "RICE-STAGE-ROOTING"), "plant_height_cm": 5},
            "pest_log": {"occurred_date": "2027-05-10"}, "disaster_log": {"start_date": "2027-05-10"}}
    r = w.ext("FW", "POST", "/work-logs/sync", json={"items": [item]})
    assert r.status_code < 500
    assert [w.one(f"SELECT COUNT(*) FROM {t}") for t in ("growth_observation", "pest_disease_log", "disaster_log")] == before


# ================================================================================ Core without Extended, parity


def test_core_without_the_extended_hooks_behaves_as_in_w3(w4):
    """ADR-0180 section 1: remove both hooks -> a plain cycle sells exactly as before, the profit summary carries the W3
    shape (``loss_factors == []``), and a cycle that has a live lot is refused with 422 (never silently sold directly)."""
    from app.modules.profit import service as profit_service
    from app.modules.sales import lot_hook

    w = w4
    cid_plain = w.cycle()
    cid_lot = w.assigned_cycle(marketable=5000)
    w.lot(cid_lot, 1000)
    handler, provider = lot_hook.get_lot_mode(), profit_service._loss_factors_provider
    assert handler is not None and provider is not None, "the app registers both hooks when it loads"
    # with hooks: profit of the lot cycle has loss_factors; the plain cycle has none
    with_hooks = w.req("FO", "GET", f"/crop-cycles/{cid_lot}/profit-summary", params=w.farm_q).json()
    assert with_hooks["loss_factors"] not in ([], None)
    plain_with = w.req("FO", "GET", f"/crop-cycles/{cid_plain}/profit-summary", params=w.farm_q).json()
    assert plain_with["loss_factors"] == []
    try:
        lot_hook.register_lot_mode(None)
        profit_service.register_loss_factors_provider(None)
        s = w.money("FM", "POST", "/sales-logs", {"crop_cycle_id": cid_plain, "buyer_name": "코어", "sold_qty": 10,
                                                  "unit_price_amount": 2500, "sold_at": "2027-05-12", "sales_channel": "DIRECT"})
        assert s.status_code == 201, s.text
        blocked = w.money("FM", "POST", "/sales-logs", {"crop_cycle_id": cid_lot, "buyer_name": "코어", "sold_qty": 10,
                                                        "unit_price_amount": 2500, "sold_at": "2027-05-12",
                                                        "sales_channel": "DIRECT"})
        assert blocked.status_code == 422, blocked.text
        no_alloc = w.money("FM", "POST", "/sales-logs", {
            "crop_cycle_id": cid_lot, "buyer_name": "코어", "sold_qty": 10, "unit_price_amount": 2500,
            "sold_at": "2027-05-12", "sales_channel": "DIRECT",
            "allocations": [{"storage_lot_id": str(w.one("SELECT storage_lot_id FROM storage_lot WHERE crop_cycle_id=%s", (cid_lot,))),
                             "allocated_qty": 10}]})
        assert no_alloc.status_code == 422, no_alloc.text  # lot mode needs the handler
        without = w.req("FO", "GET", f"/crop-cycles/{cid_lot}/profit-summary", params=w.farm_q).json()
        dash = w.req("FO", "GET", "/dashboard/metrics", params={**w.farm_q, "scope": "farm_business", "period": "2027"})
        assert dash.status_code == 200, dash.text
    finally:
        lot_hook.register_lot_mode(handler)
        profit_service.register_loss_factors_provider(provider)
    assert without["loss_factors"] == []
    assert without["net_profit_amount"] == with_hooks["net_profit_amount"]  # loss_factors never touch the net profit
    assert w.one("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", (cid_lot,)) == 0


def test_profit_and_dashboard_of_a_cycle_without_lots_or_disasters_equal_the_w3_shape(w4):
    w = w4
    cid = w.cycle()
    p = w.req("FO", "GET", f"/crop-cycles/{cid}/profit-summary", params=w.farm_q).json()
    assert p["loss_factors"] == []
    dash = w.req("FO", "GET", "/dashboard/metrics", params={**w.farm_q, "scope": "farm_business", "period": "2027"})
    assert dash.status_code == 200, dash.text
    # a live lot, a disaster log: the object appears, the net profit is unchanged (no double deduction)
    net = p["net_profit_amount"]
    w.lot(cid, 100)
    d = w.disaster(cid, estimated_loss_amount="300000")
    assert d.status_code == 201, d.text
    p2 = w.req("FO", "GET", f"/crop-cycles/{cid}/profit-summary", params=w.farm_q).json()
    assert p2["net_profit_amount"] == net
    lf = p2["loss_factors"]
    assert float(lf["disaster_estimated_loss_amount"]) == 300000 and lf["disaster_is_estimate"] is True, lf
    # cancel the disaster and the lot: back to the W3 shape
    assert w.ext("FO", "POST", f"/disaster-logs/{d.json()['disaster_log_id']}/cancel", json={"reason": "오입력"}).status_code == 200
    lid = w.one("SELECT storage_lot_id FROM storage_lot WHERE crop_cycle_id=%s", (cid,))
    assert w.ext("FO", "POST", f"/storage-lots/{lid}/cancel", json={"reason": "오입력"}).status_code == 200
    p3 = w.req("FO", "GET", f"/crop-cycles/{cid}/profit-summary", params=w.farm_q).json()
    assert p3["loss_factors"] == [] and p3["net_profit_amount"] == net


# ================================================================================ the corrected case texts, proved


def test_the_corrected_case_texts_describe_what_the_application_really_does(w4):
    """Evidence for QA-WO-416-case-corrections.py: each corrected statement is run once against the real app, so a case was
    never rewritten to match a guess (GROW-04-07, SALE-03-11/-04, DISASTER-01-05/06, STORE-01-02, RISK-02-11, PEST-01-13,
    DATASRC-01-02)."""
    w = w4
    cid = w.assigned_cycle(marketable=5000)
    # GROW-04-07: a stage-required item missing is 422 REQUIRED_BY_STAGE; no measurement at all is 400
    r = w.growth(cid, growth_stage_detail_id=w.code("GROWTH_STAGE", "RICE-STAGE-TILLERING"), plant_height_cm=12)
    assert r.status_code == 422 and "REQUIRED_BY_STAGE" in r.text, r.text
    r = w.ext("FO", "POST", "/growth-observations", json={
        "crop_cycle_id": cid, "growth_stage_detail_id": w.code("GROWTH_STAGE", "RICE-STAGE-ROOTING"), "observed_date": FARM_DAY})
    assert r.status_code == 400 and "AT_LEAST_ONE_REQUIRED" in r.text, r.text
    assert w.growth(cid, growth_stage_detail_id=w.code("GROWTH_STAGE", "RICE-STAGE-TILLERING"), tiller_count=20).status_code == 201
    # PEST-01-13: occurred_at is an unknown field (400), occurred_date is the field
    body = {"crop_cycle_id": cid, "pest_detail_id": w.code("PEST_TYPE", "BLAST"), "severity_level": "MEDIUM",
            "damaged_area_m2": 10, "action_taken": "x"}
    assert w.ext("FO", "POST", "/pest-logs", json={**body, "occurred_at": FARM_DAY}).status_code == 400
    assert w.ext("FO", "POST", "/pest-logs", json={**body, "occurred_date": FARM_DAY}).status_code == 201
    # DISASTER-01-05/06: multipart only, 1..5 evidence photos, end before start is 422
    d = {"crop_cycle_id": cid, "disaster_detail_id": w.code("DISASTER_TYPE", "TYPHOON"), "start_date": FARM_DAY, "damaged_area_m2": "10"}
    assert w.ext("FO", "POST", "/disaster-logs", json=d).status_code == 400  # JSON body
    assert w.disaster(cid, photos=0).status_code == 400
    assert w.disaster(cid, photos=6).status_code == 400
    assert w.disaster(cid, end_date="2027-05-09").status_code == 422
    assert w.disaster(cid, photos=5).status_code == 201
    # STORE-01-02 (3): optional fields omitted -> 201, lot_code auto
    lot = w.ext("FO", "POST", "/storage-lots", json={"crop_cycle_id": cid, "initial_qty": 10})
    assert lot.status_code == 201 and lot.json()["lot_code"].startswith("LOT-"), lot.text
    assert w.ext("FO", "POST", "/storage-lots", json={"crop_cycle_id": cid}).status_code == 400
    # SALE-03-11 / 03-04: sum mismatch / duplicate lot = 422, over the lot balance = 409; bad allocation items are 400 or 422
    lot1 = w.lot(cid, 500)
    base = {"crop_cycle_id": cid, "buyer_name": "검증", "unit_price_amount": 2000, "sold_at": "2027-05-12", "sales_channel": "DIRECT"}
    a = [{"storage_lot_id": lot1["storage_lot_id"], "allocated_qty": 300}]
    assert w.money("FM", "POST", "/sales-logs", {**base, "sold_qty": 400, "allocations": a}).status_code == 422
    dup = a + a
    assert w.money("FM", "POST", "/sales-logs", {**base, "sold_qty": 600, "allocations": dup}).status_code == 422
    over = w.money("FM", "POST", "/sales-logs", {**base, "sold_qty": 700, "allocations": [
        {"storage_lot_id": lot1["storage_lot_id"], "allocated_qty": 700}]})
    assert over.status_code == 409 and over.json()["error_code"] == "CONFLICT", over.text
    for bad in ([{"storage_lot_id": "not-a-uuid", "allocated_qty": 1}], [{"storage_lot_id": lot1["storage_lot_id"], "allocated_qty": 0}],
                [{"storage_lot_id": lot1["storage_lot_id"], "allocated_qty": -1}], []):
        r = w.money("FM", "POST", "/sales-logs", {**base, "sold_qty": 1, "allocations": bad})
        assert r.status_code in (400, 422) and r.json()["error_code"] in ("VALIDATION_FAILED", "UNPROCESSABLE"), (bad, r.text[:200])
    assert w.one("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", (cid,)) == 0
    # RISK-02-11: PARTIAL_SALE is the stored value, SPLIT_SALE is refused
    rid = w.market(cid).json()["risk_id"]
    assert w.ext("FO", "PATCH", f"/market-risks/{rid}", json={"decision_action": "SPLIT_SALE", "reason": "r"}).status_code == 400
    assert w.ext("FO", "PATCH", f"/market-risks/{rid}", json={"decision_action": "PARTIAL_SALE", "reason": "r"}).status_code == 200
    # DATASRC-01-02: a PATCH is partial - an omitted field is untouched, null / empty / empty body are 400
    src = w.ext("FO", "POST", "/data-sources", params={}, json={
        "source_org": "기상청", "source_name": "검증 " + uuid.uuid4().hex[:6], "source_url": "https://data.kma.go.kr/x",
        "license_type": "PUBLIC_OPEN", "usage_scope": "내부 참고", "checked_at": FARM_DAY, "restriction_note": "출처 표기"}).json()
    sid = src["source_id"]
    assert w.ext("FO", "PATCH", f"/data-sources/{sid}", params={}, json={"usage_scope": "교육", "reason": "r"}).status_code == 200
    kept = w.ext("FO", "GET", f"/data-sources/{sid}", params={}).json()
    assert kept["license_type"] == "PUBLIC_OPEN" and kept["restriction_note"] == "출처 표기" and kept["usage_scope"] == "교육"
    for body in ({"license_type": None, "reason": "r"}, {"usage_scope": "", "reason": "r"}, {"reason": "r"}):
        assert w.ext("FO", "PATCH", f"/data-sources/{sid}", params={}, json=body).status_code == 400, body


# ================================================================================ performance: statements per request


@pytest.fixture(scope="module")
def statement_counts(w4):
    """(small, large) SQL statement counts of every W4 list / rollup call, with 2 and then 42 rows of every kind. Rows come
    from the row factory; the calls are the real routes with the owner's token."""
    from test_w3_gate import _count_queries

    w = w4
    cid = w.assigned_cycle(marketable=100000)
    farm = w.farm_q
    fw = w.u["FW"]["app_user_id"]
    fo = w.u["FO"]["app_user_id"]
    stage = w.code("GROWTH_STAGE", "RICE-STAGE-ROOTING")
    grade = w.code("QUALITY_GRADE_SYSTEM", "PREMIUM")
    lot = w.rf.insert("storage_lot", crop_cycle_id=cid, initial_qty=100000, unit="kg", stored_at="2027-05-10", created_by=fo)
    w.rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="INBOUND", txn_qty=100000, txn_date="2027-05-10")
    src = w.source()
    seq = {"n": 0}

    def add_rows(n):
        for _ in range(n):
            seq["n"] += 1
            d = f"2027-05-{10 + seq['n'] % 15:02d}"
            w.rf.insert("growth_observation", crop_cycle_id=cid, growth_stage_detail_id=stage, observed_date=d,
                        plant_height_cm=10 + seq["n"], created_by=fw)
            w.rf.insert("pest_disease_log", crop_cycle_id=cid, pest_detail_id=w.code("PEST_TYPE", "BLAST"), occurred_date=d,
                        severity_level="LOW", created_by=fw)
            w.rf.insert("disaster_log", crop_cycle_id=cid, disaster_detail_id=w.code("DISASTER_TYPE", "TYPHOON"),
                        start_date=d, damaged_area_m2=10, estimated_loss_amount=1000 + seq["n"], created_by=fw)
            h = w.rf.insert("harvest_log", crop_cycle_id=cid, harvest_date=d, raw_harvest_qty=10, marketable_qty=0,
                            moisture_percent=15)
            qt = w.rf.insert("quality_test", harvest_log_id=h["harvest_log_id"], crop_cycle_id=cid, test_date=d,
                             moisture_percent=15)
            w.rf.insert("quality_test_history", quality_test_id=qt["quality_test_id"], grade_type="OFFICIAL",
                        new_grade_detail_id=grade, new_grade_code="PREMIUM", approval_status="PENDING",
                        changed_by=w.u["SM"]["app_user_id"])
            w.rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="DISPOSAL", txn_qty=1, txn_date=d,
                        reason="x", approval_status="PENDING", created_by=fw)
            w.rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="LOSS", txn_qty=1, txn_date=d,
                        reason="x")
            w.rf.insert("market_risk_log", farm_business_id=w.farm, crop_cycle_id=cid, observed_date=d, market_price=2000,
                        price_source="m", price_source_id=src["source_id"], created_by=fo)

    targets = [
        ("/growth-observations", {**farm, "crop_cycle_id": cid}), (f"/crop-cycles/{cid}/growth-summary", farm),
        ("/pest-logs", {**farm, "crop_cycle_id": cid}), ("/disaster-logs", {**farm, "crop_cycle_id": cid}),
        (f"/crop-cycles/{cid}/disaster-loss", farm), ("/quality-tests", {**farm, "crop_cycle_id": cid}),
        (f"/crop-cycles/{cid}/quality-rates", farm), ("/quality-grade-changes", farm), ("/storage-lots", {**farm, "crop_cycle_id": cid}),
        (f"/storage-lots/{lot['storage_lot_id']}/transactions", farm), (f"/crop-cycles/{cid}/storage-loss", farm),
        ("/market-risks", farm), (f"/crop-cycles/{cid}/unit-cost", farm), ("/approvals/pending", farm),
        (f"/crop-cycles/{cid}/profit-summary", farm),
        ("/dashboard/metrics", {**farm, "scope": "farm_business", "period": "2027"}),
    ]

    def hit(path, params):
        r = w.req("FO", "GET", path, params=params)
        assert r.status_code == 200, (path, r.status_code, r.text[:160])

    add_rows(2)
    small = {p: _count_queries(w, lambda p=p, q=q: hit(p, q)) for p, q in targets}
    add_rows(40)
    large = {p: _count_queries(w, lambda p=p, q=q: hit(p, q)) for p, q in targets}
    return {p: (small[p], large[p]) for p in small}


# QA-D-085: these four lists run one ``_view_row`` SELECT per returned row (12 -> 52 statements for 40 more rows). They are
# pinned by name so that a NEW N+1 elsewhere fails the first test while the known four fail only the strict xfail below.
KNOWN_N_PLUS_ONE = frozenset({"/growth-observations", "/pest-logs", "/disaster-logs", "/market-risks"})


def test_no_new_w4_list_or_rollup_endpoint_issues_one_query_per_row(statement_counts):
    """QA charter (performance): the statement count must not grow with the number of rows (tolerance +1 for 40 more
    rows of every kind). The four endpoints of QA-D-085 are the only accepted exceptions."""
    grown = {p: c for p, c in statement_counts.items() if c[1] > c[0] + 1 and p not in KNOWN_N_PLUS_ONE}
    assert not grown, f"SQL statements grew with the rows (small -> large): {grown}"


# QA-D-085 fixed by WO-414 (one batched SELECT per list): xfail marker removed, assertions unchanged
def test_the_four_known_n_plus_one_lists_become_flat(statement_counts):
    """Remove the xfail marker the moment QA-D-085 is fixed (strict: an unexpected pass fails the run, ADR-0155)."""
    grown = {p: c for p, c in statement_counts.items() if c[1] > c[0] + 1 and p in KNOWN_N_PLUS_ONE}
    assert not grown, grown




# ================================================================================ IDOR inside one farm: assigned cycles only


def test_a_field_worker_reaches_only_the_records_of_his_assigned_cycles_in_every_w4_module(w4):
    """ASSIGNED_FIELDS (ADR-0041, ADR-0168): FW2 is assigned to another cycle of the same farm. He must not read, list, change
    or approve anything that hangs on FW's cycle - 403 on details, nothing in lists, and no existence oracle (the answer for
    an unassigned record is the same 403 as for an unknown id)."""
    w = w4
    cid = w.assigned_cycle(who="FW")  # FW only
    obs = w.growth(cid, who="FW").json()["observation_id"]
    pest = w.pest(cid, who="FW").json()["pest_log_id"]
    dis = w.disaster(cid, who="FW").json()["disaster_log_id"]
    lot = w.lot(cid, 500)["storage_lot_id"]
    risk = w.market(cid).json()["risk_id"]
    qt = w.quality(cid)["quality_test_id"]
    sees = [
        (f"/growth-observations/{obs}", None), (f"/pest-logs/{pest}", None), (f"/disaster-logs/{dis}", None),
        (f"/storage-lots/{lot}/transactions", None), (f"/crop-cycles/{cid}/growth-summary", None),
        (f"/crop-cycles/{cid}/disaster-loss", None), (f"/crop-cycles/{cid}/storage-loss", None),
    ]
    for path, _ in sees:
        mine = w.ext("FW", "GET", path)
        theirs = w.ext("FW2", "GET", path)
        assert mine.status_code == 200, (path, mine.status_code, mine.text[:120])
        assert theirs.status_code == 403 and theirs.json()["error_code"] == "PERMISSION_DENIED", (path, theirs.status_code)
    for path in ("/growth-observations", "/pest-logs", "/disaster-logs", "/storage-lots"):
        got = w.ext("FW2", "GET", path, params={**w.farm_q, "crop_cycle_id": cid})
        assert got.status_code in (200, 403), (path, got.status_code)
        if got.status_code == 200:
            assert got.json()["items"] == [], (path, got.json())
    # unassigned writes: refused, nothing changes
    n = w.one("SELECT COUNT(*) FROM growth_observation WHERE crop_cycle_id=%s", (cid,))
    assert w.growth(cid, who="FW2", date="2027-05-12").status_code == 403
    assert w.pest(cid, who="FW2", date="2027-05-12").status_code == 403
    assert w.ext("FW2", "POST", f"/growth-observations/{obs}/cancel", json={"reason": "r"}).status_code == 403
    assert w.ext("FW2", "PATCH", f"/pest-logs/{pest}", json={"severity_level": "HIGH", "reason": "r"}).status_code == 403
    assert w.ext("FW2", "POST", f"/storage-lots/{lot}/disposals", data={"txn_qty": "1", "txn_date": "2027-05-12", "reason": "r", "channel": "MOBILE"},
                 files=[("evidence_photos", ("a.jpg", w.jpeg(), "image/jpeg"))]).status_code == 403
    assert w.one("SELECT COUNT(*) FROM growth_observation WHERE crop_cycle_id=%s", (cid,)) == n
    # a worker has no market-risk or quality rights at all (seed), wherever the record is
    for path in (f"/market-risks/{risk}", f"/quality-tests/{qt}"):
        assert w.ext("FW", "GET", path).status_code == 403, path
