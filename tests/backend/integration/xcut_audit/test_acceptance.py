"""FR-AUTH-25 ACCEPT cases (WO-501): TC-FR-AUTH-25-91 .. -94.

-91 every correction / cancellation of the inventory needs a reason and leaves a complete audit row;
-92 a closed month rejects them all (409 CLOSED_PERIOD) until a reopen requested by one person is approved by another;
-93 cancelled records leave every list default and aggregate; -94 there is no physical delete anywhere.
The inventory is the live route table of the application (``client.app``), so a route added later that is not covered
here and not listed in ``NOT_SWEPT`` (with its reason) fails the build.
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import pytest
from harness import err, jbody
from targets import TARGETS, full_path
from targets_extra import EXTRA, NO_REASON_CORRECTIONS

ROOT = Path(__file__).resolve().parents[4]
ALL = TARGETS + EXTRA
ACTION_SEGMENTS = {"cancel", "end", "revoke", "reject", "deactivate", "reassign", "transitions", "resolve-conflict",
                   "reopen", "reopen-requests"}

# Correction-like routes that WO-501 does NOT sweep, each with the written reason. Anything correction-like that is neither
# swept nor listed here fails ``test_the_inventory_is_covered`` (drift guard).
NOT_SWEPT: dict[tuple[str, str], str] = {
    **{("PATCH", p): "reference data edit (name/flags): the API spec marks the simple edit as reason-free or says nothing "
                     "(spec 5, SCR-MASTER-01 edit) - acceptance criteria undefined, see QA-WO-501 section 5"
       for p in ("/api/v1/code-categories/{}", "/api/v1/code-details/{}", "/api/v1/crops/{}", "/api/v1/work-codes/{}",
                 "/api/v1/varieties/{}", "/api/v1/data-sources/{}")},
    ("PATCH", "/api/v1/material-usages/{}"): "usage edit with cost+stock cascade: TC-FR-MATERIAL-07-*, not re-swept",
    ("PATCH", "/api/v1/materials/safety-stocks/{}"): "versioned row (new row + old ended, ADR-0066): module cases TC-FR-MATERIAL-08-*",
    ("PUT", "/api/v1/cost-logs/allocations/{}"): "whole-group re-allocation with optimistic lock: TC-FR-COST-09-*, not re-swept",
    ("PATCH", "/api/v1/farm-businesses/{}"): "account attributes (representative change = account domain, WO-104): module cases",
    ("PATCH", "/api/v1/farm-businesses/{}/data-policy"): "consent model (FR-CONSENT-01) module cases",
    ("POST", "/api/v1/farm-businesses/{}/consents/revoke"): "consent log is append-only by design (new row, ADR-0074/BMD-0019), reason optional by spec",
    ("PATCH", "/api/v1/admin/otp-providers/{}"): "OTP provider admin (FR-AUTH-27) module cases",
    ("POST", "/api/v1/verifications/{}/reject"): "verification workflow (FR-AUTH-08/10/17) module cases",
    ("POST", "/api/v1/quality-grade-changes/{}/reject"): "approval route, requester!=approver rules: TC-FR-QUAL-04-*",
    ("POST", "/api/v1/inventory-txns/{}/reject"): "approval route: TC-FR-STORE-04-*",
    ("PATCH", "/api/v1/ai-responses/{}/review"): "AI advice review (FR-PEST-02) - not a business record correction",
    ("POST", "/api/v1/crop-cycles/{}/transitions"): "status transition with crop_cycle_history (FR-CYCLE-03): module cases",
    ("POST", "/api/v1/work-logs/{}/resolve-conflict"): "sync conflict resolution, reason optional by spec (v1.22), manager review path ADR-0148",
    ("POST", "/api/v1/work-logs/{}/photos/{}/cancel"): "photo cancel (FR-WORK-10) module cases TC-FR-WORK-10-*",
    ("POST", "/api/v1/close-periods/{}/reopen"): "reopen approval - FR-AUTH-22 (WO-310); the flow itself is exercised by -21 and -92",
    ("POST", "/api/v1/close-periods/{}/reopen-requests"): "reopen request - FR-AUTH-22 (WO-310); exercised by -21 and -92",
    ("PATCH", "/api/v1/nav-menu-items/{}"): "menu edit (FR-MENU-01); deactivation is swept",
    ("PATCH", "/api/v1/me/notifications/{}/read"): "own read marker, not a business record",
}


def _routes(client):
    import route_lint as L

    return L.iter_routes(client.app)


def _correction_like(r) -> bool:
    return r.method in ("PATCH", "PUT") or (r.method == "POST" and r.npath.rsplit("/", 1)[-1] in ACTION_SEGMENTS)


def _norm_tpl(t) -> tuple[str, str]:
    import route_lint as L

    return t.method, L.norm("/api/v1" + t.tpl)


def _swept() -> set[tuple[str, str]]:
    import route_lint as L

    s = {_norm_tpl(t) for t in ALL}
    s |= {(m, L.norm("/api/v1" + tpl)) for m, tpl, *_ in NO_REASON_CORRECTIONS}
    return s


@pytest.mark.trace("FR-AUTH-25", "TC-FR-AUTH-25-91(IT)")
@pytest.mark.parametrize("tc", ["TC-FR-AUTH-25-91(IT)"])
def test_every_correction_route_needs_a_reason_and_leaves_a_complete_audit_row(env, client, tc):
    # 1. the inventory is covered: nothing correction-like is neither swept nor explained
    swept = _swept()
    loose = sorted((r.method, r.npath) for r in _routes(client)
                   if _correction_like(r) and (r.method, r.npath) not in swept and (r.method, r.npath) not in NOT_SWEPT)
    assert not loose, f"correction-like routes with neither a sweep case nor a NOT_SWEPT reason: {loose}"
    stale = sorted(k for k in NOT_SWEPT if k not in {(r.method, r.npath) for r in _routes(client)})
    assert not stale, f"NOT_SWEPT lists routes that do not exist: {stale}"
    # 2. every swept route: no reason -> 400, reason -> audit_log with actor, role, reason, before and after
    for t in ALL:
        role = next(iter(t.roles)) if t.roles else "FARM_OWNER"
        m = t.make(env, role)
        body = dict(t.body(m))
        if t.token is not None:
            body["expected_updated_at"] = t.token(env, m, role)
        no_reason = {k: v for k, v in body.items() if k != t.reason_field}
        r0 = env.call(t.method, full_path(t, m), role, no_reason, idem=t.idem)
        assert r0.status_code == 400, f"{t.method} {t.tpl}: without a reason {r0.status_code} {r0.text[:120]}"
        r1 = env.call(t.method, full_path(t, m), role, body, idem=t.idem)
        assert r1.status_code in (200, 201), f"{t.method} {t.tpl}: {r1.status_code} {r1.text[:160]}"
        rows = env.audits(t.entity, m.pk)
        assert rows, f"{t.method} {t.tpl}: no audit row"
        a = rows[-1]
        assert a["performed_by"] and a["actor_role"] == role and a["reason"] and a["before_value"] and a["after_value"], (
            t.method, t.tpl, {k: a[k] for k in ("actor_role", "reason", "before_value", "after_value")})


@pytest.mark.trace("FR-AUTH-25", "TC-FR-AUTH-25-92(IT)")
@pytest.mark.parametrize("tc", ["TC-FR-AUTH-25-92(IT)"])
def test_closed_month_rejects_every_correction_until_a_second_person_approves_the_reopen(
    env, close_month, req_reopen, reopen, second_owner, tc
):
    month_targets = [t for t in ALL if "CLOSED" in t.tags or t.n == 7]
    made = []
    for t in month_targets:
        m = t.make(env, "FARM_OWNER")
        if m.lock == "month":
            made.append((t, m))
    assert len(made) >= 20, len(made)
    r0 = close_month("2027-05")
    assert r0.status_code == 201, r0.text[:200]
    cp = r0.json()["close_period_id"]
    # payments are dated 2027-11 and live in another month: close it too so every row is covered
    env.lock_month("2027-11")  # months close in sequence through the API (409 otherwise); this one is locked directly
    for t, m in made:
        body = dict(t.body(m))
        if t.token is not None:
            body["expected_updated_at"] = t.token(env, m, "FARM_OWNER")
        r = env.call(t.method, full_path(t, m), "FARM_OWNER", body, idem=t.idem)
        assert r.status_code == 409 and err(r) == "CLOSED_PERIOD", f"{t.method} {t.tpl}: {r.status_code} {r.text[:160]}"
        assert "재오픈" in (jbody(r) or {}).get("message", "")
    # the requester can not approve his own request
    rq = req_reopen(cp, role="FARM_OWNER")
    assert rq.status_code in (200, 201), rq.text[:200]
    same = reopen(cp, role="FARM_OWNER")  # the requester approving his own request (FR-AUTH-22, ADR-0102)
    assert same.status_code == 403, f"requester approving his own request: {same.status_code} {same.text[:160]}"
    still = env.call("POST", full_path(*next((t, m) for t, m in made if t.tpl == "/work-logs/{id}/cancel")), "FARM_OWNER",
                     {"reason": "x"})
    assert still.status_code == 409, "the rejected self-approval must not have reopened the month"
    ok = reopen(cp, headers=second_owner["h"])  # a second owner of the same farm approves
    assert ok.status_code in (200, 201), ok.text[:200]
    t, m = next((t, m) for t, m in made if t.tpl == "/work-logs/{id}/cancel")
    after = env.call(t.method, full_path(t, m), "FARM_OWNER", t.body(m))
    assert after.status_code in (200, 201), f"after the approved reopen: {after.status_code} {after.text[:160]}"


LIST_CASES = [  # (list path, needs farm param, target tpl that cancels one row)
    ("/api/v1/cost-logs", False, "/cost-logs/{id}/cancel"), ("/api/v1/work-logs", False, "/work-logs/{id}/cancel"),
    ("/api/v1/pest-logs", False, "/pest-logs/{id}/cancel"), ("/api/v1/quality-tests", False, "/quality-tests/{id}/cancel"),
]
NO_INCLUDE = [  # lists that ignore ?include_cancelled=true although API spec Core v1.26 section 0 says they honour it
    ("/api/v1/disaster-logs", "/disaster-logs/{id}/cancel"), ("/api/v1/growth-observations", "/growth-observations/{id}/cancel"),
    ("/api/v1/harvest-logs", "/harvest-logs/{id}/cancel"), ("/api/v1/storage-lots", "/storage-lots/{id}/cancel"),
    ("/api/v1/market-risks", "/market-risks/{id}/cancel"),
]


def _ids(body) -> list[str]:
    items = body.get("items", []) if isinstance(body, dict) else []
    out = []
    for i in items:
        for k, v in i.items():
            if k.endswith("_id") and isinstance(v, str) and len(v) == 36 and k not in ("crop_cycle_id", "farm_business_id", "field_id"):
                out.append(v)
                break
    return out


def _list(env, path, m, include=False):
    params = {"crop_cycle_id": m.cycle} if m.cycle else {}
    if "market-risks" in path:
        params = {"farm_business_id": str(env.fid)}
    if include:
        params["include_cancelled"] = "true"
    r = env.call("GET", path, "FARM_OWNER", params=params)
    assert r.status_code == 200, r.text[:200]
    return r.json()


@pytest.mark.trace("FR-AUTH-25", "TC-FR-AUTH-25-93(IT)")
@pytest.mark.parametrize("tc", ["TC-FR-AUTH-25-93(IT)"])
def test_cancelled_records_leave_every_default_list_and_aggregate(env, tc):
    by_tpl = {t.tpl: t for t in TARGETS}
    for path, tpl in [(p, t) for p, _f, t in LIST_CASES] + NO_INCLUDE:
        t = by_tpl[tpl]
        m = t.make(env, "FARM_OWNER")
        before = [i for i in _ids(_list(env, path, m)) if str(m.pk) == i]
        assert before == [str(m.pk)], f"{path}: the live row is not listed"
        c = env.call(t.method, full_path(t, m), "FARM_OWNER", t.body(m), idem=t.idem)
        assert c.status_code in (200, 201), c.text[:160]
        assert str(m.pk) not in _ids(_list(env, path, m)), f"{path}: a cancelled row is still in the default list"
    # aggregates: the cycle total of the profit summary drops by exactly the cancelled amount
    t = by_tpl["/cost-logs/{id}/cancel"]
    c = env.cycle()
    env.rf.insert("cost_log", crop_cycle_id=c["crop_cycle_id"], cost_category="ETC", cost_origin="DIRECT", amount=2000,
                         recognition_basis="MANAGEMENT", incurred_date=dt.date(2027, 5, 10))
    gone = env.rf.insert("cost_log", crop_cycle_id=c["crop_cycle_id"], cost_category="ETC", cost_origin="DIRECT", amount=1000,
                         recognition_basis="MANAGEMENT", incurred_date=dt.date(2027, 5, 10))

    def total() -> float:
        r = env.call("GET", f"/api/v1/crop-cycles/{c['crop_cycle_id']}/profit-summary", "FARM_OWNER", params={"basis": "MANAGEMENT"})
        assert r.status_code == 200, r.text[:200]
        return float(r.json()["total_cost_amount"])

    assert total() == 3000.0
    x = env.call("POST", f"/api/v1/cost-logs/{gone['cost_log_id']}/cancel", "FARM_OWNER", {"reason": "정정"}, idem=True)
    assert x.status_code == 200, x.text[:200]
    assert total() == 2000.0, "a cancelled cost row is still in the profit summary"
    # harvest totals
    th = by_tpl["/harvest-logs/{id}/cancel"]
    hm = th.make(env, "FARM_OWNER")
    lst = _list(env, "/api/v1/harvest-logs", hm)
    assert lst["totals"]["count"] == 1
    assert env.call(th.method, full_path(th, hm), "FARM_OWNER", th.body(hm)).status_code == 200
    assert _list(env, "/api/v1/harvest-logs", hm)["totals"]["count"] == 0


@pytest.mark.trace("FR-AUTH-25", "TC-FR-AUTH-25-93(IT)")
@pytest.mark.parametrize("path,tpl", NO_INCLUDE, ids=[p for p, _ in NO_INCLUDE])
def test_include_cancelled_true_lists_the_cancelled_row(env, path, tpl):
    t = {x.tpl: x for x in TARGETS}[tpl]
    m = t.make(env, "FARM_OWNER")
    assert env.call(t.method, full_path(t, m), "FARM_OWNER", t.body(m), idem=t.idem).status_code in (200, 201)
    assert str(m.pk) in _ids(_list(env, path, m, include=True))


@pytest.mark.trace("FR-AUTH-25", "TC-FR-AUTH-25-94(IT)")
@pytest.mark.parametrize("tc", ["TC-FR-AUTH-25-94(IT)"])
def test_there_is_no_physical_delete_path(env, client, tc):
    import route_lint as L

    # 1. routes: one DELETE, the push-subscription release
    assert sorted((r.method, r.npath) for r in _routes(client) if r.method == "DELETE") == sorted(L.DELETE_ALLOWED)
    # 2. database: the application account may DELETE from exactly one table (TC-DB-06 pins the same; independent check here)
    deletable = [r["table_name"] for r in env.rows(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema() AND table_type = 'BASE TABLE'")
        if env.one("SELECT has_table_privilege('farm_app_user', %s, 'DELETE') AS p",
                   (f'{env.rows("SELECT current_schema() AS s")[0]["s"]}.{r["table_name"]}',))["p"]]
    assert deletable == ["idempotency_key"], deletable
    # 3. code: every DELETE statement / delete call in the application, against the table of ADR-backed exceptions
    app = ROOT / "backend" / "app"
    found = {}
    pat = re.compile(r"DELETE\s+FROM\s+(\w+)|\.delete\(|@router\.delete\(\s*[\"']([^\"']+)", re.IGNORECASE)
    for p in app.rglob("*.py"):
        if "db" in p.relative_to(app).parts[:1]:
            continue
        for mt in pat.finditer(p.read_text(encoding="utf-8")):
            found.setdefault(str(p.relative_to(app)).replace("\\", "/"), []).append(mt.group(1) or mt.group(2) or "<.delete(>")
    allowed = {
        "core/idempotency.py": {"idempotency_key"},  # ADR-0157: expired-key sweep and the in-flight record of a failed first call
        "modules/notification/router.py": {"/me/push-subscriptions/{subscription_id}"},  # ADR-0086 #3, ADR-0019: sets is_active=false
    }
    assert {k: set(v) for k, v in found.items()} == allowed, found
    # 4. the guard test of the DB suite is still there (never weakened or removed)
    guard = (ROOT / "tests" / "backend" / "db" / "test_db_schema_cases.py").read_text(encoding="utf-8")
    assert "def test_no_physical_delete_path" in guard and "TC-DB-06-IT" in guard
