"""W4 cases added by qa (WO-416): the implementers proposed these as NEW-* ids (RESULT-WO-410 / 411 / 412); qa gave them real
catalog ids in ``docs/traceability/test_cases.csv`` (results/QA-WO-416-case-additions.py) and proves them here, against the
real app and a throwaway ``test_<hex>`` schema (PD-21; farm_db ``public`` is never read or written).

Ids (proposed -> catalog):
  NEW-RISK-CLOSE-01 -> TC-FR-RISK-01-17     NEW-RISK-FWMONEY-01 -> TC-FR-RISK-01-18   NEW-RISK-SYNC-01 -> TC-FR-RISK-01-19
  NEW-RISK-SCOPE-01 -> TC-FR-RISK-01-20     NEW-RISK-FARM-01 -> TC-FR-RISK-01-21      NEW-RISK-FARM-02 -> TC-FR-RISK-01-22
  NEW-RISK-FARM-03 -> TC-FR-RISK-01-23      NEW-RISK-ALERT-01 -> TC-FR-RISK-04-12     NEW-RISK-FARM-04 -> TC-FR-RISK-04-13
  NEW-DB-29-01 -> TC-DB-12                  NEW-DATASRC-LOCK-01 -> TC-FR-DATASRC-01-11
  NEW-DATASRC-ID-01 -> TC-FR-DATASRC-01-12  NEW-DATASRC-SEL-01 -> TC-FR-DATASRC-01-13
"""
# ruff: noqa: F811  (the module-scoped fixtures ``w4`` / ``_open_periods`` are imported from test_w4_gate, like the world fixtures of the W2/W3 gates)
from __future__ import annotations

import re
import uuid

import pytest
from test_w2_gate import API, money_keys
from test_w3_gate import key
from test_w4_gate import FARM_DAY, _closed, _open_periods, w4  # noqa: F401


def tc(*tc_ids: str):
    """``@tc("TC-FR-X-01-01-IT")``: the case id is a test parameter (part of the JUnit name) and a trace marker."""

    def deco(fn):
        frs = sorted({m.group(1) for t in tc_ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def _two_account_owner(w):
    """A user who is FARM_OWNER of farm A (the world's farm) AND of a second farm C."""
    from factories.memberships import add_membership
    from factories.users import create_user
    from test_w2_gate import _login

    farm_c = w.rf.insert("farm_business")["farm_business_id"]
    u = create_user(w.conn, role="FARM_OWNER")
    add_membership(w.conn, u, w.farm, "FARM_OWNER")
    add_membership(w.conn, u, farm_c, "FARM_OWNER")
    return u, farm_c, _login(w.client, u)


def _risk_body(w, **over):
    crop = w.rf.insert("crop_master")["crop_id"]
    return {"crop_id": str(crop), "observed_date": FARM_DAY, "market_price": 2100, "price_source": "수기 입력",
            "price_source_id": str(w.source()["source_id"]), "internal_cost_per_kg": 1800, "target_price": 2500,
            "risk_type": "PRICE_DROP", "risk_level": "MEDIUM", **over}


# ============================================================================================ FR-RISK (WO-411)


@tc("TC-FR-RISK-01-17-IT")
def test_market_risk_writes_in_a_closed_month_or_season_are_409_closed_period_before_any_other_check(tc, w4):
    w = w4
    cid = w.assigned_cycle()
    r = w.market(cid, date="2027-02-10")
    assert r.status_code == 201, r.text
    rid = r.json()["risk_id"]
    done = w.market(cid, date="2027-02-12").json()["risk_id"]
    assert w.ext("FO", "POST", f"/market-risks/{done}/cancel", json={"reason": "오입력"}).status_code == 200
    w.rf.insert("close_period", farm_business_id=w.farm, close_type="MONTHLY_CLOSE", period_year_month="2027-02", is_active=True)
    n = w.one("SELECT COUNT(*) FROM market_risk_log")
    _closed(w.market(cid, date="2027-02-11"), "create in a closed month")
    _closed(w.ext("FO", "PATCH", f"/market-risks/{rid}", json={"note": "x", "reason": "r"}), "patch")
    _closed(w.ext("FO", "POST", f"/market-risks/{rid}/cancel", json={"reason": "r"}), "cancel")
    # the close check comes before the state-transition check (ADR-0178 section 1): a record cancelled BEFORE the close and
    # cancelled again in the closed month answers CLOSED_PERIOD, not INVALID_STATE_TRANSITION
    _closed(w.ext("FO", "POST", f"/market-risks/{done}/cancel", json={"reason": "again"}), "second cancel in a closed month")
    assert w.one("SELECT COUNT(*) FROM market_risk_log") == n
    other = w.assigned_cycle()
    w.rf.insert("close_period", farm_business_id=w.farm, close_type="SEASON_CLOSE", crop_cycle_id=other, is_active=True)
    _closed(w.market(other, date="2027-04-10"), "create in a closed season")
    assert w.market(cid, date="2027-04-10").status_code == 201  # another cycle, another month: open


@tc("TC-FR-RISK-01-18-IT")
def test_a_field_worker_cannot_use_the_market_risk_api_and_no_response_carries_a_money_key(tc, w4):
    w = w4
    cid = w.assigned_cycle()
    rid = w.market(cid).json()["risk_id"]
    n = w.one("SELECT COUNT(*) FROM market_risk_log")
    calls = [("GET", "/market-risks", None), ("GET", f"/market-risks/{rid}", None), ("GET", f"/crop-cycles/{cid}/unit-cost", None),
             ("POST", "/market-risks", _risk_body(w, crop_cycle_id=cid)),
             ("PATCH", f"/market-risks/{rid}", {"market_price": 1, "reason": "r"}),
             ("POST", f"/market-risks/{rid}/cancel", {"reason": "r"})]
    for method, path, body in calls:
        resp = w.ext("FW", method, path, **({"json": body} if body is not None else {}))
        assert resp.status_code == 403 and resp.json()["error_code"] == "PERMISSION_DENIED", (method, path, resp.status_code)
        assert money_keys(resp.json()) == [], (path, resp.text)
    assert w.one("SELECT COUNT(*) FROM market_risk_log") == n


@tc("TC-FR-RISK-01-19-IT")
def test_market_risk_is_online_only_no_sync_route_and_a_work_log_sync_creates_no_risk_row(tc, w4):
    w = w4
    cid = w.assigned_cycle()
    n = w.one("SELECT COUNT(*) FROM market_risk_log")
    for path in ("/market-risks/sync", "/market-risks/batch"):
        r = w.ext("FO", "POST", path, json={"items": [_risk_body(w)]})
        assert 400 <= r.status_code < 500, (path, r.status_code)
    item = {"client_temp_id": "mr1", "crop_cycle_id": cid, "work_code_id": str(w.work_code), "log_date": FARM_DAY,
            "market_risk": _risk_body(w)}
    r = w.ext("FW", "POST", "/work-logs/sync", json={"items": [item]})
    assert r.status_code < 500
    assert w.one("SELECT COUNT(*) FROM market_risk_log") == n


@tc("TC-FR-RISK-01-20-IT")
def test_market_risk_scope_other_account_403_unknown_id_403_malformed_id_404(tc, w4):
    w = w4
    cid = w.assigned_cycle()
    rid = w.market(cid).json()["risk_id"]
    foreign = w.client.get(API + f"/market-risks/{rid}", headers=w.h["FOB"], params={"farm_business_id": str(w.farm_b)})
    assert foreign.status_code == 403, foreign.text
    cross = w.client.get(API + f"/market-risks/{rid}", headers=w.h["FOB"], params=w.farm_q)
    assert cross.status_code == 403, cross.text
    assert w.ext("FO", "GET", f"/market-risks/{uuid.uuid4()}").status_code == 403  # unknown id: no existence oracle
    assert w.ext("FO", "GET", "/market-risks/not-a-uuid").status_code == 404
    assert w.client.get(API + f"/market-risks/{rid}", params=w.farm_q).status_code == 401


@tc("TC-FR-RISK-01-21-IT")
def test_a_record_without_a_cycle_is_stored_under_the_chosen_account_and_a_two_account_author_must_choose(tc, w4):
    w = w4
    _user, farm_c, h = _two_account_owner(w)
    body = _risk_body(w)
    # one account only: chosen automatically
    solo = w.ext("FOB", "POST", "/market-risks", params={"farm_business_id": str(w.farm_b)}, json=body)
    assert solo.status_code == 201, solo.text
    assert str(w.one("SELECT farm_business_id FROM market_risk_log WHERE risk_id=%s", (solo.json()["risk_id"],))) == str(w.farm_b)
    # two accounts, none named: 400 (never a silent choice)
    none = w.client.post(API + "/market-risks", headers=h, json=body)
    assert none.status_code == 400, none.text
    ok_a = w.client.post(API + "/market-risks", headers=h, params={"farm_business_id": str(w.farm)}, json=body)
    ok_c = w.client.post(API + "/market-risks", headers=h, params={"farm_business_id": str(farm_c)}, json=body)
    assert ok_a.status_code == ok_c.status_code == 201, (ok_a.text, ok_c.text)
    assert str(w.one("SELECT farm_business_id FROM market_risk_log WHERE risk_id=%s", (ok_a.json()["risk_id"],))) == str(w.farm)
    assert str(w.one("SELECT farm_business_id FROM market_risk_log WHERE risk_id=%s", (ok_c.json()["risk_id"],))) == str(farm_c)


@tc("TC-FR-RISK-01-22-IT")
def test_a_two_account_authors_record_is_invisible_in_his_other_account(tc, w4):
    w = w4
    _user, farm_c, h = _two_account_owner(w)
    rid = w.client.post(API + "/market-risks", headers=h, params={"farm_business_id": str(w.farm)},
                        json=_risk_body(w)).json()["risk_id"]
    lst_a = w.client.get(API + "/market-risks", headers=h, params={"farm_business_id": str(w.farm)})
    lst_c = w.client.get(API + "/market-risks", headers=h, params={"farm_business_id": str(farm_c)})
    assert rid in {x["risk_id"] for x in lst_a.json()["items"]}
    assert rid not in {x["risk_id"] for x in lst_c.json()["items"]}
    det_c = w.client.get(API + f"/market-risks/{rid}", headers=h, params={"farm_business_id": str(farm_c)})
    assert det_c.status_code == 403, det_c.text
    assert w.client.get(API + f"/market-risks/{rid}", headers=h, params={"farm_business_id": str(w.farm)}).status_code == 200


@tc("TC-FR-RISK-01-23-IT")
def test_the_named_account_must_be_the_cycles_account_and_an_unreachable_cycle_is_403(tc, w4):
    w = w4
    _user, farm_c, h = _two_account_owner(w)
    cid = w.assigned_cycle()  # a cycle of farm A
    mismatch = w.client.post(API + "/market-risks", headers=h, params={"farm_business_id": str(farm_c)},
                             json=_risk_body(w, crop_cycle_id=cid))
    assert mismatch.status_code == 400, mismatch.text
    assert "cycle_farm_mismatch" in mismatch.text
    foreign_cycle = w.cb["crop_cycle_id"]  # a cycle of farm B: the author is not a member there
    r = w.client.post(API + "/market-risks", headers=h, params={"farm_business_id": str(w.farm)},
                      json=_risk_body(w, crop_cycle_id=foreign_cycle))
    assert r.status_code == 403, r.text
    assert w.one("SELECT COUNT(*) FROM market_risk_log WHERE crop_cycle_id IN (%s)", (foreign_cycle,)) == 0


@tc("TC-FR-RISK-04-12-IT")
def test_only_a_raise_to_high_alerts_once_a_second_high_or_a_fall_alerts_nobody_and_cancel_keeps_the_alerts(tc, w4):
    w = w4
    cid = w.assigned_cycle()
    rid = w.market(cid, level="LOW").json()["risk_id"]

    def n():
        return w.one("SELECT COUNT(*) FROM notification_log WHERE related_entity_id::text=%s", (rid,))

    assert n() == 0
    assert w.ext("FO", "PATCH", f"/market-risks/{rid}", json={"risk_level": "HIGH", "reason": "상승"}).status_code == 200
    first = n()
    assert first >= 1
    r = w.ext("FO", "PATCH", f"/market-risks/{rid}", json={"risk_level": "HIGH", "reason": "같은 값"})
    assert r.status_code in (400, 409, 422) and n() == first
    assert w.ext("FO", "PATCH", f"/market-risks/{rid}", json={"risk_level": "MEDIUM", "reason": "하락"}).status_code == 200
    assert n() == first
    assert w.ext("FO", "POST", f"/market-risks/{rid}/cancel", json={"reason": "오입력"}).status_code == 200
    assert n() == first  # alerts already sent are kept


@tc("TC-FR-RISK-04-13-IT")
def test_alert_recipients_are_the_members_of_the_records_account_with_the_alert_roles_only(tc, w4):
    w = w4
    user, _farm_c, h = _two_account_owner(w)
    outsider_owner_c = w.rf.insert("farm_business")["farm_business_id"]  # an unrelated account with its own owner
    from factories.memberships import add_membership
    from factories.users import create_user

    stranger = create_user(w.conn, role="FARM_OWNER")
    add_membership(w.conn, stranger, outsider_owner_c, "FARM_OWNER")
    rid = w.client.post(API + "/market-risks", headers=h, params={"farm_business_id": str(w.farm)},
                        json=_risk_body(w, risk_level="HIGH")).json()["risk_id"]
    got = {x[0] for x in w.q("SELECT recipient_user_id::text FROM notification_log WHERE related_entity_id::text=%s", (rid,))}
    members = {x[0] for x in w.q(
        """SELECT DISTINCT r.user_id::text FROM user_farm_role r
             JOIN user_farm_business b ON b.user_id = r.user_id AND b.farm_business_id = r.farm_business_id
            WHERE r.farm_business_id = %s AND r.revoked_at IS NULL AND b.status = 'ACTIVE'
              AND r.role_code IN ('SALES_MANAGER', 'FARM_MANAGER', 'FARM_OWNER')""", (w.farm,))}  # independent of rules.ALERT_ROLES
    assert {str(u["app_user_id"]) for u in (w.u["FO"], w.u["FM"], w.u["SM"], user)} <= members
    assert got == members, (got, members)
    for who in ("FW", "FW2", "CO", "AM"):
        assert str(w.u[who]["app_user_id"]) not in got, who
    assert str(stranger["app_user_id"]) not in got
    assert w.one("SELECT COUNT(*) FROM notification_log WHERE related_entity_id::text=%s AND recipient_user_id::text=%s",
                 (rid, str(w.u["FO"]["app_user_id"]))) == 1  # one alert per recipient, not per role


# ============================================================================================ DDL 29 (WO-412)


@tc("TC-DB-12-IT")
def test_ddl_29_adds_the_columns_and_the_seed_and_its_guard_stops_an_ambiguous_backfill(tc):
    from app.db import migrate
    from app.db.conn import admin_connect, drop_schema

    files = migrate.ddl_files()
    nums = [migrate.file_number(p) for p in files]
    assert 29 in nums, nums
    before = [p for p in files if migrate.file_number(p) < 29]
    ddl29 = next(p for p in files if migrate.file_number(p) == 29)
    name = migrate.new_schema_name()
    try:
        migrate.create_schema(name)
        conn = admin_connect(name)
        conn.autocommit = True
        for p in before:
            migrate.apply_file(conn, name, p)
        from factories.db_rows import RowFactory
        from factories.memberships import add_membership
        from factories.users import create_user

        rf = RowFactory(conn, name)
        farm_a = rf.insert("farm_business")["farm_business_id"]
        farm_b = rf.insert("farm_business")["farm_business_id"]
        field = rf.insert("field", farm_business_id=farm_a)
        cyc = rf.insert("crop_cycle", farm_business_id=farm_a, field_id=field["field_id"])
        solo, dual = create_user(conn, role="FARM_OWNER"), create_user(conn, role="FARM_OWNER")
        add_membership(conn, solo, farm_a, "FARM_OWNER")
        add_membership(conn, dual, farm_a, "FARM_OWNER")
        add_membership(conn, dual, farm_b, "FARM_OWNER")
        with_cycle = rf.insert("market_risk_log", crop_cycle_id=cyc["crop_cycle_id"], created_by=dual["app_user_id"])
        solo_row = rf.insert("market_risk_log", created_by=solo["app_user_id"])
        ambiguous = rf.insert("market_risk_log", created_by=dual["app_user_id"])
        cur = conn.cursor()
        # 1) the guard: a row that cannot be placed stops the migration and leaves no half-applied state
        with pytest.raises(Exception) as exc:
            migrate.apply_file(conn, name, ddl29)
        assert "market_risk_log" in str(exc.value) or "DDL 29" in str(exc.value), str(exc.value)[:200]
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name='market_risk_log' "
                    "AND column_name='farm_business_id'", (name,))
        assert cur.fetchall() == [], "a failed DDL 29 must not leave the new column behind"
        # 2) map the ambiguous row by hand (delete it), re-run: backfill places the other two rows
        cur.execute("DELETE FROM market_risk_log WHERE risk_id=%s", (ambiguous["risk_id"],))
        migrate.apply_file(conn, name, ddl29)
        cur.execute("SELECT risk_id, farm_business_id FROM market_risk_log")
        placed = {str(a): str(b) for a, b in cur.fetchall()}
        assert placed == {str(with_cycle["risk_id"]): str(farm_a), str(solo_row["risk_id"]): str(farm_a)}, placed
        cur.execute("SELECT is_nullable FROM information_schema.columns WHERE table_schema=%s AND table_name='market_risk_log' "
                    "AND column_name='farm_business_id'", (name,))
        assert cur.fetchone()[0] == "NO"
        # 3) the other ADR-0181 / ADR-0178 section 5 items
        for table, column in (("payment_log", "updated_at"), ("payment_log", "updated_by"), ("sales_log", "sales_channel_name"),
                              ("cost_log", "equipment_code_id"), ("evidence_photo", "description")):
            cur.execute("SELECT 1 FROM information_schema.columns WHERE table_schema=%s AND table_name=%s AND column_name=%s",
                        (name, table, column))
            assert cur.fetchone(), (table, column)
        cur.execute("SELECT count(*) FROM code_detail WHERE detail_code='LAND_RENT_COST'")
        assert cur.fetchone()[0] == 1
        cur.close()
        conn.close()
    finally:
        drop_schema(name)


# ============================================================================================ FR-DATASRC (WO-410)


def _source_body(**over) -> dict:
    return {"source_org": "기상청", "source_name": "기상자료 " + uuid.uuid4().hex[:6], "source_url": "https://data.kma.go.kr/x",
            "license_type": "PUBLIC_OPEN", "usage_scope": "내부 참고", "checked_at": FARM_DAY, "restriction_note": "출처 표기 필수",
            **over}


@tc("TC-FR-DATASRC-01-11-IT")
def test_a_stale_expected_updated_at_on_a_source_patch_is_409_and_changes_nothing(tc, w4):
    w = w4
    created = w.ext("FO", "POST", "/data-sources", params={}, json=_source_body())
    assert created.status_code == 201, created.text
    sid = created.json()["source_id"]
    cur = w.ext("FO", "GET", f"/data-sources/{sid}", params={}).json()
    ok = w.ext("FO", "PATCH", f"/data-sources/{sid}", params={}, json={
        "usage_scope": "내부 참고·교육", "reason": "범위 확인", "expected_updated_at": cur["updated_at"]})
    assert ok.status_code == 200, ok.text
    stale = w.ext("FO", "PATCH", f"/data-sources/{sid}", params={}, json={
        "usage_scope": "다른 값", "reason": "낡은 화면", "expected_updated_at": cur["updated_at"]})
    assert stale.status_code == 409, stale.text
    assert w.ext("FO", "GET", f"/data-sources/{sid}", params={}).json()["usage_scope"] == "내부 참고·교육"


@tc("TC-FR-DATASRC-01-12-IT")
def test_an_unknown_or_malformed_source_id_is_404_on_get_and_patch(tc, w4):
    w = w4
    for sid in (str(uuid.uuid4()), "not-a-uuid"):
        g = w.ext("FO", "GET", f"/data-sources/{sid}", params={})
        p = w.ext("FO", "PATCH", f"/data-sources/{sid}", params={}, json={"usage_scope": "x", "reason": "r"})
        assert (g.status_code, p.status_code) == (404, 404), (sid, g.status_code, p.status_code)


@tc("TC-FR-DATASRC-01-13-IT")
def test_only_a_prohibited_source_cannot_be_chosen_for_a_new_record_and_an_unknown_one_is_404(tc, w4, db_engine):
    from app.core.errors import AppError
    from app.modules.data_source_ext import assert_selectable

    w = w4
    with db_engine.connect() as conn:
        for status in ("APPROVED", "PENDING_REVIEW", "RESTRICTED_USE"):
            assert_selectable(conn, w.source(status)["source_id"])  # no exception
        with pytest.raises(AppError) as exc:
            assert_selectable(conn, w.source("PROHIBITED")["source_id"])
        assert exc.value.status_code == 400 and exc.value.field_errors[0].field == "price_source_id"
        for bad in (uuid.uuid4(), "not-a-uuid"):
            with pytest.raises(AppError) as nf:
                assert_selectable(conn, bad)
            assert nf.value.status_code == 404
    # through the API: a market risk on a PROHIBITED source is refused and stores nothing
    n = w.one("SELECT COUNT(*) FROM market_risk_log")
    r = w.ext("FO", "POST", "/market-risks", json=_risk_body(w, price_source_id=str(w.source("PROHIBITED")["source_id"])))
    assert r.status_code == 400, r.text
    assert w.one("SELECT COUNT(*) FROM market_risk_log") == n
    assert key()  # (keeps the helper import used)
