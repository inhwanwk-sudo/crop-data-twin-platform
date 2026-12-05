"""TC-NFR-21-01(SEC): the important actions leave an ``audit_log`` row (NFR-21, ADR-0020, ADR-0054, ADR-0058, BMD-0017).

Target actions of the case: sales confirm, settlement confirm, monthly close, permission change. Season close, reopen request,
reopen approval and role revoke are checked as well. Each action is run through the real API; afterwards one or more
``audit_log`` rows must exist with the actor (``performed_by``), the actor's role (``actor_role``), the entity, a time
(``performed_at``) and the before / after values; the reason is checked wherever the API takes one (revoke, reopen request,
reopen approval): sales confirm, settlement confirm, monthly close and season close have no reason input, so their reason is
NULL by design and not asserted.

PRD NFR-21 also lists 'profit confirm'. API spec Core v1.26 has no action that confirms profit (``profit-summary`` is a GET and
only shows ``confirmation_status``), so there is nothing to execute: reported as a PRD-versus-design gap in RESULT-WO-505.
"""
from __future__ import annotations

import datetime as dt
import uuid

import pytest
import test_permission_matrix as PM


@pytest.fixture(scope="module")
def world(nfr_world):
    return nfr_world


def _q(conn, sql, args=()):
    import psycopg2.extras

    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute(sql, args)
    out = [dict(r) for r in cur.fetchall()]
    cur.close()
    return out


def _post(world, role, path, body=None, headers=None):
    h = dict(headers or world.headers[role])
    h["Idempotency-Key"] = "nfr21-" + uuid.uuid4().hex
    return world.client.post(f"/api/v1{path}", json=body, headers=h)


def _audit(world, entity_type, entity_id, action):
    return _q(world.conn, "SELECT * FROM audit_log WHERE entity_type = %s AND entity_id = %s AND action_type = %s",
              (entity_type, str(entity_id), action))


def _expect(rows, role, world, *, before_none=False, reason=None):
    assert len(rows) >= 1, "no audit_log row"
    a = rows[0]
    assert str(a["performed_by"]) == str(world.users[role]["app_user_id"]), "actor is not the caller"
    assert a["actor_role"] == role, a["actor_role"]
    assert a["performed_at"] is not None and abs((dt.datetime.now(dt.UTC) - a["performed_at"]).total_seconds()) < 600
    assert a["after_value"] not in (None, {}), "after value missing"
    if not before_none:
        assert a["before_value"] not in (None, {}), "before value missing"
    if reason is not None:
        assert a["reason"] == reason, a["reason"]
    return a


def _cycle_with_stock(world, status="IN_PROGRESS"):
    from factories.memberships import create_field_with_cycle

    _f, cycle = create_field_with_cycle(world.rf, world.farm)
    cur = world.conn.cursor()
    cur.execute("UPDATE crop_cycle SET status = %s WHERE crop_cycle_id = %s", (status, cycle["crop_cycle_id"]))
    cur.close()
    world.rf.insert("harvest_log", crop_cycle_id=cycle["crop_cycle_id"], harvest_date=dt.date(2027, 5, 10),
                    raw_harvest_qty=1200, marketable_qty=1000, moisture_percent=20)
    return cycle


def test_TC_NFR_21_01_SEC_sale_confirm_and_settlement_confirm_leave_audit_rows(world):
    cycle = _cycle_with_stock(world)
    made = _post(world, "FARM_MANAGER", "/sales-logs", {
        "crop_cycle_id": str(cycle["crop_cycle_id"]), "buyer_name": "NFR21 구매처", "sold_qty": 100,
        "unit_price_amount": 2500, "sold_at": "2027-11-02", "sales_channel": "AUCTION_MARKET"})
    assert made.status_code == 201, made.text
    sid = made.json()["sales_log_id"]
    # separation of duties (BMD-0017 / FR-AUTH-19): the sales confirmer cannot also confirm the settlement
    ok = _post(world, "FARM_OWNER", f"/sales-logs/{sid}/confirm")
    assert ok.status_code == 200, ok.text
    a = _expect(_audit(world, "sales_log", sid, "CONFIRM"), "FARM_OWNER", world)
    assert a["before_value"]["approval_status"] == "PENDING" and a["after_value"]["approval_status"] == "CONFIRMED"
    body = {"commission_amount": 100, "transport_cost_amount": 100, "other_deduction_amount": 0}
    same = _post(world, "FARM_OWNER", f"/sales-logs/{sid}/settlement", body)
    assert same.status_code in (403, 409, 422), (same.status_code, same.text[:200])
    assert not _q(world.conn, "SELECT 1 FROM settlement_log WHERE sales_log_id = %s", (sid,)), "same identity settled its own sale"
    st = _post(world, "ACCOUNT_MANAGER", f"/sales-logs/{sid}/settlement", body)
    assert st.status_code == 201, st.text
    stid = st.json()["settlement_log_id"]
    _expect(_audit(world, "settlement_log", stid, "CONFIRM"), "ACCOUNT_MANAGER", world, before_none=True)


def test_TC_NFR_21_01_SEC_monthly_close_season_close_and_reopen_leave_audit_rows(world):
    last = _q(world.conn, "SELECT max(period_year_month) AS m FROM close_period WHERE farm_business_id = %s "
                          "AND close_type = 'MONTHLY_CLOSE' AND is_active", (str(world.farm),))[0]["m"]
    year, month = (int(x) for x in last.split("-"))
    ym = f"{year + month // 12}-{month % 12 + 1:02d}"  # months are closed in order: the one after the last closed month
    r = _post(world, "FARM_OWNER", f"/farm-businesses/{world.farm}/close-monthly", {"period_year_month": ym})
    assert r.status_code in (200, 201), r.text
    cp = _q(world.conn, "SELECT close_period_id FROM close_period WHERE farm_business_id = %s AND period_year_month = %s "
                        "AND close_type = 'MONTHLY_CLOSE'", (str(world.farm), ym))[0]["close_period_id"]
    _expect(_audit(world, "close_period", cp, "CLOSE"), "FARM_OWNER", world, before_none=True)
    # reopen request by the manager, approval by a SECOND owner (requester != approver, ADR-0102)
    req = _post(world, "FARM_MANAGER", f"/close-periods/{cp}/reopen-requests", {"reason": "NFR21 오입력 정정 요청"})
    assert req.status_code in (200, 201), req.text
    _expect(_audit(world, "close_period", cp, "REOPEN_REQUEST"), "FARM_MANAGER", world, reason="NFR21 오입력 정정 요청")
    from factories.memberships import add_membership
    from factories.users import create_user

    second = create_user(world.conn, role="FARM_OWNER")
    add_membership(world.conn, second, world.farm, "FARM_OWNER")
    approve = _post(world, "FARM_OWNER", f"/close-periods/{cp}/reopen", {"reason": "NFR21 대표자 승인"}, headers=PM._login(world.client, second))
    assert approve.status_code in (200, 201), approve.text
    rows = _audit(world, "close_period", cp, "REOPEN")
    assert len(rows) == 1 and str(rows[0]["performed_by"]) == str(second["app_user_id"]) and rows[0]["actor_role"] == "FARM_OWNER"
    assert rows[0]["reason"] == "NFR21 대표자 승인" and rows[0]["before_value"] and rows[0]["after_value"]
    # season close of a SETTLED crop cycle
    settled = _cycle_with_stock(world, status="SETTLED")
    sc = _post(world, "FARM_OWNER", f"/crop-cycles/{settled['crop_cycle_id']}/close-season")
    assert sc.status_code in (200, 201), sc.text
    cp2 = _q(world.conn, "SELECT close_period_id FROM close_period WHERE crop_cycle_id = %s AND close_type = 'SEASON_CLOSE'",
             (str(settled["crop_cycle_id"]),))[0]["close_period_id"]
    _expect(_audit(world, "close_period", cp2, "CLOSE"), "FARM_OWNER", world, before_none=True)


def test_TC_NFR_21_01_SEC_permission_change_grant_and_revoke_leave_audit_rows(world):
    from factories.users import create_user

    staff = create_user(world.conn, role="FARM_MANAGER")
    cur = world.conn.cursor()
    cur.execute("INSERT INTO user_farm_business (user_id, farm_business_id, status) VALUES (%s, %s, 'ACTIVE')",
                (staff["app_user_id"], str(world.farm)))
    cur.close()
    g = _post(world, "FARM_OWNER", f"/users/{staff['app_user_id']}/roles",
              {"role_code": "FARM_MANAGER", "farm_business_id": str(world.farm)})
    assert g.status_code == 201, g.text
    rid = g.json()["user_farm_role_id"]
    a = _expect(_audit(world, "user_farm_role", rid, "GRANT"), "FARM_OWNER", world, before_none=True)
    assert a["after_value"]["role_code"] == "FARM_MANAGER"
    rv = _post(world, "FARM_OWNER", f"/users/{staff['app_user_id']}/roles/{rid}/revoke", {"reason": "NFR21 권한 회수"})
    assert rv.status_code in (200, 201, 204), rv.text
    _expect(_audit(world, "user_farm_role", rid, "REVOKE"), "FARM_OWNER", world, reason="NFR21 권한 회수")
