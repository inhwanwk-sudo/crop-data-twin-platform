"""Market-risk records: create, correct, cancel, read (WO-411; FR-RISK-01, FR-RISK-02, FR-RISK-04; ADR-0016/0052/0056).

Seed (DDL 18): MARKET_RISK_CREATE = FARM_OWNER, SALES_MANAGER; MARKET_RISK_VIEW = FARM_OWNER, FARM_MANAGER, SALES_MANAGER.
FIELD_WORKER, ACCOUNT_MANAGER, CONSULTANT and SYS_ADMIN hold neither code. The case RISK-02-07 lists every role as denied
for ``GET /market-risks`` (an unresolved placeholder in the generated case, contradicting RISK-02-01 and RISK-04-01):
these tests follow the seed and the API spec (RESULT-WO-411, section 5).
"""
from __future__ import annotations

import uuid

import pytest
from mr_tcmark import NOBODY, field_errors, tc

CREATE = ["FARM_OWNER", "SALES_MANAGER"]
VIEW = ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER"]
NO_CREATE = ["FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN", "LONELY_FO"]
NO_VIEW = ["FIELD_WORKER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN", "LONELY_FO"]  # no right in any account
FOREIGN = "OTHER_FO"  # a full owner of another account: refused for this account's records only
RISKS = "/market-risks"


def _count(rows) -> int:
    return rows("SELECT count(*) AS n FROM market_risk_log")[0]["n"]


def _db(rows, risk_id) -> dict:
    return rows("SELECT * FROM market_risk_log WHERE risk_id = %s", (str(risk_id),))[0]


# ================================================================ POST
@tc("TC-FR-RISK-01-03-IT", "TC-FR-RISK-02-05-IT", "TC-FR-RISK-04-04-IT")
@pytest.mark.parametrize("role", CREATE)
def test_create_happy(tc, api, rows, audits, good, src, role):
    r = api("POST", RISKS, role, json=good(src))
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["risk_id"] and j["cancelled_at"] is None
    assert float(j["market_price"]) == 2100 and j["risk_level"] == "MEDIUM" and j["risk_type"] == "PRICE_DROP"
    assert j["observed_date"] == "2027-05-10" and j["price_source"] == "수기 입력(시장 조사)"
    assert j["source"] == {"source_id": str(src["source_id"]), "source_name": src["source_name"],
                           "license_type": src["license_type"], "review_status": "APPROVED"}
    gap = j["reference_gap"]
    assert gap["cost_gap_pct"] == pytest.approx(-14.29) and gap["target_gap_pct"] == pytest.approx(19.05)
    db = _db(rows, j["risk_id"])
    assert str(db["created_by"]) and str(db["price_source_id"]) == str(src["source_id"]) and db["cancelled_at"] is None
    a = audits(j["risk_id"], "CREATE")
    assert len(a) == 1 and a[0]["before_value"] is None and a[0]["actor_role"] == role


@tc("TC-FR-RISK-01-03-IT")
def test_create_optional_fields_and_decision_action(tc, api, rows, good, src):
    body = good(src, risk_level="__omit__", risk_type="__omit__", note="__omit__", internal_cost_per_kg="__omit__",
                target_price="__omit__", decision_action="REVIEW_CONTRACT")
    r = api("POST", RISKS, json=body)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["risk_level"] is None and j["decision_action"] == "REVIEW_CONTRACT"
    assert j["reference_gap"]["cost_gap_pct"] is None and j["reference_gap"]["target_gap_pct"] is None
    assert _db(rows, j["risk_id"])["risk_level"] is None


@tc("TC-FR-RISK-01-04-IT", "TC-FR-RISK-02-06-IT", "TC-FR-RISK-04-05-IT")
@pytest.mark.parametrize("missing", ["crop_id", "observed_date", "market_price", "price_source", "price_source_id"])
def test_create_required_field_missing_is_400(tc, api, rows, good, src, missing):
    n = _count(rows)
    r = api("POST", RISKS, json=good(src, **{missing: "__omit__"}))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert missing in field_errors(r)
    assert _count(rows) == n


@tc("TC-FR-RISK-01-04-IT", "TC-FR-RISK-02-06-IT", "TC-FR-RISK-04-05-IT")
@pytest.mark.parametrize(
    "field,value",
    [("crop_id", "not-a-uuid"), ("crop_id", NOBODY), ("observed_date", "2027-13-40"), ("observed_date", ""),
     ("observed_date", 20270510), ("market_price", -1), ("market_price", 0), ("market_price", "abc"),
     ("market_price", None), ("market_price", True), ("price_source", ""), ("price_source", "   "),
     ("price_source_id", "not-a-uuid"), ("internal_cost_per_kg", -1), ("target_price", -1),
     ("risk_type", "테스트"), ("risk_level", "테스트"), ("risk_level", "high"), ("decision_action", "테스트"),
     ("decision_action", ""), ("note", ""), ("crop_cycle_id", "bad-cycle-id"), ("unknown_field", 1),
     ("cancelled_at", "2027-01-01T00:00:00Z"), ("created_by", NOBODY)],
)
def test_create_bad_value_is_400(tc, api, rows, good, src, field, value):
    n = _count(rows)
    r = api("POST", RISKS, json=good(src, **{field: value}))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in field_errors(r), r.json()
    assert _count(rows) == n


@tc("TC-FR-RISK-01-16-IT")
def test_prohibited_source_cannot_be_chosen(tc, api, rows, good, mk_source):
    n = _count(rows)
    r = api("POST", RISKS, json=good(mk_source("PROHIBITED")))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert "price_source_id" in field_errors(r)
    assert _count(rows) == n


@tc("TC-FR-RISK-01-16-IT")
@pytest.mark.parametrize("status", ["PENDING_REVIEW", "RESTRICTED_USE", "APPROVED"])
def test_other_review_states_can_be_chosen_and_are_shown(tc, api, good, mk_source, status):
    s = mk_source(status)
    r = api("POST", RISKS, json=good(s))
    assert r.status_code == 201, r.text
    assert r.json()["source"]["review_status"] == status


@tc("TC-FR-RISK-01-16-IT")
def test_unknown_source_id_is_404(tc, api, rows, good, src):
    n = _count(rows)
    r = api("POST", RISKS, json=good(src, price_source_id=NOBODY))
    assert r.status_code == 404, r.text
    assert _count(rows) == n


@tc("TC-FR-RISK-01-14-IT")
def test_create_for_a_cycle_derives_the_crop_and_uses_the_unit_cost(tc, api, rows, good, src, mk_cycle, mk_money):
    cycle = mk_cycle()
    mk_money(cycle, 3_000_000, 3_000)
    uc = api("GET", f"/crop-cycles/{cycle['crop_cycle_id']}/unit-cost")
    assert uc.status_code == 200, uc.text
    cost = uc.json()["internal_cost_per_kg"]
    assert cost == pytest.approx(1000)
    body = good(src, crop_id="__omit__", crop_cycle_id=cycle["crop_cycle_id"], market_price=2100,
                internal_cost_per_kg=cost, risk_level="LOW", target_price="__omit__")
    r = api("POST", RISKS, json=body)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["crop_cycle_id"] == cycle["crop_cycle_id"] and str(j["crop_id"]) == str(cycle["crop_id"])
    assert j["reference_gap"]["cost_gap_pct"] == pytest.approx(-52.38)  # (1000 - 2100) / 2100
    assert j["reference_gap"]["market_below_cost"] is False
    assert _db(rows, j["risk_id"])["crop_cycle_id"] == cycle["crop_cycle_id"]


@tc("TC-FR-RISK-01-14-IT")
def test_cycle_and_crop_must_agree_and_the_cycle_must_be_in_the_account(tc, api, good, src, mk_cycle, mk_crop):
    cycle = mk_cycle()
    other_crop = mk_crop()
    r = api("POST", RISKS, json=good(src, crop=other_crop, crop_cycle_id=cycle["crop_cycle_id"]))
    assert r.status_code == 400 and "crop_id" in field_errors(r), r.text
    foreign = mk_cycle("B")
    r = api("POST", RISKS, json=good(src, crop_id="__omit__", crop_cycle_id=foreign["crop_cycle_id"]))
    assert r.status_code == 403, r.text
    ghost = "2027-NOSUCH-RICE-V1-TRANSPLANT_GENERAL-0001"
    r = api("POST", RISKS, json=good(src, crop_id="__omit__", crop_cycle_id=ghost))
    assert r.status_code in (400, 403, 404), r.text  # nothing to disclose about an unknown cycle


@tc("TC-FR-RISK-01-09-IT", "TC-FR-RISK-02-02-IT")
@pytest.mark.parametrize("role", NO_CREATE)
def test_create_patch_cancel_denied_roles_are_403(tc, api, rows, good, src, mk_risk, role):
    risk = mk_risk()
    n = _count(rows)
    before = _db(rows, risk["risk_id"])
    assert api("POST", RISKS, role, json=good(src)).status_code == 403
    assert api("PATCH", f"{RISKS}/{risk['risk_id']}", role, json={"note": "x", "reason": "사유"}).status_code == 403
    assert api("POST", f"{RISKS}/{risk['risk_id']}/cancel", role, json={"reason": "사유"}).status_code == 403
    assert _count(rows) == n and _db(rows, risk["risk_id"]) == before


@tc("TC-FR-RISK-01-03-IT")
def test_create_without_token_is_401_and_unnamed_farm_of_two_accounts_is_400(tc, client, api, good, src, world):
    assert client.post("/api/v1/market-risks", json=good(src)).status_code == 401
    r = api("POST", RISKS, "BOTH_FO", json=good(src))  # a member of two accounts must name one (no cycle to say it)
    assert r.status_code == 400 and "farm_business_id" in field_errors(r), r.text
    r = api("POST", RISKS, "BOTH_FO", json=good(src), params={"farm_business_id": str(world["fid"])})
    assert r.status_code == 201, r.text
    r = api("POST", RISKS, "OTHER_FO", json=good(src), params={"farm_business_id": str(world["fid"])})
    assert r.status_code == 403, r.text


# ================================================================ GET one
@tc("TC-FR-RISK-04-01-IT")
@pytest.mark.parametrize("role", VIEW)
def test_get_one_happy(tc, api, mk_risk, src, role):
    risk = mk_risk(source=src, risk_level="HIGH")
    r = api("GET", f"{RISKS}/{risk['risk_id']}", role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["risk_id"] == risk["risk_id"] and j["risk_level"] == "HIGH" and float(j["market_price"]) == 2100
    assert j["source"]["source_id"] == str(src["source_id"]) and j["source"]["review_status"] == "APPROVED"
    assert set(j["source"]) == {"source_id", "source_name", "license_type", "review_status"}
    assert j["reference_gap"]["target_gap_pct"] == pytest.approx(19.05)


@tc("TC-FR-RISK-04-06-IT")
@pytest.mark.parametrize("role", NO_VIEW + [FOREIGN])
def test_get_one_denied(tc, api, mk_risk, role):
    risk = mk_risk()
    r = api("GET", f"{RISKS}/{risk['risk_id']}", role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text


@tc("TC-FR-RISK-04-06-IT")
def test_get_one_unknown_foreign_and_malformed_ids(tc, api, mk_risk):
    risk = mk_risk()
    assert api("GET", f"{RISKS}/{NOBODY}", "OTHER_FO").status_code == 403  # same answer as another account's record
    assert api("GET", f"{RISKS}/{NOBODY}", "FARM_OWNER").status_code == 403
    assert api("GET", f"{RISKS}/{risk['risk_id']}", "OTHER_FO").status_code == 403
    assert api("GET", f"{RISKS}/not-a-uuid", "FARM_OWNER").status_code == 404
    r = api("GET", f"{RISKS}/{risk['risk_id']}", "FARM_OWNER", params={"farm_business_id": str(uuid.uuid4())})
    assert r.status_code == 403  # a named account that is not the record's


@tc("TC-FR-RISK-04-01-IT")
def test_get_one_of_a_cancelled_record_shows_the_cancel(tc, api, mk_risk):
    risk = mk_risk()
    assert api("POST", f"{RISKS}/{risk['risk_id']}/cancel", json={"reason": "잘못 입력"}).status_code == 200
    j = api("GET", f"{RISKS}/{risk['risk_id']}", "FARM_MANAGER").json()
    assert j["cancelled_at"] and j["cancel_reason"] == "잘못 입력" and j["cancelled_by"]


# ================================================================ GET list
@tc("TC-FR-RISK-01-02-IT", "TC-FR-RISK-02-01-IT")
@pytest.mark.parametrize("role", VIEW)
def test_list_happy_with_filters(tc, api, mk_risk, mk_source, mk_cycle, mk_crop, role):
    s = mk_source("RESTRICTED_USE")
    cycle = mk_cycle()
    a = mk_risk(source=s, crop_id="__omit__", crop_cycle_id=cycle["crop_cycle_id"], risk_level="HIGH")
    b = mk_risk(source=s, crop_id="__omit__", crop_cycle_id=cycle["crop_cycle_id"], risk_level="LOW",
                observed_date="2027-06-01")
    r = api("GET", RISKS, role, params={"crop_cycle_id": cycle["crop_cycle_id"]})
    assert r.status_code == 200, r.text
    j = r.json()
    assert [i["risk_id"] for i in j["items"]] == [b["risk_id"], a["risk_id"]]  # newest observation first
    assert j["total"] == 2 and j["limit"] == 100 and j["offset"] == 0
    assert j["items"][0]["source"]["review_status"] == "RESTRICTED_USE"
    assert set(j["items"][0]["source"]) == {"source_id", "source_name", "license_type", "review_status"}
    hi = api("GET", RISKS, role, params={"crop_cycle_id": cycle["crop_cycle_id"], "risk_level": "HIGH"}).json()
    assert [i["risk_id"] for i in hi["items"]] == [a["risk_id"]]
    by_crop = api("GET", RISKS, role, params={"crop_id": str(cycle["crop_id"])}).json()
    assert {i["risk_id"] for i in by_crop["items"]} == {a["risk_id"], b["risk_id"]}
    none = api("GET", RISKS, role, params={"crop_id": str(mk_crop()["crop_id"])}).json()
    assert none["items"] == [] and none["total"] == 0


@tc("TC-FR-RISK-02-01-IT")
def test_list_leaves_cancelled_records_out_and_pages(tc, api, mk_risk, mk_cycle):
    cycle = mk_cycle()
    made = [mk_risk(crop_id="__omit__", crop_cycle_id=cycle["crop_cycle_id"], observed_date=f"2027-05-0{d}")
            for d in (1, 2, 3)]
    assert api("POST", f"{RISKS}/{made[1]['risk_id']}/cancel", json={"reason": "중복"}).status_code == 200
    q = {"crop_cycle_id": cycle["crop_cycle_id"]}
    j = api("GET", RISKS, params=q).json()
    assert [i["risk_id"] for i in j["items"]] == [made[2]["risk_id"], made[0]["risk_id"]] and j["total"] == 2
    first = api("GET", RISKS, params={**q, "limit": 1, "offset": 0}).json()
    second = api("GET", RISKS, params={**q, "limit": 1, "offset": 1}).json()
    assert [i["risk_id"] for i in first["items"]] == [made[2]["risk_id"]] and first["total"] == 2
    assert [i["risk_id"] for i in second["items"]] == [made[0]["risk_id"]]
    for bad in ({"limit": 0}, {"limit": 501}, {"offset": -1}, {"risk_level": "NOPE"}, {"crop_id": "x"},
                {"crop_cycle_id": "bad"}):
        r = api("GET", RISKS, params={**q, **bad})
        assert r.status_code in (400, 422), (bad, r.text)


@tc("TC-FR-RISK-02-07-IT")
@pytest.mark.parametrize("role", NO_VIEW)
def test_list_denied(tc, api, role):
    r = api("GET", RISKS, role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text


@tc("TC-FR-RISK-02-07-IT")
def test_list_is_limited_to_the_callers_account(tc, api, mk_risk, mk_cycle, world):
    cycle_a = mk_cycle()
    risk_a = mk_risk(crop_id="__omit__", crop_cycle_id=cycle_a["crop_cycle_id"])
    own = api("GET", RISKS, "OTHER_FO").json()
    assert risk_a["risk_id"] not in {i["risk_id"] for i in own["items"]}
    r = api("GET", RISKS, "OTHER_FO", params={"crop_cycle_id": cycle_a["crop_cycle_id"]})
    assert r.status_code == 403
    r = api("GET", RISKS, "OTHER_FO", params={"farm_business_id": str(world["fid"])})
    assert r.status_code == 403
    r = api("GET", RISKS, "BOTH_FO")  # two accounts and none named
    assert r.status_code == 400 and "farm_business_id" in field_errors(r)
    named = api("GET", RISKS, "BOTH_FO", params={"farm_business_id": str(world["fid"])})
    assert named.status_code == 200 and risk_a["risk_id"] in {i["risk_id"] for i in named.json()["items"]}


@tc("TC-FR-RISK-02-07-IT")
def test_record_without_a_cycle_belongs_to_the_account_of_its_author(tc, api, mk_risk):
    mine = mk_risk("SALES_MANAGER")  # no cycle: the account follows the author's membership
    assert api("GET", f"{RISKS}/{mine['risk_id']}", "FARM_OWNER").status_code == 200
    assert api("GET", f"{RISKS}/{mine['risk_id']}", "OTHER_FO").status_code == 403
    assert api("GET", f"{RISKS}/{mine['risk_id']}", "OTHER_SM").status_code == 403
    assert mine["risk_id"] in {i["risk_id"] for i in api("GET", RISKS, "FARM_MANAGER").json()["items"]}
    assert mine["risk_id"] not in {i["risk_id"] for i in api("GET", RISKS, "OTHER_FO").json()["items"]}
    assert api("PATCH", f"{RISKS}/{mine['risk_id']}", "OTHER_SM", json={"note": "x", "reason": "r"}).status_code == 403


# ================================================================ PATCH
def _patch(**over) -> dict:
    return {"risk_level": "HIGH", "decision_action": "HOLD_STORAGE", "note": "저장 후 판매 검토", "market_price": 2300,
            "reason": "시세 재확인", **over}


@tc("TC-FR-RISK-02-02-IT")
@pytest.mark.parametrize("role", CREATE)
def test_patch_happy(tc, api, rows, audits, mk_risk, mk_source, role):
    risk = mk_risk(risk_level="LOW")
    other = mk_source("RESTRICTED_USE")
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", role, json=_patch(price_source_id=str(other["source_id"])))
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["risk_level"] == "HIGH" and j["decision_action"] == "HOLD_STORAGE" and j["note"] == "저장 후 판매 검토"
    assert float(j["market_price"]) == 2300 and j["source"]["source_id"] == str(other["source_id"])
    assert j["source"]["review_status"] == "RESTRICTED_USE"
    assert j["reference_gap"]["cost_gap_pct"] == pytest.approx(-21.74)  # (1800 - 2300) / 2300 (re-read, not stored)
    db = _db(rows, risk["risk_id"])
    assert db["risk_level"] == "HIGH" and str(db["price_source_id"]) == str(other["source_id"])
    assert float(db["internal_cost_per_kg"]) == 1800 and db["risk_type"] == "PRICE_DROP"  # untouched columns
    a = audits(risk["risk_id"], "UPDATE")
    assert len(a) == 1 and a[0]["reason"] == "시세 재확인" and a[0]["actor_role"] == role


@tc("TC-FR-RISK-02-03-IT")
def test_patch_partial_update_omitted_fields_stay(tc, api, rows, mk_risk):
    risk = mk_risk(decision_action="SELL_NOW")
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"note": "메모만 수정", "reason": "메모 수정"})
    assert r.status_code == 200, r.text
    db = _db(rows, risk["risk_id"])
    assert db["note"] == "메모만 수정" and db["decision_action"] == "SELL_NOW" and db["risk_level"] == "MEDIUM"
    assert float(db["market_price"]) == 2100


@tc("TC-FR-RISK-02-03-IT")
@pytest.mark.parametrize(
    "field,value",
    [("risk_level", ""), ("decision_action", ""), ("note", ""), ("market_price", -1), ("market_price", 0),
     ("market_price", None), ("risk_level", None), ("price_source_id", None), ("price_source_id", "not-a-uuid"),
     ("risk_level", "테스트"), ("decision_action", "테스트"), ("market_price", "abc"),
     ("observed_date", "2027-06-01"), ("crop_id", NOBODY), ("crop_cycle_id", "x"), ("risk_type", "PRICE_DROP"),
     ("internal_cost_per_kg", 1), ("created_by", NOBODY), ("cancelled_at", "2027-01-01T00:00:00Z")],
)
def test_patch_bad_value_is_400(tc, api, rows, mk_risk, field, value):
    risk = mk_risk()
    before = _db(rows, risk["risk_id"])
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"note": "정상", "reason": "수정", field: value})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in field_errors(r), r.json()
    assert _db(rows, risk["risk_id"]) == before


@tc("TC-FR-RISK-02-03-IT")
def test_patch_without_any_change_is_400(tc, api, rows, mk_risk, audits):
    risk = mk_risk()
    for body in ({"reason": "사유만"}, {"note": "도매시장 가격 하락", "reason": "같은 값"}):
        r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json=body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert audits(risk["risk_id"], "UPDATE") == []


@tc("TC-FR-RISK-02-03-IT")
def test_patch_can_clear_the_optional_texts_but_prohibited_source_is_refused(tc, api, rows, mk_risk, mk_source):
    risk = mk_risk(decision_action="SELL_NOW")
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"note": None, "decision_action": None, "reason": "정리"})
    assert r.status_code == 200, r.text
    db = _db(rows, risk["risk_id"])
    assert db["note"] is None and db["decision_action"] is None
    bad = mk_source("PROHIBITED")
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"price_source_id": str(bad["source_id"]), "reason": "출처 변경"})
    assert r.status_code == 400 and "price_source_id" in field_errors(r)
    assert str(_db(rows, risk["risk_id"])["price_source_id"]) != str(bad["source_id"])


@tc("TC-FR-RISK-02-03-IT")
def test_patch_keeps_an_old_source_that_became_prohibited(tc, api, rows, mk_risk, mk_source):
    s = mk_source("APPROVED")
    risk = mk_risk(source=s)
    rows("UPDATE data_source_registry SET review_status = 'PROHIBITED' WHERE source_id = %s", (str(s["source_id"]),))
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"note": "출처는 그대로", "reason": "메모 수정"})
    assert r.status_code == 200, r.text  # only choosing a prohibited source is refused, not editing the note
    assert r.json()["source"]["review_status"] == "PROHIBITED"


@tc("TC-FR-RISK-02-04-IT")
def test_patch_reason_is_mandatory_and_audited_with_before_and_after(tc, api, rows, audits, mk_risk):
    risk = mk_risk(risk_level="LOW")
    for body in ({"risk_level": "HIGH"}, {"risk_level": "HIGH", "reason": ""}, {"risk_level": "HIGH", "reason": "  "}):
        r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json=body)
        assert r.status_code == 400 and "reason" in field_errors(r), r.text
    assert audits(risk["risk_id"], "UPDATE") == [] and _db(rows, risk["risk_id"])["risk_level"] == "LOW"
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", "SALES_MANAGER", json={"risk_level": "HIGH", "reason": "시세 급락"})
    assert r.status_code == 200
    (row,) = audits(risk["risk_id"], "UPDATE")
    assert row["reason"] == "시세 급락" and row["actor_role"] == "SALES_MANAGER" and str(row["performed_by"])
    assert row["before_value"]["risk_level"] == "LOW" and row["after_value"]["risk_level"] == "HIGH"


@tc("TC-FR-RISK-02-11-IT")
@pytest.mark.parametrize("action", ["SELL_NOW", "HOLD_STORAGE", "PARTIAL_SALE", "REVIEW_CONTRACT"])
def test_decision_action_four_values(tc, api, rows, audits, mk_risk, action):
    """The four decisions of FR-RISK-02 as stored by the DDL CHECK (immediate sale, keep in storage, split sale,
    contract review). The case text names the split sale ``SPLIT_SALE``; the DDL value is ``PARTIAL_SALE``."""
    risk = mk_risk()
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"decision_action": action, "reason": "판매 의사결정"})
    assert r.status_code == 200, r.text
    assert r.json()["decision_action"] == action and _db(rows, risk["risk_id"])["decision_action"] == action
    (row,) = audits(risk["risk_id"], "UPDATE")
    assert row["after_value"]["decision_action"] == action and row["before_value"]["decision_action"] is None


@tc("TC-FR-RISK-02-11-IT")
@pytest.mark.parametrize("value", ["SPLIT_SALE", "sell_now", "즉시판매", "NONE"])
def test_decision_action_other_values_are_400(tc, api, rows, audits, mk_risk, value):
    risk = mk_risk()
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"decision_action": value, "reason": "판매 의사결정"})
    assert r.status_code == 400 and "decision_action" in field_errors(r), r.text
    assert _db(rows, risk["risk_id"])["decision_action"] is None and audits(risk["risk_id"], "UPDATE") == []


@tc("TC-FR-RISK-02-11-IT")
def test_decision_action_at_creation_and_history_of_changes(tc, api, audits, mk_risk):
    risk = mk_risk(decision_action="SELL_NOW")
    assert risk["decision_action"] == "SELL_NOW"
    for action in ("HOLD_STORAGE", "PARTIAL_SALE"):
        assert api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"decision_action": action, "reason": "재검토"}).status_code == 200
    seq = [(a["before_value"]["decision_action"], a["after_value"]["decision_action"]) for a in audits(risk["risk_id"], "UPDATE")]
    assert seq == [("SELL_NOW", "HOLD_STORAGE"), ("HOLD_STORAGE", "PARTIAL_SALE")]  # the history is the audit trail


# ================================================================ cancel
@tc("TC-FR-RISK-01-05-IT")
@pytest.mark.parametrize("role", CREATE)
def test_cancel_happy(tc, api, rows, audits, mk_risk, role):
    risk = mk_risk()
    r = api("POST", f"{RISKS}/{risk['risk_id']}/cancel", role, json={"reason": "중복 입력"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["cancelled_at"] and j["cancel_reason"] == "중복 입력" and j["cancelled_by"]
    db = _db(rows, risk["risk_id"])
    assert db["cancelled_at"] is not None and db["cancel_reason"] == "중복 입력" and str(db["cancelled_by"])
    (a,) = audits(risk["risk_id"], "CANCEL")
    assert a["actor_role"] == role and a["reason"] == "중복 입력"


@tc("TC-FR-RISK-01-06-IT")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5}])
def test_cancel_reason_missing_or_blank_is_400(tc, api, rows, audits, mk_risk, body):
    risk = mk_risk()
    r = api("POST", f"{RISKS}/{risk['risk_id']}/cancel", json=body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert "reason" in field_errors(r)
    assert _db(rows, risk["risk_id"])["cancelled_at"] is None and audits(risk["risk_id"], "CANCEL") == []


@tc("TC-FR-RISK-01-07-IT")
def test_second_cancel_and_patch_after_cancel_are_409(tc, api, rows, audits, mk_risk):
    risk = mk_risk()
    assert api("POST", f"{RISKS}/{risk['risk_id']}/cancel", json={"reason": "첫 취소"}).status_code == 200
    again = api("POST", f"{RISKS}/{risk['risk_id']}/cancel", json={"reason": "두번째"})
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION", again.text
    patch = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"note": "취소 뒤 수정", "reason": "수정"})
    assert patch.status_code == 409 and patch.json()["error_code"] == "INVALID_STATE_TRANSITION", patch.text
    assert _db(rows, risk["risk_id"])["cancel_reason"] == "첫 취소" and len(audits(risk["risk_id"], "CANCEL")) == 1


@tc("TC-FR-RISK-01-08-IT")
def test_cancel_audit_has_before_and_after(tc, api, audits, mk_risk):
    risk = mk_risk()
    assert api("POST", f"{RISKS}/{risk['risk_id']}/cancel", json={}).status_code == 400
    assert audits(risk["risk_id"], "CANCEL") == []
    assert api("POST", f"{RISKS}/{risk['risk_id']}/cancel", "SALES_MANAGER", json={"reason": "잘못된 출처"}).status_code == 200
    (a,) = audits(risk["risk_id"], "CANCEL")
    assert a["reason"] == "잘못된 출처" and a["actor_role"] == "SALES_MANAGER" and str(a["performed_by"])
    assert a["before_value"]["cancelled_at"] is None and a["after_value"]["cancelled_at"] is not None


@tc("TC-FR-RISK-01-05-IT")
def test_cancel_unknown_and_foreign_ids(tc, api, mk_risk):
    risk = mk_risk()
    assert api("POST", f"{RISKS}/{NOBODY}/cancel", json={"reason": "x"}).status_code == 403
    assert api("POST", f"{RISKS}/not-a-uuid/cancel", json={"reason": "x"}).status_code == 404
    assert api("POST", f"{RISKS}/{risk['risk_id']}/cancel", "OTHER_FO", json={"reason": "x"}).status_code == 403
    assert api("PATCH", f"{RISKS}/{risk['risk_id']}", "OTHER_FO", json={"note": "x", "reason": "x"}).status_code == 403


# ================================================================ close period (ADR-0043, ADR-0178 section 1)
@tc("TC-FR-RISK-01-03-IT", "TC-FR-RISK-02-02-IT", "TC-FR-RISK-01-05-IT")
def test_closed_month_blocks_create_patch_cancel(tc, api, rows, audits, good, src, mk_risk, lock_month):
    risk = mk_risk(observed_date="2027-05-10")
    lock_month("2027-05")
    n = _count(rows)
    r = api("POST", RISKS, json=good(src, observed_date="2027-05-20"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert "재오픈" in r.json()["message"]
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"note": "마감 뒤", "reason": "수정"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    r = api("POST", f"{RISKS}/{risk['risk_id']}/cancel", json={"reason": "마감 뒤"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _count(rows) == n and _db(rows, risk["risk_id"])["cancelled_at"] is None
    assert audits(risk["risk_id"], "UPDATE") == [] and audits(risk["risk_id"], "CANCEL") == []
    assert api("POST", RISKS, json=good(src, observed_date="2027-06-02")).status_code == 201  # another month is open


@tc("TC-FR-RISK-01-05-IT")
def test_closed_period_is_judged_before_the_state_check(tc, api, mk_risk, lock_month):
    """ADR-0178 section 1: a cancelled record of a closed month answers CLOSED_PERIOD, not INVALID_STATE_TRANSITION."""
    risk = mk_risk(observed_date="2027-07-10")
    assert api("POST", f"{RISKS}/{risk['risk_id']}/cancel", json={"reason": "먼저 취소"}).status_code == 200
    lock_month("2027-07")
    again = api("POST", f"{RISKS}/{risk['risk_id']}/cancel", json={"reason": "다시"})
    assert again.status_code == 409 and again.json()["error_code"] == "CLOSED_PERIOD", again.text
    patch = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"note": "x", "reason": "y"})
    assert patch.status_code == 409 and patch.json()["error_code"] == "CLOSED_PERIOD", patch.text


@tc("TC-FR-RISK-01-03-IT", "TC-FR-RISK-02-02-IT")
def test_closed_season_blocks_records_of_that_cycle(tc, api, good, src, mk_cycle, mk_risk, lock_season):
    cycle = mk_cycle()
    risk = mk_risk(crop_id="__omit__", crop_cycle_id=cycle["crop_cycle_id"])
    lock_season(cycle)
    r = api("POST", RISKS, json=good(src, crop_id="__omit__", crop_cycle_id=cycle["crop_cycle_id"]))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"note": "시즌 마감 뒤", "reason": "수정"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text


# ================================================================ FIELD_WORKER and money (ADR-0176 section 2)
@tc("TC-FR-RISK-01-09-IT")
def test_field_worker_cannot_reach_any_endpoint_even_with_money_fields(tc, api, rows, good, src, mk_risk, mk_cycle):
    risk = mk_risk()
    cycle = mk_cycle()
    n = _count(rows)
    before = _db(rows, risk["risk_id"])
    assert api("POST", RISKS, "FIELD_WORKER", json=good(src)).status_code == 403
    assert api("PATCH", f"{RISKS}/{risk['risk_id']}", "FIELD_WORKER",
               json={"market_price": 1, "target_price": 1, "reason": "x"}).status_code == 403
    for path in (RISKS, f"{RISKS}/{risk['risk_id']}", f"/crop-cycles/{cycle['crop_cycle_id']}/unit-cost",
                 f"/crops/{cycle['crop_id']}/unit-cost"):
        r = api("GET", path, "FIELD_WORKER")
        assert r.status_code == 403, (path, r.text)
        assert "market_price" not in r.text and "internal_cost_per_kg" not in r.text
    assert _count(rows) == n and _db(rows, risk["risk_id"]) == before


def _fw_ctx():
    from app.core.permissions import AuthzContext

    fid = uuid.uuid4()
    return AuthzContext(user_id=uuid.uuid4(), permission_code="MARKET_RISK_VIEW", farm_business_id=fid,
                        roles=frozenset({"FIELD_WORKER"}), data_scopes=frozenset(), farm_business_ids=frozenset({fid}))


def _fo_ctx():
    from app.core.permissions import AuthzContext

    fid = uuid.uuid4()
    return AuthzContext(user_id=uuid.uuid4(), permission_code="MARKET_RISK_VIEW", farm_business_id=fid,
                        roles=frozenset({"FARM_OWNER"}), data_scopes=frozenset(), farm_business_ids=frozenset({fid}))


@tc("TC-FR-RISK-01-09-IT")
def test_money_guards_for_a_field_worker_context(tc):
    """The seed gives FIELD_WORKER neither code, so the HTTP layer is a plain 403; the guards stay in the service so a
    later seed change cannot expose the amounts (ADR-0176 section 2: keys removed from responses, input is 403)."""
    from app.core.errors import AppError
    from app.modules.market_risk import service

    with pytest.raises(AppError) as exc:
        service.reject_money_input(_fw_ctx(), {"note", "market_price", "target_price"})
    assert exc.value.error_code == "PERMISSION_DENIED"
    assert {f.field for f in exc.value.field_errors} == {"market_price", "target_price"}
    assert {f.code for f in exc.value.field_errors} == {"money_not_allowed"}
    service.reject_money_input(_fw_ctx(), {"note", "risk_level"})  # no money field: passes
    service.reject_money_input(_fo_ctx(), {"market_price", "internal_cost_per_kg", "target_price"})  # other roles pass

    item = {"risk_id": "r", "market_price": 1, "internal_cost_per_kg": 2, "target_price": 3, "note": "n",
            "reference_gap": {"cost_gap_pct": 1.0}, "source": {"source_name": "s"}}
    shown = service.hide_money(_fw_ctx(), {"items": [item], "total": 1})
    assert shown["items"][0] == {"risk_id": "r", "note": "n", "source": {"source_name": "s"}}
    uc = service.hide_money(_fw_ctx(), {"crop_cycle_id": "c", "total_cost_amount": 5, "internal_cost_per_kg": 6,
                                        "marketable_qty": 7})
    assert uc == {"crop_cycle_id": "c", "marketable_qty": 7}
    assert service.hide_money(_fo_ctx(), item) == item


# ================================================================ offline (ADR-0065)
@tc("TC-FR-RISK-01-03-IT")
def test_sync_endpoint_does_not_take_market_risks(tc, api, rows, good, src, mk_cycle):
    """Market-risk entry is online only: the offline outbox endpoint (work logs) must not create a record."""
    cycle = mk_cycle()
    n = _count(rows)
    item = {"client_temp_id": str(uuid.uuid4()), "type": "market_risk", "crop_cycle_id": cycle["crop_cycle_id"],
            **good(src)}
    r = api("POST", "/work-logs/sync", json={"items": [item]})
    if r.status_code == 200:
        results = r.json().get("results") or r.json().get("items") or []
        assert all(x.get("status") != "SYNCED" for x in results), r.text
    else:
        assert 400 <= r.status_code < 500, r.text
    assert _count(rows) == n


# ================================================================ public service functions (PD-33)
@tc("TC-FR-RISK-04-01-IT", "TC-FR-RISK-01-01-IT")
def test_public_functions_are_exported_and_work_on_a_connection(tc, engine, world, mk_risk, mk_cycle, mk_money):
    import uuid as _uuid

    from app.core.permissions import authorize
    from app.modules import market_risk

    assert {"get_market_risk", "list_market_risks", "unit_cost_of_cycle", "unit_cost_of_crop"} <= set(market_risk.__all__)
    risk = mk_risk(risk_level="HIGH")
    cycle = mk_cycle()
    mk_money(cycle, 2_000_000, 1_000)
    with engine.connect() as conn:
        ctx = authorize(conn, _uuid.UUID(str(world["users"]["FARM_OWNER"]["app_user_id"])), "MARKET_RISK_VIEW",
                        _uuid.UUID(str(world["fid"])))
        one = market_risk.get_market_risk(conn, ctx, risk["risk_id"])
        assert one["risk_id"] == risk["risk_id"] and one["source"]["review_status"] == "APPROVED"
        page = market_risk.list_market_risks(conn, ctx, crop_id=str(risk["crop_id"]))
        assert [i["risk_id"] for i in page["items"]] == [risk["risk_id"]]
        uc = market_risk.unit_cost_of_cycle(conn, ctx, cycle["crop_cycle_id"])
        assert uc["internal_cost_per_kg"] == pytest.approx(2000)
        crop = market_risk.unit_cost_of_crop(conn, ctx, str(cycle["crop_id"]))
        assert crop["internal_cost_per_kg"] == pytest.approx(2000) and crop["included_cycle_count"] == 1
        conn.rollback()
