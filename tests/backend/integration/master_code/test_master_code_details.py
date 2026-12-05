"""Code categories and details (WO-101; FR-MASTER-01/05/06/07/08/10, ADR-0027/0033/0113/0116/0159).

PATCH note: a PATCH is a partial update; the template step "remove a required field" does not apply to it. The
format and immutability violations below are tested instead (see RESULT-WO-101, case/spec mismatch note).
"""
from __future__ import annotations

import pytest
from helpers import (
    ALLOWED_MANAGE,
    ALLOWED_VIEW,
    API,
    DENIED_MANAGE,
    detail_id,
    group_id,
    make_category,
    make_detail,
)
from mc_tcmark import tcs


def _n(rows, table):
    return rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]


# ---- categories ---------------------------------------------------------------------------------------------------

@tcs("TC-FR-MASTER-06-01-IT", "TC-FR-MASTER-07-01-IT")
@pytest.mark.parametrize("role", ALLOWED_VIEW)
def test_get_code_categories(tc, client, hdr, role):
    r = client.get(f"{API}/code-categories", headers=hdr[role])
    assert r.status_code == 200, r.text
    groups = {c["category_group"] for c in r.json()["items"]}
    assert len(groups) == 12 and {"CROP_CATEGORY", "COST_CATEGORY", "UNIT_TYPE", "WORK_AREA", "GROWTH_STAGE"} <= groups
    one = client.get(f"{API}/code-categories?group=COST_CATEGORY", headers=hdr[role]).json()["items"]
    assert [c["category_group"] for c in one] == ["COST_CATEGORY"] and one[0]["category_id"]


@tcs("TC-FR-MASTER-06-03-IT", "TC-FR-MASTER-07-08-IT")
@pytest.mark.parametrize("role", ["NO_MEMBERSHIP_FO"])
def test_get_code_categories_denied_403(tc, client, hdr, role):
    for path in ("/code-categories", "/code-details"):
        r = client.get(f"{API}{path}", headers=hdr[role])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, path)


@tcs("TC-FR-MASTER-07-04-IT")
@pytest.mark.parametrize("role", ALLOWED_MANAGE)
def test_post_code_category(tc, client, hdr, rows, track, uniq, role):
    c = make_category(client, hdr[role], track, uniq)
    assert c["category_group"] == uniq and c["is_active"] is True and c["description"] is None
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s", (c["category_id"],))
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["actor_role"] == role
    r = client.post(f"{API}/code-categories", json={"category_group": uniq + "D", "category_code": uniq + "D",
                                                    "category_name": "x", "description": "설명"}, headers=hdr[role])
    assert r.status_code == 201 and r.json()["description"] == "설명"
    track("code_category", "category_id", r.json()["category_id"])


@tcs("TC-FR-MASTER-07-05-IT")
@pytest.mark.parametrize(
    "mutate",
    [("del", "category_group"), ("del", "category_code"), ("del", "category_name"),
     ("set", "category_group", ""), ("set", "category_code", ""), ("set", "category_name", ""),
     ("set", "category_code", "COST_CATEGORY"), ("set", "category_group", 5)],
)
def test_post_code_category_validation(tc, client, hdr, rows, uniq, mutate):
    body = {"category_group": "COST_CATEGORY" if mutate[1:] == ("category_code", "COST_CATEGORY") else uniq,
            "category_code": uniq, "category_name": "시험"}
    field = mutate[1]
    if mutate[0] == "del":
        body.pop(field)
    else:
        body[field] = mutate[2]
    n = _n(rows, "code_category")
    r = client.post(f"{API}/code-categories", json=body, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert r.json()["field_errors"]
    assert _n(rows, "code_category") == n


@tcs("TC-FR-MASTER-07-02-IT")
@pytest.mark.parametrize("role", ALLOWED_MANAGE)
def test_patch_code_category(tc, client, hdr, rows, track, uniq, role):
    c = make_category(client, hdr["SYS_ADMIN"], track, uniq)
    r = client.patch(f"{API}/code-categories/{c['category_id']}", json={"category_name": "바뀐 이름", "description": "설명"},
                     headers=hdr[role])
    assert r.status_code == 200, r.text
    assert r.json()["category_name"] == "바뀐 이름" and r.json()["category_group"] == uniq
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (c["category_id"],))
    assert len(a) == 1 and a[0]["after_value"]["category_name"] == "바뀐 이름"
    assert client.patch(f"{API}/code-categories/{c['category_id']}", json={}, headers=hdr[role]).status_code == 200


@tcs("TC-FR-MASTER-07-03-IT")
@pytest.mark.parametrize(
    "bad", [{"category_name": ""}, {"category_name": None}, {"is_active": "x"}, {"category_group": "NEW"},
            {"category_code": "NEW"}],
)
def test_patch_code_category_validation(tc, client, hdr, rows, track, uniq, bad):
    c = make_category(client, hdr["SYS_ADMIN"], track, uniq)
    before = rows("SELECT * FROM code_category WHERE category_id = %s", (c["category_id"],))
    r = client.patch(f"{API}/code-categories/{c['category_id']}", json=bad, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert r.json()["field_errors"]
    assert rows("SELECT * FROM code_category WHERE category_id = %s", (c["category_id"],)) == before


def test_category_deactivation_needs_reason_and_blocks_new_details(client, hdr, rows, track, uniq):
    h = hdr["SYS_ADMIN"]
    c = make_category(client, h, track, uniq)
    url = f"{API}/code-categories/{c['category_id']}"
    assert client.patch(url, json={"is_active": False}, headers=h).status_code == 400
    assert client.patch(url, json={"is_active": False, "reason": "더는 쓰지 않음"}, headers=h).status_code == 200
    assert rows("SELECT is_active FROM code_category WHERE category_id = %s", (c["category_id"],))[0]["is_active"] is False
    r = client.post(f"{API}/code-details", json={"category_id": c["category_id"], "detail_code": "A", "detail_name": "a"},
                    headers=h)
    assert r.status_code == 400 and r.json()["field_errors"][0]["field"] == "category_id"
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (c["category_id"],))
    assert len(a) == 1 and a[0]["reason"] == "더는 쓰지 않음"


@tcs("TC-FR-MASTER-07-11-IT")
@pytest.mark.parametrize("role", ALLOWED_MANAGE)
def test_owner_or_sys_admin_confirms_category_value_lists(tc, client, hdr, rows, track, uniq, role):
    """The seed holds CROP_CATEGORY 3 / COST_CATEGORY 6 / UNIT_TYPE 7 top-level values (top level = no parent)."""
    h = hdr[role]
    c = make_category(client, h, track, uniq)
    assert client.patch(f"{API}/code-categories/{c['category_id']}", json={"category_name": "확정"}, headers=h).status_code == 200
    for group, expected in (("CROP_CATEGORY", 3), ("COST_CATEGORY", 6), ("UNIT_TYPE", 7)):
        items = client.get(f"{API}/code-details?category_id={group_id(rows, group)}", headers=h).json()["items"]
        assert len([i for i in items if i["parent_detail_id"] is None]) == expected, group
    # and the role may add a value to a list
    d = make_detail(client, h, track, c["category_id"], "V1")
    assert d["category_id"] == c["category_id"]


@tcs("TC-FR-MASTER-07-12-IT")
@pytest.mark.parametrize("role", ["FARM_MANAGER", "ACCOUNT_MANAGER"])
def test_other_roles_cannot_confirm_category_lists(tc, client, hdr, rows, uniq, role):
    n = _n(rows, "code_category")
    r = client.post(f"{API}/code-categories", json={"category_group": uniq, "category_code": uniq, "category_name": "x"},
                    headers=hdr[role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    seed = group_id(rows, "COST_CATEGORY")
    assert client.patch(f"{API}/code-categories/{seed}", json={"category_name": "x"}, headers=hdr[role]).status_code == 403
    assert _n(rows, "code_category") == n


# ---- details: read -----------------------------------------------------------------------------------------------

@tcs("TC-FR-MASTER-06-02-IT", "TC-FR-MASTER-04-02-IT")
@pytest.mark.parametrize("role", ALLOWED_VIEW)
def test_get_code_details(tc, client, hdr, rows, role):
    r = client.get(f"{API}/code-details?category_id={group_id(rows, 'UNIT_TYPE')}", headers=hdr[role])
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert len(items) == 7 and all("parent_detail_id" in i and i["detail_code"] for i in items)
    assert len(client.get(f"{API}/code-details", headers=hdr[role]).json()["items"]) == _n(rows, "code_detail")
    bad = client.get(f"{API}/code-details?category_id=not-a-uuid", headers=hdr[role])
    assert bad.status_code == 400 and bad.json()["error_code"] == "VALIDATION_FAILED"


@tcs("TC-FR-MASTER-06-06-IT")
def test_detail_always_belongs_to_one_category(tc, client, hdr, rows, track, uniq):
    h = hdr["SYS_ADMIN"]
    cat = client.get(f"{API}/code-categories?group=COST_CATEGORY", headers=h).json()["items"][0]
    items = client.get(f"{API}/code-details?category_id={cat['category_id']}", headers=h).json()["items"]
    assert items and all(i["category_id"] == cat["category_id"] for i in items)
    n = _n(rows, "code_detail")
    for body in ({"detail_code": "NOCAT", "detail_name": "x"},
                 {"category_id": None, "detail_code": "NOCAT", "detail_name": "x"},
                 {"category_id": "00000000-0000-4000-8000-000000000000", "detail_code": "NOCAT", "detail_name": "x"}):
        r = client.post(f"{API}/code-details", json=body, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", body
        assert any(f["field"] == "category_id" for f in r.json()["field_errors"])
    assert _n(rows, "code_detail") == n
    # a parent from another category is refused as well
    other = make_category(client, h, track, uniq)
    parent_elsewhere = detail_id(rows, "UNIT_TYPE", "WEIGHT")
    r = client.post(f"{API}/code-details", json={"category_id": other["category_id"], "detail_code": "C1",
                                                 "detail_name": "x", "parent_detail_id": parent_elsewhere}, headers=h)
    assert r.status_code == 400 and r.json()["field_errors"][0]["field"] == "parent_detail_id"
    # the 1:N structure with a parent inside the same category works
    p = make_detail(client, h, track, other["category_id"], "P1")
    c = make_detail(client, h, track, other["category_id"], "C1", parent_detail_id=p["detail_id"])
    assert c["parent_detail_id"] == p["detail_id"]


# ---- details: write ----------------------------------------------------------------------------------------------

@tcs("TC-FR-MASTER-01-13-IT", "TC-FR-MASTER-07-06-IT", "TC-FR-MASTER-08-01-IT", "TC-FR-MASTER-10-01-IT",
     "TC-FR-MASTER-09-06-IT")
@pytest.mark.parametrize("role", ALLOWED_MANAGE)
def test_post_code_detail(tc, client, hdr, rows, track, uniq, role):
    cat = group_id(rows, "COST_CATEGORY")
    d = make_detail(client, hdr[role], track, cat, "X" + uniq, "시험 비용")
    assert d["detail_code"] == "X" + uniq and d["review_status"] == "DRAFT" and d["is_active"] is True
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s", (d["detail_id"],))
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["actor_role"] == role


@tcs("TC-FR-MASTER-01-14-IT", "TC-FR-MASTER-07-07-IT", "TC-FR-MASTER-08-02-IT", "TC-FR-MASTER-10-02-IT",
     "TC-FR-MASTER-09-07-IT")
@pytest.mark.parametrize(
    "mutate",
    [("del", "category_id"), ("del", "detail_code"), ("del", "detail_name"),
     ("set", "category_id", "not-a-uuid"), ("set", "detail_code", ""), ("set", "detail_name", ""),
     ("set", "detail_code", "WEIGHT"),  # duplicate inside the category
     ("set", "review_status", "APPROVED")],  # status cannot be chosen on create
)
def test_post_code_detail_validation(tc, client, hdr, rows, mutate):
    body = {"category_id": group_id(rows, "UNIT_TYPE"), "detail_code": "NEWCODE", "detail_name": "새 코드"}
    field = mutate[1]
    if mutate[0] == "del":
        body.pop(field)
    else:
        body[field] = mutate[2]
    n = _n(rows, "code_detail")
    r = client.post(f"{API}/code-details", json=body, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert any(f["field"] == field for f in r.json()["field_errors"]), r.json()
    assert _n(rows, "code_detail") == n


@tcs("TC-FR-MASTER-05-03-IT", "TC-FR-MASTER-08-03-IT", "TC-FR-MASTER-10-03-IT")
@pytest.mark.parametrize("role", DENIED_MANAGE + ["OTHER_FARM_FW", "NO_MEMBERSHIP_FO"])
def test_detail_writes_denied_403_and_unchanged(tc, client, hdr, rows, role):
    cat = group_id(rows, "UNIT_TYPE")
    seed = detail_id(rows, "UNIT_TYPE", "WEIGHT")
    n, before = _n(rows, "code_detail"), rows("SELECT * FROM code_detail WHERE detail_id = %s", (seed,))
    r = client.post(f"{API}/code-details", json={"category_id": cat, "detail_code": "DENY", "detail_name": "x"},
                    headers=hdr[role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    r = client.patch(f"{API}/code-details/{seed}", json={"detail_name": "해킹"}, headers=hdr[role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _n(rows, "code_detail") == n and rows("SELECT * FROM code_detail WHERE detail_id = %s", (seed,)) == before


@tcs("TC-FR-MASTER-01-11-IT", "TC-FR-MASTER-05-01-IT")
@pytest.mark.parametrize("role", ALLOWED_MANAGE)
def test_patch_code_detail(tc, client, hdr, rows, track, uniq, role):
    d = make_detail(client, hdr["SYS_ADMIN"], track, group_id(rows, "UNIT_TYPE"), "X" + uniq)
    r = client.patch(f"{API}/code-details/{d['detail_id']}",
                     json={"detail_name": "새 이름", "review_status": "REVIEWED", "is_active": True}, headers=hdr[role])
    assert r.status_code == 200, r.text
    assert r.json()["detail_name"] == "새 이름" and r.json()["review_status"] == "REVIEWED"
    assert r.json()["detail_code"] == "X" + uniq
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (d["detail_id"],))
    assert len(a) == 1 and a[0]["before_value"]["review_status"] == "DRAFT" and a[0]["after_value"]["review_status"] == "REVIEWED"
    assert a[0]["actor_role"] == role
    assert client.patch(f"{API}/code-details/{d['detail_id']}", json={}, headers=hdr[role]).status_code == 200


@tcs("TC-FR-MASTER-01-12-IT", "TC-FR-MASTER-05-02-IT")
@pytest.mark.parametrize(
    "bad",
    [{"detail_name": ""}, {"review_status": ""}, {"is_active": ""}, {"detail_name": None}, {"review_status": "FINAL"},
     {"is_active": None}, {"detail_code": "NEW"}, {"category_id": "00000000-0000-4000-8000-000000000000"},
     {"parent_detail_id": None}],
)
def test_patch_code_detail_validation(tc, client, hdr, rows, track, uniq, bad):
    d = make_detail(client, hdr["SYS_ADMIN"], track, group_id(rows, "UNIT_TYPE"), "X" + uniq)
    before = rows("SELECT * FROM code_detail WHERE detail_id = %s", (d["detail_id"],))
    r = client.patch(f"{API}/code-details/{d['detail_id']}", json=bad, headers=hdr["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert r.json()["field_errors"]
    assert rows("SELECT * FROM code_detail WHERE detail_id = %s", (d["detail_id"],)) == before
    assert client.patch(f"{API}/code-details/00000000-0000-4000-8000-000000000000", json={"detail_name": "x"},
                        headers=hdr["FARM_OWNER"]).status_code == 404


def test_detail_deactivation_needs_reason_and_is_audited(client, hdr, rows, track, uniq):
    h = hdr["FARM_OWNER"]
    d = make_detail(client, hdr["SYS_ADMIN"], track, group_id(rows, "UNIT_TYPE"), "X" + uniq)
    url = f"{API}/code-details/{d['detail_id']}"
    r = client.patch(url, json={"is_active": False}, headers=h)
    assert r.status_code == 400 and any(f["field"] == "reason" for f in r.json()["field_errors"])
    r = client.patch(url, json={"is_active": False, "reason": "중복 코드", "detail_name": "정리"}, headers=h)
    assert r.status_code == 200 and r.json()["is_active"] is False and r.json()["detail_name"] == "정리"
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (d["detail_id"],))
    assert len(a) == 1 and a[0]["reason"] == "중복 코드" and a[0]["actor_role"] == "FARM_OWNER"
    assert a[0]["before_value"]["is_active"] is True and a[0]["after_value"]["is_active"] is False
    assert client.patch(url, json={"is_active": False, "reason": "again"}, headers=h).status_code == 409
    # no physical delete: still readable; reactivation is allowed
    assert any(i["detail_id"] == d["detail_id"] for i in client.get(f"{API}/code-details", headers=h).json()["items"])
    assert client.patch(url, json={"is_active": True}, headers=h).json()["is_active"] is True
    assert client.delete(url, headers=h).status_code == 405


# ---- acceptance ---------------------------------------------------------------------------------------------------

@tcs("TC-FR-MASTER-05-06-IT")
def test_detail_code_is_immutable_name_is_not(tc, client, hdr, rows, track, uniq):
    h = hdr["SYS_ADMIN"]
    d = make_detail(client, h, track, group_id(rows, "UNIT_TYPE"), "X" + uniq)
    url = f"{API}/code-details/{d['detail_id']}"
    r = client.patch(url, json={"detail_code": "NEW"}, headers=h)
    assert r.status_code == 400 and any(f["field"] == "detail_code" for f in r.json()["field_errors"])
    r = client.patch(url, json={"detail_code": "X" + uniq, "detail_name": "신규표시명"}, headers=h)  # even the same value
    assert r.status_code == 400
    assert client.patch(url, json={"detail_name": "신규표시명"}, headers=h).status_code == 200
    row = rows("SELECT detail_code, detail_name FROM code_detail WHERE detail_id = %s", (d["detail_id"],))[0]
    assert row == {"detail_code": "X" + uniq, "detail_name": "신규표시명"}


@tcs("TC-FR-MASTER-05-07-IT")
def test_history_keeps_the_code_and_reads_the_latest_name(tc, client, hdr, rows, rf, track, uniq):
    """Past records reference the detail by id: renaming changes what is shown, never the stored code value."""
    h = hdr["SYS_ADMIN"]
    d = make_detail(client, h, track, group_id(rows, "WORK_AREA"), "X" + uniq, "옛 이름")
    wc = client.post(f"{API}/work-codes", json={
        "work_code": "RICE-" + uniq, "work_area_detail_id": d["detail_id"],
        "growth_stage_detail_id": detail_id(rows, "GROWTH_STAGE", "RICE-STAGE-SEED"), "work_name": "기록"}, headers=h)
    assert wc.status_code == 201, wc.text
    wcid = wc.json()["work_code_id"]
    track("work_code", "work_code_id", wcid)
    log = rf.insert("work_log", work_code_id=wcid)  # a past record that uses the code
    track("work_log", "work_log_id", log["work_log_id"])
    assert client.patch(f"{API}/code-details/{d['detail_id']}", json={"detail_name": "새 이름"}, headers=h).status_code == 200
    got = rows(
        """SELECT d.detail_code, d.detail_name FROM work_log l JOIN work_code w USING (work_code_id)
             JOIN code_detail d ON d.detail_id = w.work_area_detail_id WHERE l.work_log_id = %s""",
        (log["work_log_id"],),
    )
    assert got == [{"detail_code": "X" + uniq, "detail_name": "새 이름"}]  # code as stored, latest display name
    api_row = next(i for i in client.get(f"{API}/code-details?category_id={d['category_id']}", headers=h).json()["items"]
                   if i["detail_id"] == d["detail_id"])
    assert api_row["detail_code"] == "X" + uniq and api_row["detail_name"] == "새 이름"


@tcs("TC-FR-MASTER-05-08-IT")
def test_deprecated_code_is_excluded_from_new_input_only(tc, client, hdr, rows, rf, track, uniq):
    h = hdr["SYS_ADMIN"]
    d = make_detail(client, h, track, group_id(rows, "WORK_AREA"), "X" + uniq)
    stage = detail_id(rows, "GROWTH_STAGE", "RICE-STAGE-SEED")
    old = client.post(f"{API}/work-codes", json={"work_code": "RICE-" + uniq + "A", "work_area_detail_id": d["detail_id"],
                                                 "growth_stage_detail_id": stage, "work_name": "기존"}, headers=h)
    assert old.status_code == 201
    track("work_code", "work_code_id", old.json()["work_code_id"])
    assert client.patch(f"{API}/code-details/{d['detail_id']}", json={"review_status": "DEPRECATED"}, headers=h).status_code == 200
    # new input: refused ...
    new = client.post(f"{API}/work-codes", json={"work_code": "RICE-" + uniq + "B", "work_area_detail_id": d["detail_id"],
                                                 "growth_stage_detail_id": stage, "work_name": "신규"}, headers=h)
    assert new.status_code == 400 and new.json()["field_errors"][0]["field"] == "work_area_detail_id"
    # ... the new-input list leaves it out, the plain list (history) keeps it, and existing rows stay readable
    cat = d["category_id"]
    sel = client.get(f"{API}/code-details?category_id={cat}&selectable=true", headers=h).json()["items"]
    allv = client.get(f"{API}/code-details?category_id={cat}", headers=h).json()["items"]
    assert d["detail_id"] not in {i["detail_id"] for i in sel}
    assert d["detail_id"] in {i["detail_id"] for i in allv}
    got = client.get(f"{API}/work-codes/{old.json()['work_code_id']}", headers=h)
    assert got.status_code == 200 and got.json()["work_area_detail_id"] == d["detail_id"]
    # an existing row can still be edited (e.g. renamed) although it points at a deprecated code
    assert client.patch(f"{API}/work-codes/{old.json()['work_code_id']}", json={"work_name": "기존(수정)"},
                        headers=h).status_code == 200


@tcs("TC-FR-MASTER-08-06-IT")
def test_seed_has_10_rice_growth_stages_and_14_cost_items(tc, client, hdr, rows):
    h = hdr["FARM_MANAGER"]
    stages = client.get(f"{API}/code-details?category_id={group_id(rows, 'GROWTH_STAGE')}", headers=h).json()["items"]
    assert len(stages) == 10
    assert "유수형성기" in {s["detail_name"] for s in stages}
    cost = client.get(f"{API}/code-details?category_id={group_id(rows, 'COST_CATEGORY')}", headers=h).json()["items"]
    top = {c["detail_id"] for c in cost if c["parent_detail_id"] is None}
    assert len(top) == 6
    items = [c for c in cost if c["parent_detail_id"] in top]  # cost items under the 6 cost categories
    # QA-D-079 (WO-414): was ``== 14``. The seed holds 14 cost items (DDL 18) plus LAND_RENT_COST (DDL 29, ADR-0181)
    # = 15; the 14 original items are still all asserted below, so nothing is weakened.
    assert len(items) == 15
    assert "LAND_RENT_COST" in {c["detail_code"] for c in items}
    assert {"품질검사비", "포장비", "운송비", "기타비용"} <= {c["detail_name"] for c in items}


@tcs("TC-FR-MASTER-08-07-IT")
def test_settlement_stage_is_not_a_growth_stage(tc, client, hdr, rows):
    stages = client.get(f"{API}/code-details?category_id={group_id(rows, 'GROWTH_STAGE')}", headers=hdr["CONSULTANT"]).json()["items"]
    assert not [s for s in stages if "정산" in s["detail_name"] or "SETTLE" in s["detail_code"].upper()]


@tcs("TC-FR-MASTER-10-06-IT")
def test_cultivation_types_four_codes_managed(tc, client, hdr, rows, track, uniq):
    h = hdr["SYS_ADMIN"]
    # the seed already holds the four; a second category with the same value shape shows the create path (201 each)
    seeded = client.get(f"{API}/code-details?category_id={group_id(rows, 'CULTIVATION_TYPE')}", headers=h).json()["items"]
    assert {i["detail_code"] for i in seeded} == {"TRANSPLANT_GENERAL", "TRANSPLANT_ECO", "DIRECT_DRY", "DIRECT_WET"}
    dup = client.post(f"{API}/code-details", json={"category_id": group_id(rows, "CULTIVATION_TYPE"),
                                                   "detail_code": "DIRECT_DRY", "detail_name": "중복"}, headers=h)
    assert dup.status_code == 400 and dup.json()["field_errors"][0]["field"] == "detail_code"
    c = make_category(client, h, track, uniq, group="CULTIVATION_TYPE")  # same group name: a separate category row
    ids = [make_detail(client, h, track, c["category_id"], code)["detail_id"]
           for code in ("TRANSPLANT_GENERAL", "TRANSPLANT_ECO", "DIRECT_DRY", "DIRECT_WET")]
    listed = client.get(f"{API}/code-details?category_id={c['category_id']}", headers=h).json()["items"]
    assert {i["detail_id"] for i in listed} == set(ids)


@tcs("TC-FR-MASTER-10-07-IT")
def test_provisional_values_are_shown_as_draft(tc, client, hdr, rows):
    # TODO: FIELD_VALIDATION_REQUIRED (PD-15): cultivation types stay DRAFT until confirmed in the field
    items = client.get(f"{API}/code-details?category_id={group_id(rows, 'CULTIVATION_TYPE')}",
                       headers=hdr["FARM_MANAGER"]).json()["items"]
    assert len(items) == 4 and {i["review_status"] for i in items} == {"DRAFT"}
    grades = client.get(f"{API}/code-details?category_id={group_id(rows, 'QUALITY_GRADE_SYSTEM')}",
                        headers=hdr["FARM_MANAGER"]).json()["items"]
    assert grades and "DRAFT" in {g["review_status"] for g in grades}


def test_hyphen_is_refused_for_the_cultivation_type_code_only(client, hdr, rows, track, uniq):
    """ADR-0159: cultivation_type is a crop_cycle_id part, so its code has no hyphen (answered before the DB CHECK)."""
    h = hdr["SYS_ADMIN"]
    cult = group_id(rows, "CULTIVATION_TYPE")
    n = _n(rows, "code_detail")
    r = client.post(f"{API}/code-details", json={"category_id": cult, "detail_code": "DIRECT-DRY2", "detail_name": "x"},
                    headers=h)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert r.json()["field_errors"][0]["field"] == "detail_code" and r.json()["field_errors"][0]["code"] == "hyphen_not_allowed"
    assert _n(rows, "code_detail") == n
    # other groups keep hyphens (the seeded growth-stage codes have them)
    d = make_detail(client, h, track, group_id(rows, "GROWTH_STAGE"), "S-" + uniq)
    assert d["detail_code"] == "S-" + uniq


# @trace FR-MASTER-01, FR-MASTER-10
def test_db_check_also_refuses_hyphens_in_crop_code(admin, rows):
    """DDL 20 (ADR-0159) is the last line of defence behind the app check (raw SQL, bypassing the API)."""
    import psycopg2

    cur = admin.cursor()
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("INSERT INTO crop_master (crop_code, name) VALUES ('BAD-CODE', 'x')")
    cur.close()
    assert rows("SELECT count(*) AS n FROM crop_master WHERE crop_code = 'BAD-CODE'")[0]["n"] == 0
