"""API halves of the two display NFRs (WO-505): every response that carries external data shows its source and review status
(TC-NFR-DATASRC-01-01(E2E)), every AI response shows ``confidence_level`` and the disclaimer (TC-NFR-PEST-01-01(E2E)).
The screen halves are Playwright specs in tests/frontend/e2e/nfr/. The same TC-ID appears in both JUnit files: the worst result wins
(QA-D-028), so a case passes only when its API half and its screen half both pass.

Inventories are taken from the code (not typed from memory), so a new endpoint or a new table that carries an external source
fails the inventory test until its response is covered here.
"""
from __future__ import annotations

import re
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
APP = ROOT / "backend" / "app"


@pytest.fixture(scope="module")
def world(nfr_world):
    return nfr_world


def _source(world, status: str) -> dict:
    return world.rf.insert("data_source_registry", review_status=status, source_name="NFR 출처 " + uuid.uuid4().hex[:6])


def _risk_body(world, source: dict) -> dict:
    crop = world.rf.insert("crop_master")
    return {"crop_id": str(crop["crop_id"]), "observed_date": "2027-05-10", "market_price": 2100,
            "price_source": "수기 입력(시장 조사)", "price_source_id": str(source["source_id"]), "internal_cost_per_kg": 1800,
            "target_price": 2500, "risk_type": "PRICE_DROP", "risk_level": "MEDIUM", "note": "NFR DATASRC"}


def _call(world, method, path, role="FARM_OWNER", **kw):
    h = dict(world.headers[role])
    h["Idempotency-Key"] = "nfr-ds-" + uuid.uuid4().hex
    params = {"farm_business_id": str(world.farm), **kw.pop("params", {})}
    return world.client.request(method, "/api/v1" + path, headers=h, params=params, **kw)


# ---------------------------------------------------------------------------------------------- DATASRC


def test_TC_NFR_DATASRC_01_01_E2E_inventory_of_external_data_tables_and_endpoints_comes_from_the_code():
    # tables that hold an external source reference: every DDL foreign key to data_source_registry
    tables = set()
    for ddl in (ROOT / "database" / "ddl").glob("*.sql"):
        text = ddl.read_text(encoding="utf-8")
        for m in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\);", text, re.S):
            if "REFERENCES data_source_registry" in m.group(2):
                tables.add(m.group(1))
    assert tables == {"weather_data", "market_risk_log"}, tables
    # modules that build a ``source`` object / badge for a response
    users = {p.parent.name for p in (APP / "modules").glob("*/*.py") if re.search(r"\b(source_object|source_objects|source_badge)\b", p.read_text(encoding="utf-8"))}
    assert users == {"market_risk", "data_source_ext"}, users
    # weather_data has no endpoint and no screen: nothing external-from-weather is displayed (inventory is complete)
    assert not [p for p in (APP / "modules").rglob("*.py") if "weather_data" in p.read_text(encoding="utf-8")]
    routes = (APP / "modules" / "market_risk" / "router.py").read_text(encoding="utf-8")
    assert len(re.findall(r"@router\.(get|post|patch)\(\"/market-risks", routes)) == 5  # create, list, one, patch, cancel


@pytest.mark.parametrize("status", ["PENDING_REVIEW", "RESTRICTED_USE", "APPROVED"])
def test_TC_NFR_DATASRC_01_01_E2E_every_market_risk_response_carries_source_and_review_status(world, status):
    src = _source(world, status)
    r = _call(world, "POST", "/market-risks", json=_risk_body(world, src))
    assert r.status_code == 201, r.text[:200]
    created = r.json()
    risk_id = created["risk_id"]
    want = {"source_id": str(src["source_id"]), "source_name": src["source_name"], "license_type": src["license_type"], "review_status": status}
    responses = {"POST": created}
    one = _call(world, "GET", f"/market-risks/{risk_id}")
    assert one.status_code == 200
    responses["GET one"] = one.json()
    lst = _call(world, "GET", "/market-risks")
    assert lst.status_code == 200
    mine = [i for i in lst.json()["items"] if i["risk_id"] == risk_id]
    assert len(mine) == 1
    responses["GET list item"] = mine[0]
    patched = _call(world, "PATCH", f"/market-risks/{risk_id}", json={"note": "정정", "reason": "NFR 정정 사유"})
    assert patched.status_code == 200, patched.text[:200]
    responses["PATCH"] = patched.json()
    for where, body in responses.items():
        assert body.get("source") == want, (where, body.get("source"))
    # every row of the list, not only ours, has the source object (no row without a badge)
    assert all(i.get("source") is None or set(i["source"]) == set(want) for i in lst.json()["items"])
    assert all(i["source"] is not None for i in lst.json()["items"] if i["risk_id"] == risk_id)
    cancelled = _call(world, "POST", f"/market-risks/{risk_id}/cancel", json={"reason": "NFR 취소 사유"})
    assert cancelled.status_code == 200, cancelled.text[:200]
    assert cancelled.json().get("source") == want


def test_TC_NFR_DATASRC_01_01_E2E_every_role_that_can_read_a_risk_sees_the_source_and_the_registry_row_shows_its_status(world):
    src = _source(world, "RESTRICTED_USE")
    created = _call(world, "POST", "/market-risks", json=_risk_body(world, src)).json()
    seen = 0
    for role in ("FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = _call(world, "GET", f"/market-risks/{created['risk_id']}", role=role)
        if r.status_code == 200:
            assert r.json()["source"]["review_status"] == "RESTRICTED_USE", role
            seen += 1
    assert seen >= 3, seen
    reg = _call(world, "GET", f"/data-sources/{src['source_id']}", role="FARM_OWNER")
    assert reg.status_code == 200 and reg.json()["review_status"] == "RESTRICTED_USE"
    assert {"source_name", "license_type", "review_status"} <= set(reg.json())
    assert any(i["review_status"] == "RESTRICTED_USE" for i in _call(world, "GET", "/data-sources").json()["items"])


# ---------------------------------------------------------------------------------------------- PEST

AI_KEYS = ("confidence_level", "disclaimer")


def _ask(world, role="FARM_OWNER"):
    return world.client.post(f"/api/v1/pest-logs/{world.ids['pest_log_id']}/ai-advice", params={"farm_business_id": str(world.farm)},
                             headers=world.headers[role])


def _has(body: dict, where: str):
    assert body.get("confidence_level") in ("A", "B", "C"), (where, body.get("confidence_level"))
    assert isinstance(body.get("disclaimer"), str) and len(body["disclaimer"]) >= 10, (where, body.get("disclaimer"))
    assert body.get("is_reference_only") is True, where


def test_TC_NFR_PEST_01_01_E2E_inventory_of_ai_endpoints_comes_from_the_code():
    routes = (APP / "modules" / "pest_ai" / "router.py").read_text(encoding="utf-8")
    found = sorted(re.findall(r"@router\.(get|post|patch)\(\"([^\"]+)\"", routes))
    assert found == sorted([("post", "/pest-logs/{pest_log_id}/ai-advice"), ("get", "/ai-responses/{response_id}"),
                            ("patch", "/ai-responses/{response_id}/review"), ("get", "/ai-responses/{response_id}/review-history"),
                            ("post", "/ai-responses/{response_id}/feedback")])
    # no other module produces an AI response: only pest_ai writes ai_response_log
    writers = {p.parent.name for p in (APP / "modules").glob("*/*.py") if "INSERT INTO ai_response_log" in p.read_text(encoding="utf-8")}
    assert writers <= {"pest_ai"}, writers


def test_TC_NFR_PEST_01_01_E2E_every_ai_response_shape_has_confidence_and_disclaimer(world):
    first = _ask(world)
    assert first.status_code in (200, 201), first.text[:200]
    adv = first.json()
    _has(adv, "POST ai-advice (new)")
    rid = adv["response_id"]
    again = _ask(world)  # duplicate inside the window -> the stored advice again (reused=true)
    assert again.status_code in (200, 201) and again.json()["reused"] is True and again.json()["response_id"] == rid
    _has(again.json(), "POST ai-advice (reused)")
    assert adv["review_status"] == "DRAFT" and adv["reused"] is False  # a fresh advice is a draft, never "reviewed"
    got = world.client.get(f"/api/v1/ai-responses/{rid}", params={"farm_business_id": str(world.farm)}, headers=world.headers["FARM_MANAGER"])
    assert got.status_code == 200
    _has(got.json(), "GET ai-response (DRAFT)")
    local = world.client.patch(f"/api/v1/ai-responses/{rid}/review", params={"farm_business_id": str(world.farm)},
                               headers=world.headers["FARM_MANAGER"],
                               json={"review_status": "LOCAL_CENTER_REVIEW_REQUIRED", "reason": "NFR 검토 단계"})
    assert local.status_code == 200, local.text[:200]
    _has(local.json(), "PATCH review (not yet confirmed)")
    done = world.client.patch(f"/api/v1/ai-responses/{rid}/review", params={"farm_business_id": str(world.farm)},
                              headers=world.headers["FARM_MANAGER"],
                              json={"review_status": "REVIEWED", "reason": "NFR 공식 자료 확인",
                                    "source_ref": {"institution": "농촌진흥청", "document_name": "벼 병해충 방제 지침", "confirmed_date": "2026-01-02"}})
    assert done.status_code == 200, done.text[:200]
    _has(done.json(), "PATCH review (REVIEWED)")
    assert done.json()["review_status"] == "REVIEWED"
    hist = world.client.get(f"/api/v1/ai-responses/{rid}/review-history", params={"farm_business_id": str(world.farm)},
                            headers=world.headers["FARM_MANAGER"])
    assert hist.status_code == 200
    fb = world.client.post(f"/api/v1/ai-responses/{rid}/feedback", params={"farm_business_id": str(world.farm)},
                           headers=world.headers["FARM_OWNER"], json={"rating": "HELPFUL"})
    assert fb.status_code == 201, fb.text[:200]
    # the advice shown inside the pest log detail (the summary the screens render) carries both as well
    detail = world.client.get(f"/api/v1/pest-logs/{world.ids['pest_log_id']}", params={"farm_business_id": str(world.farm)},
                              headers=world.headers["FARM_OWNER"])
    assert detail.status_code == 200
    summary = detail.json().get("ai_advice")
    assert summary, detail.json().keys()
    assert summary["confidence_level"] in ("A", "B", "C") and summary["disclaimer"] and summary["is_reference_only"] is True


def test_TC_NFR_PEST_01_01_E2E_a_503_answer_carries_no_advice_so_there_is_no_confidence_to_show(world):
    """Stub mode with no model: ``AI_UNAVAILABLE`` has no advice, therefore no confidence level; it must say so plainly and must
    not invent one. (Reason recorded for the RESULT: the NFR covers shown advice, not the absence of advice.)"""
    from app.integrations.llm import UnavailableLlmClient

    keep = world.app.state.llm_client
    world.app.state.llm_client = UnavailableLlmClient()
    try:
        other = world.rf.insert("pest_disease_log", crop_cycle_id=world.cycle["crop_cycle_id"],
                                pest_detail_id=world.rf.insert("code_detail")["detail_id"], occurred_date="2027-05-11",
                                severity_level="LOW", created_by=world.users["FIELD_WORKER"]["app_user_id"])
        r = world.client.post(f"/api/v1/pest-logs/{other['pest_log_id']}/ai-advice", params={"farm_business_id": str(world.farm)},
                              headers=world.headers["FARM_OWNER"])
    finally:
        world.app.state.llm_client = keep
    assert r.status_code == 503, r.text[:200]
    body = r.json()
    assert "confidence_level" not in body and "response_text" not in body
    assert any(f.get("code") == "AI_UNAVAILABLE" for f in body.get("field_errors", []))
