"""W5 risk probes (WO-503, qa). Plain functions (not collected by pytest) shared by two files:

* ``test_w5_risk_regression.py`` runs every probe against the real code: all of them must pass.
* ``test_w5_mutation.py`` switches ONE rule off with ``monkeypatch`` (source untouched, WO-316 / WO-416 precedent) and requires the SAME probe to FAIL
  with an ``AssertionError`` - a probe that still passes with its rule switched off would be a hole in the tests.

Every number is re-derived from the request values, never from another response. Every probe makes its own cycles (``w.cycle()`` / ``w.assigned_cycle()``)
and its own close periods (deleted by the autouse fixture of the calling file), so a probe that is run twice (plain and mutated) never sees the other's rows.
Oracles: ADR-0031/0043/0056/0058/0059/0069/0070/0073/0102/0109/0148/0157/0177/0178, BMD-0017, FR-AUTH-04/19/20/21/22, FR-PROFIT-07, ADR-0055.
"""
from __future__ import annotations

import json
from datetime import date

from test_w2_gate import _login, money_keys
from test_w3_gate import key
from test_w4_gate import W4

FARM_DAY = "2027-05-10"
SETTLE0 = {"commission_amount": 0, "transport_cost_amount": 0, "other_deduction_amount": 0}


class W5(W4):
    """W4 world + DUAL (one identity holding SALES_MANAGER and ACCOUNT_MANAGER) + SA (SYS_ADMIN membership of farm A)."""

    def __init__(self, app, client, conn, schema):
        from factories.memberships import add_membership
        from factories.users import create_user

        super().__init__(app, client, conn, schema)
        dual = create_user(conn, role="SALES_MANAGER")
        add_membership(conn, dual, self.farm, "SALES_MANAGER")
        add_membership(conn, dual, self.farm, "ACCOUNT_MANAGER")
        self.u["DUAL"] = dual
        self.h["DUAL"] = _login(client, dual)
        sa = create_user(conn, role="SYS_ADMIN")
        add_membership(conn, sa, self.farm, "SYS_ADMIN")
        self.u["SA"] = sa
        self.h["SA"] = _login(client, sa)

    # -- small helpers -------------------------------------------------------------------------------------------------
    def count(self, sql: str, *params) -> int:
        return int(self.one(sql, params))

    def close_month(self, month: str) -> str:
        r = self.money("FO", "POST", f"/farm-businesses/{self.farm}/close-monthly", {"period_year_month": month})
        assert r.status_code == 201, r.text
        return str(self.one("SELECT close_period_id FROM close_period WHERE farm_business_id=%s AND is_active "
                            "AND period_year_month=%s", (self.farm, month)))

    def confirmed_sale(self, cid: str, confirmer: str = "SM", qty: int = 100, price: int = 2500, **over) -> dict:
        s = self.sale(cid, qty=qty, price=price, **over)
        r = self.money(confirmer, "POST", f"/sales-logs/{s['sales_log_id']}/confirm")
        assert r.status_code == 200, r.text
        return s


def closed(resp, label: str) -> None:
    """409 CLOSED_PERIOD with the reopen guidance (ADR-0043, FR-WORK-09)."""
    assert resp.status_code == 409, (label, resp.status_code, resp.text[:200])
    body = resp.json()
    assert body["error_code"] == "CLOSED_PERIOD" and "재오픈" in body["message"], (label, body)


def no_money(resp, label: str) -> None:
    if resp.headers.get("content-type", "").startswith("application/json"):
        leaks = [k for k in money_keys(resp.json()) if not k.endswith("heading_rate_pct")]
        assert not leaks, (label, leaks)


# ======================================================================================================== close (FR-AUTH-21)


def probe_closed_month_refuses_the_six_money_writes_and_leaves_other_months_alone(w: W5) -> None:
    """After the 2027-05 close: work log, usage, cost, sale, settlement and payment writes are all 409 + reopen guidance and change nothing; June is untouched."""
    cid = w.cycle(marketable=200000)
    fl = w.full_log("FO", cycle=cid, log_date="2027-05-05")  # a log with usages, dated in May, made before the close
    pending = w.confirmed_sale(cid, "SM", qty=10, price=1000)  # confirmed, not yet settled
    _c, _s, st = w.settled_chain(cid, qty=200, price=1000)  # a settled sale (for the payment write)
    before = {t: w.count(f"SELECT COUNT(*) FROM {t}") for t in ("work_log", "input_usage", "cost_log", "sales_log", "settlement_log", "payment_log")}
    w.close_month("2027-05")
    code = w.code("COST_CATEGORY", "OTHER_COST")
    writes = {
        "work log": w.req("FO", "POST", "/work-logs", json={"crop_cycle_id": cid, "work_code_id": str(w.work_code), "log_date": "2027-05-20"}),
        "usage": w.material("FO", fl["lid"]),
        "cost": w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": code,
                                                    "amount": 1000, "incurred_date": "2027-05-21"}),
        "sale": w.money("FM", "POST", "/sales-logs", {"crop_cycle_id": cid, "buyer_name": "마감", "sold_qty": 1, "unit_price_amount": 1,
                                                      "sold_at": "2027-05-12", "sales_channel": "DIRECT"}),
        "settlement": w.money("AM", "POST", f"/sales-logs/{pending['sales_log_id']}/settlement", SETTLE0),
        "payment": w.money("FO", "POST", f"/settlements/{st['settlement_log_id']}/payments",
                           {"paid_amount": 1000, "paid_at": "2027-05-22", "payment_method": "계좌이체"}),
    }
    for label, resp in writes.items():
        closed(resp, label)
    after = {t: w.count(f"SELECT COUNT(*) FROM {t}") for t in before}
    assert after == before, (before, after)  # nothing was written by the refused calls
    # June is another month: not locked at all
    assert w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": code,
                                                "amount": 1000, "incurred_date": "2027-06-10"}).status_code == 201
    assert w.sale(cid, qty=1, price=1, sold_at="2027-06-05")["sales_log_id"]
    assert w.req("FO", "POST", "/work-logs", json={"crop_cycle_id": cid, "work_code_id": str(w.work_code), "log_date": "2027-06-05"}).status_code == 201


def probe_closed_month_refuses_every_extended_record_and_spares_other_months(w: W5) -> None:
    """Growth, pest, disaster, quality, storage and market-risk creates dated in a closed month are 409; the same creates in June pass (ADR-0178 section 1)."""
    cid = w.assigned_cycle()
    w.close_month("2027-05")
    closed(w.growth(cid, date="2027-05-12"), "growth")
    closed(w.pest(cid, date="2027-05-12"), "pest")
    closed(w.disaster(cid, date="2027-05-12"), "disaster")
    closed(w.market(cid, date="2027-05-12"), "market risk")
    closed(w.ext("FO", "POST", "/storage-lots", json={"crop_cycle_id": cid, "lot_code": "L-" + key()[-8:], "initial_qty": 10,
                                                      "unit": "kg", "stored_at": "2027-05-12"}), "storage lot")
    h = w.rf.insert("harvest_log", crop_cycle_id=cid, harvest_date="2027-05-12", raw_harvest_qty=100, marketable_qty=90, moisture_percent=15)
    closed(w.ext("FO", "POST", "/quality-tests", json={"harvest_log_id": str(h["harvest_log_id"]), "crop_cycle_id": cid,
                                                       "test_date": "2027-05-12", "moisture_percent": 15.0}), "quality")
    assert w.growth(cid, date="2027-06-12").status_code == 201
    assert w.pest(cid, date="2027-06-12").status_code == 201
    assert w.market(cid, date="2027-06-12").status_code == 201


def probe_a_closed_season_locks_that_cycle_only(w: W5) -> None:
    locked, free = w.cycle(), w.cycle()
    w.rf.insert("close_period", farm_business_id=w.farm, close_type="SEASON_CLOSE", crop_cycle_id=locked, is_active=True)
    code = w.code("COST_CATEGORY", "OTHER_COST")
    body = {"cost_category": "ETC", "cost_detail_code_id": code, "amount": 1000, "incurred_date": "2027-07-01"}
    closed(w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": locked, **body}), "cost in a closed season")
    closed(w.money("FM", "POST", "/sales-logs", {"crop_cycle_id": locked, "buyer_name": "시즌", "sold_qty": 1, "unit_price_amount": 1,
                                                 "sold_at": "2027-07-01", "sales_channel": "DIRECT"}), "sale in a closed season")
    assert w.money("FO", "POST", "/cost-logs", {"crop_cycle_id": free, **body}).status_code == 201


def probe_a_reopened_month_accepts_writes_again_and_a_request_is_not_enough(w: W5) -> None:
    cid = w.cycle()
    cp = w.close_month("2027-05")
    code = w.code("COST_CATEGORY", "OTHER_COST")
    body = {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": code, "amount": 1000, "incurred_date": "2027-05-11"}
    closed(w.money("FO", "POST", "/cost-logs", body), "before the request")
    assert w.money("FM", "POST", f"/close-periods/{cp}/reopen-requests", {"reason": "정정 필요"}).status_code == 201
    closed(w.money("FO", "POST", "/cost-logs", body), "request only (no approval yet)")
    assert w.money("FO", "POST", f"/close-periods/{cp}/reopen", {"reason": "승인"}).status_code == 200
    assert w.money("FO", "POST", "/cost-logs", body).status_code == 201


def probe_the_closed_answer_is_stored_and_a_new_key_passes_after_the_reopen(w: W5) -> None:
    """ADR-0157: a 409 CLOSED_PERIOD is stored (same key = same answer); the retry after the reopen needs a NEW key."""
    cid = w.cycle()
    cp = w.close_month("2027-05")
    code = w.code("COST_CATEGORY", "OTHER_COST")
    body = {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": code, "amount": 1000, "incurred_date": "2027-05-11"}
    k = key()
    closed(w.money("FO", "POST", "/cost-logs", body, k=k), "first")
    assert w.money("FM", "POST", f"/close-periods/{cp}/reopen-requests", {"reason": "정정"}).status_code == 201
    assert w.money("FO", "POST", f"/close-periods/{cp}/reopen", {"reason": "승인"}).status_code == 200
    closed(w.money("FO", "POST", "/cost-logs", body, k=k), "same key replays the stored closed answer")
    assert w.count("SELECT COUNT(*) FROM cost_log WHERE crop_cycle_id=%s", cid) == 0
    assert w.money("FO", "POST", "/cost-logs", body).status_code == 201
    assert w.count("SELECT COUNT(*) FROM cost_log WHERE crop_cycle_id=%s", cid) == 1


# ====================================================================================================== separated approval


def probe_nobody_confirms_and_settles_the_same_sale_even_for_one_won(w: W5) -> None:
    """BMD-0017 / FR-AUTH-19: no threshold, no role pair is an exception: FO+FO, a SALES_MANAGER+ACCOUNT_MANAGER holder, then a second identity passes."""
    cid = w.cycle()
    s1 = w.confirmed_sale(cid, "FO", qty=1, price=1)
    assert w.money("FO", "POST", f"/sales-logs/{s1['sales_log_id']}/settlement", SETTLE0).status_code == 403
    s2 = w.confirmed_sale(cid, "DUAL", qty=1, price=1)
    assert w.money("DUAL", "POST", f"/sales-logs/{s2['sales_log_id']}/settlement", SETTLE0).status_code == 403  # holds both roles: still one identity
    assert w.count("SELECT COUNT(*) FROM settlement_log WHERE sales_log_id IN (%s, %s)", s1["sales_log_id"], s2["sales_log_id"]) == 0
    s3 = w.confirmed_sale(cid, "SM", qty=1, price=1)
    assert w.money("DUAL", "POST", f"/sales-logs/{s3['sales_log_id']}/settlement", SETTLE0).status_code == 201  # the other half is fine for him
    assert w.money("AM", "POST", f"/sales-logs/{s1['sales_log_id']}/settlement", SETTLE0).status_code == 201


def probe_a_requester_cannot_approve_his_own_disposal_or_grade_change(w: W5) -> None:
    """ADR-0056 / BMD-0017: the owner who asked cannot approve; the request stays PENDING and nothing moves."""
    cid = w.assigned_cycle()
    lot = w.lot(cid, 500)
    lid = lot["storage_lot_id"]
    d = w.disposal(lid, 50, who="FO")
    tid = d["inventory_txn_id"]
    assert w.ext("FO", "POST", f"/inventory-txns/{tid}/approve", k="").status_code == 403
    assert w.one("SELECT approval_status FROM inventory_txn WHERE inventory_txn_id=%s", (tid,)) == "PENDING"
    assert w.bal(lid) == 500
    ok = w.ext("FM", "POST", f"/inventory-txns/{tid}/approve", k="")  # a second identity (FARM_MANAGER holds STORAGE_APPROVE, seed DDL 18) may
    assert ok.status_code == 200, ok.text
    assert w.bal(lid) == 450  # taken exactly once
    q = w.quality(cid, test_date="2027-05-11")
    hist = w.grade_change(q["quality_test_id"], "PREMIUM", who="FO")["history_id"]
    assert w.ext("FO", "POST", f"/quality-grade-changes/{hist}/approve", k="").status_code == 403
    assert w.one("SELECT approval_status FROM quality_test_history WHERE history_id=%s", (hist,)) == "PENDING"


def probe_a_reopen_needs_a_second_identity_and_a_sysadmin_approval_needs_a_reason(w: W5) -> None:
    """ADR-0102/0109: FO asks, FO cannot approve; SA without a reason is refused and the month stays closed; SA with a reason reopens and audits an extra event."""
    cp = w.close_month("2027-05")
    assert w.money("FO", "POST", f"/close-periods/{cp}/reopen-requests", {"reason": "정정 필요"}).status_code == 201
    assert w.money("FO", "POST", f"/close-periods/{cp}/reopen", {"reason": "본인 승인"}).status_code == 403
    assert w.one("SELECT is_active FROM close_period WHERE close_period_id=%s", (cp,)) is True
    for body in ({}, {"reason": ""}, {"reason": "   "}):
        r = w.money("SA", "POST", f"/close-periods/{cp}/reopen", body)
        assert r.status_code in (400, 422), (body, r.status_code)
    assert w.one("SELECT is_active FROM close_period WHERE close_period_id=%s", (cp,)) is True
    ok = w.money("SA", "POST", f"/close-periods/{cp}/reopen", {"reason": "대표자 단독 계정 승인"})
    assert ok.status_code == 200, ok.text
    assert w.one("SELECT is_active FROM close_period WHERE close_period_id=%s", (cp,)) is False
    assert w.count("SELECT COUNT(*) FROM audit_log WHERE entity_type='CLOSE_PERIOD_REOPEN_BY_SYS_ADMIN' AND entity_id::text=%s", cp) == 1


def probe_cancelling_a_confirmed_sale_is_the_owners_alone(w: W5) -> None:
    cid = w.cycle()
    s = w.confirmed_sale(cid, "SM", qty=10, price=100)
    sid = s["sales_log_id"]
    for who in ("SM", "FM", "AM", "FW", "CO"):
        assert w.money(who, "POST", f"/sales-logs/{sid}/cancel", {"reason": "r"}).status_code == 403, who
    assert w.one("SELECT approval_status FROM sales_log WHERE sales_log_id=%s", (sid,)) == "CONFIRMED"
    assert w.money("FO", "POST", f"/sales-logs/{sid}/cancel", {"reason": "오류 정정"}).status_code == 200


# =============================================================================================================== idempotency


def probe_a_replayed_key_returns_the_first_answer_and_creates_nothing_more(w: W5) -> None:
    cid = w.cycle()
    body = {"crop_cycle_id": cid, "buyer_name": "멱등", "sold_qty": 30, "unit_price_amount": 1000, "sold_at": FARM_DAY, "sales_channel": "DIRECT"}
    k = key()
    first = w.money("FM", "POST", "/sales-logs", body, k=k)
    assert first.status_code == 201, first.text
    sid = first.json()["sales_log_id"]
    audits = w.count("SELECT COUNT(*) FROM audit_log WHERE entity_id::text=%s", sid)
    again = w.money("FM", "POST", "/sales-logs", body, k=k)
    assert again.status_code == 201 and again.json() == first.json(), again.text
    assert w.count("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", cid) == 1
    assert w.count("SELECT COUNT(*) FROM audit_log WHERE entity_id::text=%s", sid) == audits
    # a NEW key for the same fact is refused by the business rule (a 409), never a second row
    assert w.money("FM", "POST", "/sales-logs", body).status_code == 409
    assert w.count("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", cid) == 1


def probe_the_same_key_with_another_body_is_a_conflict(w: W5) -> None:
    cid = w.cycle()
    body = {"crop_cycle_id": cid, "buyer_name": "충돌", "sold_qty": 30, "unit_price_amount": 1000, "sold_at": FARM_DAY, "sales_channel": "DIRECT"}
    k = key()
    assert w.money("FM", "POST", "/sales-logs", body, k=k).status_code == 201
    other = w.money("FM", "POST", "/sales-logs", {**body, "sold_qty": 31}, k=k)
    assert other.status_code == 409 and other.json()["error_code"] == "IDEMPOTENCY_CONFLICT", other.text
    assert w.count("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", cid) == 1
    assert float(w.one("SELECT SUM(sold_qty) FROM sales_log WHERE crop_cycle_id=%s", (cid,))) == 30


def probe_a_refused_request_is_not_stored_so_the_corrected_one_reuses_the_key(w: W5) -> None:
    cid = w.cycle()
    bad = {"crop_cycle_id": cid, "buyer_name": "수정", "sold_qty": 0, "unit_price_amount": 1000, "sold_at": FARM_DAY, "sales_channel": "DIRECT"}
    k = key()
    r = w.money("FM", "POST", "/sales-logs", bad, k=k)
    assert r.status_code in (400, 422), r.text
    assert w.count("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", cid) == 0
    ok = w.money("FM", "POST", "/sales-logs", {**bad, "sold_qty": 5}, k=k)
    assert ok.status_code == 201, ok.text
    assert w.count("SELECT COUNT(*) FROM sales_log WHERE crop_cycle_id=%s", cid) == 1


def probe_a_new_key_retry_never_double_processes_a_lot_sale_confirmation_or_settlement(w: W5) -> None:
    """Allocated (lot) sale x idempotency: confirm and settle twice with new keys: 409, one settlement, stock moved once, audit once."""
    cid = w.assigned_cycle(marketable=5000)
    lot = w.lot(cid, 600)
    lid = lot["storage_lot_id"]
    s = w.sale(cid, who="FM", qty=200, price=1000, allocations=[{"storage_lot_id": lid, "allocated_qty": 200}])
    sid = s["sales_log_id"]
    assert w.bal(lid) == 400
    assert w.money("SM", "POST", f"/sales-logs/{sid}/confirm").status_code == 200
    assert w.money("SM", "POST", f"/sales-logs/{sid}/confirm").status_code == 409
    assert w.money("AM", "POST", f"/sales-logs/{sid}/settlement", SETTLE0).status_code == 201
    assert w.money("AM", "POST", f"/sales-logs/{sid}/settlement", SETTLE0).status_code == 409
    assert w.count("SELECT COUNT(*) FROM settlement_log WHERE sales_log_id=%s", sid) == 1
    assert w.bal(lid) == 400 == w.api_bal(cid, lid)
    assert w.count("SELECT COUNT(*) FROM audit_log WHERE entity_id::text=%s AND action_type ILIKE 'CONFIRM%%'", sid) <= 1


def probe_the_retention_sweep_removes_only_expired_keys(w: W5) -> None:
    """ADR-0157: records live 48 hours; the worker job deletes rows with expires_at < now and nothing younger."""
    from datetime import UTC, datetime, timedelta

    from app.core import idempotency as idem

    now = datetime.now(UTC)
    engine = w.app.state.engine
    assert engine is not None
    store = idem.IdempotencyStore(engine)
    uid = w.u["FO"]["app_user_id"]
    old, fresh = "sweep-old-" + key()[-12:], "sweep-new-" + key()[-12:]
    store.begin(uid, old, "POST", "/qa/sweep", "h", now - timedelta(hours=49))   # expired 1 h ago
    store.begin(uid, fresh, "POST", "/qa/sweep", "h", now - timedelta(hours=47))  # still 1 h to live
    assert w.count("SELECT COUNT(*) FROM idempotency_key WHERE key_value IN (%s, %s)", old, fresh) == 2
    with engine.begin() as conn:
        removed = idem.sweep(conn, now)
    assert removed >= 1
    assert w.count("SELECT COUNT(*) FROM idempotency_key WHERE key_value=%s", old) == 0
    assert w.count("SELECT COUNT(*) FROM idempotency_key WHERE key_value=%s", fresh) == 1


# ================================================================================================================== offline


def _sync_item(w: W5, tag: str, day: str, **over) -> dict:
    item = {"client_temp_id": f"w5-{tag}", "crop_cycle_id": w.cid1, "work_code_id": str(w.work_code), "log_date": day,
            "materials": [{"client_temp_id": f"w5m-{tag}", "material_type": "FERTILIZER", "material_name": "복합비료", "quantity": 4,
                           "unit": "kg", "unit_price_type": "ACTUAL"}],
            "labor": [{"client_temp_id": f"w5l-{tag}", "labor_type": "HIRED", "paid_yn": True, "work_days": 1, "pay_basis": "DAY"}],
            "equipment": [{"client_temp_id": f"w5e-{tag}", "equipment_code_id": w.tractor, "ownership_type": "OWNED", "usage_hours": 2}]}
    item.update(over)
    return item


def probe_an_offline_batch_sent_twice_creates_one_set_of_rows(w: W5) -> None:
    tag = key()[-10:]
    item = _sync_item(w, tag, w.day())
    r1 = w.req("FW", "POST", "/work-logs/sync", json={"items": [item]})
    assert r1.status_code == 200 and r1.json()["results"][0]["status"] == "SYNCED", r1.text
    lid = r1.json()["results"][0]["work_log_id"]
    tables = ("input_usage", "labor_usage", "equipment_usage")
    snap = {t: w.count(f"SELECT COUNT(*) FROM {t} WHERE work_log_id=%s::uuid", lid) for t in tables}
    assert snap == {t: 1 for t in tables}, snap
    costs = w.count("SELECT COUNT(*) FROM cost_log WHERE source_id::text IN (SELECT input_usage_id::text FROM input_usage WHERE work_log_id=%s::uuid)", lid)
    r2 = w.req("FW", "POST", "/work-logs/sync", json={"items": [item]})  # the recovery re-sends the whole batch
    assert r2.status_code == 200 and r2.json()["results"][0]["status"] == "DUPLICATE", r2.text
    assert w.count("SELECT COUNT(*) FROM work_log WHERE client_temp_id=%s", f"w5-{tag}") == 1
    assert {t: w.count(f"SELECT COUNT(*) FROM {t} WHERE work_log_id=%s::uuid", lid) for t in tables} == snap
    assert w.count("SELECT COUNT(*) FROM cost_log WHERE source_id::text IN (SELECT input_usage_id::text FROM input_usage WHERE work_log_id=%s::uuid)", lid) == costs


def probe_an_offline_item_that_contradicts_the_server_is_kept_for_review_not_overwritten(w: W5) -> None:
    """ADR-0018/0148: no last-write-wins: the server value stays, the local one is kept in sync_conflict_data and the item is flagged for a manager."""
    tag = key()[-10:]
    day = w.day()
    item = {"client_temp_id": f"w5c-{tag}", "crop_cycle_id": w.cid1, "work_code_id": str(w.work_code), "log_date": day, "details": "서버 값"}
    assert w.req("FW", "POST", "/work-logs/sync", json={"items": [item]}).json()["results"][0]["status"] == "SYNCED"
    res = w.req("FW", "POST", "/work-logs/sync", json={"items": [{**item, "details": "로컬 값"}]}).json()["results"][0]
    assert res["status"] == "CONFLICT" and res["sync_status"] == "SYNC_FAILED", res
    row = w.q("SELECT details, sync_status, sync_conflict_data::text FROM work_log WHERE client_temp_id=%s", (f"w5c-{tag}",))
    assert len(row) == 1 and row[0][0] == "서버 값" and row[0][1] == "SYNC_FAILED", row
    assert row[0][2] is not None and json.loads(row[0][2])["details"] == {"local": "로컬 값", "server": "서버 값"}, row


def probe_an_offline_item_dated_in_a_month_closed_meanwhile_is_reported_and_not_created(w: W5) -> None:
    """Offline x closed month: the queued item comes back as a per-item CLOSED_PERIOD error with the reopen guidance; no row, no usage, no cost."""
    w.close_month("2027-05")
    tag = key()[-10:]
    before = {t: w.count(f"SELECT COUNT(*) FROM {t}") for t in ("work_log", "input_usage", "labor_usage", "equipment_usage", "cost_log")}
    r = w.req("FW", "POST", "/work-logs/sync", json={"items": [_sync_item(w, tag, "2027-05-07")]})
    assert r.status_code == 200, r.text
    res = r.json()["results"][0]
    assert res["status"] == "ERROR" and res["error"]["error_code"] == "CLOSED_PERIOD" and "재오픈" in res["error"]["message"], res
    assert {t: w.count(f"SELECT COUNT(*) FROM {t}") for t in before} == before
    # the other month of the same batch is processed normally (an item's error never blocks its neighbours)
    ok = w.req("FW", "POST", "/work-logs/sync", json={"items": [_sync_item(w, tag + "a", "2027-05-07"), _sync_item(w, tag + "b", "2027-06-07")]})
    st = [x["status"] for x in ok.json()["results"]]
    assert st == ["ERROR", "SYNCED"], ok.text


# ================================================================================================================ permission


def probe_another_farm_and_no_token_are_refused_on_the_smoke_routes(w: W5) -> None:
    cid = w.cycle()
    s = w.sale(cid, qty=5, price=100)
    f = str(w.farm)
    routes = [
        ("GET", f"/crop-cycles/{cid}/profit-summary", {"farm_business_id": f}),
        ("GET", "/sales-logs", {"farm_business_id": f, "crop_cycle_id": cid}),
        ("GET", f"/sales-logs/{s['sales_log_id']}/allocations", {"farm_business_id": f}),
        ("GET", "/cost-logs", {"farm_business_id": f, "crop_cycle_id": cid}),
        ("GET", f"/farm-businesses/{f}/close-status", {"month": "2027-05"}),
        ("GET", f"/farm-businesses/{f}/settlements", None),
        ("GET", "/storage-lots", {"farm_business_id": f}),
        ("GET", "/quality-tests", {"farm_business_id": f}),
        ("GET", "/market-risks", {"farm_business_id": f}),
        ("GET", "/approvals/pending", {"farm_business_id": f}),
    ]
    for method, path, params in routes:
        other = w.client.request(method, "/api/v1" + path, headers=w.h["FOB"], params=params)
        assert other.status_code == 403, (path, other.status_code, other.text[:160])
        assert str(s["sales_log_id"]) not in other.text, path
        anon = w.client.request(method, "/api/v1" + path, params=params)
        assert anon.status_code == 401, (path, anon.status_code)
    # a write into another farm's cycle is refused and writes nothing
    n = w.count("SELECT COUNT(*) FROM cost_log WHERE crop_cycle_id=%s", cid)
    code = w.code("COST_CATEGORY", "OTHER_COST")
    r = w.money("FOB", "POST", "/cost-logs", {"crop_cycle_id": cid, "cost_category": "ETC", "cost_detail_code_id": code, "amount": 1,
                                              "incurred_date": FARM_DAY}, farm=w.farm_b)
    assert r.status_code in (403, 404) and w.count("SELECT COUNT(*) FROM cost_log WHERE crop_cycle_id=%s", cid) == n, r.text


def probe_a_field_worker_response_body_carries_no_money_key(w: W5) -> None:
    """FR-AUTH-04 / NFR-20: FO prices the usages, FW reads the same log: the body (not the screen) holds no money key."""
    fl = w.full_log("FO", cycle=w.cid1, log_date=w.day())
    lid = fl["lid"]
    seen = 0
    for path, params in ((f"/work-logs/{lid}", None), (f"/work-logs/{lid}/materials", None), (f"/work-logs/{lid}/labor", None),
                         (f"/work-logs/{lid}/equipment", None), ("/work-logs", {"crop_cycle_id": w.cid1})):
        r = w.req("FW", "GET", path, params=params)
        assert r.status_code < 500, (path, r.status_code)
        no_money(r, path)
        seen += r.status_code == 200
    assert seen >= 1
    created = w.material("FW", lid, material_name="현장 추가")
    assert created.status_code == 201, created.text
    no_money(created, "FW usage create")
    cost_fw = w.req("FW", "GET", "/cost-logs", params={"farm_business_id": str(w.farm), "crop_cycle_id": w.cid1})
    assert cost_fw.status_code == 403  # no cost view at all
    no_money(cost_fw, "FW cost list")


# =================================================================================================================== profit


def probe_a_partly_settled_cycle_is_never_shown_as_fully_confirmed(w: W5) -> None:
    """FR-PROFIT-07: two sales, one settled -> PARTIALLY_CONFIRMED (예상손익(부분확정)); both settled -> CONFIRMED."""
    cid = w.cycle()
    a = w.confirmed_sale(cid, "SM", qty=100, price=1000)
    b = w.confirmed_sale(cid, "SM", qty=100, price=1000)
    assert w.money("AM", "POST", f"/sales-logs/{a['sales_log_id']}/settlement", SETTLE0).status_code == 201

    def profit() -> dict:
        r = w.req("FO", "GET", f"/crop-cycles/{cid}/profit-summary", params={"farm_business_id": str(w.farm)})
        assert r.status_code == 200, r.text
        return r.json()

    p = profit()
    assert p["confirmation_status"] == "PARTIALLY_CONFIRMED", p["confirmation_status"]
    assert "부분" in json.dumps(p, ensure_ascii=False)
    assert w.money("AM", "POST", f"/sales-logs/{b['sales_log_id']}/settlement", SETTLE0).status_code == 201
    assert profit()["confirmation_status"] == "CONFIRMED"


def probe_a_cancelled_sale_leaves_every_profit_figure(w: W5) -> None:
    """ADR-0057: cancelled rows drop out of every aggregate: total sales = the live sale alone (hand derived)."""
    cid = w.cycle()
    live = w.sale(cid, qty=100, price=1000)
    gone = w.sale(cid, qty=300, price=1000)
    assert w.money("FM", "POST", f"/sales-logs/{gone['sales_log_id']}/cancel", {"reason": "오입력"}).status_code == 200
    r = w.req("FO", "GET", f"/crop-cycles/{cid}/profit-summary", params={"farm_business_id": str(w.farm)})
    assert r.status_code == 200, r.text
    assert float(r.json()["total_sales_amount"]) == 100 * 1000, r.json()
    assert live["sales_log_id"]
    assert date.today().year >= 2026
