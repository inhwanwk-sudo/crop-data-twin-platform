"""OTP sender / entrustment notice admin and the public notice (FR-AUTH-27; ADR-0156 section 4, ADR-0054 pattern C).

@trace FR-AUTH-27
"""
from __future__ import annotations

import pytest
from factories.wo103_fixtures import API, login, tc

OTHER_ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]


@pytest.fixture(autouse=True)
def _clean_providers(admin):
    """One active provider at a time: start every test with an empty table (admin connection, temp schema only)."""
    admin.cursor().execute("DELETE FROM otp_provider_config")


@pytest.fixture()
def sa(client, make_user):
    return login(client, make_user(role="SYS_ADMIN"))


def new_provider(**over) -> dict:
    body = {
        "provider_name": "시험문자(주)",
        "entrusted_task": "OTP 문자 발송",
        "entrustment_notice": "휴대폰번호 처리를 시험문자(주)에 위탁합니다.",
        "notice_version": "v1",
        "effective_start_date": "2026-11-01",
    }
    body.update(over)
    return body


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-10-IT")
def test_sys_admin_registers_edits_ends_and_lists(tc, client, sa, rows):
    r = client.post(f"{API}/admin/otp-providers", json=new_provider(), headers=sa)
    assert r.status_code == 201, r.text
    created = r.json()
    pid = created["provider_id"]
    assert created["provider_name"] == "시험문자(주)" and created["is_active"] is True
    assert created["effective_end_date"] is None

    p = client.patch(
        f"{API}/admin/otp-providers/{pid}",
        json={"entrustment_notice": "수정된 위탁 고지", "notice_version": "v1.1", "reason": "문구 수정"},
        headers=sa,
    )
    assert p.status_code == 200, p.text
    assert p.json()["entrustment_notice"] == "수정된 위탁 고지" and p.json()["notice_version"] == "v1.1"
    audit = rows("SELECT * FROM audit_log WHERE entity_type = 'otp_provider_config' AND entity_id = %s", (pid,))
    assert {a["action_type"] for a in audit} >= {"CREATE", "UPDATE"}
    upd = next(a for a in audit if a["action_type"] == "UPDATE")
    assert upd["reason"] == "문구 수정" and upd["before_value"] and upd["after_value"]

    end = client.patch(
        f"{API}/admin/otp-providers/{pid}",
        json={"effective_end_date": "2026-12-31", "reason": "계약 종료"},
        headers=sa,
    )
    assert end.status_code == 200 and end.json()["is_active"] is False and end.json()["effective_end_date"] == "2026-12-31"

    lst = client.get(f"{API}/admin/otp-providers", headers=sa)
    assert lst.status_code == 200 and [x["provider_id"] for x in lst.json()["items"]] == [pid]  # history stays


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-10-IT")
def test_provider_name_is_not_editable_and_a_reason_is_required(tc, client, sa):
    pid = client.post(f"{API}/admin/otp-providers", json=new_provider(), headers=sa).json()["provider_id"]
    name = client.patch(f"{API}/admin/otp-providers/{pid}", json={"provider_name": "다른곳", "reason": "x"}, headers=sa)
    assert name.status_code == 400 and name.json()["error_code"] == "VALIDATION_FAILED"
    assert "provider_name" in [e["field"] for e in name.json()["field_errors"]]
    for body in ({"entrustment_notice": "문구"}, {"entrustment_notice": "문구", "reason": ""},
                 {"entrustment_notice": "문구", "reason": "   "}):
        r = client.patch(f"{API}/admin/otp-providers/{pid}", json=body, headers=sa)
        assert r.status_code == 400 and "reason" in [e["field"] for e in r.json()["field_errors"]], body
    assert client.get(f"{API}/admin/otp-providers", headers=sa).json()["items"][0]["entrustment_notice"].startswith("휴대폰")


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-10-IT")
def test_create_validation_is_400(tc, client, sa, rows):
    for field in ("provider_name", "entrustment_notice", "notice_version", "effective_start_date"):
        body = new_provider()
        del body[field]
        r = client.post(f"{API}/admin/otp-providers", json=body, headers=sa)
        assert r.status_code == 400 and field in [e["field"] for e in r.json()["field_errors"]], field
    bad = client.post(f"{API}/admin/otp-providers", json=new_provider(effective_start_date="2026-13-40"), headers=sa)
    assert bad.status_code == 400
    assert rows("SELECT count(*) AS n FROM otp_provider_config")[0]["n"] == 0


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-10-IT")
@pytest.mark.parametrize("role", OTHER_ROLES)
def test_other_roles_are_403_even_with_a_farm_membership(tc, client, member, farm, role):
    h = login(client, member(role, farm))
    assert client.get(f"{API}/admin/otp-providers", headers=h).status_code == 403
    r = client.post(f"{API}/admin/otp-providers", json=new_provider(), headers=h)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert client.patch(f"{API}/admin/otp-providers/{farm}", json={"reason": "x"}, headers=h).status_code == 403


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-10-IT")
def test_provider_admin_needs_login(tc, client):
    assert client.get(f"{API}/admin/otp-providers").status_code == 401
    assert client.post(f"{API}/admin/otp-providers", json=new_provider()).status_code == 401


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-11-IT")
def test_a_new_provider_ends_the_previous_one_and_exactly_one_stays_active(tc, client, sa, rows):
    first = client.post(f"{API}/admin/otp-providers", json=new_provider(effective_start_date="2026-10-01"), headers=sa)
    second = client.post(
        f"{API}/admin/otp-providers",
        json=new_provider(provider_name="새문자(주)", notice_version="v2", effective_start_date="2026-11-10"),
        headers=sa,
    )
    assert first.status_code == 201 and second.status_code == 201, second.text
    old = rows("SELECT * FROM otp_provider_config WHERE provider_id = %s", (first.json()["provider_id"],))[0]
    assert old["is_active"] is False and str(old["effective_end_date"]) == "2026-11-09"
    active = rows("SELECT provider_name FROM otp_provider_config WHERE is_active")
    assert [a["provider_name"] for a in active] == ["새문자(주)"]
    items = client.get(f"{API}/admin/otp-providers", headers=sa).json()["items"]
    assert [i["effective_start_date"] for i in items] == ["2026-10-01", "2026-11-10"]  # period order
    audit = rows("SELECT action_type FROM audit_log WHERE entity_type = 'otp_provider_config' AND entity_id = %s",
                 (first.json()["provider_id"],))
    assert "UPDATE" in {a["action_type"] for a in audit}  # the automatic ending is audited too


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-11-IT")
def test_a_start_date_before_the_previous_start_is_422(tc, client, sa, rows):
    client.post(f"{API}/admin/otp-providers", json=new_provider(effective_start_date="2026-11-10"), headers=sa)
    r = client.post(f"{API}/admin/otp-providers", json=new_provider(effective_start_date="2026-11-09"), headers=sa)
    assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE"
    assert rows("SELECT count(*) AS n FROM otp_provider_config")[0]["n"] == 1
    assert rows("SELECT is_active FROM otp_provider_config")[0]["is_active"] is True  # untouched


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-11-IT")
def test_an_ended_row_is_history_and_cannot_be_edited(tc, client, sa):
    first = client.post(f"{API}/admin/otp-providers", json=new_provider(effective_start_date="2026-10-01"), headers=sa)
    client.post(f"{API}/admin/otp-providers", json=new_provider(provider_name="B", effective_start_date="2026-11-10"), headers=sa)
    r = client.patch(
        f"{API}/admin/otp-providers/{first.json()['provider_id']}",
        json={"entrustment_notice": "과거 행 수정", "reason": "x"},
        headers=sa,
    )
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    missing = client.patch(
        f"{API}/admin/otp-providers/00000000-0000-0000-0000-000000000000",
        json={"entrustment_notice": "x", "reason": "x"},
        headers=sa,
    )
    assert missing.status_code == 404


# @trace FR-AUTH-27
@tc("TC-FR-AUTH-27-12-IT")
def test_public_notice_for_the_signup_screen(tc, client, sa, clock):
    assert client.get(f"{API}/auth/otp-provider-notice").status_code == 404  # no active provider
    client.post(f"{API}/admin/otp-providers", json=new_provider(), headers=sa)
    r = client.get(f"{API}/auth/otp-provider-notice")  # no Authorization header
    assert r.status_code == 200, r.text
    assert r.json() == {
        "provider_name": "시험문자(주)",
        "entrusted_task": "OTP 문자 발송",
        "entrustment_notice": "휴대폰번호 처리를 시험문자(주)에 위탁합니다.",
        "notice_version": "v1",
    }
    # an ended provider is no longer shown
    pid = client.get(f"{API}/admin/otp-providers", headers=sa).json()["items"][0]["provider_id"]
    client.patch(f"{API}/admin/otp-providers/{pid}", json={"effective_end_date": "2026-11-30", "reason": "종료"}, headers=sa)
    assert client.get(f"{API}/auth/otp-provider-notice").status_code == 404


# @trace FR-AUTH-27
def test_a_provider_that_has_not_started_yet_is_not_shown(client, sa):
    client.post(f"{API}/admin/otp-providers", json=new_provider(effective_start_date="2027-01-01"), headers=sa)
    assert client.get(f"{API}/auth/otp-provider-notice").status_code == 404
