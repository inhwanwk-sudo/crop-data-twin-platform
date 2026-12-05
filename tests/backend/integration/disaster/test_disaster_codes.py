"""Disaster classification codes through the Core code-management endpoints (WO-404; FR-DISASTER-04, 05: ADR-0038,
ADR-0156 section 8, API spec Extended section 9).

No new endpoint: ``DISASTER_TYPE`` (2 groups WEATHER / GROWTH_DAMAGE + 5 details) is managed with ``/code-details``
(CODE_MASTER_MANAGE: FARM_OWNER and SYS_ADMIN). Every row a test creates is removed again (``track``) so the seed counts
stay exact for the seed test.
"""
from __future__ import annotations

import pytest
from disaster_tcmark import field_errors, tc

API = "/api/v1"
ALLOWED = ["FARM_OWNER", "SYS_ADMIN"]
DENIED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]
BOTH = ("TC-FR-DISASTER-04-{n}-IT", "TC-FR-DISASTER-05-{n}-IT")


def both(n: str):
    return tc(*(t.format(n=n) for t in BOTH))


def _headers(world, role: str) -> dict:
    return world["h_sa"] if role == "SYS_ADMIN" else world["h"][role]


@pytest.fixture()
def category(rows) -> str:
    return str(rows("SELECT category_id FROM code_category WHERE category_group = 'DISASTER_TYPE'")[0]["category_id"])


def _n(rows) -> int:
    return rows("SELECT count(*) AS n FROM code_detail")[0]["n"]


@both("09")
def test_seed_has_two_groups_and_five_details(tc, client, world, category, rows):
    r = client.get(f"{API}/code-details", params={"category_id": category}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    by_code = {i["detail_code"]: i for i in items}
    groups = [i for i in items if i["parent_detail_id"] is None]
    assert {g["detail_code"] for g in groups} == {"WEATHER", "GROWTH_DAMAGE"} and len(groups) == 2
    details = [i for i in items if i["parent_detail_id"] is not None]
    assert {d["detail_code"] for d in details} == {"FLOOD", "DROUGHT", "TYPHOON", "HEAT", "LODGING"}
    parent = {d["detail_code"]: next(g["detail_code"] for g in groups if g["detail_id"] == d["parent_detail_id"])
              for d in details}
    assert parent == {"FLOOD": "WEATHER", "DROUGHT": "WEATHER", "TYPHOON": "WEATHER", "HEAT": "WEATHER",
                      "LODGING": "GROWTH_DAMAGE"}
    assert all(i["review_status"] == "APPROVED" and i["is_active"] for i in items)
    assert by_code["TYPHOON"]["detail_name"] == "태풍" and by_code["LODGING"]["detail_name"] == "도복"


@both("01")
@pytest.mark.parametrize("role", ALLOWED)
def test_post_disaster_code_detail(tc, client, world, category, rows, track, uniq, role):
    parent = rows("SELECT detail_id FROM code_detail WHERE category_id = %s AND detail_code = 'WEATHER'",
                  (category,))[0]["detail_id"]
    r = client.post(f"{API}/code-details", headers=_headers(world, role),
                    json={"category_id": category, "parent_detail_id": str(parent), "detail_code": "X" + uniq,
                          "detail_name": "시험 재해"})
    assert r.status_code == 201, r.text
    track("code_detail", "detail_id", r.json()["detail_id"])
    assert r.json()["review_status"] == "DRAFT" and r.json()["parent_detail_id"] == str(parent)
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s", (r.json()["detail_id"],))
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["actor_role"] == role


@both("02")
@pytest.mark.parametrize(
    "mutate",
    [("del", "category_id"), ("del", "detail_code"), ("del", "detail_name"), ("set", "category_id", "not-a-uuid"),
     ("set", "detail_code", ""), ("set", "detail_name", ""), ("set", "detail_code", "TYPHOON")],  # duplicate
)
def test_post_disaster_code_detail_validation(tc, client, world, category, rows, mutate):
    body = {"category_id": category, "detail_code": "NEWDZ", "detail_name": "새 재해"}
    if mutate[0] == "del":
        body.pop(mutate[1])
    else:
        body[mutate[1]] = mutate[2]
    n = _n(rows)
    r = client.post(f"{API}/code-details", json=body, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert mutate[1] in field_errors(r)
    assert _n(rows) == n


@both("03")
@pytest.mark.parametrize("role", ALLOWED)
def test_patch_disaster_code_detail(tc, client, world, category, rows, track, uniq, role):
    d = client.post(f"{API}/code-details", headers=world["h_sa"],
                    json={"category_id": category, "detail_code": "P" + uniq, "detail_name": "시험"}).json()
    track("code_detail", "detail_id", d["detail_id"])
    r = client.patch(f"{API}/code-details/{d['detail_id']}", headers=_headers(world, role),
                     json={"detail_name": "새 이름", "review_status": "REVIEWED", "is_active": True})
    assert r.status_code == 200, r.text
    assert r.json()["detail_name"] == "새 이름" and r.json()["review_status"] == "REVIEWED"
    assert r.json()["detail_code"] == "P" + uniq  # the code itself never changes (FR-MASTER-05)
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (d["detail_id"],))
    assert len(a) == 1 and a[0]["before_value"]["review_status"] == "DRAFT"
    assert a[0]["after_value"]["review_status"] == "REVIEWED" and a[0]["actor_role"] == role


@both("04")
@pytest.mark.parametrize(
    "bad",
    [{"detail_name": ""}, {"review_status": ""}, {"is_active": ""}, {"detail_name": None}, {"review_status": "FINAL"},
     {"is_active": None}, {"detail_code": "NEW"}, {"category_id": "00000000-0000-4000-8000-000000000000"}],
)
def test_patch_disaster_code_detail_validation(tc, client, world, rows, code, bad):
    seed = code("HEAT")
    before = rows("SELECT * FROM code_detail WHERE detail_id = %s", (seed,))
    r = client.patch(f"{API}/code-details/{seed}", json=bad, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert rows("SELECT * FROM code_detail WHERE detail_id = %s", (seed,)) == before


@both("05")
@pytest.mark.parametrize("who", DENIED + ["OTHER_FARM_FW", "NO_MEMBERSHIP_FO"])
def test_disaster_code_writes_denied_403_and_unchanged(tc, client, world, category, rows, code, who):
    h = {"OTHER_FARM_FW": world["h_fw_b"], "NO_MEMBERSHIP_FO": world["h_lonely"]}.get(who) or world["h"][who]
    seed = code("FLOOD")
    n, before = _n(rows), rows("SELECT * FROM code_detail WHERE detail_id = %s", (seed,))
    r = client.post(f"{API}/code-details", headers=h,
                    json={"category_id": category, "detail_code": "DENYDZ", "detail_name": "x"})
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    r = client.patch(f"{API}/code-details/{seed}", json={"detail_name": "해킹"}, headers=h)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _n(rows) == n and rows("SELECT * FROM code_detail WHERE detail_id = %s", (seed,)) == before


@tc("TC-FR-DISASTER-04-09-IT")
def test_candidate_code_becomes_a_formal_detail_and_is_usable(
    tc, client, world, category, rows, track, uniq, scene, post_d, good
):
    """The candidate codes of the Wiki (RICE-DISASTER-*) enter as DRAFT details under WEATHER and are formalised by a
    review-status change; a formal code is then selectable for a disaster log, a deprecated one is not."""
    parent = str(rows("SELECT detail_id FROM code_detail WHERE category_id = %s AND detail_code = 'WEATHER'",
                      (category,))[0]["detail_id"])
    candidate = "RICE-DISASTER-" + uniq
    made = client.post(f"{API}/code-details", headers=world["h"]["FARM_OWNER"],
                       json={"category_id": category, "parent_detail_id": parent, "detail_code": candidate,
                             "detail_name": "후보 재해(냉해)"})
    assert made.status_code == 201, made.text
    did = made.json()["detail_id"]
    track("code_detail", "detail_id", did)
    assert made.json()["review_status"] == "DRAFT"
    for status in ("REVIEWED", "APPROVED"):
        r = client.patch(f"{API}/code-details/{did}", json={"review_status": status}, headers=world["h"]["FARM_OWNER"])
        assert r.status_code == 200 and r.json()["review_status"] == status
    listed = client.get(f"{API}/code-details", params={"category_id": category, "selectable": "true"},
                        headers=world["h"]["FARM_MANAGER"]).json()["items"]
    assert did in {i["detail_id"] for i in listed}
    cycle = scene()
    ok = post_d(good(cycle, disaster_detail_id=did), photos=1)
    assert ok.status_code == 201 and ok.json()["disaster_detail_code"] == candidate
    dep = client.patch(f"{API}/code-details/{did}", json={"review_status": "DEPRECATED"},
                       headers=world["h"]["FARM_OWNER"])
    assert dep.status_code == 200
    again = post_d(good(cycle, disaster_detail_id=did), photos=1)  # a deprecated code is not for new input
    assert again.status_code == 422 and "disaster_detail_id" in field_errors(again)
    assert ok.json()["disaster_log_id"]  # the old record keeps its code
    off = client.patch(f"{API}/code-details/{did}",
                       json={"is_active": False, "reason": "사용 중지"}, headers=world["h"]["FARM_OWNER"])
    assert off.status_code == 200
    assert post_d(good(cycle, disaster_detail_id=did), photos=1).status_code == 422
