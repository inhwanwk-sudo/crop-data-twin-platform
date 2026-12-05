"""GET /approvals/pending for every member and the storage ``type`` aliases (WO-413; ADR-0063 item 4,
ADR-0180 section 3, QA-D-066).

A logged-in member of the named account who holds no approval right gets 200 and an empty list (never 403); an account
outside the caller's memberships and a missing token stay refused; no item of another right or account is ever shown.
``STORAGE_DISPOSAL`` / ``DISPOSAL`` are query aliases of the internal ``STORAGE_APPROVE`` (RESULT-WO-408 section 5);
unknown values stay 400 and the six known types do not change.

@trace FR-SALE-04
"""

from __future__ import annotations

import pytest
from confirm_tcmark import tc

NO_APPROVAL_RIGHT = ["FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"]


@pytest.mark.parametrize("role", NO_APPROVAL_RIGHT)
@tc("TC-FR-SALE-04-05-IT", "TC-FR-SETTLE-01-05-IT")
def test_a_member_without_any_approval_right_gets_an_empty_list_not_403(
    tc, role, get_pending, mk_sale, stocked, world
):
    c = stocked()
    mk_sale(c)
    for params in ({"crop_cycle_id": c["crop_cycle_id"]}, {"farm_business_id": str(world["fid"])}, {}):
        r = get_pending(params, role=role)
        assert r.status_code == 200, (role, params, r.text)
        body = r.json()
        assert body["items"] == [] and body["total"] == 0 and body["limit"] == 100 and body["offset"] == 0
        assert "amount" not in r.text


@pytest.mark.parametrize("role", NO_APPROVAL_RIGHT)
@tc("TC-FR-SALE-04-05-IT")
def test_every_type_filter_is_an_empty_list_for_a_member_without_rights(tc, role, get_pending, mk_sale, stocked):
    from app.modules.approvals import sources

    mk_sale(stocked())
    for kind in sources.KNOWN_TYPES:
        r = get_pending({"type": kind}, role=role)
        assert r.status_code == 200 and r.json()["items"] == [], (role, kind)


@pytest.mark.parametrize("who", ["h_b", "h_lonely"])
@tc("TC-FR-SALE-04-05-IT")
def test_an_account_outside_the_callers_memberships_is_still_403(tc, who, get_pending, world):
    r = get_pending({"farm_business_id": str(world["fid"])}, headers=world[who])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED" and "items" not in r.json()


@tc("TC-FR-SALE-04-05-IT")
def test_a_caller_without_any_membership_is_refused_and_no_token_is_401(tc, get_pending, client, world):
    assert get_pending({}, headers=world["h_lonely"]).status_code == 403  # membership is required, even unnamed
    assert client.get("/api/v1/approvals/pending").status_code == 401
    assert client.get("/api/v1/approvals/pending", headers={"Authorization": "Bearer nonsense"}).status_code == 401


@tc("TC-FR-SALE-04-05-IT")
def test_a_member_still_sees_only_the_items_of_his_own_right(tc, get_pending, mk_sale, stocked):
    c = stocked()
    s = mk_sale(c)
    owner = get_pending({"crop_cycle_id": c["crop_cycle_id"]}, role="FARM_OWNER")
    assert [i["target_id"] for i in owner.json()["items"]] == [s["sales_log_id"]]
    fw = get_pending({"crop_cycle_id": c["crop_cycle_id"]}, role="FIELD_WORKER")
    assert fw.status_code == 200 and s["sales_log_id"] not in fw.text


@tc("TC-FR-SALE-04-05-IT")
def test_the_route_still_declares_a_permission_for_the_route_linter(tc):
    """R3 stays strict: the route is not on the no-permission list; it carries a declared code."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "qa"))
    import route_lint as L

    assert ("GET", "/api/v1/approvals/pending") not in L.NO_PERMISSION_ROUTES
    from app.modules.approvals import router as r

    route = next(x for x in r.router.routes if x.path == "/approvals/pending")
    codes = {getattr(d.call, "permission_code", None) for d in route.dependant.dependencies}
    assert codes - {None}, "the pending route must declare a permission code"


# ---- type aliases ----------------------------------------------------------------------------------------------------

@pytest.fixture
def storage_probe(monkeypatch):
    from app.modules.approvals import sources

    item = {"type": "STORAGE_APPROVE", "target_id": "probe-1", "title": "probe", "crop_cycle_id": None,
            "requested_at": "2027-01-01T00:00:00", "requested_by": None, "farm_business_id": None}
    seen: list[str | None] = []

    def fake(conn, ctx, crop_cycle_id):
        seen.append(crop_cycle_id)
        return [dict(item)]

    monkeypatch.setitem(sources._SOURCES, "STORAGE_APPROVE", fake)
    return seen


@pytest.mark.parametrize("alias", ["STORAGE_DISPOSAL", "DISPOSAL", "STORAGE_APPROVE"])
@tc("TC-FR-STORE-04-14-IT")
def test_storage_aliases_map_to_the_internal_storage_type(tc, alias, get_pending, storage_probe):
    r = get_pending({"type": alias})
    assert r.status_code == 200, r.text
    assert [i["target_id"] for i in r.json()["items"]] == ["probe-1"]
    # QA-D-082 (WO-414): was ``== "STORAGE_APPROVE"`` (the internal name). The response now shows the spec value
    # (API spec Extended v1.10 section 10, ADR-0180 section 3); the internal key and the filter are unchanged.
    assert r.json()["items"][0]["type"] == "STORAGE_DISPOSAL"


@tc("TC-FR-STORE-04-14-IT")
def test_an_alias_selects_only_the_storage_source(tc, get_pending, storage_probe):
    others = get_pending({"type": "SALES_CONFIRM"}).json()["items"]  # other tests may leave pending sales behind
    assert "probe-1" not in [i["target_id"] for i in others] and {i["type"] for i in others} <= {"SALES_CONFIRM"}
    assert [i["target_id"] for i in get_pending({"type": "DISPOSAL"}).json()["items"]] == ["probe-1"]


@pytest.mark.parametrize("bad", ["disposal", "STORAGE", "STORAGE_DISPOSAL ", "", "UNKNOWN", "SALES_CONFIRM,DISPOSAL"])
@tc("TC-FR-SALE-04-05-IT")
def test_an_unknown_type_is_still_400(tc, bad, get_pending):
    r = get_pending({"type": bad})
    assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY"


@tc("TC-FR-SALE-04-05-IT")
def test_known_types_and_the_single_import_point_are_unchanged(tc):
    from app.modules.approvals import router, sources

    assert sources.KNOWN_TYPES == ("SALES_CONFIRM", "SETTLEMENT_CONFIRM", "QUALITY_APPROVE", "STORAGE_APPROVE",
                                   "PEST_DISEASE_APPROVE", "CLOSE_PERIOD_REOPEN")
    assert set(router.TYPE_ALIASES) == {"STORAGE_DISPOSAL", "DISPOSAL"}
    assert set(router.TYPE_ALIASES.values()) == {"STORAGE_APPROVE"}
    assert router.RESPONSE_TYPES == {"STORAGE_APPROVE": "STORAGE_DISPOSAL"}  # QA-D-082: only this source is renamed
