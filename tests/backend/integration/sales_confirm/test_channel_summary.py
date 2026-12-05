"""GET /sales-logs/channel-summary?crop_cycle_id= (FR-SALE-05; ADR-0014, ADR-0041, ADR-0176).

@trace FR-SALE-05
"""

from __future__ import annotations

import pytest
from confirm_tcmark import NOBODY, tc


def _by(resp):
    return {i["sales_channel"]: i for i in resp.json()["items"]}


@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER"])
@tc("TC-FR-SALE-05-01-IT")
def test_channel_summary_by_roles_with_sales_view(tc, role, get_channels, mk_sale, stocked, world):
    c = stocked()
    mk_sale(c, sales_channel="DIRECT", sold_qty=100, unit_price_amount=3000)
    mk_sale(c, sales_channel="DIRECT", sold_qty=300, unit_price_amount=2000)
    mk_sale(c, sales_channel="WHOLESALE_MARKET", sold_qty=200, unit_price_amount=2500)
    r = get_channels({"crop_cycle_id": c["crop_cycle_id"]}, role=role)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["crop_cycle_id"] == c["crop_cycle_id"]
    by = _by(r)
    assert set(by) == {"DIRECT", "WHOLESALE_MARKET"}
    d = by["DIRECT"]
    assert d["sold_qty"] == 400 and d["sales_amount"] == 900_000 and d["sales_count"] == 2
    assert d["avg_unit_price"] == 2250 and d["deduction_amount"] == 0 and d["net_amount"] == 900_000
    w = by["WHOLESALE_MARKET"]
    assert w["sold_qty"] == 200 and w["sales_amount"] == 500_000 and w["avg_unit_price"] == 2500


@tc("TC-FR-SALE-05-06-IT")
def test_cancelled_sales_are_left_out_and_deductions_are_subtracted(
    tc, get_channels, mk_sale, cancel_sale, mk_settlement, stocked, confirm
):
    c = stocked()
    a = mk_sale(c, sales_channel="DIRECT", sold_qty=1000, unit_price_amount=3000)  # 3,000,000
    b = mk_sale(c, sales_channel="WHOLESALE_MARKET", sold_qty=1000, unit_price_amount=4000)  # 4,000,000
    gone = mk_sale(c, sales_channel="ONLINE", sold_qty=500, unit_price_amount=1000)
    assert cancel_sale(gone["sales_log_id"]).status_code == 200
    assert confirm(a["sales_log_id"]).status_code == 200
    assert confirm(b["sales_log_id"]).status_code == 200
    mk_settlement(b["sales_log_id"], commission=400_000, transport=100_000)
    mk_settlement(a["sales_log_id"], status="CANCELLED", commission=999_999)  # a cancelled settlement never counts
    r = get_channels({"crop_cycle_id": c["crop_cycle_id"]})
    assert r.status_code == 200
    by = _by(r)
    assert set(by) == {"DIRECT", "WHOLESALE_MARKET"}
    assert by["DIRECT"]["net_amount"] == 3_000_000 and by["DIRECT"]["deduction_amount"] == 0
    assert by["WHOLESALE_MARKET"]["sales_amount"] == 4_000_000
    assert by["WHOLESALE_MARKET"]["deduction_amount"] == 500_000
    assert by["WHOLESALE_MARKET"]["net_amount"] == 3_500_000
    assert [i["sales_channel"] for i in r.json()["items"]] == ["WHOLESALE_MARKET", "DIRECT"]  # highest net first


@tc("TC-FR-SALE-05-06-IT")
def test_no_sales_is_an_empty_list_and_only_the_given_cycle_counts(tc, get_channels, mk_sale, stocked):
    c1, c2 = stocked(), stocked()
    mk_sale(c2, sales_channel="DIRECT")
    r = get_channels({"crop_cycle_id": c1["crop_cycle_id"]})
    assert r.status_code == 200 and r.json()["items"] == []


@pytest.mark.parametrize("role", ["FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"])
@tc("TC-FR-SALE-05-02-IT")
def test_roles_without_sales_view_get_403_and_no_amount(tc, role, get_channels, mk_sale, stocked):
    c = stocked()
    mk_sale(c)
    r = get_channels({"crop_cycle_id": c["crop_cycle_id"]}, role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert not ({"sales_amount", "net_amount", "avg_unit_price", "items"} & set(r.json()))


@pytest.mark.parametrize("who", ["h_b", "h_lonely"])
@tc("TC-FR-SALE-05-02-IT")
def test_other_farm_and_no_membership_get_403(tc, who, get_channels, mk_sale, stocked, world):
    c = stocked()
    mk_sale(c)
    assert get_channels({"crop_cycle_id": c["crop_cycle_id"]}, headers=world[who]).status_code == 403


@tc("TC-FR-SALE-05-02-IT")
def test_farm_query_mismatch_unknown_cycle_prep_account_and_no_token(
    tc, get_channels, client, stocked, mk_cycle, world
):
    c = stocked()
    assert get_channels({"crop_cycle_id": c["crop_cycle_id"], "farm_business_id": str(world["fid_b"])}).status_code == 403
    assert get_channels({"crop_cycle_id": "2099-X0001-RICE-V0001-TRANSPLANT_GENERAL-0001"}).status_code == 403
    prep = mk_cycle(farm="PREP")
    assert get_channels({"crop_cycle_id": prep["crop_cycle_id"]}, headers=world["h_prep"]).status_code == 403
    assert client.get("/api/v1/sales-logs/channel-summary", params={"crop_cycle_id": c["crop_cycle_id"]}).status_code == 401


@tc("TC-FR-SALE-05-01-IT")
def test_missing_or_malformed_cycle_id_is_400(tc, get_channels):
    r = get_channels({})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    r = get_channels({"crop_cycle_id": "bad id"})
    assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY"


@tc("TC-FR-SALE-05-01-IT")
def test_the_static_path_does_not_collide_with_the_sale_id_routes(tc, client, world, stocked, mk_sale):
    c = stocked()
    s = mk_sale(c)
    h = dict(world["h"]["FARM_OWNER"])
    # a sale id on the same prefix still resolves as before (PATCH/cancel/confirm are POST/PATCH only)
    assert client.get(f"/api/v1/sales-logs/{s['sales_log_id']}", headers=h).status_code in (404, 405)
    assert client.get("/api/v1/sales-logs/channel-summary", params={"crop_cycle_id": NOBODY}, headers=h).status_code != 404
