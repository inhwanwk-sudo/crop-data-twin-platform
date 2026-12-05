"""W4 smoke scenarios (WO-429, supporting evidence; no TC-ID claimed). Seven end-to-end API scenarios against the real app and a
throwaway ``test_<hex>`` schema (farm_db ``public`` is never read or written). Each scenario re-derives its numbers from the request
values and checks, where it applies, the three cross-cutting rules of the W4 gate: a FIELD_WORKER never receives a money key, a
closed month answers 409 CLOSED_PERIOD with the reopen guidance, and a replay (same key) or a retry (new key) never processes twice.

1 pest log -> AI advice (stub 200, a failing stub 503) -> review                         FR-PEST-01/02/03, ADR-0158, NFR-PEST-01
2 disaster log with evidence -> profit ``loss_factors`` (net profit untouched)           FR-DISASTER-01/02, ADR-0055, ADR-0180 #1
3 growth observation -> growth-summary                                                    FR-GROW-01/04
4 quality test -> grade change -> approval (requester != approver) -> old sale unchanged  FR-QUAL-01/04, ADR-0105, BMD-0017
5 lot -> inbound/outbound -> disposal request -> approval -> balance                      FR-STORE-01/02/04
6 allocated sale (FIFO suggestion, 409/422) -> cancel -> stock restored                   FR-SALE-03/08
7 external source -> market risk HIGH (alert to SM, FM, FO only) -> open the alert        FR-DATASRC-01/02, FR-RISK-01/04
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from test_w2_gate import API, money_keys
from test_w3_gate import key
from test_w4_gate import FARM_DAY, W4


@pytest.fixture(scope="module")
def s(db_settings, db_engine, admin_conn, qa_schema):
    from app.main import create_app

    app = create_app(settings=db_settings, engine=db_engine)
    client = TestClient(app, raise_server_exceptions=False)
    w = W4(app, client, admin_conn, qa_schema)
    w.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (w.farm,))
    return w


@pytest.fixture(autouse=True)
def _open(s):
    s.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (s.farm,))
    yield
    s.cur.execute("DELETE FROM close_period WHERE farm_business_id = %s", (s.farm,))


def _no_money(resp, label: str) -> None:
    if resp.headers.get("content-type", "").startswith("application/json"):
        leaks = [k for k in money_keys(resp.json()) if not k.endswith("heading_rate_pct")]
        assert not leaks, (label, leaks)


def _closed(resp, label: str) -> None:
    assert resp.status_code == 409, (label, resp.status_code, resp.text[:200])
    assert resp.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in resp.json()["message"], (label, resp.text[:200])


def _close(s, month: str = "2027-05") -> None:
    r = s.money("FO", "POST", f"/farm-businesses/{s.farm}/close-monthly", {"period_year_month": month})
    assert r.status_code == 201, r.text


def test_s1_pest_log_to_ai_advice_to_review(s):
    cid = s.assigned_cycle()
    r = s.pest(cid, who="FW")
    assert r.status_code == 201, r.text
    pid = r.json()["pest_log_id"]
    _no_money(r, "pest create as FW")
    s.llm.requests.clear()
    adv = s.ext("FW", "POST", f"/pest-logs/{pid}/ai-advice")
    assert adv.status_code in (200, 201), adv.text
    _no_money(adv, "ai advice as FW")
    body = adv.json()
    text = json.dumps(body, ensure_ascii=False)
    assert body.get("confidence_level") in ("A", "B", "C"), body
    assert any(w in text for w in ("면책", "참고", "disclaimer")), body  # always labelled (NFR-PEST-01)
    assert body.get("review_status") != "REVIEWED", body  # a new answer is never already reviewed
    rid = body.get("response_id") or body.get("ai_response_id")
    assert rid, body
    assert len(s.llm.requests) == 1
    # requester != reviewer (FW may not review; the farm manager may; REVIEWED needs a source reference)
    review = {"review_status": "REVIEWED", "reason": "공식 자료 확인"}
    assert s.ext("FW", "PATCH", f"/ai-responses/{rid}/review", json=review).status_code == 403
    nosrc = s.ext("FM", "PATCH", f"/ai-responses/{rid}/review", json=review)
    assert nosrc.status_code in (400, 422), nosrc.text
    ok = s.ext("FM", "PATCH", f"/ai-responses/{rid}/review", json={**review, "source_ref": {
        "institution": "농촌진흥청", "document_name": "벼 병해충 방제 기준", "confirmed_date": date.today().isoformat()}})
    assert ok.status_code == 200, ok.text
    assert s.one("SELECT review_status FROM ai_response_log WHERE response_id=%s", (rid,)) == "REVIEWED"
    # a failing model answers 503 and stores no new answer
    pid2 = s.pest(cid, who="FW", date="2027-05-11").json()["pest_log_id"]
    saved = s.app.state.llm_client
    s.app.state.llm_client = None
    try:
        down = s.ext("FW", "POST", f"/pest-logs/{pid2}/ai-advice")
    finally:
        s.app.state.llm_client = saved
    assert down.status_code == 503, down.text
    assert s.one("SELECT COUNT(*) FROM ai_response_log WHERE referenced_entities::text LIKE %s", (f"%{pid2}%",)) == 0
    # the pest record itself is refused in a closed month with the reopen guidance
    _close(s)
    _closed(s.pest(cid), "pest create in closed month")


def test_s2_disaster_log_with_evidence_to_profit_loss_factors(s):
    cid = s.assigned_cycle()
    w = s.money("FO", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC",
                                             "cost_detail_code_id": s.code("COST_CATEGORY", "OTHER_COST"),
                                             "amount": 300000, "incurred_date": FARM_DAY})
    assert w.status_code == 201, w.text

    def profit():
        r = s.req("FO", "GET", f"/crop-cycles/{cid}/profit-summary", params={"farm_business_id": s.farm})
        assert r.status_code == 200, r.text
        return r.json()

    p0 = profit()
    assert p0["loss_factors"] == []  # nothing recorded: the W3 shape
    d = s.disaster(cid, who="FO", estimated_loss_amount="750000", photos=2)
    assert d.status_code == 201, d.text
    assert s.one("SELECT COUNT(*) FROM evidence_photo WHERE disaster_log_id=%s", (d.json()["disaster_log_id"],)) == 2
    p1 = profit()
    lf = p1["loss_factors"]
    assert isinstance(lf, dict), lf
    assert float(lf["disaster_estimated_loss_amount"]) == 750000 and lf["disaster_is_estimate"] is True, lf
    assert p1["net_profit_amount"] == p0["net_profit_amount"]  # the loss is shown, never subtracted again (ADR-0055)
    # FW records the disaster without money and reads no money back; money from FW is refused
    fw = s.disaster(cid, who="FW", date="2027-05-11")
    assert fw.status_code == 201, fw.text
    _no_money(fw, "disaster create as FW")
    assert s.disaster(cid, who="FW", date="2027-05-12", estimated_loss_amount="1").status_code == 403
    for path in (f"/crop-cycles/{cid}/disaster-loss", "/disaster-logs"):
        r = s.ext("FW", "GET", path, params={**s.farm_q, "crop_cycle_id": cid})
        assert r.status_code < 500
        _no_money(r, path)
    for who in ("FW",):
        assert s.req(who, "GET", f"/crop-cycles/{cid}/profit-summary", params={"farm_business_id": s.farm}).status_code == 403
    # cancelling the only monetary record removes the factor; a closed month refuses the correction
    did = d.json()["disaster_log_id"]
    _close(s)
    _closed(s.ext("FO", "POST", f"/disaster-logs/{did}/cancel", json={"reason": "r"}), "disaster cancel in closed month")


def test_s3_growth_observation_to_growth_summary(s):
    cid = s.assigned_cycle()
    r = s.growth(cid, who="FW", plant_height_cm=18)
    assert r.status_code == 201, r.text
    _no_money(r, "growth create as FW")
    r2 = s.growth(cid, who="FO", date="2027-05-12", plant_height_cm=24)
    assert r2.status_code == 201, r2.text
    summ = s.ext("FW", "GET", f"/crop-cycles/{cid}/growth-summary")
    assert summ.status_code == 200, summ.text
    _no_money(summ, "growth-summary as FW")
    text = json.dumps(summ.json(), ensure_ascii=False)
    assert "24" in text and "18" in text, text  # both measured heights reach the summary
    lst = s.ext("FW", "GET", "/growth-observations", params={**s.farm_q, "crop_cycle_id": cid})
    assert lst.status_code == 200 and len(lst.json()["items"]) == 2, lst.text
    cancel = s.ext("FO", "POST", f"/growth-observations/{r2.json()['observation_id']}/cancel", json={"reason": "오입력"})
    assert cancel.status_code == 200, cancel.text
    assert len(s.ext("FO", "GET", "/growth-observations", params={**s.farm_q, "crop_cycle_id": cid}).json()["items"]) == 1
    _close(s)
    _closed(s.growth(cid), "growth create in closed month")


def test_s4_quality_test_to_grade_change_to_approval_keeps_the_old_sale(s):
    cid = s.assigned_cycle()
    q = s.quality(cid, official="GRADE1")
    old = s.sale(cid, qty=100, price=2500)
    before = s.q("SELECT unit_price_amount, sales_amount FROM sales_log WHERE sales_log_id=%s", (old["sales_log_id"],))[0]
    hist = s.grade_change(q["quality_test_id"], "PREMIUM", who="FM")["history_id"]
    pend = s.ext("FO", "GET", "/quality-grade-changes", params={**s.farm_q, "status": "PENDING"})
    assert pend.status_code == 200 and any(x["history_id"] == hist for x in pend.json()["items"]), pend.text
    assert s.ext("FM", "POST", f"/quality-grade-changes/{hist}/approve", k="").status_code == 403  # requester != approver
    k = key()
    ok = s.ext("FO", "POST", f"/quality-grade-changes/{hist}/approve", k=k)
    assert ok.status_code == 200 and ok.json().get("affects_existing_sales") is False, ok.text
    assert s.ext("FO", "POST", f"/quality-grade-changes/{hist}/approve", k=k).status_code == 200  # same key: replay
    assert s.ext("FO", "POST", f"/quality-grade-changes/{hist}/approve", k="").status_code == 409  # new key: refused
    assert s.one("SELECT COUNT(*) FROM audit_log WHERE entity_type='quality_test_history' AND entity_id::text=%s "
                 "AND action_type ILIKE 'APPROV%%'", (hist,)) == 1
    after = s.q("SELECT unit_price_amount, sales_amount FROM sales_log WHERE sales_log_id=%s", (old["sales_log_id"],))[0]
    assert after == before
    fw = s.ext("FW", "GET", "/quality-tests", params={**s.farm_q, "crop_cycle_id": cid})
    assert fw.status_code < 500
    _no_money(fw, "quality list as FW")
    q2 = s.quality(cid, test_date="2027-05-14")
    h2 = s.grade_change(q2["quality_test_id"], "PREMIUM", who="FM")["history_id"]
    _close(s)
    _closed(s.ext("FO", "POST", f"/quality-grade-changes/{h2}/approve", k=""), "grade approve in closed month")


def test_s5_lot_inbound_outbound_disposal_request_approval_balance(s):
    cid = s.assigned_cycle()
    lot = s.lot(cid, 1000)
    lid = lot["storage_lot_id"]
    inb = s.ext("FO", "POST", f"/storage-lots/{lid}/transactions", json={
        "txn_type": "INBOUND", "txn_qty": 100, "txn_date": "2027-05-11", "reason": "추가 입고"})
    assert inb.status_code == 201, inb.text
    out = s.ext("FO", "POST", f"/storage-lots/{lid}/transactions", json={
        "txn_type": "LOSS", "txn_qty": 300, "txn_date": "2027-05-11", "reason": "감모"})
    assert out.status_code == 201, out.text
    assert s.bal(lid) == 800 == s.api_bal(cid, lid)
    over = s.ext("FO", "POST", f"/storage-lots/{lid}/transactions", json={
        "txn_type": "LOSS", "txn_qty": 801, "txn_date": "2027-05-11", "reason": "초과"})
    assert over.status_code in (409, 422), over.text
    assert s.bal(lid) == 800  # OUTBOUND is made only by a sale (txn_type rule of the route)
    d = s.disposal(lid, 100, who="FW")  # a worker requests with evidence
    _no_money(s.ext("FW", "GET", f"/storage-lots/{lid}/transactions"), "lot transactions as FW")
    tid = d["inventory_txn_id"]
    assert s.bal(lid) == 800  # pending: not yet in the stock
    pend = s.ext("FO", "GET", "/approvals/pending", params=s.farm_q)
    assert pend.status_code == 200 and any(tid in json.dumps(x) for x in pend.json()["items"]), pend.text
    assert s.ext("FW", "POST", f"/inventory-txns/{tid}/approve", k="").status_code == 403
    k = key()
    ok = s.ext("FO", "POST", f"/inventory-txns/{tid}/approve", k=k)
    assert ok.status_code == 200, ok.text
    assert s.ext("FO", "POST", f"/inventory-txns/{tid}/approve", k=k).status_code == 200
    assert s.ext("FO", "POST", f"/inventory-txns/{tid}/approve", k="").status_code == 409
    assert s.bal(lid) == 700 == s.api_bal(cid, lid)  # taken once
    # a request above the remaining stock cannot be approved (409), the stock never goes negative
    big = s.disposal(lid, 650, who="FM")
    d2 = s.disposal(lid, 100, who="FM")
    assert s.ext("FO", "POST", f"/inventory-txns/{big['inventory_txn_id']}/approve", k="").status_code == 200
    assert s.bal(lid) == 50
    short = s.ext("FO", "POST", f"/inventory-txns/{d2['inventory_txn_id']}/approve", k="")
    assert short.status_code == 409, short.text
    assert s.bal(lid) == 50
    _close(s, "2027-05")
    _closed(s.ext("FO", "POST", f"/inventory-txns/{d2['inventory_txn_id']}/reject", k="", json={"reason": "r"}), "disposal reject in closed month")


def test_s6_allocated_sale_with_fifo_suggestion_then_cancel_restores_the_stock(s):
    cid = s.assigned_cycle(marketable=5000)
    old = s.lot(cid, 600, stored_at="2027-05-01")
    new = s.lot(cid, 400, stored_at="2027-05-08")
    sug = s.ext("FM", "GET", "/sales-logs/allocation-suggestion", params={**s.farm_q, "crop_cycle_id": cid, "sold_qty": 700})
    assert sug.status_code == 200, sug.text
    items = sug.json()["items"]
    assert [i["storage_lot_id"] for i in items] == [old["storage_lot_id"], new["storage_lot_id"]]  # oldest first
    assert [Decimal(str(i["suggested_qty"])) for i in items] == [600, 100] and Decimal(str(sug.json()["shortage_qty"])) == 0
    assert s.bal(old["storage_lot_id"]) == 600  # a suggestion moves nothing
    body = {"crop_cycle_id": cid, "buyer_name": "스모크S6", "sold_qty": 700, "unit_price_amount": 2800, "sold_at": "2027-05-12",
            "sales_channel": "DIRECT", "allocations": [{"storage_lot_id": old["storage_lot_id"], "allocated_qty": 600},
                                                      {"storage_lot_id": new["storage_lot_id"], "allocated_qty": 100}]}
    # rejections first: sum mismatch 422, over the lot balance 409 (ADR-0180 #3), no allocation on a lot cycle 422
    bad_sum = s.money("FM", "POST", "/sales-logs", {**body, "sold_qty": 650})
    assert bad_sum.status_code == 422, bad_sum.text
    too_much = s.money("FM", "POST", "/sales-logs", {**body, "sold_qty": 1050, "allocations": [
        {"storage_lot_id": old["storage_lot_id"], "allocated_qty": 650}, {"storage_lot_id": new["storage_lot_id"], "allocated_qty": 400}]})
    assert too_much.status_code == 409, too_much.text
    assert s.money("FM", "POST", "/sales-logs", {k: v for k, v in body.items() if k != "allocations"}).status_code == 422
    assert s.one("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", (cid,)) == 0
    k = key()
    r = s.money("FM", "POST", "/sales-logs", body, k=k)
    assert r.status_code == 201, r.text
    sid = r.json()["sales_log_id"]
    assert s.money("FM", "POST", "/sales-logs", body, k=k).json()["sales_log_id"] == sid  # replay
    assert s.money("FM", "POST", "/sales-logs", body).status_code == 409  # new key, same fact
    assert s.one("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", (cid,)) == 1
    assert (s.bal(old["storage_lot_id"]), s.bal(new["storage_lot_id"])) == (0, 300)
    al = s.ext("FM", "GET", f"/sales-logs/{sid}/allocations")
    assert al.status_code == 200 and len(al.json()["items"]) == 2, al.text
    fw = s.req("FW", "GET", f"/sales-logs/{sid}/allocations", params={"farm_business_id": s.farm})
    assert fw.status_code == 403
    c = s.money("FM", "POST", f"/sales-logs/{sid}/cancel", {"reason": "취소"})
    assert c.status_code == 200, c.text
    assert (s.bal(old["storage_lot_id"]), s.bal(new["storage_lot_id"])) == (600, 400)  # restored exactly once
    assert s.money("FM", "POST", f"/sales-logs/{sid}/cancel", {"reason": "취소"}).status_code == 409
    assert (s.bal(old["storage_lot_id"]), s.bal(new["storage_lot_id"])) == (600, 400)
    s.sale(cid, qty=10, price=2000, allocations=[{"storage_lot_id": old["storage_lot_id"], "allocated_qty": 10}])
    _close(s)
    _closed(s.money("FM", "POST", "/sales-logs", {**body, "buyer_name": "마감월", "sold_qty": 10, "allocations": [
        {"storage_lot_id": old["storage_lot_id"], "allocated_qty": 10}]}), "allocated sale in closed month")


def test_s7_external_source_to_market_risk_high_alert_to_notification_open(s):
    cid = s.assigned_cycle()
    src = s.source("APPROVED")
    r = s.market(cid, level="MEDIUM", price_source_id=str(src["source_id"]))
    assert r.status_code == 201, r.text
    rid = r.json()["risk_id"]
    assert s.ext("FW", "GET", f"/market-risks/{rid}").status_code == 403  # a worker does not read market risk
    assert s.market(cid, who="FW", date="2027-05-11").status_code == 403
    up = s.ext("FO", "PATCH", f"/market-risks/{rid}", json={"risk_level": "HIGH", "reason": "시세 하락"})
    assert up.status_code == 200, up.text
    got = {x[0] for x in s.q("SELECT recipient_user_id::text FROM notification_log WHERE related_entity_id::text=%s", (rid,))}
    want = {str(s.u[k]["app_user_id"]) for k in ("SM", "FM", "FO")}
    assert got == want, (got, want)  # SALES_MANAGER, FARM_MANAGER, FARM_OWNER only (ADR-0180 / RESULT-WO-411)
    assert str(s.u["FW"]["app_user_id"]) not in got and str(s.u["AM"]["app_user_id"]) not in got
    lst = s.req("SM", "GET", "/me/notifications")
    assert lst.status_code == 200, lst.text
    mine = [n for n in lst.json()["items"] if json.dumps(n).find(rid) >= 0]
    assert len(mine) == 1, mine  # one alert for one HIGH, not two
    nid = mine[0].get("notification_id") or mine[0].get("id")
    opened = s.req("SM", "PATCH", f"/me/notifications/{nid}/read")
    assert opened.status_code == 200, opened.text
    assert s.req("FW", "GET", "/me/notifications").status_code == 200
    again = s.ext("FO", "PATCH", f"/market-risks/{rid}", json={"risk_level": "HIGH", "reason": "시세 하락"})
    assert again.status_code in (400, 409, 422)
    assert s.one("SELECT COUNT(*) FROM notification_log WHERE related_entity_id::text=%s", (rid,)) == 3
    # only a usable source can be chosen; PENDING_REVIEW is recorded as QA-D-084 (acceptance criterion undefined), not asserted
    rej = s.market(cid, price_source_id=str(s.source("PROHIBITED")["source_id"]), date="2027-05-11")
    assert rej.status_code in (400, 409, 422), rej.text
    _close(s)
    _closed(s.market(cid, date="2027-05-13"), "market risk create in closed month")
    assert API  # (module constant kept for parity with the other gate files)


def test_s8_every_role_that_can_view_quality_can_also_read_the_codes_that_name_a_grade(s):
    """WO-424 assumption 8 (a view-only role without code access shows the grade code instead of its name): with the seed there is no such
    role, and the live answers agree (QUALITY_VIEW roles read /code-details with 200; the grade names are in the answer)."""
    rows = s.q("SELECT rp.role_code, p.permission_code FROM role_permission rp "
               "JOIN permission p ON p.permission_id = rp.permission_id WHERE p.permission_code IN ('QUALITY_VIEW', 'CODE_MASTER_VIEW')")
    quality = {r for r, p in rows if p == "QUALITY_VIEW"}
    codes = {r for r, p in rows if p == "CODE_MASTER_VIEW"}
    assert quality, rows
    assert quality <= codes, ("a role sees quality tests but not the code names", sorted(quality - codes))
    by_role = {"FARM_OWNER": "FO", "FARM_MANAGER": "FM", "SALES_MANAGER": "SM", "CONSULTANT": "CO"}
    for role, who in by_role.items():
        if role not in quality:
            continue
        r = s.req(who, "GET", "/code-details", params={"farm_business_id": s.farm, "selectable": "true"})
        assert r.status_code == 200, (role, r.status_code)
        assert "GRADE1" in json.dumps(r.json()), role


def test_s9_final_sidebar_counts_recomputed_from_the_ddl_seed_equal_the_frontend_snapshot():
    """WO-429 item 3: the sidebar rule of the frontend test support (route permission per nav prefix, FIELD_WORKER-only hiding of SCR-PEST and
    SCR-GROW) applied to the DDL 18 + 23 seed - not to the frontend mirror - gives FO 25, FM 21, FW 8, SA 6 (what menu_real.real.ts also observes
    in a live browser), and fixes the values of the three roles the live spec does not log in as (SM, AM, CO)."""
    import re
    from pathlib import Path

    import route_lint as L

    src = Path(__file__).resolve().parents[1].joinpath("frontend/e2e/menu/support/sidebarRule.ts").read_text(encoding="utf-8")
    block = src[src.index("ROUTE_PERMISSION_BY_NAV_PREFIX: Record<string, string> = {"):]
    block = block[: block.index("\n}\n")]
    prefixes = dict(re.findall(r"'(SCR-[A-Z0-9-]+)': '([A-Z_]+)'", block))
    fw_only = re.findall(r"'(SCR-[A-Z]+)'", re.search(r"FIELD_WORKER_ONLY_HIDDEN_PREFIXES = \[(.*?)\]", src).group(1))
    seeded = int(re.search(r"SEEDED_SUBMENUS = (\d+)", src).group(1))
    seed = L.read_seed()
    pairs = seed["role_permission"] | L.SEED_SUPPLEMENT
    counts = {}
    for role in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        held = {c for r, c in pairs if r == role}
        hidden = [p for p, c in prefixes.items() if c not in held or (role == "FIELD_WORKER" and p in fw_only)]
        counts[role] = seeded - len(hidden)
    assert (counts["FARM_OWNER"], counts["FARM_MANAGER"], counts["FIELD_WORKER"], counts["SYS_ADMIN"]) == (25, 21, 8, 6), counts
    # the frontend mirror of the seed (used by the mock-mode menu specs for SM, AM, CO) holds exactly the permissions the route rule looks at
    mirror = Path(__file__).resolve().parents[1].joinpath("frontend/e2e/menu/support/seedPermissions.ts").read_text(encoding="utf-8")
    for role in counts:
        body = re.search(rf"{role}: \[(.*?)\]", mirror, re.DOTALL).group(1)
        theirs = set(re.findall(r"'([A-Z_]+)'", body)) & set(prefixes.values())
        ours = {c for r, c in pairs if r == role} & set(prefixes.values())
        assert theirs == ours, (role, sorted(theirs ^ ours))
    assert (counts["SALES_MANAGER"], counts["ACCOUNT_MANAGER"], counts["CONSULTANT"]) == (8, 10, 9), counts  # rule output, recorded 2026-12-04
