"""GET /approvals/pending with the settlement source (FR-SETTLE-01; ADR-0063, BMD-0017, ADR-0041; WO-306 reads).

A CONFIRMED sale without a live settlement is a SETTLEMENT_CONFIRM item for holders of SETTLEMENT_CONFIRM; the
confirmer of the sale does not see it (he may not settle it, BMD-0017).

@trace FR-SETTLE-01
"""

from __future__ import annotations

import uuid

import pytest
from confirm_tcmark import tc

BODY = {"commission_amount": 400000, "transport_cost_amount": 100000, "other_deduction_amount": 0}


@pytest.fixture()
def waiting(stocked, mk_sale, confirm):
    """A sale registered by the FARM_MANAGER and confirmed by the SALES_MANAGER: (cycle, sale)."""
    c = stocked()
    s = mk_sale(c, role="FARM_MANAGER", sold_qty=200, unit_price_amount=2500)
    assert confirm(s["sales_log_id"], role="SALES_MANAGER").status_code == 200
    return c, s


def _q(c, type_="SETTLEMENT_CONFIRM"):
    q = {"crop_cycle_id": c["crop_cycle_id"]}
    if type_:
        q["type"] = type_
    return q


def _targets(resp):
    return [i["target_id"] for i in resp.json()["items"]]


@pytest.mark.parametrize("role", ["FARM_OWNER", "ACCOUNT_MANAGER"])
@tc("TC-FR-SETTLE-01-01-IT")
def test_settlement_items_for_holders_of_settlement_confirm(tc, role, waiting, get_pending):
    c, s = waiting
    r = get_pending(_q(c), role=role)
    assert r.status_code == 200, r.text
    assert _targets(r) == [s["sales_log_id"]]
    item = r.json()["items"][0]
    assert item["type"] == "SETTLEMENT_CONFIRM" and item["crop_cycle_id"] == c["crop_cycle_id"]
    assert item["title"] and item["requested_at"] and item["amount"] == 500_000


@tc("TC-FR-SETTLE-01-01-IT")
def test_the_confirmer_of_the_sale_does_not_see_it_but_a_pending_sale_is_not_listed(
    tc, waiting, get_pending, stocked, mk_sale
):
    c, _s = waiting
    assert _targets(get_pending(_q(c), role="SALES_MANAGER")) == []  # BMD-0017: not his to settle
    c2 = stocked()
    mk_sale(c2)  # still PENDING: a sales confirmation, not a settlement item
    assert _targets(get_pending(_q(c2), role="ACCOUNT_MANAGER")) == []


@tc("TC-FR-SETTLE-01-01-IT")
def test_both_types_appear_without_a_type_filter_and_the_filter_separates_them(
    tc, waiting, get_pending, mk_sale, stocked
):
    c, s = waiting
    p = mk_sale(c, role="FARM_MANAGER", sold_qty=50)  # another sale of the cycle, still PENDING
    both = get_pending(_q(c, None), role="FARM_OWNER").json()["items"]
    assert {(i["type"], i["target_id"]) for i in both} == {
        ("SALES_CONFIRM", p["sales_log_id"]), ("SETTLEMENT_CONFIRM", s["sales_log_id"])}
    assert get_pending(_q(c, "SALES_CONFIRM"), role="FARM_OWNER").json()["total"] == 1
    assert get_pending(_q(c, "SETTLEMENT_CONFIRM"), role="FARM_OWNER").json()["total"] == 1


@tc("TC-FR-SETTLE-01-01-IT")
def test_a_settled_sale_leaves_the_list(tc, waiting, get_pending, client, world):
    c, s = waiting
    h = dict(world["h"]["FARM_OWNER"])
    h["Idempotency-Key"] = "k-" + uuid.uuid4().hex
    r = client.post(f"/api/v1/sales-logs/{s['sales_log_id']}/settlement", json=BODY, headers=h)
    assert r.status_code == 201, r.text
    assert _targets(get_pending(_q(c), role="ACCOUNT_MANAGER")) == []


@tc("TC-FR-SETTLE-01-01-IT")
def test_a_member_without_settlement_confirm_gets_an_empty_settlement_list(tc, waiting, get_pending):
    c, _ = waiting
    r = get_pending(_q(c), role="FARM_MANAGER")
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["total"] == 0


@pytest.mark.parametrize("role", ["FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"])
@tc("TC-FR-SETTLE-01-05-IT")
def test_roles_without_any_sales_right_get_an_empty_list(tc, role, waiting, get_pending):
    # WO-413 (ADR-0063 item 4, ADR-0180 section 3, QA-D-066): was ``403 PERMISSION_DENIED and "items" not in body``
    c, _ = waiting
    r = get_pending(_q(c), role=role)
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["total"] == 0


@pytest.mark.parametrize("who", ["h_b", "h_lonely"])
@tc("TC-FR-SETTLE-01-05-IT")
def test_other_farm_or_no_membership_is_403_and_sees_no_item(tc, who, waiting, get_pending, world):
    c, _ = waiting
    assert get_pending({"farm_business_id": str(world["fid"]), "type": "SETTLEMENT_CONFIRM"},
                       headers=world[who]).status_code == 403
    r = get_pending(_q(c), headers=world[who])
    assert r.status_code == 403 or r.json()["items"] == []


def test_the_settlement_source_is_registered_through_the_single_public_import_point():
    """The old guard forbade any ``settle*`` import (WO-306 was not a predecessor). Now exactly one place may import
    the PUBLIC package of the settlement module: ``sources.py``; no other file, and never a settlement submodule."""
    import re
    from pathlib import Path

    from app.modules import approvals

    assert {"SALES_CONFIRM", "SETTLEMENT_CONFIRM"} <= set(approvals.source_types())
    root = Path(__file__).resolve().parents[4] / "backend" / "app" / "modules" / "approvals"
    pat = re.compile(r"^\s*(from|import)\s+app\.modules(\.|\s+import\s+[^\n]*)\bsettle", re.MULTILINE)
    hits = sorted(p.name for p in root.glob("*.py") if pat.search(p.read_text(encoding="utf-8")))
    assert hits == ["sources.py"]
    sources = (root / "sources.py").read_text(encoding="utf-8")
    assert not re.search(r"app\.modules\.settlement\.\w+", sources)  # public package only (PD-33)
