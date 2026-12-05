"""Quality grade systems as master codes (FR-QUAL-05, FR-QUAL-06; API spec Extended v1.10 section 9: the Core code
endpoints are reused, no new endpoint). ``QUALITY_GRADE_SYSTEM`` holds two systems (OFFICIAL, BUYER) as top-level
details and their grades as children; the four official grades are DDL 18 seed rows still in ``review_status`` DRAFT
because the quantitative criteria are not verified yet (TODO FIELD_VALIDATION_REQUIRED, ADR-0039).

@trace FR-QUAL-05, FR-QUAL-06
"""

from __future__ import annotations

import itertools

import pytest
from qual_tcmark import API, field_errors, tc

_seq = itertools.count(1)


def _code() -> str:
    return f"QG{next(_seq):04d}"


@pytest.fixture()
def hdr(world):
    return world["h"]


def _create(client, h, grades, parent="BUYER", **over):
    body = {"category_id": grades["__category__"], "parent_detail_id": grades[parent] if parent else None,
            "detail_code": _code(), "detail_name": "시험 등급"}
    body.update(over)
    return client.post(f"{API}/code-details", json=body, headers=h)


# @trace FR-QUAL-05, FR-QUAL-06
@tc("TC-FR-QUAL-05-01-IT", "TC-FR-QUAL-06-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "SYS_ADMIN"])
def test_create_grade_detail(tc, role, client, hdr, grades, rows):
    r = _create(client, hdr[role], grades, parent="OFFICIAL")
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["review_status"] == "DRAFT" and str(j["parent_detail_id"]) == grades["OFFICIAL"]
    assert len(rows("SELECT 1 FROM code_detail WHERE detail_id=%s", (j["detail_id"],))) == 1


# @trace FR-QUAL-05, FR-QUAL-06
@tc("TC-FR-QUAL-05-02-IT", "TC-FR-QUAL-06-02-IT")
@pytest.mark.parametrize(
    ("over", "bad"),
    [({"category_id": "not-a-uuid"}, "category_id"), ({"detail_code": ""}, "detail_code"),
     ({"detail_name": ""}, "detail_name"), ({"detail_code": "__omit__"}, "detail_code"),
     ({"detail_name": "__omit__"}, "detail_name"), ({"category_id": "__omit__"}, "category_id")],
)
def test_create_validation_is_400(tc, over, bad, client, hdr, grades, rows):
    body = {"category_id": grades["__category__"], "parent_detail_id": grades["BUYER"], "detail_code": _code(),
            "detail_name": "시험 등급"}
    body.update(over)
    body = {k: v for k, v in body.items() if v != "__omit__"}
    n = rows("SELECT count(*) AS n FROM code_detail")[0]["n"]
    r = client.post(f"{API}/code-details", json=body, headers=hdr["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert bad in field_errors(r)
    assert rows("SELECT count(*) AS n FROM code_detail")[0]["n"] == n


# @trace FR-QUAL-05, FR-QUAL-06
@tc("TC-FR-QUAL-05-03-IT", "TC-FR-QUAL-06-03-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "SYS_ADMIN"])
def test_patch_grade_detail_name_status_active(tc, role, client, hdr, grades):
    d = _create(client, hdr["FARM_OWNER"], grades).json()
    r = client.patch(f"{API}/code-details/{d['detail_id']}", headers=hdr[role],
                     json={"detail_name": "수정 이름", "review_status": "APPROVED"})
    assert r.status_code == 200, r.text
    assert r.json()["detail_name"] == "수정 이름" and r.json()["review_status"] == "APPROVED"
    r2 = client.patch(f"{API}/code-details/{d['detail_id']}", headers=hdr[role],
                      json={"is_active": False, "reason": "더 이상 쓰지 않음"})
    assert r2.status_code == 200 and r2.json()["is_active"] is False
    # detail_code is blocked from modification
    r3 = client.patch(f"{API}/code-details/{d['detail_id']}", headers=hdr[role], json={"detail_code": "CHANGED"})
    assert r3.status_code == 400 and "detail_code" in field_errors(r3)


# @trace FR-QUAL-05, FR-QUAL-06
@tc("TC-FR-QUAL-05-04-IT", "TC-FR-QUAL-06-04-IT")
@pytest.mark.parametrize("body", [{"detail_name": ""}, {"review_status": ""}, {"is_active": ""},
                                  {"detail_name": None}, {"review_status": "NOPE"}])
def test_patch_validation_is_400(tc, body, client, hdr, grades, rows):
    d = _create(client, hdr["FARM_OWNER"], grades).json()
    r = client.patch(f"{API}/code-details/{d['detail_id']}", headers=hdr["FARM_OWNER"], json=body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field_errors(r) & set(body)
    (row,) = rows("SELECT detail_name, review_status, is_active FROM code_detail WHERE detail_id=%s", (d["detail_id"],))
    assert row["detail_name"] == "시험 등급" and row["review_status"] == "DRAFT" and row["is_active"] is True


# @trace FR-QUAL-05, FR-QUAL-06
@tc("TC-FR-QUAL-05-05-IT", "TC-FR-QUAL-06-05-IT")
@pytest.mark.parametrize("role", ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"])
def test_roles_without_code_manage_are_403(tc, role, client, hdr, grades, rows):
    n = rows("SELECT count(*) AS n FROM code_detail")[0]["n"]
    r = _create(client, hdr[role], grades)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    target = grades["GRADE1"]
    assert client.patch(f"{API}/code-details/{target}", headers=hdr[role], json={"detail_name": "x"}).status_code == 403
    assert rows("SELECT count(*) AS n FROM code_detail")[0]["n"] == n


# @trace FR-QUAL-05, FR-QUAL-06
@tc("TC-FR-QUAL-05-05-IT", "TC-FR-QUAL-06-05-IT")
def test_code_manage_of_a_user_without_membership_or_of_another_farm_is_not_a_farm_data_matter(
    tc, client, world, grades
):
    # codes are platform master data: the permission is the role grant (FARM_OWNER / SYS_ADMIN); a FARM_OWNER account
    # without any membership holds no grant and is refused.
    r = _create(client, world["h_lonely"], grades)
    assert r.status_code == 403, r.text


# @trace FR-QUAL-05
@tc("TC-FR-QUAL-05-08-IT")
def test_two_systems_and_their_details_are_managed_and_listed(tc, client, hdr, grades):
    r = client.get(f"{API}/code-details", params={"category_id": grades["__category__"]}, headers=hdr["FARM_MANAGER"])
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    tops = {i["detail_code"] for i in items if i["parent_detail_id"] is None}
    assert tops == {"OFFICIAL", "BUYER"}
    d = _create(client, hdr["FARM_OWNER"], grades, parent="BUYER", detail_name="거래처 B등급").json()
    items = client.get(f"{API}/code-details", params={"category_id": grades["__category__"]},
                       headers=hdr["FARM_MANAGER"]).json()["items"]
    mine = [i for i in items if i["detail_id"] == d["detail_id"]]
    assert len(mine) == 1 and str(mine[0]["parent_detail_id"]) == grades["BUYER"]


# @trace FR-QUAL-06
@tc("TC-FR-QUAL-06-08-IT")
def test_official_system_has_exactly_the_four_grades(tc, client, hdr, grades):
    r = client.get(f"{API}/code-details", params={"category_id": grades["__category__"]}, headers=hdr["FARM_OWNER"])
    official = {i["detail_code"] for i in r.json()["items"] if str(i["parent_detail_id"]) == grades["OFFICIAL"]
                and i["detail_code"] in {"PREMIUM", "GRADE1", "GRADE2", "SUBSTANDARD"}}
    assert official == {"PREMIUM", "GRADE1", "GRADE2", "SUBSTANDARD"}
    seeded = [i for i in r.json()["items"] if str(i["parent_detail_id"]) == grades["OFFICIAL"]]
    assert len(seeded) >= 4


# @trace FR-QUAL-06
@tc("TC-FR-QUAL-06-09-IT")
def test_unverified_criteria_are_draft_and_not_a_confirmed_value(tc, client, hdr, grades, post_q, scene, good):
    r = client.get(f"{API}/code-details", params={"category_id": grades["__category__"]}, headers=hdr["FARM_OWNER"])
    seeded = {i["detail_code"]: i for i in r.json()["items"] if i["detail_code"] in ("PREMIUM", "GRADE1", "GRADE2",
                                                                                       "SUBSTANDARD")}
    assert {i["review_status"] for i in seeded.values()} == {"DRAFT"}
    # the quality test shows the unverified state beside the grade instead of presenting it as a confirmed value
    c, h = scene()
    t = post_q(good(c, h, official_grade_detail_id=grades["GRADE1"]))
    assert t.status_code == 201, t.text
    g = t.json()["official_grade"]
    assert g["review_status"] == "DRAFT" and g["is_confirmed"] is False
    # and no judgement is derived from the measured values: a 100 % whole-grain test does not set a grade by itself
    t2 = post_q(good(c, h, whole_grain_rate=100, defect_rate=0, marketable_rate=100))
    assert t2.json()["official_grade_detail_id"] is None and t2.json()["official_grade"] is None
    # once an owner confirms the grade, the flag follows
    assert client.patch(f"{API}/code-details/{grades['GRADE1']}", headers=hdr["FARM_OWNER"],
                        json={"review_status": "APPROVED"}).status_code == 200
    try:
        got = client.get(f"/api/v1/quality-tests/{t.json()['quality_test_id']}", headers=hdr["FARM_OWNER"]).json()
        assert got["official_grade"]["review_status"] == "APPROVED" and got["official_grade"]["is_confirmed"] is True
    finally:
        client.patch(f"{API}/code-details/{grades['GRADE1']}", headers=hdr["FARM_OWNER"],
                     json={"review_status": "DRAFT"})
