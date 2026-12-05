"""External data-source registry, Extended rules (WO-410; FR-DATASRC-01, FR-DATASRC-02; ADR-0002/0056).

Seed (DDL 18): DATA_SOURCE_MANAGE = FARM_OWNER, SYS_ADMIN; DATA_SOURCE_VIEW = FO, FM, SM, AM, CO, SA (not FIELD_WORKER).
Case DATASRC-02-02 lists FM, SM, AM, CO as denied for GET, which contradicts the seed and the case DATASRC-02-06
("일반 사용자도 조회 가능"); like the W1 tests (MASTER-03-01/04) these tests follow the seed (see RESULT-WO-410).
"""
from __future__ import annotations

import uuid

import pytest
from dsx_tcmark import tcs

API = "/api/v1"
MANAGE = ["FARM_OWNER", "SYS_ADMIN"]
VIEW = ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
NO_MANAGE = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT",
             "OTHER_FARM_FW", "NO_MEMBERSHIP_FO"]
NO_VIEW = ["FIELD_WORKER", "OTHER_FARM_FW", "NO_MEMBERSHIP_FO"]
STATUSES = ["PENDING_REVIEW", "RESTRICTED_USE", "APPROVED", "PROHIBITED"]
REQUIRED = ["source_org", "source_name", "source_url", "license_type", "usage_scope", "checked_at", "restriction_note"]


def _body(uniq, **over):
    return {"source_org": "기관 " + uniq, "source_name": "출처 " + uniq, "source_url": "https://example.invalid/" + uniq,
            "license_type": "비상업 이용 제한 가능", "usage_scope": "개발·검증 내부 사용", "checked_at": "2027-01-10",
            "restriction_note": "상업 이용 전 재확인", **over}


def _patch(**over):
    return {"license_type": "CC BY 4.0", "usage_scope": "내부 분석", "checked_at": "2027-05-10T09:00:00+09:00",
            "restriction_note": "출처 표시 필요", "reason": "라이선스 재확인", **over}


@pytest.fixture()
def src(client, hdr, track, uniq):
    r = client.post(f"{API}/data-sources", json=_body(uniq), headers=hdr["SYS_ADMIN"])
    assert r.status_code == 201, r.text
    track("data_source_registry", "source_id", r.json()["source_id"])
    return r.json()


def _row(rows, sid):
    return rows("SELECT * FROM data_source_registry WHERE source_id = %s", (sid,))[0]


def _n(rows):
    return rows("SELECT count(*) AS n FROM data_source_registry")[0]["n"]


# ---------------------------------------------------------------- PATCH
@tcs("TC-FR-DATASRC-01-01-IT")
@pytest.mark.parametrize("role", MANAGE)
def test_patch_happy(tc, client, hdr, rows, src, role):
    r = client.patch(f"{API}/data-sources/{src['source_id']}", json=_patch(review_status="RESTRICTED_USE"),
                     headers=hdr[role])
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["license_type"] == "CC BY 4.0" and j["usage_scope"] == "내부 분석"
    assert j["checked_at"] == "2027-05-10" and j["restriction_note"] == "출처 표시 필요"
    assert j["review_status"] == "RESTRICTED_USE"
    db = _row(rows, src["source_id"])
    assert db["license_type"] == "CC BY 4.0" and str(db["checked_at"]) == "2027-05-10"
    assert db["review_status"] == "RESTRICTED_USE"
    assert db["source_org"] == src["source_org"] and db["source_url"] == src["source_url"]  # untouched


@tcs("TC-FR-DATASRC-01-02-IT")
@pytest.mark.parametrize(
    "field,value",
    [("license_type", ""), ("usage_scope", ""), ("restriction_note", ""), ("checked_at", "not-a-date"),
     ("checked_at", ""), ("review_status", "OK"), ("review_status", "approved"), ("license_type", None),
     ("usage_scope", None), ("checked_at", None), ("restriction_note", None), ("review_status", None),
     ("source_org", "다른 기관"), ("source_url", "https://example.invalid/x")],
)
def test_patch_validation(tc, client, hdr, rows, src, field, value):
    before = _row(rows, src["source_id"])
    r = client.patch(f"{API}/data-sources/{src['source_id']}", json=_patch(**{field: value}), headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert any(f["field"] == field for f in r.json()["field_errors"]), r.json()
    assert _row(rows, src["source_id"]) == before
    assert rows("SELECT 1 FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (src["source_id"],)) == []


@tcs("TC-FR-DATASRC-01-02-IT")
def test_patch_without_any_change_field_is_400(tc, client, hdr, src):
    r = client.patch(f"{API}/data-sources/{src['source_id']}", json={"reason": "변경 없음"}, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text


@tcs("TC-FR-DATASRC-01-02-IT")
def test_patch_omitted_field_means_no_change(tc, client, hdr, rows, src):
    r = client.patch(f"{API}/data-sources/{src['source_id']}", json={"restriction_note": "새 제한", "reason": "정정"},
                     headers=hdr["FARM_OWNER"])
    assert r.status_code == 200, r.text
    db = _row(rows, src["source_id"])
    assert db["restriction_note"] == "새 제한" and db["license_type"] == src["license_type"]
    assert db["usage_scope"] == src["usage_scope"] and db["review_status"] == "PENDING_REVIEW"


@tcs("TC-FR-DATASRC-01-03-IT")
@pytest.mark.parametrize("role", MANAGE)
def test_patch_reason_required_and_audited(tc, client, hdr, rows, src, role):
    sid = src["source_id"]
    for bad in (None, "", "   "):
        body = _patch(review_status="APPROVED")
        if bad is None:
            body.pop("reason")
        else:
            body["reason"] = bad
        r = client.patch(f"{API}/data-sources/{sid}", json=body, headers=hdr[role])
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
        assert any(f["field"] == "reason" for f in r.json()["field_errors"])
    assert _row(rows, sid)["review_status"] == "PENDING_REVIEW"
    assert rows("SELECT 1 FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (sid,)) == []
    r = client.patch(f"{API}/data-sources/{sid}", json=_patch(review_status="APPROVED"), headers=hdr[role])
    assert r.status_code == 200, r.text
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (sid,))
    assert len(a) == 1
    assert a[0]["entity_type"] == "data_source_registry" and a[0]["actor_role"] == role
    assert a[0]["reason"] == "라이선스 재확인"
    assert a[0]["before_value"]["review_status"] == "PENDING_REVIEW"
    assert a[0]["after_value"]["review_status"] == "APPROVED"
    assert a[0]["before_value"]["license_type"] == src["license_type"] and a[0]["after_value"]["license_type"] == "CC BY 4.0"


@tcs("TC-FR-DATASRC-01-06-IT")
@pytest.mark.parametrize("role", NO_MANAGE)
def test_patch_denied(tc, client, hdr, rows, src, role):
    before = _row(rows, src["source_id"])
    r = client.patch(f"{API}/data-sources/{src['source_id']}", json=_patch(), headers=hdr[role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _row(rows, src["source_id"]) == before


def test_patch_anonymous_401(client, src):
    r = client.patch(f"{API}/data-sources/{src['source_id']}", json=_patch())
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"


@pytest.mark.parametrize("sid", [str(uuid.uuid4()), "not-a-uuid", "123"])
def test_patch_and_get_unknown_id_404(client, hdr, sid):
    r = client.patch(f"{API}/data-sources/{sid}", json=_patch(), headers=hdr["SYS_ADMIN"])
    assert r.status_code == 404 and r.json()["error_code"] == "NOT_FOUND", r.text
    r = client.get(f"{API}/data-sources/{sid}", headers=hdr["SYS_ADMIN"])
    assert r.status_code == 404 and r.json()["error_code"] == "NOT_FOUND", r.text


def test_patch_optimistic_lock(client, hdr, src):
    sid = src["source_id"]
    ok = client.patch(f"{API}/data-sources/{sid}", json=_patch(expected_updated_at=src["updated_at"]),
                      headers=hdr["SYS_ADMIN"])
    assert ok.status_code == 200, ok.text
    stale = client.patch(f"{API}/data-sources/{sid}", json=_patch(expected_updated_at=src["updated_at"]),
                         headers=hdr["SYS_ADMIN"])
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE", stale.text
    fresh = client.patch(f"{API}/data-sources/{sid}", json=_patch(expected_updated_at=ok.json()["updated_at"]),
                         headers=hdr["SYS_ADMIN"])
    assert fresh.status_code == 200, fresh.text


# ---------------------------------------------------------------- POST (Extended rules on the W1 route)
@tcs("TC-FR-DATASRC-01-04-IT")
@pytest.mark.parametrize("role", MANAGE)
def test_post_happy(tc, client, hdr, rows, track, uniq, role):
    body = _body(uniq, checked_at="2027-05-10T09:00:00+09:00")
    r = client.post(f"{API}/data-sources", json=body, headers=hdr[role])
    assert r.status_code == 201, r.text
    track("data_source_registry", "source_id", r.json()["source_id"])
    j = r.json()
    assert j["review_status"] == "PENDING_REVIEW" and j["checked_at"] == "2027-05-10"
    for k in ("source_org", "source_name", "source_url", "license_type", "usage_scope", "restriction_note"):
        assert j[k] == body[k], k
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s", (j["source_id"],))
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["actor_role"] == role


@tcs("TC-FR-DATASRC-01-05-IT")
@pytest.mark.parametrize(
    "mutate",
    [("del", f) for f in REQUIRED] + [("set", f, "") for f in REQUIRED] + [("set", f, None) for f in REQUIRED]
    + [("set", "source_url", "테스트"), ("set", "source_url", "ftp://example.invalid/x"),
       ("set", "source_url", "https://"), ("set", "source_url", "not a url"),
       ("set", "checked_at", "not-a-date"), ("set", "review_status", "OK")],
)
def test_post_validation(tc, client, hdr, rows, uniq, mutate):
    body = _body(uniq)
    field = mutate[1]
    if mutate[0] == "del":
        body.pop(field)
    else:
        body[field] = mutate[2]
    n = _n(rows)
    r = client.post(f"{API}/data-sources", json=body, headers=hdr["SYS_ADMIN"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert any(f["field"] == field for f in r.json()["field_errors"]), r.json()
    assert _n(rows) == n


# ---------------------------------------------------------------- acceptance
@tcs("TC-FR-DATASRC-01-09-IT")
def test_register_then_reconfirm_with_four_statuses(tc, client, hdr, rows, track, uniq):
    h = hdr["SYS_ADMIN"]
    r = client.post(f"{API}/data-sources", json=_body(uniq), headers=h)
    assert r.status_code == 201, r.text
    sid = r.json()["source_id"]
    track("data_source_registry", "source_id", sid)
    assert r.json()["review_status"] == "PENDING_REVIEW"
    for status in STATUSES[1:] + ["PENDING_REVIEW"]:
        p = client.patch(f"{API}/data-sources/{sid}", json=_patch(review_status=status, reason="재확인 " + status),
                         headers=h)
        assert p.status_code == 200 and p.json()["review_status"] == status, p.text
    bad = client.patch(f"{API}/data-sources/{sid}", json=_patch(review_status="UNKNOWN"), headers=h)
    assert bad.status_code == 400 and bad.json()["error_code"] == "VALIDATION_FAILED"
    noreason = _patch(review_status="APPROVED")
    noreason.pop("reason")
    assert client.patch(f"{API}/data-sources/{sid}", json=noreason, headers=h).status_code == 400
    assert len(rows("SELECT 1 FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (sid,))) == 4
    assert _row(rows, sid)["review_status"] == "PENDING_REVIEW"


# ---------------------------------------------------------------- GET
@tcs("TC-FR-DATASRC-02-01-IT")
@pytest.mark.parametrize("role", MANAGE)
def test_get_list_and_one(tc, client, hdr, src, role):
    r = client.get(f"{API}/data-sources", headers=hdr[role])
    assert r.status_code == 200, r.text
    assert src["source_id"] in {i["source_id"] for i in r.json()["items"]}
    one = client.get(f"{API}/data-sources/{src['source_id']}", headers=hdr[role])
    assert one.status_code == 200, one.text
    assert one.json() == src


@tcs("TC-FR-DATASRC-02-02-IT")
@pytest.mark.parametrize("role", NO_VIEW)
def test_get_denied(tc, client, hdr, src, role):
    for url in (f"{API}/data-sources", f"{API}/data-sources/{src['source_id']}"):
        r = client.get(url, headers=hdr[role])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text


def test_get_one_anonymous_401(client, src):
    assert client.get(f"{API}/data-sources/{src['source_id']}").status_code == 401


@tcs("TC-FR-DATASRC-02-06-IT")
@pytest.mark.parametrize("role", VIEW)
@pytest.mark.parametrize("status", STATUSES)
def test_ordinary_users_see_source_name_license_and_review_status(tc, client, hdr, src, role, status):
    p = client.patch(f"{API}/data-sources/{src['source_id']}", json=_patch(review_status=status),
                     headers=hdr["SYS_ADMIN"])
    assert p.status_code == 200, p.text
    r = client.get(f"{API}/data-sources/{src['source_id']}", headers=hdr[role])
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["source_name"] == src["source_name"] and j["license_type"] == "CC BY 4.0"
    assert j["review_status"] == status
    lst = next(i for i in client.get(f"{API}/data-sources", headers=hdr[role]).json()["items"]
               if i["source_id"] == src["source_id"])
    assert lst["review_status"] == status and lst["license_type"] == "CC BY 4.0"


# ---------------------------------------------------------------- public service functions
@tcs("TC-FR-DATASRC-02-06-IT")
def test_source_badge_shape_and_missing(tc, engine, hdr, client, src):
    from app.modules.data_source_ext import source_badge

    with engine.connect() as conn:
        badge = source_badge(conn, uuid.UUID(src["source_id"]))
        assert badge is not None
        assert badge["source_id"] == src["source_id"] and badge["source_name"] == src["source_name"]
        assert badge["license_type"] == src["license_type"] and badge["review_status"] == "PENDING_REVIEW"
        assert badge["usage_scope"] == src["usage_scope"] and badge["restriction_note"] == src["restriction_note"]
        assert source_badge(conn, str(uuid.uuid4())) is None
        assert source_badge(conn, "not-a-uuid") is None
        assert source_badge(conn, None) is None


@tcs("TC-FR-DATASRC-02-06-IT")
def test_source_badge_follows_review_status(tc, engine, client, hdr, src):
    from app.modules.data_source_ext import source_badge

    client.patch(f"{API}/data-sources/{src['source_id']}", json=_patch(review_status="PROHIBITED"),
                 headers=hdr["SYS_ADMIN"])
    with engine.connect() as conn:
        assert source_badge(conn, src["source_id"])["review_status"] == "PROHIBITED"  # type: ignore[index]


@tcs("TC-FR-DATASRC-01-09-IT")
@pytest.mark.parametrize("status,ok", [("PENDING_REVIEW", True), ("RESTRICTED_USE", True), ("APPROVED", True),
                                       ("PROHIBITED", False)])
def test_assert_selectable_blocks_prohibited(tc, engine, client, hdr, src, status, ok):
    from app.core.errors import AppError
    from app.modules.data_source_ext import assert_selectable

    assert client.patch(f"{API}/data-sources/{src['source_id']}", json=_patch(review_status=status),
                        headers=hdr["SYS_ADMIN"]).status_code == 200
    with engine.connect() as conn:
        if ok:
            assert_selectable(conn, src["source_id"])
        else:
            with pytest.raises(AppError) as ei:
                assert_selectable(conn, src["source_id"], field="price_source_id")
            assert ei.value.error_code == "VALIDATION_FAILED" and ei.value.status_code == 400
            assert any(f.field == "price_source_id" for f in ei.value.field_errors)


@tcs("TC-FR-DATASRC-01-09-IT")
@pytest.mark.parametrize("bad", [str(uuid.uuid4()), "not-a-uuid", None])
def test_assert_selectable_unknown_is_404(tc, engine, bad):
    from app.core.errors import AppError
    from app.modules.data_source_ext import assert_selectable

    with engine.connect() as conn, pytest.raises(AppError) as ei:
        assert_selectable(conn, bad)
    assert ei.value.error_code == "NOT_FOUND" and ei.value.status_code == 404


@tcs("TC-FR-DATASRC-02-06-IT")
def test_source_object_has_exactly_the_four_fixed_keys(tc, engine, src):
    from app.modules.data_source_ext import source_object

    with engine.connect() as conn:
        obj = source_object(conn, src["source_id"])
        assert obj == {"source_id": src["source_id"], "source_name": src["source_name"],
                       "license_type": src["license_type"], "review_status": "PENDING_REVIEW"}
        assert source_object(conn, str(uuid.uuid4())) is None
