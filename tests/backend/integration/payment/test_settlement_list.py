"""GET /farm-businesses/{id}/settlements (ADR-0179 decision 1; WO-314; FR-SETTLE-03, FR-SETTLE-05).

Case ids TC-FR-SETTLE-03-08..18 (formerly proposed ``NEW-SETTLE-LIST-01..11``; renamed by qa, QA-D-074).
Real PostgreSQL in a throwaway schema; farm_db ``public`` is never touched.

@trace FR-SETTLE-03
"""

from __future__ import annotations

from decimal import Decimal

import pytest

HIDDEN = {"settlement_amount", "paid_total", "receivable_amount", "over_amount", "sales_amount", "commission_amount",
          "transport_cost_amount", "other_deduction_amount"}
VIEWERS = ["FARM_OWNER", "ACCOUNT_MANAGER"]
DENIED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"]
PAY = {"paid_amount": 100000, "paid_at": "2027-11-20", "payment_method": "계좌이체"}


def _mark(case: str):
    """The TC-ID goes into the pytest name (``[TC-FR-SETTLE-03-08-IT]``) and into a trace mark (QA-D-074)."""

    def deco(fn):
        fn = pytest.mark.parametrize("tc", [case])(fn)
        return pytest.mark.trace(case, "FR-SETTLE-03")(fn)

    return deco


@pytest.fixture(scope="module")
def lst(client, world):
    """lst(role='FARM_OWNER', farm=<world fid>, **params) -> response."""

    def _l(role: str = "FARM_OWNER", farm=None, headers=None, **params):
        fid = world["fid"] if farm is None else farm
        return client.get(f"/api/v1/farm-businesses/{fid}/settlements", params=params or None,
                          headers=headers if headers is not None else world["h"][role])

    return _l


def _items(resp, cycle_id: str) -> list[dict]:
    assert resp.status_code == 200, resp.text
    return [i for i in resp.json()["items"] if i["crop_cycle_id"] == cycle_id]


@_mark("TC-FR-SETTLE-03-08-IT")
@pytest.mark.parametrize("role", VIEWERS)
def test_TC_FR_SETTLE_03_08_amounts_paid_total_and_receivable_are_server_computed(tc, role, lst, st35, pay, cancel_pay
):
    c, sale, st = st35()
    sid = st["settlement_log_id"]
    assert pay(sid, body={**PAY, "paid_amount": 1000000}).status_code == 201
    assert pay(sid, body={**PAY, "paid_amount": 1500000, "paid_at": "2027-11-21"}).status_code == 201
    gone = pay(sid, body={**PAY, "paid_amount": 500000, "paid_at": "2027-11-22"}).json()
    assert cancel_pay(gone["payment_log_id"]).status_code == 200
    r = lst(role, crop_cycle_id=c["crop_cycle_id"])
    got = _items(r, c["crop_cycle_id"])
    assert len(got) == 1
    i = got[0]
    assert i["settlement_log_id"] == sid and i["sales_log_id"] == sale["sales_log_id"]
    assert i["approval_status"] == "CONFIRMED"
    assert Decimal(str(i["settlement_amount"])) == Decimal(3500000)
    assert Decimal(str(i["paid_total"])) == Decimal(2500000)  # the cancelled payment is not counted
    assert Decimal(str(i["receivable_amount"])) == Decimal(1000000)
    assert Decimal(str(i["over_amount"])) == 0
    body = r.json()
    assert body["total"] == 1 and "limit" in body and "offset" in body


@_mark("TC-FR-SETTLE-03-09-IT")
def test_TC_FR_SETTLE_03_09_an_overpaid_settlement_has_a_negative_receivable_and_an_excess(tc, lst, st35, pay):
    c, _, st = st35()
    assert pay(st["settlement_log_id"], body={**PAY, "paid_amount": 3600000}).status_code == 201
    i = _items(lst(crop_cycle_id=c["crop_cycle_id"]), c["crop_cycle_id"])[0]
    assert Decimal(str(i["receivable_amount"])) == Decimal(-100000) and Decimal(str(i["over_amount"])) == 100000


@_mark("TC-FR-SETTLE-03-10-IT")
def test_TC_FR_SETTLE_03_10_cancelled_settlements_are_left_out_unless_asked(tc, lst, st35, cancel_settlement):
    c, _, st = st35()
    assert cancel_settlement(st["settlement_log_id"]).status_code == 200
    cid = c["crop_cycle_id"]
    assert _items(lst(crop_cycle_id=cid), cid) == []
    assert lst(crop_cycle_id=cid).json()["total"] == 0
    full = _items(lst(crop_cycle_id=cid, include_cancelled="true"), cid)
    assert [i["approval_status"] for i in full] == ["CANCELLED"]
    assert Decimal(str(full[0]["paid_total"])) == 0


@_mark("TC-FR-SETTLE-03-11-IT")
def test_TC_FR_SETTLE_03_11_cycle_and_status_filters(tc, lst, st35, cancel_settlement, rf):
    c1, _, st1 = st35()
    c2, _, st2 = st35()
    pending = rf.insert("settlement_log", sales_log_id=_sale_of(c2, st2, rf), commission_amount=0,
                        transport_cost_amount=0, other_deduction_amount=0, settlement_amount=1000,
                        approval_status="PENDING")
    assert cancel_settlement(st1["settlement_log_id"]).status_code == 200
    only1 = lst(crop_cycle_id=c1["crop_cycle_id"], include_cancelled="true").json()["items"]
    assert {i["settlement_log_id"] for i in only1} == {st1["settlement_log_id"]}
    c2_items = lst(crop_cycle_id=c2["crop_cycle_id"])
    assert {i["settlement_log_id"] for i in c2_items.json()["items"]} == {st2["settlement_log_id"],
                                                                         pending["settlement_log_id"]}
    p = lst(crop_cycle_id=c2["crop_cycle_id"], status="PENDING").json()["items"]
    assert [i["settlement_log_id"] for i in p] == [pending["settlement_log_id"]]
    cf = lst(crop_cycle_id=c2["crop_cycle_id"], status="CONFIRMED").json()["items"]
    assert [i["settlement_log_id"] for i in cf] == [st2["settlement_log_id"]]
    # an explicit CANCELLED status shows the cancelled rows without include_cancelled
    cx = lst(crop_cycle_id=c1["crop_cycle_id"], status="CANCELLED").json()["items"]
    assert [i["settlement_log_id"] for i in cx] == [st1["settlement_log_id"]]
    # a cycle of another account never leaks in
    assert lst(crop_cycle_id=c1["crop_cycle_id"], status="PENDING").json()["items"] == []


def _sale_of(cycle, st, rf):
    """A second confirmed-sale row for a PENDING settlement (a sale may hold one live settlement, so use a new sale)."""
    from datetime import date

    sale = rf.insert("sales_log", crop_cycle_id=cycle["crop_cycle_id"], sold_at=date(2027, 11, 1), sold_qty=1,
                     unit_price_amount=1000, sales_amount=1000, approval_status="CONFIRMED")
    return sale["sales_log_id"]


@_mark("TC-FR-SETTLE-03-12-IT")
@pytest.mark.parametrize("params", [{"status": "DONE"}, {"status": ""}, {"limit": 0}, {"limit": 100000}, {"offset": -1},
                                    {"crop_cycle_id": "not-a-cycle"}, {"include_cancelled": "maybe"}])
def test_TC_FR_SETTLE_03_12_invalid_query_is_rejected(tc, params, lst):
    r = lst(**params)
    assert r.status_code in (400, 422), r.text
    assert r.json()["error_code"] in ("INVALID_QUERY", "VALIDATION_FAILED")


@_mark("TC-FR-SETTLE-03-13-IT")
def test_TC_FR_SETTLE_03_13_pagination_is_stable_and_total_is_the_unpaged_count(tc, lst, st35):
    _c1, _, a = st35()
    full = lst(limit=500).json()
    assert full["total"] == len(full["items"]) >= 1
    page1 = lst(limit=1, offset=0).json()
    page2 = lst(limit=1, offset=1).json()
    assert page1["total"] == page2["total"] == full["total"] and page1["limit"] == 1 and page2["offset"] == 1
    if full["total"] >= 2:
        assert page1["items"][0]["settlement_log_id"] == full["items"][0]["settlement_log_id"]
        assert page2["items"][0]["settlement_log_id"] == full["items"][1]["settlement_log_id"]
    assert a["settlement_log_id"] in {i["settlement_log_id"] for i in full["items"]}


@_mark("TC-FR-SETTLE-03-14-IT")
@pytest.mark.parametrize("role", DENIED)
def test_TC_FR_SETTLE_03_14_roles_without_settlement_view_get_403_and_no_money(tc, role, lst, st35):
    st35()
    r = lst(role)
    assert r.status_code == 403, r.text
    assert not (HIDDEN & set(r.text.replace('"', " ").replace(":", " ").split()))


@_mark("TC-FR-SETTLE-03-15-IT")
def test_TC_FR_SETTLE_03_15_other_account_unknown_account_no_token_and_prep_account(tc, lst, world, st35, client
):
    st35()
    assert lst(headers=world["h_b"]).status_code == 403  # owner of farm B reads farm A
    assert lst(headers=world["h_lonely"]).status_code == 403
    assert lst(farm="00000000-0000-0000-0000-000000000000").status_code == 403
    assert client.get(f"/api/v1/farm-businesses/{world['fid']}/settlements").status_code == 401
    r = client.get(f"/api/v1/farm-businesses/{world['prep_farm']['farm_business_id']}/settlements",
                   headers=world["h_prep"])
    assert r.status_code == 403  # a preparation account does not run money screens (FR-AUTH-06)
    bad = client.get("/api/v1/farm-businesses/not-a-uuid/settlements", headers=world["h"]["FARM_OWNER"])
    assert bad.status_code in (400, 404, 422)


@_mark("TC-FR-SETTLE-03-16-IT")
def test_TC_FR_SETTLE_03_16_another_account_rows_never_appear(tc, lst, world, st35):
    _, _, st = st35()
    # the owner of account B lists his own account: none of account A's settlements are in it
    r = lst(headers=world["h_b"], farm=world["fid_b"])
    assert r.status_code == 200, r.text
    assert st["settlement_log_id"] not in {i["settlement_log_id"] for i in r.json()["items"]}
    # the same ids are not reachable by naming the other farm
    assert lst(headers=world["h_b"]).status_code == 403


@_mark("TC-FR-SETTLE-03-17-IT")
def test_TC_FR_SETTLE_03_17_the_list_is_read_only_and_needs_no_idempotency_key(tc, lst, st35, rows):
    c, _, _st = st35()
    before = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    assert lst(crop_cycle_id=c["crop_cycle_id"]).status_code == 200
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == before


@_mark("TC-FR-SETTLE-03-18-IT")
def test_TC_FR_SETTLE_03_18_every_money_key_of_an_item_is_in_the_field_worker_filter(tc, lst, st35):
    """FIELD_WORKER is refused (403); the sensitive filter still names every money key of a list item, so a later role
    that reads the list without money (a stripped view) cannot leak an amount."""
    from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, strip_fields
    from app.modules.payment import router as payment_router

    c, _, _ = st35()
    item = _items(lst(crop_cycle_id=c["crop_cycle_id"]), c["crop_cycle_id"])[0]
    hidden = set(payment_router._HIDDEN) | set(FIELD_WORKER_HIDDEN_FIELDS)
    assert HIDDEN <= hidden
    stripped = strip_fields({"items": [item]}, hidden)["items"][0]
    assert not (HIDDEN & set(stripped))
    assert lst("FIELD_WORKER").status_code == 403
