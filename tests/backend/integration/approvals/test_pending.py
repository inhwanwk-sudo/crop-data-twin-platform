"""GET /approvals/pending: the unified list of what the caller may approve (FR-SALE-04; ADR-0063, ADR-0056, ADR-0099,
BMD-0017, ADR-0041). Only sales confirmations exist in WO-305; the settlement source joins in WO-306.

@trace FR-SALE-04
"""

from __future__ import annotations

import pytest
from confirm_tcmark import tc


def _targets(resp):
    return [i["target_id"] for i in resp.json()["items"]]


@pytest.mark.parametrize("role", ["FARM_OWNER", "SALES_MANAGER"])
@tc("TC-FR-SALE-04-01-IT")
def test_pending_sales_confirmations_for_approvers(tc, role, get_pending, mk_sale, stocked, world):
    c = stocked()
    s = mk_sale(c, role="FARM_MANAGER", sold_qty=200, unit_price_amount=2500)
    r = get_pending({"crop_cycle_id": c["crop_cycle_id"]}, role=role)
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) >= {"items", "total", "limit", "offset"}
    assert _targets(r) == [s["sales_log_id"]]
    item = body["items"][0]
    assert item["type"] == "SALES_CONFIRM" and item["crop_cycle_id"] == c["crop_cycle_id"]
    assert item["amount"] == 500_000 and item["title"]
    assert item["requested_by"] == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert item["requested_at"]


@tc("TC-FR-SALE-04-11-IT")
def test_only_pending_sales_are_listed_and_a_confirmation_removes_the_item(
    tc, get_pending, mk_sale, cancel_sale, confirm, stocked
):
    c = stocked()
    a, b, gone = mk_sale(c), mk_sale(c), mk_sale(c)
    assert cancel_sale(gone["sales_log_id"]).status_code == 200
    q = {"crop_cycle_id": c["crop_cycle_id"], "type": "SALES_CONFIRM"}
    assert sorted(_targets(get_pending(q))) == sorted([a["sales_log_id"], b["sales_log_id"]])
    assert confirm(a["sales_log_id"]).status_code == 200
    r = get_pending(q)
    assert _targets(r) == [b["sales_log_id"]] and r.json()["total"] == 1


@tc("TC-FR-SALE-04-11-IT")
def test_the_registrar_sees_and_may_confirm_his_own_sale(tc, get_pending, mk_sale, stocked):
    c = stocked()
    s = mk_sale(c, role="SALES_MANAGER")  # ADR-0099: self confirmation is allowed, so the item is his to handle
    assert _targets(get_pending({"crop_cycle_id": c["crop_cycle_id"]}, role="SALES_MANAGER")) == [s["sales_log_id"]]


@pytest.mark.parametrize("role", ["FARM_MANAGER", "ACCOUNT_MANAGER"])
@tc("TC-FR-SALE-04-11-IT")
def test_members_with_sales_view_but_no_approval_right_get_an_empty_list(tc, role, get_pending, mk_sale, stocked):
    c = stocked()
    mk_sale(c)
    r = get_pending({"crop_cycle_id": c["crop_cycle_id"]}, role=role)
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["total"] == 0


@tc("TC-FR-SALE-04-11-IT")
def test_filters_type_and_cycle_and_the_farm_scope(tc, get_pending, mk_sale, stocked):
    c1, c2, cb = stocked(), stocked(), stocked(farm="B")
    s1, s2 = mk_sale(c1), mk_sale(c2)
    only1 = get_pending({"crop_cycle_id": c1["crop_cycle_id"]})
    assert _targets(only1) == [s1["sales_log_id"]]
    everything = _targets(get_pending())
    assert {s1["sales_log_id"], s2["sales_log_id"]} <= set(everything)
    none = get_pending({"type": "SETTLEMENT_CONFIRM"})
    assert none.status_code == 200 and none.json()["items"] == []  # known type, source not built yet
    bad = get_pending({"type": "NOPE"})
    assert bad.status_code == 400 and bad.json()["error_code"] == "INVALID_QUERY"
    assert get_pending({"crop_cycle_id": "bad id"}).status_code == 400
    assert cb["crop_cycle_id"] not in {i["crop_cycle_id"] for i in get_pending().json()["items"]}


@tc("TC-FR-SALE-04-11-IT")
def test_pagination(tc, get_pending, mk_sale, stocked):
    c = stocked()
    ids = [mk_sale(c)["sales_log_id"] for _ in range(3)]
    q = {"crop_cycle_id": c["crop_cycle_id"]}
    r = get_pending({**q, "limit": 2, "offset": 0})
    assert r.json()["total"] == 3 and len(r.json()["items"]) == 2 and r.json()["limit"] == 2
    r2 = get_pending({**q, "limit": 2, "offset": 2})
    assert len(r2.json()["items"]) == 1
    assert sorted(_targets(r) + _targets(r2)) == sorted(ids)
    assert get_pending({**q, "limit": 0}).status_code == 400
    assert get_pending({**q, "limit": 100000}).status_code == 400
    assert get_pending({**q, "offset": -1}).status_code == 400


@pytest.mark.parametrize("role", ["FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"])
@tc("TC-FR-SALE-04-05-IT")
def test_roles_without_any_sales_right_get_an_empty_list(tc, role, get_pending, mk_sale, stocked):
    # WO-413 (ADR-0063 item 4, ADR-0180 section 3, QA-D-066): was ``status 403 PERMISSION_DENIED and no "items"``
    c = stocked()
    mk_sale(c)
    r = get_pending({"crop_cycle_id": c["crop_cycle_id"]}, role=role)
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["total"] == 0


@pytest.mark.parametrize("who", ["h_b", "h_lonely"])
@tc("TC-FR-SALE-04-05-IT")
def test_other_farm_or_no_membership_is_403_when_naming_the_farm(tc, who, get_pending, mk_sale, stocked, world):
    c = stocked()
    mk_sale(c)
    r = get_pending({"farm_business_id": str(world["fid"])}, headers=world[who])
    assert r.status_code == 403
    r2 = get_pending({"crop_cycle_id": c["crop_cycle_id"]}, headers=world[who])  # a foreign cycle leaks nothing
    assert r2.status_code in (200, 403) and (r2.status_code == 403 or r2.json()["items"] == [])


@tc("TC-FR-SALE-04-05-IT")
def test_a_prep_account_and_no_token(tc, get_pending, client, world):
    r = get_pending(headers=world["h_prep"])
    assert r.status_code in (200, 403)
    if r.status_code == 200:
        assert r.json()["items"] == []
    assert client.get("/api/v1/approvals/pending").status_code == 401


@tc("TC-FR-SALE-04-01-IT")
def test_the_farm_query_narrows_to_that_farm(tc, get_pending, mk_sale, stocked, world):
    c = stocked()
    s = mk_sale(c)
    r = get_pending({"farm_business_id": str(world["fid"]), "crop_cycle_id": c["crop_cycle_id"]})
    assert _targets(r) == [s["sales_log_id"]]
    assert get_pending({"farm_business_id": "x"}).status_code == 400


def test_the_extension_point_lists_sources_and_the_module_imports_only_public_services():
    import re
    from pathlib import Path

    from app.modules import approvals

    assert "SALES_CONFIRM" in approvals.source_types()
    root = Path(__file__).resolve().parents[4] / "backend" / "app" / "modules" / "approvals"
    text = "\n".join(p.read_text(encoding="utf-8") for p in root.glob("*.py"))
    assert not re.search(r"from app\.modules\.(?!approvals)\w+\.(router|repo|service|gates|rules|schemas)", text)
    # WO-306 is a predecessor now: only sources.py may import its public package (checked, with a stricter rule, in
    # test_pending_settlement.py); no other approvals file may import it.
    others = "\n".join(p.read_text(encoding="utf-8") for p in root.glob("*.py") if p.name != "sources.py")
    assert not re.search(r"^\s*(from|import)\s+app\.modules[.\s][^\n]*\bsettle", others, re.MULTILINE)
