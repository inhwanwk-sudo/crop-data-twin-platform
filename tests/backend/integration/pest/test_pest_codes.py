"""Pest / disease classification codes (FR-PEST-04; API spec Extended v1.10 section 9: the Core ``/code-details``
endpoints are reused, no new route). ``PEST_TYPE`` holds two major classes (DISEASE, PEST) and nine seeded details
(DDL 18, ADR-0156 #8, ``ETC_DISEASE`` / ``ETC_PEST`` included); candidate codes (RICE-DISEASE-*, RICE-PEST-*) are turned
into official detail codes by PATCH (``review_status``), the ``detail_code`` staying as it is (FR-MASTER-05).

@trace FR-PEST-04
"""
from __future__ import annotations

import itertools

import pytest
from pest_tcmark import API, field_errors, tc

_seq = itertools.count(1)


def _code() -> str:
    return f"RICE-DISEASE-{next(_seq):03d}"


@pytest.fixture()
def hdr(world):
    return world["h"]


@pytest.fixture(scope="module")
def category(rows):
    return str(rows("SELECT category_id FROM code_category WHERE category_group = 'PEST_TYPE'")[0]["category_id"])


def _create(client, h, category, parent=None, **over):
    body = {"category_id": category, "parent_detail_id": parent, "detail_code": _code(), "detail_name": "시험 병해"}
    body.update(over)
    return client.post(f"{API}/code-details", json=body, headers=h)


# @trace FR-PEST-04
@tc("TC-FR-PEST-04-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "SYS_ADMIN"])
def test_create_pest_code_by_permitted_roles(tc, role, client, hdr, category, code, rows):
    r = _create(client, hdr[role], category, parent=code("DISEASE"))
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["review_status"] == "DRAFT" and j["parent_detail_id"] == code("DISEASE")
    assert len(rows("SELECT 1 FROM code_detail WHERE detail_id = %s", (j["detail_id"],))) == 1


# @trace FR-PEST-04
@tc("TC-FR-PEST-04-02-IT")
@pytest.mark.parametrize(
    ("over", "bad"),
    [({"category_id": "not-a-uuid"}, "category_id"), ({"detail_code": ""}, "detail_code"),
     ({"detail_name": ""}, "detail_name"), ({"detail_code": "__omit__"}, "detail_code"),
     ({"detail_name": "__omit__"}, "detail_name"), ({"category_id": "__omit__"}, "category_id")],
)
def test_create_validation_is_400(tc, over, bad, client, hdr, category, code, rows):
    body = {"category_id": category, "parent_detail_id": code("DISEASE"), "detail_code": _code(),
            "detail_name": "시험 병해"}
    body.update(over)
    body = {k: v for k, v in body.items() if v != "__omit__"}
    n = rows("SELECT count(*) AS n FROM code_detail")[0]["n"]
    r = client.post(f"{API}/code-details", json=body, headers=hdr["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert bad in field_errors(r)
    assert rows("SELECT count(*) AS n FROM code_detail")[0]["n"] == n


# @trace FR-PEST-04
@tc("TC-FR-PEST-04-03-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "SYS_ADMIN"])
def test_patch_pest_code_name_status_active(tc, role, client, hdr, category, code):
    d = _create(client, hdr["FARM_OWNER"], category, parent=code("DISEASE")).json()
    r = client.patch(f"{API}/code-details/{d['detail_id']}", headers=hdr[role],
                     json={"detail_name": "수정 이름", "review_status": "APPROVED"})
    assert r.status_code == 200, r.text
    assert r.json()["detail_name"] == "수정 이름" and r.json()["review_status"] == "APPROVED"
    r2 = client.patch(f"{API}/code-details/{d['detail_id']}", headers=hdr[role],
                      json={"is_active": False, "reason": "더 이상 쓰지 않음"})
    assert r2.status_code == 200 and r2.json()["is_active"] is False
    r3 = client.patch(f"{API}/code-details/{d['detail_id']}", headers=hdr[role], json={"detail_code": "CHANGED"})
    assert r3.status_code == 400 and "detail_code" in field_errors(r3)  # detail_code is blocked from modification


# @trace FR-PEST-04
@tc("TC-FR-PEST-04-04-IT")
@pytest.mark.parametrize("body", [{"detail_name": ""}, {"review_status": ""}, {"is_active": ""},
                                  {"detail_name": None}, {"review_status": "NOPE"}])
def test_patch_validation_is_400(tc, body, client, hdr, category, code, rows):
    d = _create(client, hdr["FARM_OWNER"], category, parent=code("DISEASE")).json()
    r = client.patch(f"{API}/code-details/{d['detail_id']}", headers=hdr["FARM_OWNER"], json=body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field_errors(r) & set(body)
    (row,) = rows("SELECT detail_name, review_status, is_active FROM code_detail WHERE detail_id = %s",
                  (d["detail_id"],))
    assert row["detail_name"] == "시험 병해" and row["review_status"] == "DRAFT" and row["is_active"] is True


# @trace FR-PEST-04
@tc("TC-FR-PEST-04-05-IT")
@pytest.mark.parametrize("role", ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"])
def test_roles_without_code_manage_are_403(tc, role, client, hdr, category, code, rows):
    n = rows("SELECT count(*) AS n FROM code_detail")[0]["n"]
    r = _create(client, hdr[role], category, parent=code("DISEASE"))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert client.patch(f"{API}/code-details/{code('BLAST')}", headers=hdr[role],
                        json={"detail_name": "x"}).status_code == 403
    assert rows("SELECT count(*) AS n FROM code_detail")[0]["n"] == n


# @trace FR-PEST-04
@tc("TC-FR-PEST-04-05-IT")
def test_other_account_without_membership_is_403(tc, client, world, category, code):
    r = _create(client, world["h_lonely"], category, parent=code("DISEASE"))  # FARM_OWNER code, no membership
    assert r.status_code == 403, r.text


# @trace FR-PEST-04
@tc("TC-FR-PEST-04-09-IT")
def test_accept_two_major_classes_nine_details_and_candidates_become_official(
    tc, client, hdr, category, code, rows, scene, good, post_p
):
    items = client.get(f"{API}/code-details", params={"category_id": category}, headers=hdr["FARM_MANAGER"]).json()["items"]
    tops = {i["detail_code"]: i for i in items if i["parent_detail_id"] is None}
    assert set(tops) == {"DISEASE", "PEST"}  # major class: disease / pest
    kids = {i["detail_code"]: i for i in items if i["parent_detail_id"] is not None}
    # (earlier tests of this file add DRAFT candidates under DISEASE, so the seeded nine are a subset check)
    assert {"BLAST", "SHEATH", "GRAIN", "BLIGHT", "ETC_DISEASE"} <= {
        c for c, i in kids.items() if i["parent_detail_id"] == tops["DISEASE"]["detail_id"]}
    assert {c for c, i in kids.items() if i["parent_detail_id"] == tops["PEST"]["detail_id"]} == {
        "PLANTHOPPER", "LEAFROLLER", "STEMBORER", "ETC_PEST"}
    assert len(kids) >= 9 and {i["review_status"] for c, i in kids.items() if c in (
        "BLAST", "ETC_DISEASE", "ETC_PEST")} == {"APPROVED"}
    # a candidate code (RICE-DISEASE-*) is registered as a detail and turned official with its code kept
    cand = _create(client, hdr["FARM_OWNER"], category, parent=tops["DISEASE"]["detail_id"], detail_name="후보 병해").json()
    assert cand["review_status"] == "DRAFT" and cand["detail_code"].startswith("RICE-DISEASE-")
    done = client.patch(f"{API}/code-details/{cand['detail_id']}", headers=hdr["FARM_OWNER"],
                        json={"review_status": "APPROVED", "detail_name": "정식 병해"})
    assert done.status_code == 200 and done.json()["review_status"] == "APPROVED"
    assert done.json()["detail_code"] == cand["detail_code"]  # detail_code is kept
    # and the official code can be used in a pest log
    cycle = scene()
    r = post_p(good(cycle, pest_detail_id=cand["detail_id"]))
    assert r.status_code == 201 and r.json()["pest_detail_code"] == cand["detail_code"]
    assert r.json()["pest_category_code"] == "DISEASE"
    assert rows("SELECT count(*) AS n FROM code_detail d JOIN code_category c USING (category_id) "
                "WHERE c.category_group = 'PEST_TYPE' AND d.parent_detail_id IS NULL")[0]["n"] == 2
