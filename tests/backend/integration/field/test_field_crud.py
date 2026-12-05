"""GET/POST /fields, PATCH /fields/{id}, POST /fields/{id}/cancel (FR-FIELD-01/02/03/05; API spec Core v1.26 section 2).

@trace FR-FIELD-01, FR-FIELD-02, FR-FIELD-03, FR-FIELD-05
"""
from __future__ import annotations

import re
import threading

import pytest
from field_tcmark import LOC, field_body, login, tc

API = "/api/v1/fields"
CODE_RE = re.compile(r"^[A-Z][0-9]{2}$")


def _q(fid):
    return {"farm_business_id": str(fid)}


def _post(client, w, role, **over):
    return client.post(API, params=_q(w["fid"]), json=field_body(**over), headers=w["h"][role])


# @trace FR-FIELD-01
@tc("TC-FR-FIELD-01-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "CONSULTANT"])
def test_get_fields_by_permitted_roles(tc, client, world, role):
    r = client.get(API, params=_q(world["fid"]), headers=world["h"][role])
    assert r.status_code == 200, r.text
    assert isinstance(r.json()["items"], list)


# @trace FR-FIELD-01, FR-FIELD-05
@tc("TC-FR-FIELD-01-02-IT", "TC-FR-FIELD-05-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_post_field_by_permitted_roles(tc, client, world, role):
    r = _post(client, world, role)
    assert r.status_code == 201, r.text
    b = r.json()
    assert CODE_RE.match(b["field_code"]) and "-" not in b["field_code"]
    assert b["name"] == "테스트 필지" and b["area_m2"] == 3300 and b["soil_type"] == "양토"
    assert b["farm_business_id"] == str(world["fid"])


# @trace FR-FIELD-01, FR-FIELD-05
@tc("TC-FR-FIELD-01-03-IT", "TC-FR-FIELD-05-02-IT")
def test_post_field_validation(tc, client, world, rows):
    n0 = rows("SELECT count(*) AS n FROM field WHERE farm_business_id = %s", (world["fid"],))[0]["n"]
    for key in ("name", "location", "area_m2", "soil_type"):
        b = field_body()
        del b[key]
        r = client.post(API, params=_q(world["fid"]), json=b, headers=world["h"]["FARM_OWNER"])
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, r.text)
        assert key in {fe["field"] for fe in r.json()["field_errors"]}, key
    bad = {"name": "", "location": "", "area_m2": -1, "soil_type": ""}
    for key, val in bad.items():
        r = _post(client, world, "FARM_OWNER", **{key: val})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, r.text)
        assert key in {fe["field"] for fe in r.json()["field_errors"]}, key
    assert _post(client, world, "FARM_OWNER", area_m2=0).status_code == 400
    assert rows("SELECT count(*) AS n FROM field WHERE farm_business_id = %s", (world["fid"],))[0]["n"] == n0


# @trace FR-FIELD-01
@tc("TC-FR-FIELD-01-04-IT")
@pytest.mark.parametrize("role", ["SALES_MANAGER", "ACCOUNT_MANAGER", "SYS_ADMIN"])
def test_get_fields_denied_roles(tc, client, world, role):
    r = client.get(API, params=_q(world["fid"]), headers=world["h"][role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


# @trace FR-FIELD-01
@tc("TC-FR-FIELD-01-04-IT")
def test_get_fields_outside_account_and_without_farm(tc, client, world):
    assert client.get(API, params=_q(world["fid_b"]), headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(API, params=_q(world["fid"]), headers=world["h_b"]).status_code == 403
    r = client.get(API, headers=world["h"]["FARM_OWNER"])  # farm_business_id is required
    assert r.status_code == 400


# @trace FR-FIELD-01
@tc("TC-FR-FIELD-01-07-IT")
def test_field_registration_records_all_attributes(tc, client, world, rows):
    r = _post(client, world, "FARM_OWNER", area_m2=3300)
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["location"]["type"] == "Polygon" and b["address"] == "전남 무안군 현경면" and b["lot_number"] == "123-4"
    assert (b["area_m2"], b["soil_type"], b["irrigation_type"], b["drainage_type"], b["ownership_type"]) == (
        3300, "양토", "관개수로", "GOOD", "OWNED")
    row = rows("SELECT * FROM field WHERE field_id = %s", (b["field_id"],))[0]
    assert row["drainage_type"] == "GOOD" and row["address"] and row["lot_number"] == "123-4"
    assert _post(client, world, "FARM_OWNER", drainage_type="BAD").status_code == 400
    r2 = _post(client, world, "FARM_OWNER", drainage_type=None)
    assert r2.status_code == 201 and r2.json()["drainage_type"] is None
    b3 = field_body()
    del b3["drainage_type"]
    assert client.post(API, params=_q(world["fid"]), json=b3, headers=world["h"]["FARM_OWNER"]).status_code == 201
    assert rows("SELECT 1 FROM audit_log WHERE entity_type='field' AND entity_id=%s AND action_type='CREATE'",
                (b["field_id"],))


# @trace FR-FIELD-01
@tc("TC-FR-FIELD-01-08-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_field_worker_and_others_cannot_register(tc, client, world, rows, role):
    r = _post(client, world, role)
    assert r.status_code == 403
    assert rows("SELECT count(*) AS n FROM field WHERE farm_business_id=%s", (world["fid"],))[0]["n"] == 0


# @trace FR-FIELD-02, FR-FIELD-03
@tc("TC-FR-FIELD-02-01-IT", "TC-FR-FIELD-03-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_patch_field_by_permitted_roles(tc, client, world, rows, role):
    f = _post(client, world, "FARM_OWNER").json()
    r = client.patch(f"{API}/{f['field_id']}", headers=world["h"][role],
                     json={"name": "바뀐 이름", "ownership_type": "LEASED", "address": "새 주소", "drainage_type": "POOR",
                           "lot_number": "9-9", "reason": "정정 사유"})
    assert r.status_code == 200, r.text
    b = r.json()
    assert (b["name"], b["ownership_type"], b["address"], b["drainage_type"]) == ("바뀐 이름", "LEASED", "새 주소", "POOR")
    assert b["field_code"] == f["field_code"]
    aud = rows("SELECT * FROM audit_log WHERE entity_type='field' AND entity_id=%s AND action_type='UPDATE'",
               (f["field_id"],))
    assert len(aud) == 1 and aud[0]["before_value"]["name"] == "테스트 필지" and aud[0]["after_value"]["name"] == "바뀐 이름"
    new_loc = {"type": "Polygon", "coordinates": [[[126.5, 35.0], [126.501, 35.0], [126.501, 35.001], [126.5, 35.0]]]}
    r2 = client.patch(f"{API}/{f['field_id']}", json={"location": new_loc, "reason": "정정 사유"}, headers=world["h"][role])
    assert r2.status_code == 200 and r2.json()["location"]["coordinates"][0][0] == [126.5, 35.0]


# @trace FR-FIELD-02, FR-FIELD-03
@tc("TC-FR-FIELD-02-02-IT", "TC-FR-FIELD-03-02-IT")
def test_patch_field_validation(tc, client, world, rows):
    f = _post(client, world, "FARM_OWNER").json()
    h = world["h"]["FARM_OWNER"]
    for key, val in {"name": "", "location": "", "ownership_type": "", "drainage_type": "X", "area_m2": 5}.items():
        r = client.patch(f"{API}/{f['field_id']}", json={key: val, "reason": "정정 사유"}, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, r.text)
        assert key in {fe["field"] for fe in r.json()["field_errors"]}, key
    for key in ("name", "location", "ownership_type"):  # explicit null of a mandatory attribute
        assert client.patch(f"{API}/{f['field_id']}", json={key: None, "reason": "정정 사유"}, headers=h).status_code == 400
    row = rows("SELECT name, ownership_type FROM field WHERE field_id=%s", (f["field_id"],))[0]
    assert (row["name"], row["ownership_type"]) == ("테스트 필지", "OWNED")
    # ASSUMPTION (ADR-0166 precedent): a PATCH that omits a field is not an error (case step 1 conflicts, see RESULT)
    assert client.patch(f"{API}/{f['field_id']}", json={"reason": "정정 사유"}, headers=h).status_code == 200


# @trace FR-FIELD-02, FR-FIELD-03
@tc("TC-FR-FIELD-02-07-IT", "TC-FR-FIELD-03-03-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_patch_field_denied(tc, client, world, rows, role):
    f = _post(client, world, "FARM_OWNER").json()
    r = client.patch(f"{API}/{f['field_id']}", json={"name": "해킹"}, headers=world["h"][role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert rows("SELECT name FROM field WHERE field_id=%s", (f["field_id"],))[0]["name"] == "테스트 필지"


# @trace FR-FIELD-02, FR-FIELD-03
@tc("TC-FR-FIELD-02-07-IT", "TC-FR-FIELD-03-03-IT")
def test_patch_field_other_account_denied(tc, client, world):
    f = _post(client, world, "FARM_OWNER").json()
    assert client.patch(f"{API}/{f['field_id']}", json={"name": "x"}, headers=world["h_b"]).status_code == 403
    r = client.patch(f"{API}/{f['field_id']}", params=_q(world["fid_b"]), json={"name": "x"},
                     headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 403


# @trace FR-FIELD-02
@tc("TC-FR-FIELD-02-03-IT", "TC-FR-FIELD-02-14-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_cancel_field_is_not_a_delete(tc, client, world, rows, role):
    f = _post(client, world, "FARM_OWNER").json()
    r = client.post(f"{API}/{f['field_id']}/cancel", json={"reason": "테스트 사유"}, headers=world["h"][role])
    assert r.status_code == 200, r.text
    assert r.json()["cancelled_at"] and r.json()["cancel_reason"] == "테스트 사유"
    assert rows("SELECT cancelled_at FROM field WHERE field_id=%s", (f["field_id"],))[0]["cancelled_at"]
    ids = [i["field_id"] for i in client.get(API, params=_q(world["fid"]), headers=world["h"]["FARM_OWNER"]).json()["items"]]
    assert f["field_id"] not in ids
    inc = client.get(API, params={**_q(world["fid"]), "include_cancelled": "true"}, headers=world["h"]["FARM_OWNER"])
    assert f["field_id"] in [i["field_id"] for i in inc.json()["items"]]


# @trace FR-FIELD-02
@tc("TC-FR-FIELD-02-04-IT")
def test_cancel_field_validation(tc, client, world, rows):
    f = _post(client, world, "FARM_OWNER").json()
    h = world["h"]["FARM_OWNER"]
    for body in ({}, {"reason": ""}, {"reason": "   "}):
        r = client.post(f"{API}/{f['field_id']}/cancel", json=body, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", body
        assert "reason" in {fe["field"] for fe in r.json()["field_errors"]}
    assert rows("SELECT cancelled_at FROM field WHERE field_id=%s", (f["field_id"],))[0]["cancelled_at"] is None


# @trace FR-FIELD-02
@tc("TC-FR-FIELD-02-05-IT")
def test_cancel_field_twice_and_with_active_cycle(tc, client, world, mk_cycle, rows):
    h = world["h"]["FARM_OWNER"]
    f = _post(client, world, "FARM_OWNER").json()
    assert client.post(f"{API}/{f['field_id']}/cancel", json={"reason": "a"}, headers=h).status_code == 200
    r = client.post(f"{API}/{f['field_id']}/cancel", json={"reason": "b"}, headers=h)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert client.patch(f"{API}/{f['field_id']}", json={"name": "z", "reason": "정정 사유"}, headers=h).status_code == 409
    for st in ("PLANNED", "IN_PROGRESS", "HARVESTED"):
        g = _post(client, world, "FARM_OWNER").json()
        mk_cycle(world["fid"], g["field_id"], status=st)
        r = client.post(f"{API}/{g['field_id']}/cancel", json={"reason": "x"}, headers=h)
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", st
        assert rows("SELECT cancelled_at FROM field WHERE field_id=%s", (g["field_id"],))[0]["cancelled_at"] is None
    g = _post(client, world, "FARM_OWNER").json()
    mk_cycle(world["fid"], g["field_id"], status="CLOSED")
    assert client.post(f"{API}/{g['field_id']}/cancel", json={"reason": "x"}, headers=h).status_code == 200


# @trace FR-FIELD-02
@tc("TC-FR-FIELD-02-06-IT")
def test_cancel_field_audit(tc, client, world, rows):
    f = _post(client, world, "FARM_MANAGER").json()
    client.post(f"{API}/{f['field_id']}/cancel", json={}, headers=world["h"]["FARM_MANAGER"])
    assert not rows("SELECT 1 FROM audit_log WHERE entity_id=%s AND action_type='CANCEL'", (f["field_id"],))
    client.post(f"{API}/{f['field_id']}/cancel", json={"reason": "사유"}, headers=world["h"]["FARM_MANAGER"])
    aud = rows("SELECT * FROM audit_log WHERE entity_id=%s AND action_type='CANCEL'", (f["field_id"],))
    assert len(aud) == 1 and aud[0]["reason"] == "사유" and aud[0]["actor_role"] == "FARM_MANAGER"
    assert aud[0]["performed_by"] == world["users"]["FARM_MANAGER"]["app_user_id"]
    assert aud[0]["before_value"]["cancelled_at"] is None and aud[0]["after_value"]["cancelled_at"]


# @trace FR-FIELD-05
@tc("TC-FR-FIELD-05-06-IT")
def test_field_code_unique_sequential_immutable(tc, client, world, rows, admin):
    codes = [_post(client, world, "FARM_OWNER").json()["field_code"] for _ in range(3)]
    assert codes == ["A01", "A02", "A03"]
    f = _post(client, world, "FARM_OWNER").json()
    h = world["h"]["FARM_OWNER"]
    # the code is never client supplied (server numbering, PD-30): POST and PATCH refuse it
    r = client.post(API, params=_q(world["fid"]), json=field_body(field_code="A01"), headers=h)
    assert r.status_code == 400 and "field_code" in {fe["field"] for fe in r.json()["field_errors"]}
    r = client.patch(f"{API}/{f['field_id']}", json={"field_code": "Z99"}, headers=h)
    assert r.status_code == 400 and "field_code" in {fe["field"] for fe in r.json()["field_errors"]}
    assert rows("SELECT field_code FROM field WHERE field_id=%s", (f["field_id"],))[0]["field_code"] == f["field_code"]
    # a cancelled field keeps its code (never reused)
    client.post(f"{API}/{f['field_id']}/cancel", json={"reason": "x"}, headers=h)
    assert _post(client, world, "FARM_OWNER").json()["field_code"] == "A05"
    # the DB also enforces uniqueness and the no-hyphen rule
    import psycopg2

    cur = admin.cursor()
    with pytest.raises(psycopg2.IntegrityError):
        cur.execute("INSERT INTO field (farm_business_id, field_code, name, owner_id) SELECT farm_business_id, field_code,"
                    " 'dup', owner_id FROM field WHERE field_id = %s", (f["field_id"],))
    with pytest.raises(psycopg2.IntegrityError):
        cur.execute("INSERT INTO field (farm_business_id, field_code, name, owner_id) SELECT farm_business_id, 'A-1',"
                    " 'h', owner_id FROM field WHERE field_id = %s", (f["field_id"],))
    cur.close()


# @trace FR-FIELD-05
@tc("TC-FR-FIELD-05-06-IT")
def test_field_code_concurrent_creation_is_unique(tc, client, world):
    out: list[str] = []

    def go():
        r = _post(client, world, "FARM_OWNER")
        out.append(r.json().get("field_code", f"ERR{r.status_code}"))

    ts = [threading.Thread(target=go) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(set(out)) == 8 and all(CODE_RE.match(c) for c in out), out


# @trace FR-FIELD-05
@tc("TC-FR-FIELD-05-07-IT")
def test_same_code_in_another_account(tc, client, world, make_user, make_farm):
    other_owner = make_user(role="FARM_OWNER")
    fb = make_farm(other_owner)
    a = _post(client, world, "FARM_OWNER").json()
    r = client.post(API, params=_q(fb["farm_business_id"]), json=field_body(), headers=login(client, other_owner))
    assert r.status_code == 201 and r.json()["field_code"] == a["field_code"] == "A01"


# @trace FR-FIELD-05
@tc("TC-FR-FIELD-05-03-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_post_field_denied_roles_and_outsider(tc, client, world, role):
    assert _post(client, world, role).status_code == 403
    assert client.post(API, params=_q(world["fid"]), json=field_body(), headers=world["h_b"]).status_code == 403
    assert client.post(API, params=_q(world["fid_b"]), json=field_body(), headers=world["h"]["FARM_OWNER"]).status_code == 403


# @trace FR-FIELD-05
def test_field_code_exhaustion_is_422(client, world, mk_field, owner):
    mk_field(world["fid"], owner["user_id"], field_code="Z99")
    r = _post(client, world, "FARM_OWNER")
    assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE"


# @trace FR-FIELD-03
@tc("TC-FR-FIELD-03-09-IT")
def test_owner_defaults_to_representative(tc, client, world, owner):
    r = _post(client, world, "FARM_MANAGER")
    assert r.status_code == 201 and r.json()["owner_id"] == owner["user_id"]


# @trace FR-FIELD-01
def test_location_must_be_a_valid_polygon(client, world):
    bad = {"type": "Polygon", "coordinates": [[[126.4, 34.9], [126.5, 35.0], [126.4, 35.0], [126.5, 34.9], [126.4, 34.9]]]}
    assert _post(client, world, "FARM_OWNER", location=bad).status_code == 400  # self-intersecting
    assert _post(client, world, "FARM_OWNER", location="테스트").status_code == 400
    assert _post(client, world, "FARM_OWNER", location={"type": "Point", "coordinates": [1, 2]}).status_code == 400
    assert _post(client, world, "FARM_OWNER", location=LOC).status_code == 201
