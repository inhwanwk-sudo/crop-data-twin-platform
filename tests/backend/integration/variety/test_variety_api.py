"""Varieties, variety cancel, code-detail history, extension crops (WO-102; FR-MASTER-02/04/09).

Conflicts with the case wording (ADR-0166 logic, listed in RESULT-WO-102): GET endpoints need CODE_MASTER_VIEW, so
cases 02-01/02-10 ("allowed FO, SA; denied FM, FW, SM, AM, CO") are tested per ADR-0166/0167 (VIEW: all seven roles
after DDL 23; only an account without any membership is denied; writes stay FO/SA).
PATCH is a partial update (no "remove a required field" step for PATCH).
"""
from __future__ import annotations

import pytest
from var_tcmark import tcs

API = "/api/v1"
MANAGE = ["FARM_OWNER", "SYS_ADMIN"]
VIEW = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
NO_MANAGE = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]


@pytest.fixture()
def crop(client, hdr, rows, track, uniq):
    cat = rows("""SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                   WHERE c.category_group = 'CROP_CATEGORY' AND d.detail_code = 'GRAIN'""")[0]["detail_id"]
    r = client.post(f"{API}/crops", json={"crop_code": "V" + uniq, "category_detail_id": str(cat), "name": "품종시험"},
                    headers=hdr["SYS_ADMIN"])
    assert r.status_code == 201, r.text
    track("crop_master", "crop_id", r.json()["crop_id"])
    return r.json()


def _body(uniq, **over):
    return {"variety_code": "V" + uniq, "variety_name": "시험품종", "confidence_level": "B", "review_status": "DRAFT",
            "attributes": {"maturity": "중생"}, **over}


@pytest.fixture()
def make(client, hdr, crop, track):
    def _m(uniq, **over):
        r = client.post(f"{API}/crops/{crop['crop_id']}/varieties", json=_body(uniq, **over), headers=hdr["SYS_ADMIN"])
        assert r.status_code == 201, r.text
        track("crop_variety", "variety_id", r.json()["variety_id"])
        return r.json()

    return _m


def _nv(rows):
    return rows("SELECT count(*) AS n FROM crop_variety")[0]["n"]


@tcs("TC-FR-MASTER-02-01-IT")
@pytest.mark.parametrize("role", VIEW)
def test_get_varieties(tc, client, hdr, crop, make, uniq, role):
    v = make(uniq)
    r = client.get(f"{API}/crops/{crop['crop_id']}/varieties", headers=hdr[role])
    assert r.status_code == 200, r.text
    got = {i["variety_id"]: i for i in r.json()["items"]}
    assert got[v["variety_id"]]["variety_code"] == "V" + uniq
    assert client.get(f"{API}/crops/00000000-0000-4000-8000-000000000000/varieties", headers=hdr[role]).status_code == 404


@tcs("TC-FR-MASTER-02-02-IT")
@pytest.mark.parametrize("role", MANAGE)
def test_post_variety(tc, client, hdr, rows, crop, track, uniq, role):
    r = client.post(f"{API}/crops/{crop['crop_id']}/varieties", json=_body(uniq), headers=hdr[role])
    assert r.status_code == 201, r.text
    track("crop_variety", "variety_id", r.json()["variety_id"])
    b = r.json()
    assert b["crop_id"] == crop["crop_id"] and b["attributes"] == {"maturity": "중생"}
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s", (b["variety_id"],))
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["actor_role"] == role and a[0]["entity_type"] == "crop_variety"


@tcs("TC-FR-MASTER-02-03-IT")
@pytest.mark.parametrize(
    "mutate",
    [("del", "variety_code"), ("del", "variety_name"), ("del", "confidence_level"), ("del", "review_status"),
     ("del", "attributes"),
     ("set", "variety_code", ""), ("set", "variety_name", ""), ("set", "confidence_level", ""),
     ("set", "review_status", ""), ("set", "attributes", "x"),
     ("set", "confidence_level", "D"), ("set", "review_status", "PENDING"),
     ("set", "review_status", "DEPRECATED"),  # only reachable through cancel
     ("set", "variety_code", "KOSHI-1")],  # hyphen (ADR-0159): answered by the app before the DB CHECK
)
def test_post_variety_validation(tc, client, hdr, rows, crop, uniq, mutate):
    body = _body(uniq)
    field = mutate[1]
    if mutate[0] == "del":
        body.pop(field)
    else:
        body[field] = mutate[2]
    n = _nv(rows)
    r = client.post(f"{API}/crops/{crop['crop_id']}/varieties", json=body, headers=hdr["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert any(f["field"] == field for f in r.json()["field_errors"]), r.json()
    assert _nv(rows) == n


def test_duplicate_variety_code_is_400_per_crop(client, hdr, crop, make, uniq):
    make(uniq)
    r = client.post(f"{API}/crops/{crop['crop_id']}/varieties", json=_body(uniq), headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["field_errors"][0]["code"] == "duplicate"


def test_db_check_also_refuses_a_hyphenated_variety_code(admin, crop):
    import psycopg2

    cur = admin.cursor()
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("INSERT INTO crop_variety (crop_id, variety_code, variety_name) VALUES (%s, 'A-B', 'x')",
                    (crop["crop_id"],))
    cur.close()


@tcs("TC-FR-MASTER-02-04-IT")
@pytest.mark.parametrize("role", MANAGE)
def test_patch_variety(tc, client, hdr, rows, make, uniq, role):
    v = make(uniq)
    r = client.patch(f"{API}/varieties/{v['variety_id']}",
                     json={"variety_name": "새 이름", "confidence_level": "A", "review_status": "REVIEWED",
                           "attributes": {"maturity": "만생"}, "variety_code": "V" + uniq + "X"}, headers=hdr[role])
    assert r.status_code == 200, r.text
    assert (r.json()["variety_name"], r.json()["confidence_level"], r.json()["review_status"]) == ("새 이름", "A", "REVIEWED")
    assert r.json()["attributes"] == {"maturity": "만생"} and r.json()["variety_code"] == "V" + uniq + "X"
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (v["variety_id"],))
    assert len(a) == 1 and a[0]["before_value"]["confidence_level"] == "B" and a[0]["after_value"]["confidence_level"] == "A"
    assert client.patch(f"{API}/varieties/{v['variety_id']}", json={}, headers=hdr[role]).status_code == 200


@tcs("TC-FR-MASTER-02-05-IT")
@pytest.mark.parametrize(
    "bad",
    [{"variety_code": ""}, {"variety_name": ""}, {"confidence_level": ""}, {"review_status": ""},
     {"confidence_level": "D"}, {"review_status": "PENDING"}, {"review_status": "DEPRECATED"}, {"attributes": "x"},
     {"variety_code": None}, {"review_status": None}, {"variety_code": "A-B"}, {"crop_id": None}],
)
def test_patch_variety_validation(tc, client, hdr, rows, make, uniq, bad):
    v = make(uniq)
    before = rows("SELECT * FROM crop_variety WHERE variety_id = %s", (v["variety_id"],))
    r = client.patch(f"{API}/varieties/{v['variety_id']}", json=bad, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert r.json()["field_errors"]
    assert rows("SELECT * FROM crop_variety WHERE variety_id = %s", (v["variety_id"],)) == before


def test_variety_code_is_frozen_once_a_crop_cycle_uses_it(client, hdr, rf, crop, make, track, uniq):
    v = make(uniq)
    cyc = rf.insert("crop_cycle", crop_id=crop["crop_id"], variety_id=v["variety_id"])
    track("crop_cycle", "crop_cycle_id", cyc["crop_cycle_id"])
    r = client.patch(f"{API}/varieties/{v['variety_id']}", json={"variety_code": "V" + uniq + "Z"}, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert client.patch(f"{API}/varieties/{v['variety_id']}", json={"review_status": "APPROVED"},
                        headers=hdr["SYS_ADMIN"]).status_code == 200


@tcs("TC-FR-MASTER-02-06-IT", "TC-FR-MASTER-09-08-IT")
@pytest.mark.parametrize("role", MANAGE)
def test_cancel_variety(tc, client, hdr, rows, make, uniq, role):
    v = make(uniq)
    r = client.post(f"{API}/varieties/{v['variety_id']}/cancel", json={"reason": "테스트 사유"}, headers=hdr[role])
    assert r.status_code == 200, r.text
    row = rows("SELECT * FROM crop_variety WHERE variety_id = %s", (v["variety_id"],))[0]  # not deleted
    assert row["review_status"] == "DEPRECATED"


@tcs("TC-FR-MASTER-02-07-IT", "TC-FR-MASTER-09-09-IT")
@pytest.mark.parametrize("bad", [{}, {"reason": ""}, {"reason": "  "}, {"reason": None}])
def test_cancel_variety_requires_reason(tc, client, hdr, rows, make, uniq, bad):
    v = make(uniq)
    r = client.post(f"{API}/varieties/{v['variety_id']}/cancel", json=bad, headers=hdr["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert any(f["field"] == "reason" for f in r.json()["field_errors"])
    assert rows("SELECT review_status FROM crop_variety WHERE variety_id = %s", (v["variety_id"],))[0]["review_status"] == "DRAFT"


@tcs("TC-FR-MASTER-02-08-IT", "TC-FR-MASTER-09-10-IT")
def test_cancel_variety_twice_is_409(tc, client, hdr, rows, make, uniq):
    v = make(uniq)
    url = f"{API}/varieties/{v['variety_id']}/cancel"
    assert client.post(url, json={"reason": "첫"}, headers=hdr["SYS_ADMIN"]).status_code == 200
    snap = rows("SELECT * FROM crop_variety WHERE variety_id = %s", (v["variety_id"],))
    r = client.post(url, json={"reason": "둘"}, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert rows("SELECT * FROM crop_variety WHERE variety_id = %s", (v["variety_id"],)) == snap
    # a cancelled variety cannot be edited either
    r2 = client.patch(f"{API}/varieties/{v['variety_id']}", json={"variety_name": "x"}, headers=hdr["SYS_ADMIN"])
    assert r2.status_code == 409 and r2.json()["error_code"] == "INVALID_STATE_TRANSITION"


@tcs("TC-FR-MASTER-02-09-IT", "TC-FR-MASTER-09-11-IT")
def test_cancel_variety_audit(tc, client, hdr, rows, make, uniq):
    v = make(uniq)
    url = f"{API}/varieties/{v['variety_id']}/cancel"
    assert client.post(url, json={}, headers=hdr["FARM_OWNER"]).status_code == 400
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'",
                (v["variety_id"],))[0]["n"] == 0
    assert client.post(url, json={"reason": "시험 종료"}, headers=hdr["FARM_OWNER"]).status_code == 200
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (v["variety_id"],))
    assert len(a) == 1 and a[0]["actor_role"] == "FARM_OWNER" and a[0]["reason"] == "시험 종료" and a[0]["performed_by"]
    assert a[0]["before_value"]["review_status"] == "DRAFT" and a[0]["after_value"]["review_status"] == "DEPRECATED"


@tcs("TC-FR-MASTER-02-10-IT")
@pytest.mark.parametrize("role", ["NO_MEMBERSHIP_FO"])
def test_variety_reads_denied(tc, client, hdr, crop, make, uniq, role):
    # CODE_MASTER_VIEW (ADR-0166/0167): FM/FW/SM/AM/CO may read -> case 02-10's denial of them conflicts (qa)
    v = make(uniq)
    for path in (f"/crops/{crop['crop_id']}/varieties", f"/varieties/{v['variety_id']}"):
        r = client.get(f"{API}{path}", headers=hdr[role])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


@pytest.mark.parametrize("role", NO_MANAGE + ["OTHER_FARM_FW", "NO_MEMBERSHIP_FO"])
def test_variety_writes_denied_and_unchanged(client, hdr, rows, crop, make, uniq, role):
    v = make(uniq)
    n, before = _nv(rows), rows("SELECT * FROM crop_variety WHERE variety_id = %s", (v["variety_id"],))
    assert client.post(f"{API}/crops/{crop['crop_id']}/varieties", json=_body(uniq + "Q"), headers=hdr[role]).status_code == 403
    assert client.patch(f"{API}/varieties/{v['variety_id']}", json={"variety_name": "x"}, headers=hdr[role]).status_code == 403
    assert client.post(f"{API}/varieties/{v['variety_id']}/cancel", json={"reason": "x"}, headers=hdr[role]).status_code == 403
    assert _nv(rows) == n and rows("SELECT * FROM crop_variety WHERE variety_id = %s", (v["variety_id"],)) == before


@tcs("TC-FR-MASTER-02-13-IT")
def test_confidence_and_status_are_stored_together(tc, client, hdr, crop, uniq):
    r = client.post(f"{API}/crops/{crop['crop_id']}/varieties",
                    json=_body(uniq, confidence_level="B", review_status="DRAFT"), headers=hdr["SYS_ADMIN"])
    assert r.status_code == 201
    assert (r.json()["confidence_level"], r.json()["review_status"]) == ("B", "DRAFT")
    for status in ("REVIEWED", "APPROVED"):
        r2 = client.post(f"{API}/crops/{crop['crop_id']}/varieties",
                         json=_body(uniq + status[:1], confidence_level="A", review_status=status), headers=hdr["SYS_ADMIN"])
        assert r2.status_code == 201 and r2.json()["review_status"] == status
    for bad in ({"confidence_level": "D"}, {"review_status": "PENDING"}):
        assert client.post(f"{API}/crops/{crop['crop_id']}/varieties", json=_body(uniq + "Z", **bad),
                           headers=hdr["SYS_ADMIN"]).status_code == 400


@tcs("TC-FR-MASTER-02-14-IT")
def test_review_status_transitions_are_recorded(tc, client, hdr, rows, make, uniq):
    v = make(uniq)
    for status in ("REVIEWED", "APPROVED"):
        assert client.patch(f"{API}/varieties/{v['variety_id']}", json={"review_status": status},
                            headers=hdr["FARM_OWNER"]).status_code == 200
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE' ORDER BY performed_at, audit_log_id",
             (v["variety_id"],))
    assert [(x["before_value"]["review_status"], x["after_value"]["review_status"]) for x in a] == [
        ("DRAFT", "REVIEWED"), ("REVIEWED", "APPROVED")]


@tcs("TC-FR-MASTER-02-15-IT")
def test_draft_variety_always_shows_grade_and_status(tc, client, hdr, make, uniq):
    v = make(uniq, confidence_level="C", review_status="DRAFT")
    for url in (f"{API}/varieties/{v['variety_id']}",):
        b = client.get(url, headers=hdr["CONSULTANT"]).json()
        assert b["confidence_level"] == "C" and b["review_status"] == "DRAFT"
    items = client.get(f"{API}/crops/{v['crop_id']}/varieties", headers=hdr["CONSULTANT"]).json()["items"]
    assert all(i["confidence_level"] and i["review_status"] for i in items)


# ---- FR-MASTER-09: crops of the extension set, cancel is a separate path ------------------------------------------

@tcs("TC-FR-MASTER-09-15-IT")
def test_extension_crops_are_registered_and_duplicates_refused(tc, client, hdr, rows):
    """DDL 18 already registered ONION/GARLIC/SWEETPOTATO/PEPPER (and RICE), so the 201 step is shown by test_post_crop
    in master_code with new codes; here: all four exist as crops and re-registering is refused (400)."""
    items = {c["crop_code"]: c for c in client.get(f"{API}/crops", headers=hdr["SYS_ADMIN"]).json()["items"]}
    cat = rows("""SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                   WHERE c.category_group = 'CROP_CATEGORY' AND d.detail_code = 'VEGETABLE'""")[0]["detail_id"]
    for code in ("ONION", "GARLIC", "SWEETPOTATO", "PEPPER"):
        assert code in items
        r = client.post(f"{API}/crops", json={"crop_code": code, "category_detail_id": str(cat), "name": "중복"},
                        headers=hdr["SYS_ADMIN"])
        assert r.status_code == 400 and r.json()["field_errors"][0]["code"] == "duplicate"


@tcs("TC-FR-MASTER-09-16-IT")
def test_cancelled_variety_leaves_lists_without_physical_delete(tc, client, hdr, rows, crop, make, uniq):
    keep, gone = make(uniq), make(uniq + "G")
    assert client.post(f"{API}/varieties/{gone['variety_id']}/cancel", json={"reason": "종료"},
                       headers=hdr["SYS_ADMIN"]).status_code == 200
    ids = {i["variety_id"] for i in client.get(f"{API}/crops/{crop['crop_id']}/varieties", headers=hdr["SYS_ADMIN"]).json()["items"]}
    assert keep["variety_id"] in ids and gone["variety_id"] not in ids
    incl = {i["variety_id"] for i in client.get(f"{API}/crops/{crop['crop_id']}/varieties?include_cancelled=true",
                                                headers=hdr["SYS_ADMIN"]).json()["items"]}
    assert gone["variety_id"] in incl
    assert rows("SELECT count(*) AS n FROM crop_variety WHERE variety_id = %s", (gone["variety_id"],))[0]["n"] == 1
    assert client.get(f"{API}/varieties/{gone['variety_id']}", headers=hdr["SYS_ADMIN"]).status_code == 200


# ---- FR-MASTER-04: history ----------------------------------------------------------------------------------------

@pytest.fixture()
def detail(client, hdr, rows, track, uniq):
    cat = rows("SELECT category_id FROM code_category WHERE category_group = 'UNIT_TYPE'")[0]["category_id"]
    r = client.post(f"{API}/code-details", json={"category_id": str(cat), "detail_code": "H" + uniq, "detail_name": "A"},
                    headers=hdr["SYS_ADMIN"])
    assert r.status_code == 201, r.text
    track("code_detail", "detail_id", r.json()["detail_id"])
    return r.json()


@tcs("TC-FR-MASTER-04-01-IT")
@pytest.mark.parametrize("role", VIEW)
def test_get_history(tc, client, hdr, detail, role):
    r = client.get(f"{API}/code-details/{detail['detail_id']}/history", headers=hdr[role])
    assert r.status_code == 200, r.text
    assert [i["action_type"] for i in r.json()["items"]] == ["CREATE"]
    assert client.get(f"{API}/code-details/00000000-0000-4000-8000-000000000000/history", headers=hdr[role]).status_code == 404


@tcs("TC-FR-MASTER-04-03-IT")
@pytest.mark.parametrize("role", ["NO_MEMBERSHIP_FO"])
def test_history_denied(tc, client, hdr, detail, role):
    r = client.get(f"{API}/code-details/{detail['detail_id']}/history", headers=hdr[role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


@tcs("TC-FR-MASTER-04-06-IT", "TC-FR-MASTER-04-07-IT")
def test_history_keeps_every_change_and_comes_from_audit_log(tc, client, hdr, rows, detail):
    h, did = hdr["FARM_OWNER"], detail["detail_id"]
    for name in ("B", "C"):
        assert client.patch(f"{API}/code-details/{did}", json={"detail_name": name}, headers=h).status_code == 200
    items = client.get(f"{API}/code-details/{did}/history", headers=h).json()["items"]
    assert [i["action_type"] for i in items] == ["CREATE", "UPDATE", "UPDATE"]
    assert [i["after_value"]["detail_name"] for i in items] == ["A", "B", "C"]  # the value at each point in time
    assert items[1]["before_value"]["detail_name"] == "A" and items[2]["before_value"]["detail_name"] == "B"
    assert all(i["entity_type"] == "code_detail" and i["performed_by"] and i["performed_at"] for i in items)
    assert items[1]["actor_role"] == "FARM_OWNER"
    assert all(i["after_value"]["detail_code"] == detail["detail_code"] for i in items)  # the code value never moves
    # the response is exactly the audit_log rows (no dedicated history table)
    db = rows("SELECT audit_log_id::text AS i FROM audit_log WHERE entity_type = 'code_detail' AND entity_id = %s", (did,))
    assert {r["i"] for r in db} == {i["audit_log_id"] for i in items}
    assert rows("""SELECT count(*) AS n FROM information_schema.tables
                    WHERE table_schema = current_schema() AND table_name ~ 'code_detail.*history'""")[0]["n"] == 0
