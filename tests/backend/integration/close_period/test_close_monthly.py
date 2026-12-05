"""POST /farm-businesses/{id}/close-monthly (FR-AUTH-20; ADR-0043, ADR-0069, ADR-0073, ADR-0102, ADR-0158 money rules).

Money/approval endpoint of API spec 0.5.3: IdempotentRoute + prep-account block. Five idempotency kinds are covered
(same key replay, same key + other body, no key, new key after a lost response, prep account). Closing is farm level:
one MONTHLY_CLOSE row per farm and month; a month that is closed again is 409 CLOSED_PERIOD.

@trace FR-AUTH-20
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from close_fixtures import MONTH, OTHER_ROLES
from confirm_tcmark import field_errors, tc

MONEY_KEYS = {"amount", "unit_price_amount", "paid_amount", "net_profit_amount", "profit_rate_pct", "sales_amount"}


def _rows(periods, ym=MONTH):
    return periods("MONTHLY_CLOSE", ym)


@tc("TC-FR-AUTH-20-01-IT")
def test_owner_closes_a_month_and_the_row_and_audit_are_written(tc, close_month, periods, audits, world):
    r = close_month(MONTH)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["close_type"] == "MONTHLY_CLOSE" and body["period_year_month"] == MONTH
    assert body["crop_cycle_id"] is None and body["is_active"] is True
    assert body["farm_business_id"] == str(world["fid"]) and body["closed_at"]
    rows = _rows(periods)
    assert len(rows) == 1 and rows[0]["crop_cycle_id"] is None and rows[0]["is_active"] is True
    assert str(rows[0]["closed_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    a = audits(rows[0]["close_period_id"], "CLOSE")
    assert len(a) == 1 and a[0]["before_value"] is None and a[0]["after_value"]["period_year_month"] == MONTH
    assert a[0]["actor_role"] == "FARM_OWNER"


@tc("TC-FR-AUTH-20-01-IT")
def test_farm_query_of_the_same_account_is_accepted(tc, close_month, world):
    r = close_month(MONTH, query={"farm_business_id": str(world["fid"])})
    assert r.status_code == 201, r.text


@tc("TC-FR-AUTH-20-02-IT")
def test_missing_or_malformed_month_is_400_and_nothing_is_stored(tc, close_month, periods):
    bad_values = ["2027-13", "2027-00", "27-03", "2027-3", "2027/03", "202703", "1999-12", "2101-01", "", " ",
                  "2027-03-01", "abc", 2027, 202703, None, True, ["2027-03"], {"a": 1}]
    for v in bad_values:
        r = close_month(body={"period_year_month": v})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (v, r.text)
        assert "period_year_month" in field_errors(r), (v, r.text)
    for body in ({}, {"month": MONTH}, {"period_year_month": MONTH, "closed_by": "x"}, {"period_year_month": MONTH,
                                                                                         "is_active": False}):
        r = close_month(body=body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (body, r.text)
    assert close_month(body=None).status_code == 400
    assert periods() == []


@tc("TC-FR-AUTH-20-03-IT")
def test_a_month_that_is_closed_again_is_409_closed_period_with_reopen_guidance(tc, close_month, periods):
    assert close_month(MONTH).status_code == 201
    r = close_month(MONTH)
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert "재오픈" in r.json()["message"]
    assert len(_rows(periods)) == 1


@tc("TC-FR-AUTH-20-04-IT")
def test_same_key_replays_the_first_response_and_closes_once(tc, close_month, periods, audits):
    first = close_month(MONTH, key="cm-same-1")
    second = close_month(MONTH, key="cm-same-1")
    assert first.status_code == 201 and second.status_code == 201
    assert second.json() == first.json()
    rows = _rows(periods)
    assert len(rows) == 1 and len(audits(rows[0]["close_period_id"], "CLOSE")) == 1


@tc("TC-FR-AUTH-20-04-IT")
def test_same_key_with_another_month_is_409_idempotency_conflict(tc, close_month, periods):
    assert close_month(MONTH, key="cm-diff-1").status_code == 201
    r = close_month("2027-04", key="cm-diff-1")
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    assert len(periods("MONTHLY_CLOSE")) == 1


@tc("TC-FR-AUTH-20-04-IT")
def test_without_a_key_it_is_400_and_stores_nothing(tc, close_month, periods):
    r = close_month(MONTH, key=None)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert "Idempotency-Key" in field_errors(r)
    assert periods() == []


@tc("TC-FR-AUTH-20-04-IT")
def test_a_rejected_request_is_not_stored_so_the_same_key_can_be_fixed_and_resent(tc, close_month, periods):
    assert close_month(body={"period_year_month": "2027-13"}, key="cm-fix-1").status_code == 400
    r = close_month(MONTH, key="cm-fix-1")
    assert r.status_code == 201, r.text
    assert len(_rows(periods)) == 1


@tc("TC-FR-AUTH-20-04-IT", "TC-FR-AUTH-20-10-IT")
def test_a_new_key_after_a_lost_response_does_not_close_twice(tc, close_month, periods, audits):
    assert close_month(MONTH, key="cm-lost-1").status_code == 201
    r = close_month(MONTH, key="cm-lost-2")
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    rows = _rows(periods)
    assert len(rows) == 1 and len(audits(rows[0]["close_period_id"], "CLOSE")) == 1


@tc("TC-FR-AUTH-20-04-IT", "TC-FR-AUTH-20-10-IT")
def test_concurrent_new_keys_close_the_month_exactly_once(tc, close_month, periods, audits):
    with ThreadPoolExecutor(max_workers=4) as pool:
        out = list(pool.map(lambda i: close_month(MONTH, key=f"cm-race-{i}"), range(4)))
    codes = sorted(r.status_code for r in out)
    assert codes == [201, 409, 409, 409], [r.text for r in out]
    assert all(r.json()["error_code"] == "CLOSED_PERIOD" for r in out if r.status_code == 409)
    rows = _rows(periods)
    assert len(rows) == 1 and len(audits(rows[0]["close_period_id"], "CLOSE")) == 1


@tc("TC-FR-AUTH-20-05-IT", "TC-FR-AUTH-20-09-IT")
def test_only_the_owner_may_close_a_month(tc, close_month, periods):
    for role in OTHER_ROLES:
        r = close_month(MONTH, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
        assert not MONEY_KEYS & set(r.json())
    assert periods() == []


@tc("TC-FR-AUTH-20-05-IT")
def test_other_accounts_unknown_farm_and_no_token_are_refused(tc, close_month, periods, world, client):
    assert close_month(MONTH, headers=world["h_b"]).status_code == 403  # owner of farm B on farm A
    assert close_month(MONTH, headers=world["h_lonely"]).status_code == 403
    assert close_month(MONTH, farm="00000000-0000-0000-0000-000000000000").status_code == 403
    assert close_month(MONTH, farm="not-a-uuid").status_code in (400, 404)
    assert close_month(MONTH, query={"farm_business_id": str(world["fid_b"])}).status_code == 403
    r = client.post(f"/api/v1/farm-businesses/{world['fid']}/close-monthly", json={"period_year_month": MONTH},
                    headers={"Idempotency-Key": "x1"})
    assert r.status_code == 401
    assert periods() == []


@tc("TC-FR-AUTH-20-05-IT", "TC-FR-AUTH-06-07-IT")
def test_a_prep_account_cannot_close_a_month(tc, close_month, world, rows):
    r = close_month(MONTH, headers=world["h_prep"], farm=world["prep_farm"]["farm_business_id"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert rows("SELECT 1 FROM close_period WHERE farm_business_id = %s", (world["prep_farm"]["farm_business_id"],)) == []


@tc("TC-FR-AUTH-20-09-IT")
def test_field_worker_is_403_and_a_replayed_key_leaves_one_close_period(tc, close_month, periods):
    assert close_month(MONTH, role="FIELD_WORKER").status_code == 403
    a, b = close_month(MONTH, key="cm-fw-1"), close_month(MONTH, key="cm-fw-1")
    assert a.status_code == b.status_code == 201 and a.json() == b.json()
    assert len(_rows(periods)) == 1


@tc("TC-FR-AUTH-20-10-IT")
def test_closing_the_same_month_with_two_different_keys_is_409(tc, close_month):
    assert close_month(MONTH, key="cm-two-1").status_code == 201
    r = close_month(MONTH, key="cm-two-2")
    assert r.status_code == 409


@tc("TC-FR-AUTH-20-01-IT")
def test_closing_is_farm_level_and_leaves_other_farms_and_months_open(tc, close_month, periods, rows, world):
    assert close_month(MONTH).status_code == 201
    assert close_month("2027-04").status_code == 201  # next month is fine (previous month closed)
    assert rows("SELECT 1 FROM close_period WHERE farm_business_id = %s", (world["fid_b"],)) == []
    r = close_month(MONTH, headers=world["h_b"], farm=world["fid_b"])
    assert r.status_code == 201, r.text  # farm B closes the same month on its own
    assert len(periods("MONTHLY_CLOSE")) == 2


# ---- AF-20: the previous month must be closed first (API spec 0.0.x G, ADR-0043) -----------------------------------

@tc("TC-FR-AUTH-20-01-IT")
def test_skipping_a_month_after_an_earlier_closing_is_409(tc, close_month, periods):
    assert close_month("2027-01").status_code == 201
    r = close_month("2027-03")  # 2027-02 is not closed
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert "2027-02" in r.json()["message"]
    assert periods("MONTHLY_CLOSE", "2027-03") == []
    assert close_month("2027-02").status_code == 201
    assert close_month("2027-03").status_code == 201


@tc("TC-FR-AUTH-20-01-IT")
def test_the_first_closing_of_a_farm_and_an_earlier_back_fill_are_allowed(tc, close_month):
    assert close_month("2027-06").status_code == 201  # nothing closed before: any month may be first
    assert close_month("2027-05").status_code == 201  # earlier month, no row before it


@tc("TC-FR-AUTH-20-01-IT")
def test_a_reopened_previous_month_must_be_closed_again_first(
    tc, close_month, closed_month, req_reopen, reopen, periods
):
    closed_month("2027-01")
    p2 = closed_month("2027-02")
    assert req_reopen(p2["close_period_id"]).status_code == 201
    assert reopen(p2["close_period_id"]).status_code == 200
    r = close_month("2027-03")  # 2027-02 is open again and an earlier month was closed
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert close_month("2027-02").status_code == 201  # a reopened month can be closed again (a new row)
    assert len(periods("MONTHLY_CLOSE", "2027-02")) == 2
    assert close_month("2027-03").status_code == 201
