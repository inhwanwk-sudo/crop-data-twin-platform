"""WO-004b: QA-D-005 regression. FIELD_WORKER in farm A + FARM_OWNER in farm B must never mix (ADR-0031/0041).

Routes without a ``farm_business_id`` (``field_param`` only, or farm-agnostic) used to merge the roles and data scopes
of every farm, so the owner role of B lifted the ASSIGNED_FIELDS restriction and the price hiding of A.
"""
from __future__ import annotations

from authz_tcmark import login, tc

MONEY = ("unit_price_amount", "paid_amount", "net_profit_amount", "profit_rate_pct")


def _setup(rf, admin, make_user, farm, farm_b):
    from factories.memberships import (
        add_membership,
        assign_field,
        create_field_with_cycle,
    )

    fa1, ca1 = create_field_with_cycle(rf, farm)
    fa2, _ = create_field_with_cycle(rf, farm)  # not assigned
    fb1, _ = create_field_with_cycle(rf, farm_b)
    u = make_user(role="FIELD_WORKER")
    add_membership(admin, u, farm, "FIELD_WORKER")
    add_membership(admin, u, farm_b, "FARM_OWNER")
    assign_field(admin, u, ca1["crop_cycle_id"])
    return u, fa1, fa2, fb1


# @trace FR-AUTH-18
@tc("TC-FR-AUTH-18-06-IT")
def test_field_only_route_recomputes_scope_from_the_fields_own_farm(tc, client, rf, admin, make_user, farm, farm_b):
    u, fa1, fa2, fb1 = _setup(rf, admin, make_user, farm, farm_b)
    h = login(client, u)
    ok = client.get(f"/api/v1/_test/fields/{fa1['field_id']}", headers=h)
    assert ok.status_code == 200 and ok.json()["roles"] == ["FIELD_WORKER"]
    idor = client.get(f"/api/v1/_test/fields/{fa2['field_id']}", headers=h)  # unassigned field of farm A
    assert idor.status_code == 403 and idor.json()["error_code"] == "PERMISSION_DENIED"
    own = client.get(f"/api/v1/_test/fields/{fb1['field_id']}", headers=h)  # owner of B: any field of B
    assert own.status_code == 200 and own.json()["roles"] == ["FARM_OWNER"]
    import uuid

    assert client.get(f"/api/v1/_test/fields/{uuid.uuid4()}", headers=h).status_code == 403


# @trace FR-AUTH-04
@tc("TC-FR-AUTH-04-04-IT")
def test_field_only_route_hides_money_fields_by_the_fields_farm(tc, client, rf, admin, make_user, farm, farm_b):
    u, fa1, _fa2, fb1 = _setup(rf, admin, make_user, farm, farm_b)
    h = login(client, u)
    in_a = client.get(f"/api/v1/_test/fields/{fa1['field_id']}/money", headers=h)
    assert in_a.status_code == 200
    for name in MONEY:
        assert name not in in_a.text
    in_b = client.get(f"/api/v1/_test/fields/{fb1['field_id']}/money", headers=h)
    assert in_b.status_code == 200 and in_b.json()["unit_price_amount"] == 1200


# @trace FR-AUTH-18, FR-AUTH-04
@tc("TC-FR-AUTH-18-06-IT")
def test_farm_agnostic_call_applies_the_most_restrictive_side(tc, client, rf, admin, make_user, farm, farm_b):
    u, fa1, fa2, fb1 = _setup(rf, admin, make_user, farm, farm_b)
    h = login(client, u)
    ids = set(client.get("/api/v1/_test/agnostic/fields", headers=h).json()["field_ids"])
    assert ids == {str(fa1["field_id"]), str(fb1["field_id"])}  # assigned in A + everything in B, not A's other field
    assert str(fa2["field_id"]) not in ids
    body = client.get("/api/v1/_test/agnostic/money", headers=h)
    assert body.status_code == 200
    for name in MONEY:
        assert name not in body.text  # FW present in at least one farm: strictest side wins


# @trace FR-AUTH-18
@tc("TC-FR-AUTH-18-02-IT")
def test_farm_required_rejects_a_missing_farm_and_still_authorizes_a_given_one(tc, client, member, farm, farm_b):
    o = member("FARM_OWNER", farm)
    h = login(client, o)
    missing = client.get("/api/v1/_test/required", headers=h)
    assert missing.status_code == 400 and missing.json()["error_code"] == "VALIDATION_FAILED"
    assert missing.json()["field_errors"][0]["field"] == "farm_business_id"
    assert client.get(f"/api/v1/_test/required?farm_business_id={farm}", headers=h).status_code == 200
    assert client.get(f"/api/v1/_test/required?farm_business_id={farm_b}", headers=h).status_code == 403
    assert client.get("/api/v1/_test/required").status_code == 401  # authentication first
