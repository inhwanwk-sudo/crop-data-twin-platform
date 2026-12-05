"""Separate permission codes for the approval acts, and separated approval of a sale and its settlement.

FR-AUTH-03 (sale confirm, settlement confirm, monthly and season close are separate Permission codes),
FR-AUTH-12 (a holder of two roles cannot approve both sides of one event alone) and FR-AUTH-19 (BMD-0017: the settlement
confirmer differs from the sale confirmer, whatever the amount).

@trace FR-AUTH-03
@trace FR-AUTH-12
@trace FR-AUTH-19
"""
from __future__ import annotations

import datetime as dt

import pytest
from confirm_tcmark import tc
from xcut_fixtures import body_of, is_denied

ZERO = {"commission_amount": 0, "transport_cost_amount": 0, "other_deduction_amount": 0}
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]

# the approval codes and who holds them (Permission map v1.12 / role matrix v1.11); pinned so a seed drift fails here
APPROVAL_CODES = {
    "SALES_CONFIRM": {"FARM_OWNER", "SALES_MANAGER"},
    "SETTLEMENT_CONFIRM": {"FARM_OWNER", "SALES_MANAGER", "ACCOUNT_MANAGER"},
    "CLOSE_PERIOD_CLOSE": {"FARM_OWNER"},
    "CLOSE_PERIOD_REOPEN": {"FARM_OWNER", "SYS_ADMIN"},
    "CLOSE_PERIOD_REOPEN_REQUEST": {"FARM_OWNER", "FARM_MANAGER"},
    "SALES_CANCEL": {"FARM_OWNER"},
    "SETTLEMENT_CANCEL": {"FARM_OWNER"},
}
ROUTE_CODE = {
    ("POST", "/api/v1/sales-logs/{}/confirm"): "SALES_CONFIRM",
    ("POST", "/api/v1/sales-logs/{}/settlement"): "SETTLEMENT_CONFIRM",
    ("POST", "/api/v1/settlements/{}/cancel"): "SETTLEMENT_CONFIRM",
    ("POST", "/api/v1/farm-businesses/{}/close-monthly"): "CLOSE_PERIOD_CLOSE",
    ("POST", "/api/v1/crop-cycles/{}/close-season"): "CLOSE_PERIOD_CLOSE",
    ("POST", "/api/v1/close-periods/{}/reopen"): "CLOSE_PERIOD_REOPEN",
    ("POST", "/api/v1/close-periods/{}/reopen-requests"): "CLOSE_PERIOD_REOPEN_REQUEST",
}


# @trace FR-AUTH-03
@tc("TC-FR-AUTH-03-01-IT", "TC-FR-AUTH-03-04-IT")
def test_the_seed_gives_each_approval_act_its_own_code_and_holders(tc, seed):
    for code, holders in APPROVAL_CODES.items():
        granted = {r for r, c in seed["role_permission"] if c == code}
        assert granted == holders, (code, granted)
    # one code per act: confirming a sale is not creating one, closing is not reopening
    assert len(APPROVAL_CODES) == 7


# @trace FR-AUTH-03
@tc("TC-FR-AUTH-03-01-IT", "TC-FR-AUTH-03-04-IT")
def test_each_approval_route_declares_its_own_code_and_no_ordinary_route_declares_it(tc, client):
    from xcut_fixtures import routes_with_module

    declared: dict[str, set[tuple[str, str]]] = {}
    for ri, _mod in routes_with_module(client.app):
        for c in ri.codes:
            declared.setdefault(c, set()).add((ri.method, ri.npath))
    for route, code in ROUTE_CODE.items():
        assert declared.get(code) and route in declared[code], (route, code)
    # SALES_CONFIRM and CLOSE_PERIOD_CLOSE belong to exactly the approval routes (no create/update route borrows them)
    assert declared["SALES_CONFIRM"] == {("POST", "/api/v1/sales-logs/{}/confirm")}
    assert declared["CLOSE_PERIOD_CLOSE"] == {("POST", "/api/v1/farm-businesses/{}/close-monthly"),
                                              ("POST", "/api/v1/crop-cycles/{}/close-season")}
    assert declared["CLOSE_PERIOD_REOPEN"] == {("POST", "/api/v1/close-periods/{}/reopen")}
    # the creating and the confirming code are different codes of different holders
    assert declared["SALES_CREATE"].isdisjoint(declared["SALES_CONFIRM"])


def _rows_sale(rows, sid):
    return rows("SELECT approval_status, approved_by FROM sales_log WHERE sales_log_id = %s", (sid,))[0]


# @trace FR-AUTH-03
@tc("TC-FR-AUTH-03-01-IT", "TC-FR-AUTH-03-04-IT")
@pytest.mark.parametrize("role", ROLES)
def test_sale_confirm_is_its_own_permission(tc, role, stocked, mk_sale, confirm, rows):
    sale = mk_sale(stocked(), role="FARM_MANAGER")
    r = confirm(sale["sales_log_id"], role=role)
    if role in APPROVAL_CODES["SALES_CONFIRM"]:
        assert r.status_code == 200, r.text
        assert _rows_sale(rows, sale["sales_log_id"])["approval_status"] == "CONFIRMED"
    else:
        assert is_denied(r), (r.status_code, r.text)
        assert _rows_sale(rows, sale["sales_log_id"])["approval_status"] == "PENDING"


# @trace FR-AUTH-03
@tc("TC-FR-AUTH-03-01-IT", "TC-FR-AUTH-03-04-IT")
@pytest.mark.parametrize("role", ROLES)
def test_settlement_confirm_is_its_own_permission(tc, role, confirmed_sale, settle, rows):
    # the confirmer is never the caller (BMD-0017), so the permission alone decides
    _cycle, sale = confirmed_sale(confirmer="FARM_OWNER" if role == "SALES_MANAGER" else "SALES_MANAGER")
    r = settle(sale["sales_log_id"], role=role)
    n = rows("SELECT count(*) AS n FROM settlement_log WHERE sales_log_id = %s", (sale["sales_log_id"],))[0]["n"]
    if role in APPROVAL_CODES["SETTLEMENT_CONFIRM"]:
        assert r.status_code == 201 and n == 1, (r.status_code, r.text)
    else:
        assert is_denied(r) and n == 0, (r.status_code, r.text)


# @trace FR-AUTH-03
@tc("TC-FR-AUTH-03-01-IT", "TC-FR-AUTH-03-04-IT")
@pytest.mark.parametrize("role", ROLES)
def test_monthly_close_is_its_own_permission(tc, role, close_month, rows, world):
    r = close_month("2061-03", role=role)
    n = rows("SELECT count(*) AS n FROM close_period WHERE farm_business_id = %s AND period_year_month = '2061-03'",
             (world["fid"],))[0]["n"]
    if role in APPROVAL_CODES["CLOSE_PERIOD_CLOSE"]:
        assert r.status_code == 201 and n == 1, (r.status_code, r.text)
    else:
        assert is_denied(r) and n == 0, (r.status_code, r.text)


# @trace FR-AUTH-03
@tc("TC-FR-AUTH-03-01-IT", "TC-FR-AUTH-03-04-IT")
@pytest.mark.parametrize("role", ROLES)
def test_season_close_is_its_own_permission(tc, role, close_season, settled_cycle, rows):
    cycle = settled_cycle()
    r = close_season(cycle, role=role)
    status = rows("SELECT status FROM crop_cycle WHERE crop_cycle_id = %s", (cycle["crop_cycle_id"],))[0]["status"]
    if role in APPROVAL_CODES["CLOSE_PERIOD_CLOSE"]:
        assert r.status_code == 201 and status == "CLOSED", (r.status_code, r.text)
    else:
        assert is_denied(r) and status == "SETTLED", (r.status_code, r.text)


# @trace FR-AUTH-03
@tc("TC-FR-AUTH-03-01-IT", "TC-FR-AUTH-03-04-IT")
@pytest.mark.parametrize("role", ROLES)
def test_reopen_request_and_reopen_approval_are_two_permissions(tc, role, rf, world, req_reopen, reopen, rows):
    fm = world["users"]["FARM_MANAGER"]["app_user_id"]
    ask = rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                    period_year_month="2031-05", is_active=True)
    r1 = req_reopen(ask["close_period_id"], role=role)
    assert (r1.status_code == 201) == (role in APPROVAL_CODES["CLOSE_PERIOD_REOPEN_REQUEST"]), (role, r1.status_code)
    if role not in APPROVAL_CODES["CLOSE_PERIOD_REOPEN_REQUEST"]:
        assert is_denied(r1)
    pending = rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                        period_year_month="2031-06", is_active=True, reopen_requested_at=dt.datetime.now(dt.UTC),
                        reopen_requested_by=fm, reopen_request_reason="요청")
    r2 = reopen(pending["close_period_id"], role=role)
    still = rows("SELECT is_active FROM close_period WHERE close_period_id = %s", (pending["close_period_id"],))[0]
    if role in APPROVAL_CODES["CLOSE_PERIOD_REOPEN"]:
        assert r2.status_code == 200 and still["is_active"] is False, (r2.status_code, r2.text)
    else:
        assert is_denied(r2) and still["is_active"] is True, (r2.status_code, r2.text)


# @trace FR-AUTH-03
@tc("TC-FR-AUTH-03-01-IT", "TC-FR-AUTH-03-04-IT")
@pytest.mark.parametrize("role", ROLES)
def test_cancelling_a_confirmed_sale_or_settlement_is_a_separate_owner_only_permission(
    tc, role, confirmed_sale, settled, cancel_sale, cancel_settlement, rows,
):
    _c, sale = confirmed_sale()
    r1 = cancel_sale(sale["sales_log_id"], role=role)
    _c2, _sale2, st = settled()
    r2 = cancel_settlement(st["settlement_log_id"], role=role)
    s1 = rows("SELECT approval_status FROM sales_log WHERE sales_log_id = %s", (sale["sales_log_id"],))[0]
    s2 = rows("SELECT approval_status FROM settlement_log WHERE settlement_log_id = %s", (st["settlement_log_id"],))[0]
    if role == "FARM_OWNER":
        assert r1.status_code == 200 and r2.status_code == 200, (r1.text, r2.text)
        assert s1["approval_status"] == "CANCELLED" and s2["approval_status"] == "CANCELLED"
    else:
        assert is_denied(r1) and is_denied(r2), (role, r1.status_code, r2.status_code)
        assert s1["approval_status"] == "CONFIRMED" and s2["approval_status"] == "CONFIRMED"


# ---- separated approval: FR-AUTH-12 / FR-AUTH-19 -------------------------------------------------------------------------

AMOUNTS = [
    pytest.param(1, 1, ZERO, id="1won"),
    pytest.param(1000, 2500, None, id="2.5M"),
    pytest.param(1000, 100000, None, id="100M"),
]


def _sale_for(stocked, mk_sale, qty, price):
    return mk_sale(stocked(), role="FARM_MANAGER", sold_qty=qty, unit_price_amount=price)


# @trace FR-AUTH-12
# @trace FR-AUTH-19
@tc("TC-FR-AUTH-12-05-IT", "TC-FR-AUTH-19-04-IT", "TC-FR-AUTH-19-01-IT")
@pytest.mark.parametrize("qty,price,body", AMOUNTS)
@pytest.mark.parametrize("who", ["dual_sm_am", "owner", "sales_manager", "owner_then_sales_manager"])
def test_one_identity_never_confirms_and_settles_the_same_sale(
    tc, who, qty, price, body, stocked, mk_sale, confirm, settle, world, dual_headers, rows,
):
    """A holder of both approval roles (SALES_MANAGER + ACCOUNT_MANAGER), the owner, a lone sales manager: whatever the
    amount, the settlement step of the same person is 403 and nothing is written; another person then settles."""
    headers = {"dual_sm_am": dual_headers, "owner": world["h"]["FARM_OWNER"], "sales_manager": world["h"]["SALES_MANAGER"],
               "owner_then_sales_manager": world["h"]["FARM_OWNER"]}[who]
    sale = _sale_for(stocked, mk_sale, qty, price)
    sid = sale["sales_log_id"]
    assert confirm(sid, headers=headers).status_code == 200
    confirmer = _rows_sale(rows, sid)["approved_by"]
    r = settle(sid, headers=headers, **({} if body is None else {"body": body}))
    assert is_denied(r), (r.status_code, r.text)
    assert rows("SELECT count(*) AS n FROM settlement_log WHERE sales_log_id = %s", (sid,))[0]["n"] == 0
    assert _rows_sale(rows, sid)["approval_status"] == "CONFIRMED"
    # a different identity settles: the sale was confirmed by `confirmer`, the settlement carries another approver
    other = "ACCOUNT_MANAGER" if who != "owner_then_sales_manager" else "SALES_MANAGER"
    ok = settle(sid, role=other, **({} if body is None else {"body": body}))
    assert ok.status_code == 201, (ok.status_code, ok.text)
    st = rows("SELECT approved_by FROM settlement_log WHERE sales_log_id = %s", (sid,))[0]
    assert st["approved_by"] is not None and str(st["approved_by"]) != str(confirmer)


# @trace FR-AUTH-12
@tc("TC-FR-AUTH-12-05-IT", "TC-FR-AUTH-19-01-IT")
def test_holding_both_roles_does_not_make_the_second_step_pass_through_the_other_role(
    tc, stocked, mk_sale, confirm, settle, dual_headers, dual_user, rows,
):
    """The dual user confirms with the sales role and tries the settlement with the accounting role (and the reverse
    order of requests): the identity is compared, not the role that happened to be used."""
    sale = _sale_for(stocked, mk_sale, 1000, 2500)
    sid = sale["sales_log_id"]
    assert confirm(sid, headers=dual_headers).status_code == 200
    for _ in range(2):  # retried, still no
        assert is_denied(settle(sid, headers=dual_headers))
    assert rows("SELECT count(*) AS n FROM settlement_log WHERE sales_log_id = %s", (sid,))[0]["n"] == 0
    assert str(_rows_sale(rows, sid)["approved_by"]) == str(dual_user["app_user_id"])


# @trace FR-AUTH-19
@tc("TC-FR-AUTH-19-05-IT", "TC-FR-AUTH-19-01-IT")
@pytest.mark.parametrize("confirmer,settler", [
    ("SALES_MANAGER", "ACCOUNT_MANAGER"), ("SALES_MANAGER", "FARM_OWNER"), ("FARM_OWNER", "SALES_MANAGER"),
    ("FARM_OWNER", "ACCOUNT_MANAGER"),
])
def test_another_person_settles_with_any_pairing_of_the_approval_roles(tc, confirmer, settler, confirmed_sale, settle, rows):
    _c, sale = confirmed_sale(confirmer=confirmer)
    r = settle(sale["sales_log_id"], role=settler)
    assert r.status_code == 201, (r.status_code, r.text)  # the case text says 200; the endpoint creates (201, WO-306)
    j = r.json()
    assert j["approval_status"] == "CONFIRMED"
    st = rows("SELECT approved_by FROM settlement_log WHERE settlement_log_id = %s", (j["settlement_log_id"],))[0]
    assert str(st["approved_by"]) != str(_rows_sale(rows, sale["sales_log_id"])["approved_by"])


# @trace FR-AUTH-19
@tc("TC-FR-AUTH-19-05-IT", "TC-FR-AUTH-19-01-IT")
def test_two_owners_are_two_identities_and_may_approve_each_side(tc, confirmed_sale, settle, second_owner, stocked, mk_sale,
                                                                  confirm, world, rows):
    _c, sale = confirmed_sale(confirmer="FARM_OWNER")
    assert is_denied(settle(sale["sales_log_id"], role="FARM_OWNER"))  # the confirmer himself
    r = settle(sale["sales_log_id"], headers=second_owner["h"])
    assert r.status_code == 201, (r.status_code, r.text)
    # and the other way round
    sale2 = _sale_for(stocked, mk_sale, 1000, 2500)
    assert confirm(sale2["sales_log_id"], headers=second_owner["h"]).status_code == 200
    r2 = settle(sale2["sales_log_id"], role="FARM_OWNER")
    assert r2.status_code == 201, (r2.status_code, r2.text)
    assert body_of(r2)["approval_status"] == "CONFIRMED"


# @trace FR-AUTH-19
@tc("TC-FR-AUTH-19-01-IT", "TC-FR-AUTH-19-04-IT")
def test_the_rule_has_no_threshold_and_no_exempt_actor(tc, stocked, mk_sale, confirm, settle, world, rows):
    """Every amount from 1 won up, every role that may confirm: the same actor is refused at settlement."""
    for confirmer in ("FARM_OWNER", "SALES_MANAGER"):
        for qty, price, body in ((1, 1, ZERO), (1, 100000000, None), (1000, 100000, None)):
            sale = _sale_for(stocked, mk_sale, qty, price)
            assert confirm(sale["sales_log_id"], role=confirmer).status_code == 200
            r = settle(sale["sales_log_id"], role=confirmer, **({} if body is None else {"body": body}))
            assert is_denied(r), (confirmer, qty, price, r.status_code, r.text)
    assert rows("SELECT count(*) AS n FROM settlement_log sl JOIN sales_log s USING (sales_log_id) "
                "WHERE s.approved_by = sl.approved_by")[0]["n"] == 0, "a settlement row was approved by its sale's confirmer"
