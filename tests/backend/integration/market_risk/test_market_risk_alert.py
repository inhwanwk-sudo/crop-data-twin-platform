"""HIGH market-risk alert (WO-411; FR-RISK-04; ADR-0052, ADR-0086 #5, ADR-0180).

Recipients: SALES_MANAGER, FARM_MANAGER and FARM_OWNER of the record's account (API spec Extended v1.10 HG-19 and the
총괄 supplement of WO-411). The case RISK-04-10 still names only SALES_MANAGER and FARM_MANAGER (a correction is the
qa step of WO-416); the recipient set is one constant in ``rules.ALERT_ROLES``, so the case text and these tests differ
by that one role. FIELD_WORKER, ACCOUNT_MANAGER, CONSULTANT and other accounts never receive it.
"""
from __future__ import annotations

import pytest
from mr_tcmark import tc

RISKS = "/market-risks"
RECIPIENTS = ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER"]
SILENT = ["FIELD_WORKER", "ACCOUNT_MANAGER", "CONSULTANT", "OTHER_FO", "OTHER_SM"]


def _rows(rows, risk_id) -> list[dict]:
    return rows("SELECT * FROM notification_log WHERE related_entity_id = %s ORDER BY created_at",
                (str(risk_id),))


@tc("TC-FR-RISK-04-10-IT")
def test_high_notifies_sales_manager_farm_manager_and_owner_once(tc, rows, inbox, mk_risk, world):
    risk = mk_risk("SALES_MANAGER", risk_level="HIGH")
    got = _rows(rows, risk["risk_id"])
    assert len(got) == 4  # owner, farm manager, sales manager and the owner who belongs to both accounts
    assert {str(n["recipient_user_id"]) for n in got} == {
        str(world["users"][r]["app_user_id"]) for r in RECIPIENTS} | {str(world["both"]["app_user_id"])}
    for n in got:
        assert n["trigger_domain"] == "DOM-22" and n["notification_type"] == "MARKET_RISK_ALERT"
        assert n["related_entity_type"] == "market_risk_log" and n["channel"] == "PUSH"
        assert n["delivery_status"] == "PENDING"  # sent by the notification_dispatch job (W2), not in the request
    for role in RECIPIENTS:
        items = inbox(role, risk["risk_id"])
        assert len(items) == 1 and items[0]["trigger_domain"] == "DOM-22"
    for role in SILENT:
        assert inbox(role, risk["risk_id"]) == []


@tc("TC-FR-RISK-04-10-IT")
def test_message_is_a_business_summary_without_money_terms(tc, rows, mk_risk):
    from app.modules.notification.rules import contains_financial_term

    risk = mk_risk(risk_level="HIGH", market_price=2100, note="가격 1,800원 아래로 하락")
    for n in _rows(rows, risk["risk_id"]):
        assert n["message"] and not contains_financial_term(n["message"])
        assert "2100" not in n["message"] and "1,800" not in n["message"]
        assert "2100" not in str(n["related_data"])  # the payload carries no amount either


@tc("TC-FR-RISK-04-10-IT")
@pytest.mark.parametrize("level", ["LOW", "MEDIUM", None])
def test_below_the_threshold_creates_no_alert(tc, rows, mk_risk, level):
    risk = mk_risk(**({"risk_level": level} if level else {"risk_level": "__omit__"}))
    assert _rows(rows, risk["risk_id"]) == []


@tc("TC-FR-RISK-04-10-IT")
def test_patch_to_high_alerts_once_and_only_on_the_change(tc, api, rows, inbox, mk_risk):
    risk = mk_risk(risk_level="MEDIUM")
    rid = risk["risk_id"]
    assert _rows(rows, rid) == []
    ok = api("PATCH", f"{RISKS}/{rid}", json={"risk_level": "HIGH", "reason": "시세 급락"})
    assert ok.status_code == 200, ok.text
    assert len(_rows(rows, rid)) == 4 and len(inbox("SALES_MANAGER", rid)) == 1
    api("PATCH", f"{RISKS}/{rid}", json={"note": "메모만 수정", "reason": "메모"})  # HIGH stays HIGH
    api("PATCH", f"{RISKS}/{rid}", json={"risk_level": "HIGH", "market_price": 2000, "reason": "가격 수정"})
    assert len(_rows(rows, rid)) == 4
    assert api("PATCH", f"{RISKS}/{rid}", json={"risk_level": "LOW", "reason": "진정"}).status_code == 200
    assert len(_rows(rows, rid)) == 4  # going down alerts nobody
    assert api("PATCH", f"{RISKS}/{rid}", json={"risk_level": "HIGH", "reason": "재상승"}).status_code == 200
    assert len(_rows(rows, rid)) == 8  # a new rise is a new alert


@tc("TC-FR-RISK-04-10-IT")
def test_a_rejected_patch_leaves_no_alert(tc, api, rows, mk_risk, lock_month):
    risk = mk_risk(risk_level="LOW", observed_date="2027-08-10")
    lock_month("2027-08")
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"risk_level": "HIGH", "reason": "마감 뒤"})
    assert r.status_code == 409
    r = api("PATCH", f"{RISKS}/{risk['risk_id']}", json={"risk_level": "HIGH"})  # no reason
    assert r.status_code in (400, 409)
    assert _rows(rows, risk["risk_id"]) == []


@tc("TC-FR-RISK-04-10-IT", "TC-FR-RISK-01-05-IT")
def test_cancel_keeps_the_alerts_already_issued(tc, api, rows, inbox, mk_risk):
    risk = mk_risk(risk_level="HIGH")
    rid = risk["risk_id"]
    before = _rows(rows, rid)
    assert len(before) == 4
    assert api("POST", f"{RISKS}/{rid}/cancel", json={"reason": "오입력"}).status_code == 200
    after = _rows(rows, rid)
    assert [n["notification_id"] for n in after] == [n["notification_id"] for n in before]
    assert all(n["delivery_status"] == "PENDING" for n in after)
    assert len(inbox("FARM_MANAGER", rid)) == 1  # still readable; the detail shows the cancel


@tc("TC-FR-RISK-04-10-IT")
def test_only_active_members_of_the_account_are_alerted(tc, client, api, rf, rows, admin, good, src):
    """An own account, so the extra members never reach the other tests' recipient counts."""
    from factories.memberships import add_membership, revoke_role
    from factories.users import create_user
    from mr_tcmark import login

    owner = create_user(admin, role="FARM_OWNER")
    farm = rf.insert("farm_business", representative_user_id=owner["user_id"])
    fid = farm["farm_business_id"]
    add_membership(admin, owner, fid, "FARM_OWNER")
    gone = create_user(admin, role="SALES_MANAGER")
    revoke_role(admin, add_membership(admin, gone, fid, "SALES_MANAGER"))  # the role was withdrawn
    off = create_user(admin, role="FARM_MANAGER", is_active=False)  # a deactivated account
    add_membership(admin, off, fid, "FARM_MANAGER")
    dual = create_user(admin, role="SALES_MANAGER")  # two alert roles in the account: still one alert
    add_membership(admin, dual, fid, "SALES_MANAGER")
    add_membership(admin, dual, fid, "FARM_MANAGER")
    fw = create_user(admin, role="FIELD_WORKER")
    add_membership(admin, fw, fid, "FIELD_WORKER")
    r = api("POST", RISKS, headers=login(client, owner), json=good(src, risk_level="HIGH"))
    assert r.status_code == 201, r.text
    to = [str(n["recipient_user_id"]) for n in _rows(rows, r.json()["risk_id"])]
    assert sorted(to) == sorted([str(owner["app_user_id"]), str(dual["app_user_id"])])


@tc("TC-FR-RISK-04-10-IT")
def test_alert_of_a_cycle_record_goes_to_the_cycle_account(tc, rows, mk_risk, mk_cycle, world):
    cycle = mk_cycle()
    risk = mk_risk(crop_id="__omit__", crop_cycle_id=cycle["crop_cycle_id"], risk_level="HIGH")
    to = {str(n["recipient_user_id"]) for n in _rows(rows, risk["risk_id"])}
    assert to == {str(world["users"][r]["app_user_id"]) for r in RECIPIENTS} | {str(world["both"]["app_user_id"])}


@tc("TC-FR-RISK-04-02-IT")
def test_inbox_lists_market_risk_and_work_plan_alerts_together(tc, api, rows, inbox, mk_risk, world):
    risk = mk_risk(risk_level="HIGH")
    r = api("GET", "/me/notifications", "SALES_MANAGER")
    assert r.status_code == 200, r.text
    mine = [n for n in r.json()["items"] if str(n.get("related_entity_id")) == risk["risk_id"]]
    assert len(mine) == 1
    n = mine[0]
    assert n["trigger_domain"] == "DOM-22" and n["notification_type"] == "MARKET_RISK_ALERT"
    assert n["related_entity_type"] == "market_risk_log" and n["message"]
    row = rows("SELECT recipient_user_id FROM notification_log WHERE notification_id = %s", (n["notification_id"],))
    assert str(row[0]["recipient_user_id"]) == str(world["users"]["SALES_MANAGER"]["app_user_id"])  # own rows only
    fw = api("GET", "/me/notifications", "FIELD_WORKER").json()["items"]
    assert all(str(x.get("related_entity_id")) != risk["risk_id"] for x in fw)
    detail = api("GET", f"{RISKS}/{n['related_entity_id']}", "SALES_MANAGER")  # the push opens the detail directly
    assert detail.status_code == 200 and detail.json()["risk_id"] == risk["risk_id"]


@tc("TC-FR-RISK-04-03-IT", "TC-FR-RISK-04-11-IT")
def test_read_marks_the_notification_read(tc, api, rows, inbox, mk_risk):
    risk = mk_risk(risk_level="HIGH")
    (n,) = inbox("FARM_MANAGER", risk["risk_id"])
    r = api("PATCH", f"/me/notifications/{n['notification_id']}/read", "FARM_MANAGER")
    assert r.status_code == 200, r.text
    db = rows("SELECT delivery_status, read_at FROM notification_log WHERE notification_id = %s",
              (n["notification_id"],))[0]
    assert db["delivery_status"] == "READ" and db["read_at"] is not None
    again = api("PATCH", f"/me/notifications/{n['notification_id']}/read", "FARM_MANAGER")
    assert again.status_code == 200  # reading twice keeps the first read time
    assert rows("SELECT read_at FROM notification_log WHERE notification_id = %s", (n["notification_id"],))[0][
        "read_at"] == db["read_at"]
    unread = api("GET", "/me/notifications", "FARM_MANAGER", params={"unread_only": True}).json()["items"]
    assert all(x["notification_id"] != n["notification_id"] for x in unread)


@tc("TC-FR-RISK-04-11-IT")
def test_read_of_another_users_notification_is_refused(tc, api, rows, inbox, mk_risk):
    risk = mk_risk(risk_level="HIGH")
    (n,) = inbox("SALES_MANAGER", risk["risk_id"])
    r = api("PATCH", f"/me/notifications/{n['notification_id']}/read", "FARM_MANAGER")
    assert r.status_code in (403, 404), r.text
    db = rows("SELECT delivery_status, read_at FROM notification_log WHERE notification_id = %s",
              (n["notification_id"],))[0]
    assert db["delivery_status"] == "PENDING" and db["read_at"] is None
