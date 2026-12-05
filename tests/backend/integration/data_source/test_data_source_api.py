"""External data-source registry, Core part (WO-102; FR-MASTER-03; ADR-0002/0056).

GET needs DATA_SOURCE_VIEW and POST DATA_SOURCE_MANAGE (case 03-08). The seed grants VIEW to FO, FM, SM, AM, CO, SA but
NOT to FIELD_WORKER (ADR-0167 adds only CODE_MASTER_VIEW for FIELD_WORKER), so case 03-08's "FIELD_WORKER GET -> 200" and case 03-01/03-04's "allowed FO, SA; denied
FM, SM, AM, CO" cannot both hold with the seed; the tests follow the seed (see RESULT-WO-102, qa correction request).
"""
from __future__ import annotations

import pytest
from ds_tcmark import tcs

API = "/api/v1"
MANAGE = ["FARM_OWNER", "SYS_ADMIN"]
VIEW = ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
NO_MANAGE = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]


def _body(uniq, **over):
    return {"source_org": "농촌진흥청 " + uniq, "source_name": "NCPMS", "source_url": "https://example.invalid/ncpms",
            "license_type": "비상업 이용 제한 가능", "usage_scope": "개발·검증 내부 사용", "checked_at": "2027-01-10",
            "restriction_note": "상업 이용 전 재확인", **over}


def _n(rows):
    return rows("SELECT count(*) AS n FROM data_source_registry")[0]["n"]


@tcs("TC-FR-MASTER-03-01-IT")
@pytest.mark.parametrize("role", VIEW)
def test_get_data_sources(tc, client, hdr, track, uniq, role):
    r0 = client.post(f"{API}/data-sources", json=_body(uniq), headers=hdr["SYS_ADMIN"])
    assert r0.status_code == 201, r0.text
    track("data_source_registry", "source_id", r0.json()["source_id"])
    r = client.get(f"{API}/data-sources", headers=hdr[role])
    assert r.status_code == 200, r.text
    assert r0.json()["source_id"] in {i["source_id"] for i in r.json()["items"]}


@tcs("TC-FR-MASTER-03-02-IT")
@pytest.mark.parametrize("role", MANAGE)
def test_post_data_source(tc, client, hdr, rows, track, uniq, role):
    r = client.post(f"{API}/data-sources", json=_body(uniq, checked_at="2027-05-10T09:00:00+09:00"), headers=hdr[role])
    assert r.status_code == 201, r.text
    track("data_source_registry", "source_id", r.json()["source_id"])
    assert r.json()["review_status"] == "PENDING_REVIEW" and r.json()["checked_at"] == "2027-05-10"
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s", (r.json()["source_id"],))
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["actor_role"] == role
    assert a[0]["entity_type"] == "data_source_registry"


@tcs("TC-FR-MASTER-03-03-IT")
@pytest.mark.parametrize(
    "mutate",
    [("del", "source_org"), ("del", "source_name"), ("del", "source_url"), ("del", "license_type"),
     ("set", "source_org", ""), ("set", "source_name", ""), ("set", "source_url", ""), ("set", "license_type", ""),
     ("set", "checked_at", "not-a-date"), ("set", "review_status", "OK"), ("set", "source_org", None)],
)
def test_post_data_source_validation(tc, client, hdr, rows, uniq, mutate):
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


@tcs("TC-FR-MASTER-03-04-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "OTHER_FARM_FW", "NO_MEMBERSHIP_FO"])
def test_get_data_sources_denied(tc, client, hdr, role):
    r = client.get(f"{API}/data-sources", headers=hdr[role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


@tcs("TC-FR-MASTER-03-07-IT")
def test_register_and_list_all_license_fields(tc, client, hdr, track, uniq):
    h = hdr["FARM_OWNER"]
    body = _body(uniq, source_org="농촌진흥청", source_name="NCPMS " + uniq)
    r = client.post(f"{API}/data-sources", json=body, headers=h)
    assert r.status_code == 201
    track("data_source_registry", "source_id", r.json()["source_id"])
    got = next(i for i in client.get(f"{API}/data-sources", headers=h).json()["items"]
               if i["source_id"] == r.json()["source_id"])
    for k in ("source_org", "source_name", "license_type", "checked_at", "usage_scope", "restriction_note"):
        assert got[k] == body[k], k
    assert got["review_status"] == "PENDING_REVIEW"  # license-gated until reviewed (ADR-0056)


def test_review_status_can_be_registered_as_restricted_or_prohibited(client, hdr, track, uniq):
    for status in ("RESTRICTED_USE", "PROHIBITED"):
        r = client.post(f"{API}/data-sources", json=_body(uniq + status[:2], review_status=status), headers=hdr["SYS_ADMIN"])
        assert r.status_code == 201 and r.json()["review_status"] == status
        track("data_source_registry", "source_id", r.json()["source_id"])


@tcs("TC-FR-MASTER-03-08-IT")
@pytest.mark.parametrize("role", NO_MANAGE + ["OTHER_FARM_FW", "NO_MEMBERSHIP_FO"])
def test_roles_without_manage_cannot_register(tc, client, hdr, rows, uniq, role):
    n = _n(rows)
    r = client.post(f"{API}/data-sources", json=_body(uniq), headers=hdr[role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _n(rows) == n


def test_view_roles_read_but_do_not_write(client, hdr, rows, uniq):
    n = _n(rows)
    for role in ("FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"):
        assert client.get(f"{API}/data-sources", headers=hdr[role]).status_code == 200
        assert client.post(f"{API}/data-sources", json=_body(uniq), headers=hdr[role]).status_code == 403
    assert _n(rows) == n


def test_anonymous_gets_401(client):
    r = client.get(f"{API}/data-sources")
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"
