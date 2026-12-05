"""FIELD_WORKER never receives (or sends) a sale unit price, payment amount, profit or cost amount (FR-AUTH-04, ADR-0041,
ADR-0176 section 2, NFR-20). Every route the seed lets a field worker call is probed with real money data in the scene
and the whole body is searched recursively for money keys (a key that is present is a leak, even with a null value).

@trace FR-AUTH-04
"""
from __future__ import annotations

import datetime as dt

import pytest
from confirm_tcmark import tc
from xcut_fixtures import (
    body_of,
    call,
    expected_allowed,
    fill_path,
    is_denied,
    key,
    money_paths,
    routes_with_module,
)

NO_PARAM_UNGUARDED_GETS = ("/api/v1/nav-menu-items", "/api/v1/auth/me", "/api/v1/me/notifications",
                           "/api/v1/me/push-subscriptions", "/api/v1/me/push-config")


@pytest.fixture(scope="module")
def fw_scene(world, admin, rf, rows, stocked, settled, mk_cost, mk_labor, mk_pay, set_targets, recalc):
    """One cycle the field worker is assigned to, carrying every kind of money: a confirmed + settled sale, a payment, a
    cost row, labor/material/equipment usage with prices and costs, a work plan with an expected cost, a target revenue
    and a stored profit summary. Returns {param name: id}."""
    from factories.memberships import assign_field

    fw = world["users"]["FIELD_WORKER"]
    fwid = fw["app_user_id"]
    c = stocked()
    cid = c["crop_cycle_id"]
    assign_field(admin, fw, cid)
    _c, _sale, st = settled(cycle=c, qty=1000, price=2500)
    mk_pay(st["settlement_log_id"], 600000)
    mk_cost(c, 100000)
    mk_labor(c, 80000, 90000)
    set_targets(c, 100000, 5000000)
    assert recalc(cid).status_code == 200
    log = rf.insert("work_log", crop_cycle_id=cid, user_id=fwid, log_date=dt.date(2027, 3, 2))
    lid = log["work_log_id"]
    mat = rf.insert("input_usage", work_log_id=lid, material_type="SEED", quantity=1, unit="kg",
                    unit_price_type="ACTUAL", unit_price_amount=1200, total_cost_amount=1200)
    lab = rf.insert("labor_usage", work_log_id=lid, labor_type="HIRED", paid_yn=True, work_days=1,
                    unit_rate_amount=100000, cash_cost_amount=100000, management_cost_amount=100000)
    eq = rf.insert("equipment_usage", work_log_id=lid, equipment_name="트랙터", ownership_type="OWNED", usage_hours=1,
                   rate_basis="HOUR", unit_rate_amount=5000, total_cost_amount=5000)
    plan = rf.insert("work_plan", crop_cycle_id=cid, assignee_id=fwid, expected_cost_amount=7000)
    crop = rf.insert("crop_master")
    photo = rf.insert("work_log_photo", work_log_id=lid, user_id=fwid, created_by=fwid)
    harvest = rows("SELECT harvest_log_id FROM harvest_log WHERE crop_cycle_id = %s", (cid,))[0]["harvest_log_id"]
    # QA-D-081 (WO-414): W4 (Extended) records the worker may reach, built like tests/qa/test_permission_matrix.py (the
    # worker is the author of what he may edit; the disposal is his own request, evidence is author-bound for him)
    from psycopg2.extras import Json

    def code(group: str, detail_code: str):
        return rows("""SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                        WHERE c.category_group = %s AND d.detail_code = %s""", (group, detail_code))[0]["detail_id"]

    day = dt.date(2027, 5, 10)
    obs = rf.insert("growth_observation", crop_cycle_id=cid, observed_date=day, plant_height_cm=20, created_by=fwid,
                    growth_stage_detail_id=code("GROWTH_STAGE", "RICE-STAGE-ROOTING"))
    pest = rf.insert("pest_disease_log", crop_cycle_id=cid, pest_detail_id=code("PEST_TYPE", "BLAST"), occurred_date=day,
                     severity_level="MEDIUM", created_by=fwid)
    dis = rf.insert("disaster_log", crop_cycle_id=cid, field_id=c["field_id"], start_date=day, damaged_area_m2=100,
                    disaster_detail_id=code("DISASTER_TYPE", "TYPHOON"), estimated_loss_amount=300000, created_by=fwid)
    lot = rf.insert("storage_lot", crop_cycle_id=cid, initial_qty=100, unit="kg", stored_at=day, created_by=fwid)
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="INBOUND", txn_qty=100, txn_date=day)
    txn = rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="DISPOSAL", txn_qty=1, txn_date=day,
                    reason="x", approval_status="PENDING", created_by=fwid)
    ai = rf.insert("ai_response_log", feature_code="PEST_ADVICE", crop_cycle_id=cid, user_id=fwid, review_status="DRAFT",
                   confidence_level="B", response_text='{"summary":"s","probable_causes":[],"checks":[]}',
                   referenced_entities=Json({"pest_log_id": str(pest["pest_log_id"])}))
    w4 = {
        "observation_id": obs["observation_id"], "pest_log_id": pest["pest_log_id"],
        "disaster_log_id": dis["disaster_log_id"], "storage_lot_id": lot["storage_lot_id"],
        "inventory_txn_id": txn["inventory_txn_id"], "response_id": ai["response_id"],
    }
    return {**w4,
        "farm_business_id": world["fid"], "crop_cycle_id": cid, "work_log_id": lid, "material_usage_id": mat["input_usage_id"],
        "labor_usage_id": lab["labor_usage_id"], "equipment_usage_id": eq["equipment_usage_id"],
        "work_plan_id": plan["work_plan_id"], "harvest_log_id": harvest, "field_id": c["field_id"],
        "plot_id": rf.insert("field_plot", field_id=c["field_id"])["plot_id"], "crop_id": crop["crop_id"],
        "work_code_id": rf.insert("work_code")["work_code_id"], "detail_id": rf.insert("code_detail")["detail_id"],
        "variety_id": rf.insert("crop_variety", crop_id=crop["crop_id"])["variety_id"], "photo_id": photo["photo_id"],
        "sales_log_id": _sale["sales_log_id"], "settlement_log_id": st["settlement_log_id"],
        "tractor_code_id": rows(
            """SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
                WHERE cc.category_group = 'EQUIPMENT_TYPE' AND cd.detail_code = 'TRACTOR'""")[0]["detail_id"],
    }


# @trace FR-AUTH-04
@tc("TC-FR-AUTH-04-01-IT", "TC-FR-AUTH-04-04-IT")
def test_no_route_a_field_worker_may_call_returns_a_money_key(tc, client, world, seed, fw_scene, monkeypatch):
    """Recursive search of every response (2xx and errors alike) of every route the seed lets FIELD_WORKER reach."""
    # QA-D-081 (WO-414): the AI advice route needs a model; the offline stub answers it (no network, ADR-0158)
    from app.integrations.llm import StubLlmClient

    monkeypatch.setattr(client.app.state, "llm_client", StubLlmClient(), raising=False)
    probed: list[str] = []
    unresolved: list[str] = []
    leaks: list[str] = []
    for ri, _mod in routes_with_module(client.app):
        reach = ("FIELD_WORKER" in expected_allowed(seed, ri.codes)) if ri.codes else (
            ri.method == "GET" and ri.path in NO_PARAM_UNGUARDED_GETS)
        if not reach:
            continue
        path = fill_path(ri.path, fw_scene)
        if path is None:
            unresolved.append(f"{ri.method} {ri.path}")
            continue
        r = call(client, ri.method, path, world["h"]["FIELD_WORKER"], farm=world["fid"])
        probed.append(f"{ri.method} {ri.path} {r.status_code}")
        b = body_of(r)
        hits = money_paths(b)
        if hits:
            leaks.append(f"{ri.method} {ri.path} -> {r.status_code}: {hits}")
        assert r.status_code < 500, (ri.method, ri.path, r.status_code, r.text[:200])
    assert not unresolved, f"add resolvers: {unresolved}"
    assert len(probed) >= 40, probed
    assert not leaks, "\n".join(leaks)


# @trace FR-AUTH-04
@tc("TC-FR-AUTH-04-01-IT", "TC-FR-AUTH-04-04-IT")
@pytest.mark.parametrize("path", [
    "/api/v1/dashboard/metrics", "/api/v1/cost-logs", "/api/v1/cost-logs/summary", "/api/v1/sales-logs",
    "/api/v1/sales-logs/channel-summary", "/api/v1/approvals/pending", "/api/v1/labor/cost-summary",
    "/api/v1/materials/cost-summary", "/api/v1/equipment/cost-summary", "/api/v1/equipment-usages",
    "/api/v1/crop-cycles/{crop_cycle_id}/profit-summary", "/api/v1/settlements/{settlement_log_id}",
    "/api/v1/materials/stock", "/api/v1/labor/standard-rates",
])
def test_money_reads_are_refused_to_a_field_worker_without_naming_money(tc, path, client, world, fw_scene):
    p = fill_path(path, fw_scene)
    r = client.get(p, params={"farm_business_id": str(world["fid"]), "crop_cycle_id": fw_scene["crop_cycle_id"],
                              "scope": "farm_business"}, headers=world["h"]["FIELD_WORKER"])
    if path.endswith("/approvals/pending"):
        # WO-413 (ADR-0063 item 4, ADR-0180 section 3, QA-D-066): was ``assert is_denied(r)``; a member without an approval
        # right now gets 200 and an empty list, which still shows no item and no money key
        assert r.status_code == 200 and r.json()["items"] == [], (path, r.status_code, r.text[:200])
    else:
        assert is_denied(r), (path, r.status_code, r.text[:200])
    assert not money_paths(body_of(r))


# @trace FR-AUTH-04
@tc("TC-FR-AUTH-04-01-IT", "TC-FR-AUTH-04-04-IT")
def test_the_scene_really_holds_money_that_the_other_roles_see(tc, client, world, fw_scene):
    """Not vacuous: where the owner reads money keys, the field worker's response has none (same rows, same cycle)."""
    cid = fw_scene["crop_cycle_id"]
    q = {"farm_business_id": str(world["fid"])}
    owner, fw = world["h"]["FARM_OWNER"], world["h"]["FIELD_WORKER"]
    pairs = [
        (f"/api/v1/crop-cycles/{cid}", {}),
        ("/api/v1/work-plans", {"crop_cycle_id": cid}),
        (f"/api/v1/work-logs/{fw_scene['work_log_id']}", {}),
        ("/api/v1/harvest-logs", {"crop_cycle_id": cid}),
    ]
    seen_by_owner = 0
    for path, extra in pairs:
        ro = client.get(path, params={**q, **extra}, headers=owner)
        rf_ = client.get(path, params={**q, **extra}, headers=fw)
        assert ro.status_code == 200 and rf_.status_code == 200, (path, ro.status_code, rf_.status_code)
        seen_by_owner += len(money_paths(body_of(ro)))
        assert not money_paths(body_of(rf_)), (path, money_paths(body_of(rf_)))
    assert seen_by_owner >= 2, "the scene carries no money the owner can see: the probes above prove nothing"
    # the money lists of the usage routes: owner sees prices/costs, a field worker has no read right at all
    for kind in ("labor", "materials", "equipment"):
        ro = client.get(f"/api/v1/work-logs/{fw_scene['work_log_id']}/{kind}", params=q, headers=owner)
        assert ro.status_code == 200 and money_paths(body_of(ro)), (kind, ro.status_code)


def usage_body(kind: str, scene: dict) -> dict:
    return {
        "labor": {"labor_type": "SELF", "paid_yn": False, "work_days": 1},
        "materials": {"material_type": "SEED", "material_name": "종자", "quantity": 1, "unit": "kg",
                      "unit_price_type": "STANDARD"},
        "equipment": {"equipment_code_id": str(scene["tractor_code_id"]), "ownership_type": "OWNED", "usage_hours": 1},
    }[kind]


# @trace FR-AUTH-04
@tc("TC-FR-AUTH-04-01-IT", "TC-FR-AUTH-04-04-IT")
@pytest.mark.parametrize("kind", ["labor", "materials", "equipment"])
def test_what_a_field_worker_writes_comes_back_without_money_while_the_owner_gets_it(tc, kind, client, world, fw_scene):
    q = {"farm_business_id": str(world["fid"])}
    path = f"/api/v1/work-logs/{fw_scene['work_log_id']}/{kind}"
    h = world["h"]["FIELD_WORKER"]
    r = client.post(path, params=q, json=usage_body(kind, fw_scene), headers={**h, "Idempotency-Key": key()})
    assert r.status_code == 201, (kind, r.status_code, r.text[:300])
    assert not money_paths(body_of(r)), money_paths(body_of(r))
    ro = client.post(path, params=q, json=usage_body(kind, fw_scene),
                     headers={**world["h"]["FARM_OWNER"], "Idempotency-Key": key()})
    assert ro.status_code == 201 and money_paths(body_of(ro)), (kind, ro.status_code, ro.text[:300])


MONEY_FIELDS = {
    "labor": ["unit_rate_amount"],
    "materials": ["unit_price_amount"],
    "equipment": ["unit_rate_amount"],
}


# @trace FR-AUTH-04
@tc("TC-FR-AUTH-04-01-IT", "TC-FR-AUTH-04-04-IT")
@pytest.mark.parametrize("kind", ["labor", "materials", "equipment"])
@pytest.mark.parametrize("mode", ["create", "correct"])
def test_a_money_field_sent_by_a_field_worker_is_403_and_changes_nothing(tc, kind, mode, client, world, fw_scene, rows):
    q = {"farm_business_id": str(world["fid"])}
    h = {**world["h"]["FIELD_WORKER"], "Idempotency-Key": key()}
    table = {"labor": "labor_usage", "materials": "input_usage", "equipment": "equipment_usage"}[kind]
    before = rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]
    for field in MONEY_FIELDS[kind]:
        if mode == "create":
            body = {**usage_body(kind, fw_scene), field: 12345}
            r = client.post(f"/api/v1/work-logs/{fw_scene['work_log_id']}/{kind}", params=q, json=body, headers=h)
        else:
            pk = {"labor": "labor_usage_id", "materials": "material_usage_id", "equipment": "equipment_usage_id"}[kind]
            url = {"labor": "labor-usages", "materials": "material-usages", "equipment": "equipment-usages"}[kind]
            r = client.patch(f"/api/v1/{url}/{fw_scene[pk]}", params=q, json={field: 12345, "reason": "정정"}, headers=h)
        assert is_denied(r), (kind, mode, field, r.status_code, r.text[:300])
        codes = {fe.get("code") for fe in body_of(r).get("field_errors", [])}
        assert "money_not_allowed" in codes, codes
        assert not money_paths({k: v for k, v in body_of(r).items() if k != "field_errors"})
    assert rows(f"SELECT count(*) AS n FROM {table}")[0]["n"] == before


# @trace FR-AUTH-04
@tc("TC-FR-AUTH-04-01-IT", "TC-FR-AUTH-04-04-IT")
@pytest.mark.parametrize("method,path,body", [
    ("POST", "/api/v1/sales-logs", {"unit_price_amount": 1}),
    ("POST", "/api/v1/cost-logs", {"amount": 1}),
    ("POST", "/api/v1/settlements/{settlement_log_id}/payments", {"paid_amount": 1}),
    ("PATCH", "/api/v1/crop-cycles/{crop_cycle_id}", {"target_revenue_amount": 1}),
])
def test_money_writes_without_the_right_are_refused_before_the_body_is_read(tc, method, path, body, client, world, fw_scene):
    r = call(client, method, fill_path(path, fw_scene), world["h"]["FIELD_WORKER"], farm=world["fid"], json=body)
    assert is_denied(r), (method, path, r.status_code, r.text[:200])


# @trace FR-AUTH-04
@tc("TC-FR-AUTH-04-01-IT")
def test_the_money_scanner_finds_leaks_at_any_depth_and_ignores_ids_and_flags(tc):
    leaky = {"items": [{"sales": {"unit_price_amount": None}}, {"x": [{"net_profit_amount": 1}]}], "profit_rate_pct": 2}
    assert sorted(p.rsplit(".", 1)[-1] for p in money_paths(leaky)) == [
        "net_profit_amount", "profit_rate_pct", "unit_price_amount"]
    clean = {"paid_yn": True, "cost_log_id": "x", "cost_log_ids": [], "unit_price_type": "ACTUAL", "pay_basis": "DAY",
             "work_days": 1, "planned_date": "2027-01-01"}
    assert money_paths(clean) == []
