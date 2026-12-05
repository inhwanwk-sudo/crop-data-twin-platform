"""W2 backend gate (WO-216): independent regressions of the W2 security / integrity rules, run against the real app and a
throwaway ``test_<hex>`` schema (PD-21; farm_db ``public`` is never read or written). No test here claims a TC-ID
(supporting evidence only, like ``test_w1_gate.py``).

Covered (each cites its source):
* FIELD_WORKER never receives money fields, judged on the RESPONSE BODY of every W2 route (FR-AUTH-04, ADR-0041, NFR-20)
* work-log cancel is one unit of work: usage, cost rows, stock, plan (ADR-0054, ADR-0045, FR-COST-02) - failure injection
* one ``cost_log`` row per usage (ADR-0110 section 3): no double counting
* closed month / season: every W2 write is 409 CLOSED_PERIOD with the reopen guidance (ADR-0043, FR-WORK-09)
* offline sync is idempotent under parallel retries (ADR-0018, FR-WORK-04)
* IDOR: no existence oracle, FIELD_WORKER limited to assigned cycles (ADR-0031, ADR-0041, ADR-0168)
* photo upload rules and file delivery (FR-WORK-10, ADR-0084)
* push subscription secrets are never returned, logged or audited (ADR-0086), ``/me`` routes touch the caller's rows only
* work-log correction trail and plan reassignment independence (ADR-0045, ADR-0051)

A test marked ``xfail(strict=True)`` would reproduce an open defect of ``docs/orchestration/DEFECTS.md``; it must be removed the
moment the defect is fixed (recorded reason, ADR-0155). QA-D-041 was closed by WO-209b/ADR-0176 and QA-D-053 (photo upload idempotency) by WO-230/ADR-0177 #1 (marker removed by WO-232, XPASS confirmed); no marker is open.
"""
from __future__ import annotations

import io
import json
import re
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from fastapi.testclient import TestClient

API = "/api/v1"
MONEY_KEY = re.compile(r"(price|cost|revenue|paid|profit|amount|daily_rate|unit_rate|rate_pct)", re.IGNORECASE)
NOT_MONEY = re.compile(r"(_ids?|^cost_log_ids)$")  # identifiers of cost rows are not money
# names that match MONEY_KEY but carry no money value: a type/flag/basis, or a plan KPI percentage
SAFE_KEYS = frozenset({"unit_price_type", "paid_yn", "completion_rate_pct", "delay_rate_pct", "on_time_rate_pct",
                       "pay_basis", "rate_basis", "unit_rate_basis"})


def tc(*tc_ids: str):
    """``@tc("TC-FR-X-01-01-IT")``: the case id is a test parameter (so it is part of the JUnit name) and a trace marker.
    Only the two cases the implementers left without an own test are claimed here (see the tests below)."""

    def deco(fn):
        frs = sorted({m.group(1) for t in tc_ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def _login(client, user: dict) -> dict[str, str]:
    from app.modules.auth.ratelimit import SlidingWindowLimiter

    client.app.state.auth_rate_limiter = SlidingWindowLimiter()  # the per-IP login window is not under test
    r = client.post(f"{API}/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def money_keys(node, path: str = "") -> list[str]:
    """Every key (any depth) whose NAME looks like a money field, e.g. ``labor[x].unit_rate_amount`` too."""
    found: list[str] = []
    if isinstance(node, dict):
        for k, v in node.items():
            here = f"{path}.{k}" if path else str(k)
            if MONEY_KEY.search(str(k)) and not NOT_MONEY.search(str(k)) and str(k) not in SAFE_KEYS:
                found.append(here)
            found += money_keys(v, here)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            found += money_keys(v, f"{path}[{i}]")
    return found


class W2:
    """Farm A (FO, FM, FW assigned to cycle 1, FW2 assigned to cycle 2, CO) and farm B (its owner)."""

    def __init__(self, app, client, conn, schema):
        from factories.db_rows import RowFactory
        from factories.memberships import (
            add_membership,
            assign_field,
            create_field_with_cycle,
        )
        from factories.users import create_user

        self.app, self.client, self.conn, self.schema = app, client, conn, schema
        rf = self.rf = RowFactory(conn, schema)
        owner = create_user(conn, role="FARM_OWNER")
        self.farm = rf.insert("farm_business", representative_user_id=owner["user_id"])["farm_business_id"]
        self.u = {"FO": owner}
        add_membership(conn, owner, self.farm, "FARM_OWNER")
        for short, role in (("FM", "FARM_MANAGER"), ("FW", "FIELD_WORKER"), ("FW2", "FIELD_WORKER"),
                            ("CO", "CONSULTANT")):
            self.u[short] = create_user(conn, role=role)
            add_membership(conn, self.u[short], self.farm, role)
        owner_b = create_user(conn, role="FARM_OWNER")
        self.farm_b = rf.insert("farm_business", representative_user_id=owner_b["user_id"])["farm_business_id"]
        add_membership(conn, owner_b, self.farm_b, "FARM_OWNER")
        self.u["FOB"] = owner_b
        self.h = {k: _login(client, v) for k, v in self.u.items()}
        _f1, self.c1 = create_field_with_cycle(rf, self.farm)
        _f2, self.c2 = create_field_with_cycle(rf, self.farm)
        _fb, self.cb = create_field_with_cycle(rf, self.farm_b)
        for cyc in (self.c1, self.c2, self.cb):
            conn.cursor().execute("UPDATE crop_cycle SET status='IN_PROGRESS' WHERE crop_cycle_id=%s", (cyc["crop_cycle_id"],))
        assign_field(conn, self.u["FW"], self.c1["crop_cycle_id"])
        assign_field(conn, self.u["FW2"], self.c2["crop_cycle_id"])
        self.cid1, self.cid2, self.cidb = (c["crop_cycle_id"] for c in (self.c1, self.c2, self.cb))
        self.work_code = rf.insert("work_code")["work_code_id"]
        cur = conn.cursor()
        cur.execute(
            """SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id=cd.category_id
                WHERE cc.category_group='EQUIPMENT_TYPE' AND cd.detail_code='TRACTOR'"""
        )
        self.tractor = str(cur.fetchone()[0])
        cur.close()
        self.n = 0

    # -- helpers ------------------------------------------------------------------------------------------------
    def q(self, sql: str, params: tuple = ()) -> list[tuple]:
        cur = self.conn.cursor()
        cur.execute(sql, params)
        out = cur.fetchall() if cur.description else []
        cur.close()
        return out

    def one(self, sql: str, params: tuple = ()):
        return self.q(sql, params)[0][0]

    def day(self) -> str:
        """A fresh work date in 2027 (never closed by another test: closing tests use their own months)."""
        self.n += 1
        return date(2027, 5, 1 + (self.n % 27)).isoformat()

    def req(self, who: str, method: str, path: str, **kw):
        return self.client.request(method, API + path, headers=self.h[who], **kw)

    def log(self, who: str = "FO", cycle: str | None = None, log_date: str | None = None, **body) -> dict:
        b = {"crop_cycle_id": cycle or self.cid1, "work_code_id": str(self.work_code),
             "log_date": log_date or self.day(), **body}
        r = self.req(who, "POST", "/work-logs", json=b)
        assert r.status_code == 201, r.text
        return r.json()

    @staticmethod
    def _no_money_for_worker(who: str, body: dict) -> dict:
        """ADR-0176 item 2: a FIELD_WORKER is refused (403) when the body carries a price or rate, so the worker's
        helpers never send one (the 403 itself is asserted in ``test_field_worker_sending_money_is_refused``)."""
        if who.startswith("FW"):
            return {k: v for k, v in body.items() if k not in ("unit_price_amount", "unit_rate_amount")}
        return body

    def material(self, who: str, log_id: str, **over):
        b = {"material_type": "FERTILIZER", "material_name": "요소비료", "quantity": 10, "unit": "kg",
             "unit_price_type": "ACTUAL", "unit_price_amount": 1500, **over}
        return self.req(who, "POST", f"/work-logs/{log_id}/materials", json=self._no_money_for_worker(who, b))

    def labor(self, who: str, log_id: str, **over):
        b = {"labor_type": "HIRED", "paid_yn": True, "work_days": 2, "pay_basis": "DAY", "unit_rate_amount": 100000,
             **over}
        return self.req(who, "POST", f"/work-logs/{log_id}/labor", json=self._no_money_for_worker(who, b))

    def equipment(self, who: str, log_id: str, **over):
        b = {"equipment_code_id": self.tractor, "ownership_type": "RENTED", "usage_hours": 3, "rate_basis": "HOUR",
             "unit_rate_amount": 30000, **over}
        return self.req(who, "POST", f"/work-logs/{log_id}/equipment", json=self._no_money_for_worker(who, b))

    def full_log(self, who: str = "FO", **kw) -> dict:
        """A log with one usage of each kind; returns ids."""
        lg = self.log(who, **kw)
        lid = lg["work_log_id"]
        m, lb, eq = self.material("FO", lid), self.labor("FO", lid), self.equipment("FO", lid)
        assert (m.status_code, lb.status_code, eq.status_code) == (201, 201, 201), (m.text, lb.text, eq.text)
        return {"log": lg, "lid": lid, "mat": m.json()["input_usage_id"], "lab": lb.json()["labor_usage_id"],
                "eq": eq.json()["equipment_usage_id"]}


@pytest.fixture(scope="module")
def w2(db_settings, db_engine, admin_conn, qa_schema):
    from app.main import create_app

    app = create_app(settings=db_settings, engine=db_engine)
    client = TestClient(app, raise_server_exceptions=False)
    return W2(app, client, admin_conn, qa_schema)


# ============================================================================== FIELD_WORKER money exposure


def _fw_sync_item(w: W2, tag: str, **over) -> dict:
    item = {"client_temp_id": f"it-{tag}", "crop_cycle_id": w.cid1, "work_code_id": str(w.work_code),
            "log_date": w.day(), "materials": [{"client_temp_id": f"m-{tag}", "material_type": "FERTILIZER",
                                                "material_name": "복합비료", "quantity": 4, "unit": "kg",
                                                "unit_price_type": "ACTUAL"}],
            "labor": [{"client_temp_id": f"l-{tag}", "labor_type": "HIRED", "paid_yn": True, "work_days": 1,
                       "pay_basis": "DAY"}],
            "equipment": [{"client_temp_id": f"e-{tag}", "equipment_code_id": w.tractor, "ownership_type": "OWNED",
                           "usage_hours": 2}]}
    item.update(over)
    return item


def test_field_worker_receives_no_money_key_in_any_w2_response(w2):
    """FR-AUTH-04 / ADR-0041: judged on the response body of every W2 route a FIELD_WORKER can reach (the unrendered
    payload, not the UI). A standard day rate exists, a manager corrects a unit price: the worker must see neither."""
    w = w2
    import datetime as dt

    w.rf.insert("labor_rate_standard", farm_business_id=w.farm, labor_type="HIRED", standard_daily_rate=120000,
                effective_start_date=dt.date(2020, 1, 1))
    bodies: dict[str, object] = {}

    def rec(label: str, resp, ok=(200, 201)):
        assert resp.status_code in ok, (label, resp.status_code, resp.text[:300])
        bodies[label] = resp.json()
        return resp.json()

    # FW writes through every W2 route a FW may call
    lg = rec("POST /work-logs", w.req("FW", "POST", "/work-logs", json={
        "crop_cycle_id": w.cid1, "work_code_id": str(w.work_code), "log_date": w.day(), "details": "방제"}))
    lid = lg["work_log_id"]
    mat = rec("POST materials", w.material("FW", lid))
    lab = rec("POST labor", w.labor("FW", lid))
    eq = rec("POST equipment", w.equipment("FW", lid))
    rec("PATCH material", w.req("FW", "PATCH", f"/material-usages/{mat['input_usage_id']}",
                                json={"quantity": 11, "reason": "정정"}))
    rec("PATCH labor", w.req("FW", "PATCH", f"/labor-usages/{lab['labor_usage_id']}",
                             json={"work_days": 3, "reason": "정정"}))
    rec("PATCH equipment", w.req("FW", "PATCH", f"/equipment-usages/{eq['equipment_usage_id']}",
                                 json={"usage_hours": 4, "reason": "정정"}))
    rec("PATCH work log", w.req("FW", "PATCH", f"/work-logs/{lid}", json={"details": "방제 2회", "reason": "정정"}))
    rec("GET work log", w.req("FW", "GET", f"/work-logs/{lid}"))
    rec("GET work logs", w.req("FW", "GET", f"/work-logs?crop_cycle_id={w.cid1}&farm_business_id={w.farm}"))
    rec("GET history", w.req("FW", "GET", f"/work-logs/{lid}/history"))
    plan = w.rf.insert("work_plan", crop_cycle_id=w.cid1, assignee_id=w.u["FW"]["app_user_id"],
                       work_code_id=w.work_code, planned_date=dt.date(2020, 1, 5), status="PLANNED",
                       expected_cost_amount=777000)
    pid = str(plan["work_plan_id"])
    rec("GET work plans", w.req("FW", "GET", f"/work-plans?crop_cycle_id={w.cid1}&farm_business_id={w.farm}"))
    rec("GET plan history", w.req("FW", "GET", f"/work-plans/{pid}/history"))
    rec("GET kpi", w.req("FW", "GET", f"/work-plans/kpi?crop_cycle_id={w.cid1}&farm_business_id={w.farm}"))
    rec("GET overdue", w.req("FW", "GET", f"/work-plans/overdue?farm_business_id={w.farm}"))
    rec("GET crop cycles", w.req("FW", "GET", f"/crop-cycles?farm_business_id={w.farm}"))
    rec("GET crop cycle", w.req("FW", "GET", f"/crop-cycles/{w.cid1}"))
    rec("GET cycle history", w.req("FW", "GET", f"/crop-cycles/{w.cid1}/history"))
    rec("GET notifications", w.req("FW", "GET", "/me/notifications"))
    # sync with sub-records (a re-send whose content differs - the conflict map - is the QA-D-041 test below)
    rec("sync first", w.req("FW", "POST", "/work-logs/sync", json={"items": [_fw_sync_item(w, "a")]}))
    leaks = {label: money_keys(body) for label, body in bodies.items() if money_keys(body)}
    assert leaks == {}, leaks


def test_field_worker_sync_conflict_does_not_reveal_the_servers_price_or_rate(w2):
    """QA-D-041 (closed by WO-209b, ADR-0176 item 3): the server value of ``unit_price_amount`` / ``unit_rate_amount``
    (set by a manager or taken from the standard day rate) must not reach a FIELD_WORKER inside ``sync_conflict_data``
    (FR-AUTH-04, judged on the response body). The worker re-sends the same item with ONE non-money field changed so the
    server answers CONFLICT; the worker never sends a price (ADR-0176 item 2 refuses that with 403)."""
    w = w2
    item = _fw_sync_item(w, "leak")
    assert w.req("FW", "POST", "/work-logs/sync", json={"items": [item]}).status_code == 200
    log_id = w.one("SELECT work_log_id FROM work_log WHERE client_temp_id = 'it-leak'")
    mat_id = w.one("SELECT input_usage_id FROM input_usage WHERE work_log_id=%s AND client_temp_id='m-leak'", (log_id,))
    r = w.req("FO", "PATCH", f"/material-usages/{mat_id}", json={"unit_price_amount": 98765, "reason": "단가 확인"})
    assert r.status_code == 200, r.text
    again = json.loads(json.dumps(item))
    again["materials"][0]["quantity"] = 5  # differs from the stored 4 -> CONFLICT on the sub-record
    resp = w.req("FW", "POST", "/work-logs/sync", json={"items": [again]})
    assert resp.status_code == 200, resp.text
    assert resp.json()["results"][0]["status"] == "CONFLICT", resp.text  # the leak path is really exercised
    leaked_price = "98765" in resp.text
    # the standard day rate the server applied (the worker never sent one) is just as hidden
    import datetime as dt

    if not w.q("SELECT 1 FROM labor_rate_standard WHERE farm_business_id=%s AND labor_type='HIRED' "
               "AND effective_start_date=%s", (w.farm, dt.date(2020, 1, 1))):  # the module-scoped farm may have it already
        w.rf.insert("labor_rate_standard", farm_business_id=w.farm, labor_type="HIRED", standard_daily_rate=120000,
                    effective_start_date=dt.date(2020, 1, 1))
    item2 = _fw_sync_item(w, "leak2")
    assert w.req("FW", "POST", "/work-logs/sync", json={"items": [item2]}).status_code == 200
    again2 = json.loads(json.dumps(item2))
    again2["labor"][0]["work_days"] = 2  # differs from the stored 1 -> CONFLICT
    resp2 = w.req("FW", "POST", "/work-logs/sync", json={"items": [again2]})
    assert resp2.status_code == 200, resp2.text
    assert resp2.json()["results"][0]["status"] == "CONFLICT", resp2.text
    leaked_rate = "120000" in resp2.text
    assert not leaked_price, "the manager's unit price is visible to the field worker"
    assert not leaked_rate, "the standard day rate is visible to the field worker"
    assert money_keys(resp.json()) == [] and money_keys(resp2.json()) == []


def test_field_worker_sending_money_is_refused(w2):
    """ADR-0176 item 2 (QA-D-047): a FIELD_WORKER body that carries a unit price / rate is refused 403 on every W2 write
    route, so a worker can neither set nor probe cost values; the same body from the FARM_OWNER is accepted."""
    w = w2
    lid = w.log("FW")["work_log_id"]
    body_m = {"material_type": "FERTILIZER", "material_name": "요소비료", "quantity": 1, "unit": "kg",
              "unit_price_type": "ACTUAL", "unit_price_amount": 1}
    body_l = {"labor_type": "HIRED", "paid_yn": True, "work_days": 1, "pay_basis": "DAY", "unit_rate_amount": 1}
    body_e = {"equipment_code_id": w.tractor, "ownership_type": "RENTED", "usage_hours": 1, "rate_basis": "HOUR",
              "unit_rate_amount": 1}
    for kind, body in (("materials", body_m), ("labor", body_l), ("equipment", body_e)):
        denied = w.req("FW", "POST", f"/work-logs/{lid}/{kind}", json=body)
        assert denied.status_code == 403, (kind, denied.status_code, denied.text[:200])
        assert denied.json().get("error_code") == "PERMISSION_DENIED", denied.text[:200]
    item = _fw_sync_item(w, "money", materials=[{**_fw_sync_item(w, "x")["materials"][0], "unit_price_amount": 1}])
    sync = w.req("FW", "POST", "/work-logs/sync", json={"items": [item]})
    # the sync envelope is 200 with one result per item (API section 5); the item itself is the 403 (no row is written)
    assert sync.status_code == 200, sync.text[:300]
    res = sync.json()["results"][0]
    assert res["status"] == "ERROR" and res["error"]["status_code"] == 403, res
    assert res["error"]["error_code"] == "PERMISSION_DENIED"
    assert [f["code"] for f in res["error"]["field_errors"]] == ["money_not_allowed"], res
    assert w.q("SELECT count(*) FROM work_log WHERE client_temp_id = 'it-money'")[0][0] == 0
    for kind, body in (("materials", body_m), ("labor", body_l), ("equipment", body_e)):
        assert w.req("FO", "POST", f"/work-logs/{lid}/{kind}", json=body).status_code == 201, kind


# ============================================================================== cancel cascade, cost rows


def test_one_cost_row_per_usage_and_the_cycle_sum_counts_each_usage_once(w2):
    """ADR-0110 section 3: paid labor, material and equipment are ONE cost_log row each (MANAGEMENT); an edit keeps
    one row; a cancel marks it cancelled. A plain sum of live rows equals the sum of the usage rows (no double count)."""
    w = w2
    f = w.full_log()
    ids = {"input_usage": f["mat"], "labor_usage": f["lab"], "equipment_usage": f["eq"]}
    rows = w.q("SELECT source_table, recognition_basis, cancelled_at FROM cost_log WHERE source_id = ANY(%s::uuid[])",
               (list(ids.values()),))
    assert sorted(r[0] for r in rows) == ["equipment_usage", "input_usage", "labor_usage"], rows
    assert {r[1] for r in rows} == {"MANAGEMENT"} and all(r[2] is None for r in rows), rows
    amounts = w.q("SELECT source_table, amount FROM cost_log WHERE source_id = ANY(%s::uuid[])",
                  (list(ids.values()),))
    assert {a: float(b) for a, b in amounts} == {"input_usage": 15000.0, "labor_usage": 200000.0,
                                                 "equipment_usage": 90000.0}
    # an edit keeps one row and changes its amount
    assert w.req("FO", "PATCH", f"/labor-usages/{f['lab']}", json={"work_days": 3, "reason": "정정"}).status_code == 200
    assert w.one("SELECT count(*) FROM cost_log WHERE source_id=%s::uuid", (f["lab"],)) == 1
    assert float(w.one("SELECT amount FROM cost_log WHERE source_id=%s::uuid", (f["lab"],))) == 300000.0
    # cancel the log: nothing live is left for these usages, and the cycle's live labor/material/equipment cost of this
    # log is zero (a cancelled row has amount 0 AND a cancel mark: both aggregates agree)
    r = w.req("FO", "POST", f"/work-logs/{f['lid']}/cancel", json={"reason": "오입력"})
    assert r.status_code == 200, r.text
    live = w.q("SELECT amount FROM cost_log WHERE source_id = ANY(%s::uuid[]) AND cancelled_at IS NULL",
               (list(ids.values()),))
    assert live == []
    assert float(w.one("SELECT coalesce(sum(amount),0) FROM cost_log WHERE source_id = ANY(%s::uuid[])",
                       (list(ids.values()),))) == 0.0


def test_work_log_cancel_cascade_is_all_or_nothing(w2, monkeypatch):
    """ADR-0054 / ADR-0045: a failure in the LAST step of the cascade (equipment) leaves the log, the material usage, its
    cost row, its stock deduction and the completed plan exactly as they were; a retry then cancels everything."""
    import datetime as dt

    from app.modules.work_log_edit import service as edit_service

    w = w2
    plan = w.rf.insert("work_plan", crop_cycle_id=w.cid1, assignee_id=w.u["FW"]["app_user_id"],
                       work_code_id=w.work_code, planned_date=dt.date(2099, 1, 5), status="PLANNED")
    pid = str(plan["work_plan_id"])
    f = w.full_log(work_plan_id=pid, complete_plan=True)
    lid = f["lid"]
    assert w.one("SELECT status FROM work_plan WHERE work_plan_id=%s::uuid", (pid,)) == "COMPLETED"

    def snapshot():
        return {
            "log_cancelled": w.one("SELECT cancelled_at IS NOT NULL FROM work_log WHERE work_log_id=%s::uuid", (lid,)),
            "qty": float(w.one("SELECT quantity FROM input_usage WHERE input_usage_id=%s::uuid", (f["mat"],))),
            "days": float(w.one("SELECT work_days FROM labor_usage WHERE labor_usage_id=%s::uuid", (f["lab"],))),
            "cost_live": w.one("SELECT count(*) FROM cost_log WHERE source_id = ANY(%s::uuid[]) AND cancelled_at IS NULL",
                               ([f["mat"], f["lab"], f["eq"]],)),
            "stock": float(w.one("SELECT coalesce(sum(txn_qty),0) FROM material_stock_txn "
                                 "WHERE related_input_usage_id=%s::uuid", (f["mat"],))),
            "plan": w.one("SELECT status FROM work_plan WHERE work_plan_id=%s::uuid", (pid,)),
            "history": w.one("SELECT count(*) FROM work_log_history WHERE work_log_id=%s::uuid", (lid,)),
            "audit_cancel": w.one("SELECT count(*) FROM audit_log WHERE action_type='CANCEL' AND entity_id IN "
                                  "(%s::uuid, %s::uuid, %s::uuid, %s::uuid)", (lid, f["mat"], f["lab"], f["eq"])),
        }

    before = snapshot()
    assert before["log_cancelled"] is False and before["cost_live"] == 3 and before["qty"] == 10.0

    def boom(*_a, **_k):
        raise RuntimeError("injected failure in the last cascade step")

    monkeypatch.setattr(edit_service, "cancel_equipment_for_work_log", boom)
    r = w.req("FO", "POST", f"/work-logs/{lid}/cancel", json={"reason": "오입력"})
    assert r.status_code == 500, r.text
    assert snapshot() == before, "a failed cascade left a partial state"
    monkeypatch.undo()
    r = w.req("FO", "POST", f"/work-logs/{lid}/cancel", json={"reason": "오입력"})
    assert r.status_code == 200, r.text
    after = snapshot()
    assert after["log_cancelled"] is True and after["qty"] == 0.0 and after["days"] == 0.0
    assert after["cost_live"] == 0 and after["stock"] == 0.0 and after["plan"] == "PLANNED"
    assert after["audit_cancel"] >= 4  # the log and its three usage rows each carry a CANCEL audit row
    assert r.json()["cascade"]["plan_reverted"] is True


def test_reassigning_a_plan_never_changes_the_author_of_an_existing_work_log(w2):
    """ADR-0051: reassignment touches ``work_plan.assignee_id`` only; the logged work keeps its author, and
    ``work_log_history`` gets no row (the two paths stay independent)."""
    import datetime as dt

    w = w2
    plan = w.rf.insert("work_plan", crop_cycle_id=w.cid1, assignee_id=w.u["FM"]["app_user_id"],
                       work_code_id=w.work_code, planned_date=dt.date(2099, 2, 5), status="PLANNED")
    pid = str(plan["work_plan_id"])
    lg = w.log("FM", work_plan_id=pid)
    lid = lg["work_log_id"]
    before = w.q("SELECT user_id, created_by, updated_by, updated_at FROM work_log WHERE work_log_id=%s::uuid", (lid,))[0]
    r = w.req("FO", "POST", f"/work-plans/{pid}/reassign",
              json={"new_assignee_id": str(w.u["FW"]["app_user_id"]), "reason": "담당 변경"})
    assert r.status_code == 409 or r.status_code == 200, r.text  # a plan with a log is "executed": 409 is correct
    after = w.q("SELECT user_id, created_by, updated_by, updated_at FROM work_log WHERE work_log_id=%s::uuid", (lid,))[0]
    assert before == after
    assert w.one("SELECT count(*) FROM work_log_history WHERE work_log_id=%s::uuid", (lid,)) == 0
    # an unexecuted plan: the reassignment works and the plan history (not the log history) records it
    plan2 = w.rf.insert("work_plan", crop_cycle_id=w.cid1, assignee_id=w.u["FM"]["app_user_id"],
                        work_code_id=w.work_code, planned_date=dt.date(2099, 3, 5), status="PLANNED")
    pid2 = str(plan2["work_plan_id"])
    r2 = w.req("FO", "POST", f"/work-plans/{pid2}/reassign",
               json={"new_assignee_id": str(w.u["FW"]["app_user_id"]), "reason": "담당 변경"})
    assert r2.status_code == 200, r2.text
    rows = w.q("SELECT changed_field, before_value, after_value, reason FROM work_plan_history "
               "WHERE work_plan_id=%s::uuid", (pid2,))
    assert [r[0] for r in rows] == ["assignee_id"] and rows[0][3]


def test_work_log_correction_keeps_before_after_editor_time_and_reason(w2):
    """ADR-0045: edit before month close = work_log_history (before, after, editor, time, reason) + audit_log
    (before/after, actor_role, reason). A 'successful edit' dropping any of them is a bug."""
    w = w2
    lg = w.log("FW", details="초기 내용")
    lid = lg["work_log_id"]
    r = w.req("FW", "PATCH", f"/work-logs/{lid}", json={"details": "정정 내용", "reason": "오타 정정"})
    assert r.status_code == 200, r.text
    h = w.q("SELECT changed_field, before_value, after_value, change_reason, changed_by, changed_at "
            "FROM work_log_history WHERE work_log_id=%s::uuid", (lid,))
    assert len(h) == 1 and h[0][:4] == ("details", "초기 내용", "정정 내용", "오타 정정")
    assert str(h[0][4]) == str(w.u["FW"]["app_user_id"]) and h[0][5] is not None
    a = w.q("SELECT action_type, actor_role, reason, before_value::text, after_value::text, performed_by "
            "FROM audit_log WHERE entity_type='work_log' AND entity_id=%s::uuid AND action_type='UPDATE'", (lid,))
    assert len(a) == 1 and a[0][0] == "UPDATE" and a[0][1] == "FIELD_WORKER" and a[0][2] == "오타 정정"
    assert "초기 내용" in a[0][3] and "정정 내용" in a[0][4] and str(a[0][5]) == str(w.u["FW"]["app_user_id"])
    # no reason / another worker's log / a non-existent field: refused, nothing written
    assert w.req("FW", "PATCH", f"/work-logs/{lid}", json={"details": "x"}).status_code == 400
    other = w.log("FO", details="관리자 일지")
    assert w.req("FW", "PATCH", f"/work-logs/{other['work_log_id']}",
                 json={"details": "x", "reason": "r"}).status_code == 403
    assert w.one("SELECT count(*) FROM work_log_history WHERE work_log_id=%s::uuid", (lid,)) == 1


# ============================================================================== closed period


def _close(w: W2, *, month: str | None = None, cycle: str | None = None) -> None:
    w.rf.insert("close_period", farm_business_id=w.farm, close_type="MONTHLY_CLOSE" if month else "SEASON_CLOSE",
                period_year_month=month, crop_cycle_id=cycle, is_active=True)


def _assert_closed(resp, label: str) -> None:
    assert resp.status_code == 409, (label, resp.status_code, resp.text[:300])
    body = resp.json()
    assert body["error_code"] == "CLOSED_PERIOD", (label, body)
    assert "재오픈" in body["message"], (label, body["message"])  # guides toward the reopen procedure (FR-WORK-09)


def test_closed_month_rejects_every_w2_write_and_guides_to_reopen(w2):
    w = w2
    f = w.full_log(log_date="2027-03-10")
    lid = f["lid"]
    photo = w.req("FO", "POST", f"/work-logs/{lid}/photos", data={"channel": "PC"},
                  files={"file": ("a.jpg", _jpeg(), "image/jpeg")})
    assert photo.status_code == 201, photo.text
    pid = photo.json()["file_id"]
    _close(w, month="2027-03")
    checks = {
        "POST /work-logs": w.req("FO", "POST", "/work-logs", json={
            "crop_cycle_id": w.cid1, "work_code_id": str(w.work_code), "log_date": "2027-03-15"}),
        "PATCH log": w.req("FO", "PATCH", f"/work-logs/{lid}", json={"details": "x", "reason": "r"}),
        "cancel log": w.req("FO", "POST", f"/work-logs/{lid}/cancel", json={"reason": "r"}),
        "POST materials": w.material("FO", lid),
        "POST labor": w.labor("FO", lid),
        "POST equipment": w.equipment("FO", lid),
        "PATCH material": w.req("FO", "PATCH", f"/material-usages/{f['mat']}", json={"quantity": 3, "reason": "r"}),
        "PATCH labor": w.req("FO", "PATCH", f"/labor-usages/{f['lab']}", json={"work_days": 1, "reason": "r"}),
        "PATCH equipment": w.req("FO", "PATCH", f"/equipment-usages/{f['eq']}", json={"usage_hours": 1, "reason": "r"}),
        "POST photos": w.req("FO", "POST", f"/work-logs/{lid}/photos", data={"channel": "PC"},
                             files={"file": ("a.jpg", _jpeg(), "image/jpeg")}),
        "cancel photo": w.req("FO", "POST", f"/work-logs/{lid}/photos/{_photo_row(w, lid)}/cancel",
                              json={"reason": "r"}),
        "POST stock": w.req("FO", "POST", "/materials/stock", json={
            "farm_business_id": str(w.farm), "txn_type": "PURCHASE", "material_type": "FERTILIZER", "material_name": "요소", "txn_qty": 5, "unit": "kg",
            "txn_date": "2027-03-20"}),
    }
    for label, resp in checks.items():
        _assert_closed(resp, label)
    sync = w.req("FO", "POST", "/work-logs/sync", json={"items": [{
        "client_temp_id": "closed-1", "crop_cycle_id": w.cid1, "work_code_id": str(w.work_code),
        "log_date": "2027-03-12"}]})
    assert sync.status_code == 200 and sync.json()["results"][0]["status"] == "ERROR"
    assert sync.json()["results"][0]["error"]["error_code"] == "CLOSED_PERIOD"
    # nothing changed, a different month still works
    assert float(w.one("SELECT quantity FROM input_usage WHERE input_usage_id=%s::uuid", (f["mat"],))) == 10.0
    assert w.one("SELECT cancelled_at IS NULL FROM work_log WHERE work_log_id=%s::uuid", (lid,))
    assert pid
    w.log("FO", log_date="2027-04-10")


def test_closed_season_rejects_plan_and_cycle_writes_and_log_writes(w2):
    import datetime as dt

    w = w2
    f = w.full_log(cycle=w.cid2, who="FO", log_date="2027-06-10")
    plan = w.rf.insert("work_plan", crop_cycle_id=w.cid2, assignee_id=w.u["FW2"]["app_user_id"],
                       work_code_id=w.work_code, planned_date=dt.date(2099, 6, 5), status="PLANNED")
    pid = str(plan["work_plan_id"])
    _close(w, cycle=w.cid2)
    checks = {
        "POST plan": w.req("FO", "POST", "/work-plans", json={
            "crop_cycle_id": w.cid2, "work_code_id": str(w.work_code), "planned_date": "2099-07-01",
            "target_quantity": 1}),
        "PATCH plan": w.req("FO", "PATCH", f"/work-plans/{pid}", json={"target_quantity": 5, "reason": "r"}),
        "cancel plan": w.req("FO", "POST", f"/work-plans/{pid}/cancel", json={"reason": "r"}),
        "reassign plan": w.req("FO", "POST", f"/work-plans/{pid}/reassign",
                               json={"new_assignee_id": str(w.u["FW2"]["app_user_id"]), "reason": "r"}),
        "PATCH cycle": w.req("FO", "PATCH", f"/crop-cycles/{w.cid2}", json={"target_harvest_qty": 5, "reason": "r"}),
        "transition": w.req("FO", "POST", f"/crop-cycles/{w.cid2}/transitions",
                            json={"new_status": "HARVESTED", "reason": "r"}),
        "POST log": w.req("FO", "POST", "/work-logs", json={
            "crop_cycle_id": w.cid2, "work_code_id": str(w.work_code), "log_date": "2027-06-20"}),
        "cancel log": w.req("FO", "POST", f"/work-logs/{f['lid']}/cancel", json={"reason": "r"}),
        "POST material": w.material("FO", f["lid"]),
    }
    for label, resp in checks.items():
        _assert_closed(resp, label)


def _photo_row(w: W2, lid: str) -> str:
    return str(w.one("SELECT photo_id FROM work_log_photo WHERE work_log_id=%s::uuid LIMIT 1", (lid,)))


# ============================================================================== offline sync


def test_parallel_resends_of_one_sync_batch_create_exactly_one_set_of_rows(w2):
    """ADR-0018 / FR-WORK-04: the same offline batch sent by 6 clients at once = one log, one usage per kind, one cost
    row per usage, one stock row; every response is SYNCED or DUPLICATE (never an error / 5xx), then DUPLICATE."""
    w = w2
    item = _fw_sync_item(w, "race")
    body = {"items": [item]}
    barrier = threading.Barrier(6)

    def send(_i: int):
        barrier.wait()
        return w.req("FW", "POST", "/work-logs/sync", json=body)

    with ThreadPoolExecutor(6) as pool:
        resps = list(pool.map(send, range(6)))
    assert [r.status_code for r in resps] == [200] * 6, [r.text[:200] for r in resps if r.status_code != 200]
    statuses = sorted(r.json()["results"][0]["status"] for r in resps)
    assert set(statuses) <= {"SYNCED", "DUPLICATE"} and statuses.count("SYNCED") == 1, statuses
    assert w.one("SELECT count(*) FROM work_log WHERE client_temp_id='it-race'") == 1
    lid = w.one("SELECT work_log_id FROM work_log WHERE client_temp_id='it-race'")
    for tbl in ("input_usage", "labor_usage", "equipment_usage"):
        assert w.one(f"SELECT count(*) FROM {tbl} WHERE work_log_id=%s", (lid,)) == 1, tbl
    ids = [w.one(f"SELECT {pk} FROM {tbl} WHERE work_log_id=%s", (lid,)) for tbl, pk in (
        ("input_usage", "input_usage_id"), ("labor_usage", "labor_usage_id"), ("equipment_usage", "equipment_usage_id"))]
    assert w.one("SELECT count(*) FROM cost_log WHERE source_id = ANY(%s::uuid[])", (ids,)) == 3
    again = w.req("FW", "POST", "/work-logs/sync", json=body).json()
    assert again["results"][0]["status"] == "DUPLICATE" and again["summary"]["duplicate"] == 1


def test_sync_conflict_keeps_both_values_and_routes_to_manager_review(w2):
    """ADR-0018 / ADR-0148: a re-send whose content differs never overwrites (no last-write-wins) and never creates a
    second log: the log goes to SYNC_FAILED with {field:{local,server}} for a manager to resolve."""
    w = w2
    item = {"client_temp_id": "cf-1", "crop_cycle_id": w.cid1, "work_code_id": str(w.work_code),
            "log_date": w.day(), "details": "서버 값"}
    assert w.req("FW", "POST", "/work-logs/sync", json={"items": [item]}).status_code == 200
    changed = {**item, "details": "로컬 값"}
    r = w.req("FW", "POST", "/work-logs/sync", json={"items": [changed]})
    res = r.json()["results"][0]
    assert res["status"] == "CONFLICT" and res["sync_status"] == "SYNC_FAILED"
    row = w.q("SELECT details, sync_status, sync_conflict_data::text FROM work_log WHERE client_temp_id='cf-1'")
    assert len(row) == 1 and row[0][0] == "서버 값" and row[0][1] == "SYNC_FAILED"
    assert json.loads(row[0][2])["details"] == {"local": "로컬 값", "server": "서버 값"}
    # an administrator resolves it; a field worker cannot (administrators only, ADR-0148)
    lid = res["work_log_id"]
    assert w.req("FW", "POST", f"/work-logs/{lid}/resolve-conflict",
                 json={"resolution": "KEEP_LOCAL", "reason": "r"}).status_code == 403
    ok = w.req("FM", "POST", f"/work-logs/{lid}/resolve-conflict", json={"resolution": "KEEP_LOCAL", "reason": "현장 확인"})
    assert ok.status_code == 200, ok.text
    assert w.one("SELECT details FROM work_log WHERE work_log_id=%s::uuid", (lid,)) == "로컬 값"
    h = w.q("SELECT before_value, after_value, change_reason FROM work_log_history WHERE work_log_id=%s::uuid", (lid,))
    assert h and "현장 확인" in h[0][2] and h[0][0] == "서버 값" and h[0][1] == "로컬 값"


@tc("TC-FR-WORK-04-09-IT")
def test_administrator_resolves_a_sync_conflict_either_way_and_everyone_else_is_refused(w2, tc):
    """TC-FR-WORK-04-09 (corrected 2026-11-20): FO/FM resolve with KEEP_LOCAL | KEEP_SERVER; the log ends SYNCED with the
    data cleared, one history row per conflict field keeps the discarded value, an audit row is written; FW/CO are 403;
    no conflict / already resolved / cancelled is 409. (The implementers' own tests carry TC-FR-WORK-06-09~11; this one
    claims 04-09 independently.)"""
    w = w2

    def conflicted(who: str, text_a: str, text_b: str) -> str:
        item = {"client_temp_id": f"r-{uuid.uuid4().hex[:8]}", "crop_cycle_id": w.cid1, "work_code_id": str(w.work_code),
                "log_date": w.day(), "details": text_a}
        assert w.req(who, "POST", "/work-logs/sync", json={"items": [item]}).status_code == 200
        res = w.req(who, "POST", "/work-logs/sync", json={"items": [{**item, "details": text_b}]}).json()["results"][0]
        assert res["status"] == "CONFLICT"
        return res["work_log_id"]

    for who, resolution, expected in (("FO", "KEEP_LOCAL", "로컬"), ("FM", "KEEP_SERVER", "서버")):
        lid = conflicted("FW", "서버", "로컬")
        for denied in ("FW", "CO", "FOB"):
            r = w.req(denied, "POST", f"/work-logs/{lid}/resolve-conflict", json={"resolution": resolution, "reason": "r"})
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (denied, r.status_code)
        assert w.one("SELECT sync_status FROM work_log WHERE work_log_id=%s::uuid", (lid,)) == "SYNC_FAILED"
        before_audit = w.one("SELECT count(*) FROM audit_log WHERE entity_type='work_log' AND entity_id=%s::uuid", (lid,))
        ok = w.req(who, "POST", f"/work-logs/{lid}/resolve-conflict", json={"resolution": resolution, "reason": "현장 확인"})
        assert ok.status_code == 200, ok.text
        row = w.q("SELECT details, sync_status, sync_conflict_data FROM work_log WHERE work_log_id=%s::uuid", (lid,))[0]
        assert row == (expected, "SYNCED", None)
        hist = w.q("SELECT changed_field, before_value, after_value, change_reason FROM work_log_history "
                   "WHERE work_log_id=%s::uuid", (lid,))
        assert len(hist) == 1 and hist[0][0] == "details" and "현장 확인" in hist[0][3]
        discarded_kept = hist[0][1] if resolution == "KEEP_LOCAL" else hist[0][3]  # the replaced server value / the dropped local one
        assert ("서버" if resolution == "KEEP_LOCAL" else "로컬") in discarded_kept, hist
        assert w.one("SELECT count(*) FROM audit_log WHERE entity_type='work_log' AND entity_id=%s::uuid", (lid,)) > before_audit
        # resolved already: 409
        again = w.req(who, "POST", f"/work-logs/{lid}/resolve-conflict", json={"resolution": resolution, "reason": "r"})
        assert again.status_code == 409, again.text
    # a cancelled log is final
    lid = conflicted("FW", "서버", "로컬")
    assert w.req("FO", "POST", f"/work-logs/{lid}/cancel", json={"reason": "r"}).status_code == 200
    assert w.req("FO", "POST", f"/work-logs/{lid}/resolve-conflict",
                 json={"resolution": "KEEP_LOCAL", "reason": "r"}).status_code == 409


@tc("TC-FR-EQUIP-06-06-IT")
def test_equipment_type_codes_are_the_seven_details_under_the_two_classes(w2, tc):
    """TC-FR-EQUIP-06-06: GET /code-details for the EQUIPMENT_TYPE category returns TRACTOR, DRONE, CULTIVATOR, TRUCK,
    TRANSPLANTER, COMBINE and DRYER under the classes COMMON and RICE_SPECIFIC (ADR-0076)."""
    w = w2
    cat = w.one("SELECT category_id FROM code_category WHERE category_group='EQUIPMENT_TYPE' LIMIT 1")
    r = w.req("FO", "GET", f"/code-details?category_id={cat}")
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    by_id = {i["detail_id"]: i for i in items}
    classes = {i["detail_code"]: i for i in items if i["parent_detail_id"] is None}
    assert set(classes) == {"COMMON", "RICE_SPECIFIC"}
    details = {i["detail_code"]: by_id[i["parent_detail_id"]]["detail_code"] for i in items if i["parent_detail_id"]}
    assert set(details) == {"TRACTOR", "DRONE", "CULTIVATOR", "TRUCK", "TRANSPLANTER", "COMBINE", "DRYER"}, details
    assert set(details.values()) <= {"COMMON", "RICE_SPECIFIC"}
    assert all(i["is_active"] for i in items)


def test_failed_sub_record_rolls_the_whole_sync_item_back(w2):
    """ADR-0175: one bad sub-record = the item fails as a whole: no log, no usage, no cost row, no stock row."""
    w = w2
    item = _fw_sync_item(w, "rb")
    item["equipment"][0]["equipment_code_id"] = str(uuid.uuid4())  # unknown equipment code: 422 in its module
    r = w.req("FW", "POST", "/work-logs/sync", json={"items": [item]})
    res = r.json()["results"][0]
    assert r.status_code == 200 and res["status"] == "ERROR", r.text[:300]
    assert w.one("SELECT count(*) FROM work_log WHERE client_temp_id='it-rb'") == 0
    assert w.one("SELECT count(*) FROM input_usage WHERE client_temp_id='m-rb'") == 0
    assert w.one("SELECT count(*) FROM labor_usage WHERE client_temp_id='l-rb'") == 0


# ============================================================================== crop_cycle_id numbering


def test_crop_cycle_ids_stay_unique_under_parallel_creates_and_the_identity_is_immutable(w2):
    """ADR-0006/0050/0159/0174: 8 simultaneous POST /crop-cycles of one combination get 8 distinct sequences (no 500, no
    duplicate key); a core identity attribute can neither be PATCHed through the API nor UPDATEd in the database."""
    import psycopg2

    w = w2
    crop = w.rf.insert("crop_master")
    variety = w.rf.insert("crop_variety", crop_id=crop["crop_id"])
    field = w.rf.insert("field", farm_business_id=w.farm, area_m2=100000)
    body = {"field_id": str(field["field_id"]), "season_year": 2031, "crop_id": str(crop["crop_id"]),
            "variety_id": str(variety["variety_id"]), "cultivation_type": "TRANSPLANT_GENERAL"}
    barrier = threading.Barrier(8)

    def create(_i: int):
        barrier.wait()
        return w.req("FO", "POST", f"/crop-cycles?farm_business_id={w.farm}", json=body)

    with ThreadPoolExecutor(8) as pool:
        resps = list(pool.map(create, range(8)))
    assert [r.status_code for r in resps] == [201] * 8, [(r.status_code, r.text[:160]) for r in resps]
    ids = sorted(r.json()["crop_cycle_id"] for r in resps)
    assert len(set(ids)) == 8
    seqs = sorted(int(i.rsplit("-", 1)[1]) for i in ids)
    assert seqs == list(range(seqs[0], seqs[0] + 8)), seqs
    assert all(re.fullmatch(r"\d{4}-[A-Za-z0-9_]+-[A-Za-z0-9_]+-[A-Za-z0-9_]+-[A-Za-z0-9_]+-\d{4}", i) for i in ids)
    cid = ids[0]
    # identity attributes: the API refuses them, the database trigger refuses a direct UPDATE (even from an admin)
    for col, val in (("crop_id", str(crop["crop_id"])), ("season_year", 2032), ("cultivation_type", "X"),
                     ("crop_cycle_id", "2031-F00000-X-Y-Z-9999"), ("field_id", str(field["field_id"]))):
        resp = w.req("FO", "PATCH", f"/crop-cycles/{cid}", json={col: val})
        assert resp.status_code == 400, (col, resp.status_code)
    for col, val in (("season_year", 2032), ("cultivation_type", "X"), ("crop_cycle_id", "2031-F00000-X-Y-Z-9999")):
        cur = w.conn.cursor()
        with pytest.raises(psycopg2.Error):
            cur.execute(f"UPDATE crop_cycle SET {col} = %s WHERE crop_cycle_id = %s", (val, cid))
        cur.close()
    # a closed / cancelled cycle is final: no way back (ADR-0019 no delete)
    assert w.req("FO", "POST", f"/crop-cycles/{cid}/transitions",
                 json={"new_status": "CANCELLED", "reason": "계획 변경"}).status_code == 200
    assert w.req("FO", "POST", f"/crop-cycles/{cid}/transitions",
                 json={"new_status": "PLANNED", "reason": "되돌리기"}).status_code == 409
    h = w.req("FO", "GET", f"/crop-cycles/{cid}/history").json()["items"]
    assert [(x["previous_status"], x["new_status"]) for x in h] == [("PLANNED", "CANCELLED")]
    audit = w.q("SELECT action_type, entity_ref, entity_id FROM audit_log WHERE entity_type='crop_cycle' AND entity_ref=%s",
                (cid,))
    assert {a[0] for a in audit} == {"CREATE", "CANCEL"} and all(a[2] is None for a in audit), audit


# ============================================================================== IDOR


def test_no_existence_oracle_and_field_worker_is_limited_to_assigned_cycles(w2):
    """ADR-0031 / ADR-0168: a foreign id and an unknown id answer the same; FW2 (assigned to cycle 2 only) cannot reach
    anything of cycle 1; farm B's owner cannot reach farm A objects through his own farm."""
    w = w2
    f = w.full_log(who="FO")  # cycle 1: FW is assigned, FW2 is not
    lid = f["lid"]
    ph = w.req("FO", "POST", f"/work-logs/{lid}/photos", data={"channel": "PC"},
               files={"file": ("a.jpg", _jpeg(), "image/jpeg")}).json()["file_id"]
    random = str(uuid.uuid4())
    object_routes = [
        ("GET", "/work-logs/{id}", None), ("GET", "/work-logs/{id}/history", None), ("GET", "/work-logs/{id}/photos", None),
        ("PATCH", "/work-logs/{id}", {"details": "x", "reason": "r"}), ("POST", "/work-logs/{id}/cancel", {"reason": "r"}),
        ("POST", "/work-logs/{id}/materials", {}), ("GET", "/work-logs/{id}/materials", None),
    ]
    for method, tmpl, payload in object_routes:
        for who in ("FW2", "FOB"):
            kw = {"json": payload} if payload is not None else {}
            real = w.req(who, method, tmpl.format(id=lid), **kw)
            fake = w.req(who, method, tmpl.format(id=random), **kw)
            assert real.status_code == 403, (who, method, tmpl, real.status_code, real.text[:160])
            assert (real.status_code, real.json()["error_code"]) == (fake.status_code, fake.json()["error_code"]), (
                who, method, tmpl, "foreign id and unknown id differ")
    # the delivered file: FW2 / farm B / unauthenticated / unknown id
    assert w.req("FW", "GET", f"/files/{ph}").status_code == 200
    for who in ("FW2", "FOB"):
        assert w.req(who, "GET", f"/files/{ph}").status_code == 403, who
    assert w.client.get(f"{API}/files/{ph}").status_code == 401
    assert w.req("FW", "GET", f"/files/{random}").status_code in (403, 404)
    assert w.req("FW", "GET", "/files/..%2f..%2f.env").status_code in (400, 403, 404, 422)
    # a photo id of ANOTHER log through this log's cancel route is a plain 404 (never cancels the foreign photo)
    other = w.log("FO")
    other_photo = w.req("FO", "POST", f"/work-logs/{other['work_log_id']}/photos", data={"channel": "PC"},
                        files={"file": ("b.jpg", _jpeg(), "image/jpeg")}).json()["file_id"]
    r = w.req("FO", "POST", f"/work-logs/{lid}/photos/{other_photo}/cancel", json={"reason": "r"})
    assert r.status_code == 404, r.text
    assert w.one("SELECT cancelled_at IS NULL FROM work_log_photo WHERE photo_id=%s::uuid", (other_photo,))
    # work plans / cycles: FW2 on cycle 1, farm B on cycle 1
    for who in ("FW2", "FOB"):
        assert w.req(who, "GET", f"/crop-cycles/{w.cid1}").status_code == 403
        assert w.req(who, "GET", f"/crop-cycles/{w.cid1}/history").status_code == 403
        assert w.req(who, "GET", f"/work-plans?crop_cycle_id={w.cid1}").status_code == 403
    items = w.req("FW2", "GET", f"/work-logs?farm_business_id={w.farm}").json()["items"]
    assert all(i["crop_cycle_id"] == w.cid2 for i in items)
    cyc = w.req("FW2", "GET", f"/crop-cycles?farm_business_id={w.farm}").json()["items"]
    assert {c["crop_cycle_id"] for c in cyc} <= {w.cid2}


# ============================================================================== photos


def _jpeg(size=(40, 30), gps: bool = False, extra: int = 0) -> bytes:
    from PIL import Image

    img = Image.new("RGB", size, (30, 120, 40))
    buf = io.BytesIO()
    if gps:
        exif = Image.Exif()
        exif[0x010F] = "TestCam"  # Make
        exif[0x8825] = {1: "N", 2: (34.0, 47.0, 0.0), 3: "E", 4: (126.0, 28.0, 0.0)}  # GPS IFD
        img.save(buf, format="JPEG", exif=exif)
    else:
        img.save(buf, format="JPEG")
    return buf.getvalue() + (b"\0" * extra)


def test_photo_rules_formats_sizes_limits_exif_and_delivery(w2):
    """FR-WORK-10 / ADR-0084 / NFR-20: only real images, 10 MB, 5 per log (3 from the PC), GPS EXIF removed, cancelled
    photos are not served, the storage key never appears in a response."""
    from PIL import Image

    w = w2
    lg = w.log("FW")
    lid = lg["work_log_id"]
    up = lambda who, data, name="a.jpg", ctype="image/jpeg", ch="MOBILE": w.req(
        who, "POST", f"/work-logs/{lid}/photos", data={"channel": ch, "description": "논"},
        files={"file": (name, data, ctype)})
    r = up("FW", _jpeg(gps=True))
    assert r.status_code == 201, r.text
    j = r.json()
    assert "file_url" not in j and "file_url" not in json.dumps(j) and j["file_id"]
    served = w.req("FW", "GET", f"/files/{j['file_id']}")
    assert served.status_code == 200
    exif = Image.open(io.BytesIO(served.content)).getexif()
    assert 0x8825 not in exif and not exif.get_ifd(0x8825), "GPS EXIF must be stripped"
    stored = w.one("SELECT file_url FROM work_log_photo WHERE photo_id=%s::uuid", (j["file_id"],))
    assert not str(stored).startswith(("/", "http")) and ".." not in str(stored) and ":" not in str(stored)
    # formats and sizes
    gif = io.BytesIO()
    Image.new("P", (4, 4)).save(gif, format="GIF")
    assert up("FW", gif.getvalue(), "a.gif", "image/gif").status_code == 415
    assert up("FW", b"%PDF-1.4 fake", "a.jpg", "image/jpeg").status_code == 415  # a PDF named .jpg
    assert up("FW", b"<script>alert(1)</script>", "a.jpg", "image/jpeg").status_code == 415
    assert up("FW", _jpeg(extra=11 * 1024 * 1024)).status_code == 413
    assert up("FW", b"").status_code == 400
    assert w.req("FW", "POST", f"/work-logs/{lid}/photos", data={"channel": "MOBILE"}).status_code == 400  # no file
    assert up("FW", _jpeg(), ch="satellite").status_code == 400
    # limits: 5 per log (a 6th is 409), the PC channel allows 3
    for _ in range(4):
        assert up("FW", _jpeg()).status_code == 201
    r6 = up("FW", _jpeg())
    assert r6.status_code == 409 and any(fe["code"] == "PHOTO_LIMIT" for fe in r6.json()["field_errors"])
    lg2 = w.log("FO")["work_log_id"]
    pc = lambda: w.req("FO", "POST", f"/work-logs/{lg2}/photos", data={"channel": "PC"},
                       files={"file": ("a.jpg", _jpeg(), "image/jpeg")})
    assert [pc().status_code for _ in range(3)] == [201, 201, 201]
    p4 = pc()
    assert p4.status_code == 409 and any(fe["code"] == "PC_PHOTO_LIMIT" for fe in p4.json()["field_errors"])
    # cancel: needs a reason, keeps the row, the file is no longer served (404), a slot is free again
    first = j["file_id"]
    assert w.req("FW", "POST", f"/work-logs/{lid}/photos/{first}/cancel", json={}).status_code == 400
    ok = w.req("FW", "POST", f"/work-logs/{lid}/photos/{first}/cancel", json={"reason": "흐림"})
    assert ok.status_code == 200, ok.text
    assert w.one("SELECT cancelled_at IS NOT NULL FROM work_log_photo WHERE photo_id=%s::uuid", (first,))
    assert w.req("FW", "GET", f"/files/{first}").status_code == 404
    assert w.req("FW", "POST", f"/work-logs/{lid}/photos/{first}/cancel", json={"reason": "again"}).status_code == 409
    assert up("FW", _jpeg()).status_code == 201


def test_parallel_uploads_cannot_exceed_the_photo_limit(w2):
    w = w2
    lid = w.log("FO")["work_log_id"]
    barrier = threading.Barrier(8)

    def send(_i: int):
        barrier.wait()
        return w.req("FO", "POST", f"/work-logs/{lid}/photos", data={"channel": "MOBILE"},
                     files={"file": ("a.jpg", _jpeg(), "image/jpeg")})

    with ThreadPoolExecutor(8) as pool:
        codes = sorted(r.status_code for r in pool.map(send, range(8)))
    assert codes.count(201) == 5 and codes.count(409) == 3, codes
    assert w.one("SELECT count(*) FROM work_log_photo WHERE work_log_id=%s::uuid AND cancelled_at IS NULL", (lid,)) == 5


def test_photo_upload_retry_with_the_same_key_stores_one_photo(w2):
    """TC-FR-WORK-10-14 (offline photo queue, 'no duplicate registration', ADR-0018/NFR-WORK-02): the phone resends a queued
    photo when the answer was lost. With the same ``Idempotency-Key`` the server must answer the first result again instead
    of storing a second photo (and eating one of the 5 slots)."""
    w = w2
    lid = w.log("FW")["work_log_id"]
    key = {"Idempotency-Key": uuid.uuid4().hex}
    body = _jpeg()
    send = lambda: w.client.post(f"{API}/work-logs/{lid}/photos", headers={**w.h["FW"], **key}, data={"channel": "MOBILE"},
                                 files={"file": ("a.jpg", body, "image/jpeg")})
    first, second = send(), send()
    assert first.status_code == 201, first.text
    assert second.status_code in (200, 201), second.text
    live = w.one("SELECT count(*) FROM work_log_photo WHERE work_log_id=%s::uuid AND cancelled_at IS NULL", (lid,))
    assert live == 1, f"{live} photos stored for one logical upload"
    # WO-232 strengthening (QA-D-053 closed): the replay is the FIRST answer (same file_id), a new key is a new photo,
    # the same key with other content is refused, and no extra file lands in the 5-photo allowance.
    assert second.json()["file_id"] == first.json()["file_id"]
    third = w.client.post(f"{API}/work-logs/{lid}/photos", headers={**w.h["FW"], "Idempotency-Key": uuid.uuid4().hex},
                          data={"channel": "MOBILE"}, files={"file": ("b.jpg", body, "image/jpeg")})
    assert third.status_code == 201 and third.json()["file_id"] != first.json()["file_id"]
    other = w.client.post(f"{API}/work-logs/{lid}/photos", headers={**w.h["FW"], **key}, data={"channel": "MOBILE"},
                          files={"file": ("c.jpg", body + b"x", "image/jpeg")})
    assert other.status_code == 409, other.text
    assert w.one("SELECT count(*) FROM work_log_photo WHERE work_log_id=%s::uuid AND cancelled_at IS NULL", (lid,)) == 2


# ============================================================================== push / notifications


def test_push_subscription_secrets_are_never_returned_logged_or_audited(w2):
    """ADR-0086: endpoint and keys are bearer secrets of a device: not in any response, not in audit_log / access_log;
    the VAPID private key is not served; release is is_active=false (no physical delete)."""
    w = w2
    endpoint = f"https://push.example.test/secret-{uuid.uuid4().hex}"
    p256, auth = "BSecretP256dh" + uuid.uuid4().hex, "SecretAuth" + uuid.uuid4().hex
    r = w.req("FW", "POST", "/me/push-subscriptions", json={"endpoint": endpoint, "p256dh_key": p256, "auth_key": auth})
    assert r.status_code == 201, r.text
    sid = r.json()["subscription_id"]
    texts = [r.text, w.req("FW", "GET", "/me/push-subscriptions").text, w.req("FW", "GET", "/me/push-config").text]
    for t in texts:
        for secret in (endpoint, p256, auth):
            assert secret not in t
    cfg = w.req("FW", "GET", "/me/push-config").json()
    assert set(cfg) == {"vapid_public_key"}
    for table in ("audit_log", "access_log"):
        dump = w.one(f"SELECT coalesce(string_agg(t::text, ' '), '') FROM {table} t")
        for secret in (endpoint, p256, auth):
            assert secret not in dump, f"{table} contains a subscription secret"
    bad = w.req("FW", "POST", "/me/push-subscriptions", json={"endpoint": "http://insecure.example/x",
                                                                 "p256dh_key": p256, "auth_key": auth})
    assert bad.status_code in (400, 422) and endpoint not in bad.text and "insecure.example" not in bad.text
    d = w.req("FW", "DELETE", f"/me/push-subscriptions/{sid}")
    assert d.status_code == 204
    assert w.q("SELECT is_active FROM push_subscription WHERE subscription_id=%s::uuid", (sid,)) == [(False,)]
    assert w.req("FW", "GET", "/me/push-subscriptions").json()["items"] == []


def test_me_routes_only_ever_touch_the_callers_own_rows(w2):
    w = w2
    fw, fw2 = w.u["FW"]["app_user_id"], w.u["FW2"]["app_user_id"]
    nid = w.rf.insert("notification_log", recipient_user_id=fw, trigger_domain="DOM-04", channel="PUSH",
                      delivery_status="PENDING", message="업무 알림")["notification_id"]
    sid = w.rf.insert("push_subscription", user_id=fw, endpoint=f"https://push.example.test/{uuid.uuid4().hex}",
                      p256dh_key="BKey", auth_key="AKey", is_active=True)["subscription_id"]
    assert str(nid) in {n["notification_id"] for n in w.req("FW", "GET", "/me/notifications").json()["items"]}
    assert str(nid) not in {n["notification_id"] for n in w.req("FW2", "GET", "/me/notifications").json()["items"]}
    foreign = w.req("FW2", "PATCH", f"/me/notifications/{nid}/read")
    unknown = w.req("FW2", "PATCH", f"/me/notifications/{uuid.uuid4()}/read")
    assert foreign.status_code == unknown.status_code == 404
    assert w.one("SELECT read_at IS NULL FROM notification_log WHERE notification_id=%s::uuid", (nid,))
    assert w.req("FW2", "DELETE", f"/me/push-subscriptions/{sid}").status_code == 404
    assert w.one("SELECT is_active FROM push_subscription WHERE subscription_id=%s::uuid", (sid,)) is True
    for method, path in (("GET", "/me/notifications"), ("GET", "/me/push-config"), ("GET", "/me/push-subscriptions")):
        assert w.client.request(method, API + path).status_code == 401
    assert fw != fw2


# ============================================================================== W1 follow-up closure (WO-105b)


def test_w1_followups_unknown_verification_id_is_not_an_oracle_and_owners_cannot_reset_each_other(w2):
    """QA-D-036 / QA-D-038 re-check after WO-105b: an unknown verification id answers like another farm's id; a FARM_OWNER
    cannot issue a temporary password to another owner / the representative of the same farm (ADR-0172 section 1)."""
    from factories.memberships import add_membership
    from factories.users import create_user

    w = w2
    foreign = w.rf.insert("farm_business_verification", farm_business_id=w.farm_b)["verification_id"]
    a = w.req("FO", "POST", f"/verifications/{foreign}/approve", json={})
    b = w.req("FO", "POST", f"/verifications/{uuid.uuid4()}/approve", json={})
    assert (a.status_code, a.json()["error_code"]) == (b.status_code, b.json()["error_code"]) == (403, "PERMISSION_DENIED")
    co_owner = create_user(w.conn, role="FARM_OWNER")
    add_membership(w.conn, co_owner, w.farm, "FARM_OWNER")
    r = w.req("FO", "POST", f"/users/{co_owner['app_user_id']}/password-reset")
    assert r.status_code == 403, r.text
    co_h = _login(w.client, co_owner)
    rep = w.client.post(f"{API}/users/{w.u['FO']['app_user_id']}/password-reset", headers=co_h)
    assert rep.status_code == 403, rep.text


# ============================================================================== static review aids


def test_no_physical_delete_statement_in_the_w2_modules():
    """ADR-0019: no DELETE FROM and no delete-route decorator in the W2 modules except the documented push release."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "backend" / "app" / "modules"
    mods = ("crop_cycle", "work_plan", "work_log", "work_log_sync", "work_log_edit", "work_log_photo",
            "material_usage", "material_stock", "labor", "equipment", "notification")
    offenders = []
    for m in mods:
        for p in (root / m).rglob("*.py"):
            src = p.read_text(encoding="utf-8")
            if re.search(r"DELETE\s+FROM|\.delete\(|methods\s*=\s*\[[^\]]*DELETE", src, re.IGNORECASE):
                offenders.append(str(p.relative_to(root.parent.parent.parent)).replace("\\", "/"))
    # the release route of a push device is the only hit (decorator or add_api_route form, exactly one)
    assert offenders == ["backend/app/modules/notification/router.py"], offenders
    src = (root / "notification" / "router.py").read_text(encoding="utf-8")
    assert len(re.findall(r"methods=\[\"DELETE\"\]|@router\.delete\(", src)) == 1
    svc = (root / "notification" / "service.py").read_text(encoding="utf-8")
    assert "is_active = FALSE" in svc and not re.search(r"DELETE\s+FROM", svc, re.IGNORECASE)


# ============================================================================== W3 pre-WOs (WO-230/231) - independent qa cases (WO-232)
# New catalog rows (added by WO-232 from the WO-230 reinforcement): TC-FR-WORK-07-14, TC-FR-WORK-06-18, TC-FR-WORK-10-19, TC-FR-LABOR-07-08.


@tc("TC-FR-WORK-07-14-IT")
def test_field_worker_sending_money_in_an_own_log_correction_is_refused_and_nothing_changes(w2, tc):
    """QA-D-058 / ADR-0176 #2 / ADR-0177 #4: a money key in PATCH /work-logs/{id} is refused (this API answers 400 for a key it does not
    know; 403 would also satisfy the case) - the row, its history and the audit log stay as they were, and no money key is echoed."""
    w = w2
    lg = w.log("FW")
    lid = lg["work_log_id"]
    before = w.q("SELECT details, updated_at FROM work_log WHERE work_log_id=%s::uuid", (lid,))
    hist = w.one("SELECT count(*) FROM work_log_history WHERE work_log_id=%s::uuid", (lid,))
    for key in ("unit_price_amount", "total_amount", "cost_amount"):
        r = w.req("FW", "PATCH", f"/work-logs/{lid}", json={"details": "금액 끼워넣기", "reason": "시도", key: 777})
        assert r.status_code in (400, 403), (key, r.status_code, r.text)
        # QA-D-097 (WO-501): the random correlation_id (32 hex chars) can contain "777" by chance (first run of the WO-501 full
        # run failed on exactly that); the echo check looks at everything EXCEPT that id. Original: assert "777" not in r.text
        body = r.json()
        body.pop("correlation_id", None)
        assert "777" not in str(body)
    assert w.q("SELECT details, updated_at FROM work_log WHERE work_log_id=%s::uuid", (lid,)) == before
    assert w.one("SELECT count(*) FROM work_log_history WHERE work_log_id=%s::uuid", (lid,)) == hist
    ok = w.req("FW", "PATCH", f"/work-logs/{lid}", json={"details": "정상 정정", "reason": "오입력"})
    assert ok.status_code == 200, ok.text
    assert money_keys(ok.json()) == []


@tc("TC-FR-WORK-06-18-IT")
def test_cancelled_work_logs_are_listed_only_on_request_and_only_for_plan_managers(w2, tc):
    """QA-D-057 / ADR-0177 #3: include_cancelled=true works for FARM_OWNER/FARM_MANAGER (WORK_PLAN_UPDATE), 403 for the others,
    400 for a non-boolean, and the default list never shows cancelled rows."""
    w = w2
    lg = w.log("FO")
    c = w.req("FO", "POST", f"/work-logs/{lg['work_log_id']}/cancel", json={"reason": "테스트 취소"})
    assert c.status_code == 200, c.text
    q = f"?crop_cycle_id={w.cid1}"
    ids = lambda r: {i["work_log_id"] for i in r.json()["items"]}
    assert lg["work_log_id"] not in ids(w.req("FO", "GET", f"/work-logs{q}"))
    assert lg["work_log_id"] not in ids(w.req("FO", "GET", f"/work-logs{q}&include_cancelled=false"))
    for who in ("FO", "FM"):
        r = w.req(who, "GET", f"/work-logs{q}&include_cancelled=true")
        assert r.status_code == 200 and lg["work_log_id"] in ids(r), (who, r.text)
    for who in ("FW", "CO"):
        assert w.req(who, "GET", f"/work-logs{q}&include_cancelled=true").status_code == 403, who
    assert w.req("FO", "GET", f"/work-logs{q}&include_cancelled=maybe").status_code == 400


@tc("TC-FR-WORK-10-19-IT")
def test_photo_upload_with_an_idempotency_key_replays_the_first_answer(w2, tc):
    """QA-D-053 / ADR-0177 #1: same user+key+content = the first file_id again and no new row; other content under the key = 409; a new
    key = a new photo; an error leaves no record (the same key may be used again after a fix)."""
    w = w2
    lid = w.log("FW")["work_log_id"]
    key = {"Idempotency-Key": str(uuid.uuid4())}
    body = _jpeg()
    send = lambda k, data=body: w.client.post(f"{API}/work-logs/{lid}/photos", headers={**w.h["FW"], **k}, data={"channel": "MOBILE"},
                                              files={"file": ("a.jpg", data, "image/jpeg")})
    first, again = send(key), send(key)
    assert first.status_code == again.status_code == 201
    assert again.json()["file_id"] == first.json()["file_id"]
    assert send(key, body + b"x").status_code == 409
    assert send({"Idempotency-Key": str(uuid.uuid4())}).json()["file_id"] != first.json()["file_id"]
    assert w.one("SELECT count(*) FROM work_log_photo WHERE work_log_id=%s::uuid AND cancelled_at IS NULL", (lid,)) == 2
    assert send({"Idempotency-Key": "k" * 129}).status_code == 400


@tc("TC-FR-LABOR-07-08-IT")
def test_labor_hours_per_day_is_read_and_saved_with_labor_manage_only(w2, tc):
    """QA-D-059 / ADR-0177 #5: GET /farm-businesses/{id}/labor-settings and the hours-only PATCH are allowed to FARM_OWNER and FARM_MANAGER
    (LABOR_MANAGE); the response has exactly three keys; other roles and other farms get 403; any other field still needs ACCOUNT_MANAGE;
    GET /farm-businesses/{id} stays 403 for FARM_MANAGER (TC-FR-AUTH-06-04)."""
    w = w2
    for who in ("FO", "FM"):
        r = w.req(who, "GET", f"/farm-businesses/{w.farm}/labor-settings")
        assert r.status_code == 200, (who, r.text)
        assert sorted(r.json()) == ["farm_business_id", "labor_hours_per_day", "updated_at"]
    cur = w.req("FM", "GET", f"/farm-businesses/{w.farm}/labor-settings").json()
    s = w.req("FM", "PATCH", f"/farm-businesses/{w.farm}", json={"labor_hours_per_day": 7, "reason": "qa", "expected_updated_at": cur["updated_at"]})
    assert s.status_code == 200 and s.json()["labor_hours_per_day"] == 7, s.text
    assert w.req("FM", "PATCH", f"/farm-businesses/{w.farm}", json={"business_name": "x", "reason": "qa"}).status_code == 403
    for who in ("FW", "CO", "FOB"):
        assert w.req(who, "GET", f"/farm-businesses/{w.farm}/labor-settings").status_code == 403, who
    assert w.req("FM", "GET", f"/farm-businesses/{w.farm}").status_code == 403
