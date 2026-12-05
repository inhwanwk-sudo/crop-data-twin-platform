"""Corrected PATCH cases of the field endpoints (qa 2026-11-19, PD-07 / ADR-0166; WO-106c).

TC-FR-FIELD-02-02 / 03-02 (PATCH /fields/{id}), 04-03 (PATCH /lease-contracts/{id}): omit fields one at a time ->
2xx and the field keeps its value; format violation -> 400; explicit null -> 400, nothing changes.
TC-FR-FIELD-03-07 (owner change), literal steps: the actors call WITHOUT a reason.
@trace FR-FIELD-02, FR-FIELD-03, FR-FIELD-04
"""
from __future__ import annotations

from factories.wo106c_patch_cases import check_patch_case
from field_tcmark import LOC, field_body, tc

API = "/api/v1/fields"
OTHER_LOC = {
    "type": "Polygon",
    "coordinates": [[[126.50, 34.99], [126.501, 34.99], [126.501, 34.991], [126.50, 34.991], [126.50, 34.99]]],
}


def _post(client, w, **over):
    r = client.post(API, params={"farm_business_id": str(w["fid"])}, json=field_body(**over),
                    headers=w["h"]["FARM_OWNER"])
    assert r.status_code == 201, r.text
    return r.json()


# @trace FR-FIELD-02, FR-FIELD-03
@tc("TC-FR-FIELD-02-02-IT", "TC-FR-FIELD-03-02-IT")
def test_patch_field_omission_violation_and_null(tc, client, world, rows):
    assert OTHER_LOC != LOC
    check_patch_case(
        client, world["h"]["FARM_OWNER"],
        make=lambda i: _post(client, world, name=f"원래 이름{i}"),
        url=lambda r: f"{API}/{r['field_id']}",
        normal=lambda i: {"name": f"바뀐 이름{i}", "location": OTHER_LOC, "ownership_type": "LEASED"},
        bad={"name": "", "location": "", "ownership_type": ""},
        snapshot=lambda r: rows("SELECT * FROM field WHERE field_id = %s", (r["field_id"],)),
        extra={"reason": "정정 사유"},  # ADR-0182 decision 1
    )


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-03-IT")
def test_patch_lease_contract_omission_violation_and_null(tc, client, world, rows):
    def make(i):
        f = _post(client, world, ownership_type="LEASED")
        r = client.post(f"/api/v1/fields/{f['field_id']}/lease-contracts", headers=world["h"]["FARM_OWNER"],
                        json={"lessor_name": "홍길동", "contract_start_date": "2027-05-10",
                              "contract_end_date": "2028-05-09", "rent_amount": 100000})
        assert r.status_code == 201, r.text
        return r.json()

    check_patch_case(
        client, world["h"]["FARM_OWNER"], make=make,
        url=lambda r: f"/api/v1/lease-contracts/{r['lease_contract_id']}",
        normal=lambda i: {"is_renewed": True, "contract_end_date": "2029-05-09"},
        bad={"is_renewed": "", "contract_end_date": "2027-13-40"},
        snapshot=lambda r: rows("SELECT * FROM field_lease_contract WHERE lease_contract_id = %s",
                                (r["lease_contract_id"],)),
        extra={"reason": "정정 사유"},  # ADR-0182 decision 1
    )


# @trace FR-FIELD-03
@tc("TC-FR-FIELD-03-07-IT")
def test_owner_change_literal_steps_without_a_reason(tc, client, world, member, make_user, rows):
    """Corrected 03-07: FARM_OWNER / account SYS_ADMIN / FARM_MANAGER(FIELD_UPDATE) / a user of another account as
    owner_id, all WITHOUT a reason: FO -> 400 (reason), SA -> 403 (seed has no FIELD_UPDATE), FM -> 403, a non-member
    target is refused (422 or 400), and the owner never changes; the audit trail has no row for a refused call."""
    f = _post(client, world)
    new = member("FARM_MANAGER", world["fid"])
    outsider = make_user(role="FARM_MANAGER")
    body = {"owner_id": new["user_id"]}
    url = f"{API}/{f['field_id']}"
    r = client.patch(url, json=body, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400 and "reason" in {fe["field"] for fe in r.json()["field_errors"]}
    for role in ("SYS_ADMIN", "FARM_MANAGER"):
        r = client.patch(url, json=body, headers=world["h"][role])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    r = client.patch(url, json={"owner_id": outsider["user_id"]}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code in (400, 422), r.text
    assert rows("SELECT owner_id FROM field WHERE field_id = %s", (f["field_id"],))[0]["owner_id"] == f["owner_id"]
    assert rows("SELECT 1 FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (f["field_id"],)) == []
    # with a reason the owner changes and the audit row carries owner_id before/after, reason and the actor role
    ok = client.patch(url, json={**body, "reason": "양도"}, headers=world["h"]["FARM_OWNER"])
    assert ok.status_code == 200
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (f["field_id"],))
    assert len(a) == 1 and a[0]["reason"] == "양도" and a[0]["actor_role"] == "FARM_OWNER"
    assert a[0]["before_value"]["owner_id"] == f["owner_id"] and a[0]["after_value"]["owner_id"] == new["user_id"]
