"""GET /quality-tests, GET /quality-tests/{id} and GET /crop-cycles/{id}/quality-rates (FR-QUAL-01, FR-QUAL-03;
ADR-0055: KPI source is ``harvest_log`` with the RAW quantity as denominator; the test's own rates are reference values).

@trace FR-QUAL-01, FR-QUAL-03
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from qual_tcmark import API, QUALITY_TESTS, tc

VIEWERS = ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "CONSULTANT"]
NON_VIEWERS = ["FIELD_WORKER", "ACCOUNT_MANAGER", "SYS_ADMIN"]


@pytest.fixture()
def get_q(client, world):
    def _g(path="", params=None, role="FARM_OWNER", headers=None):
        return client.get(f"{QUALITY_TESTS}{path}", params=params,
                          headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture()
def rates(client, world):
    def _r(cycle_id, role="FARM_OWNER", headers=None):
        return client.get(f"{API}/crop-cycles/{cycle_id}/quality-rates",
                          headers=headers if headers is not None else world["h"][role])

    return _r


# ---- list / detail -------------------------------------------------------------------------------------------------

# @trace FR-QUAL-01
@pytest.mark.parametrize("role", VIEWERS)
def test_list_and_detail_by_cycle_and_by_harvest(role, get_q, scene, make_test, mk_harvest):
    c, h = scene()
    h2 = mk_harvest(c, date="2027-05-12")
    a, b = make_test(c, h), make_test(c, h2, test_date="2027-05-12")
    r = get_q(params={"crop_cycle_id": c["crop_cycle_id"]}, role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert {i["quality_test_id"] for i in j["items"]} == {a["quality_test_id"], b["quality_test_id"]}
    assert j["total"] == 2 and j["limit"] == 100 and j["offset"] == 0
    by_h = get_q(params={"harvest_log_id": str(h2["harvest_log_id"]), "crop_cycle_id": c["crop_cycle_id"]}, role=role)
    assert [i["quality_test_id"] for i in by_h.json()["items"]] == [b["quality_test_id"]]
    one = get_q(f"/{a['quality_test_id']}", role=role)
    assert one.status_code == 200 and one.json()["quality_test_id"] == a["quality_test_id"]
    assert one.json()["moisture_percent"] == 20.5


# @trace FR-QUAL-01
def test_list_hides_cancelled_unless_asked_but_detail_shows_it(client, world, get_q, scene, make_test):
    c, h = scene()
    a, b = make_test(c, h), make_test(c, h, test_date="2027-05-11")
    r = client.post(f"{QUALITY_TESTS}/{b['quality_test_id']}/cancel", json={"reason": "x"}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200
    live = get_q(params={"crop_cycle_id": c["crop_cycle_id"]}).json()
    assert [i["quality_test_id"] for i in live["items"]] == [a["quality_test_id"]] and live["total"] == 1
    allr = get_q(params={"crop_cycle_id": c["crop_cycle_id"], "include_cancelled": "true"}).json()
    assert allr["total"] == 2
    assert get_q(f"/{b['quality_test_id']}").json()["cancelled_at"] is not None


# @trace FR-QUAL-01
@pytest.mark.parametrize("role", NON_VIEWERS)
def test_list_and_detail_denied_roles_are_403(role, get_q, scene, make_test):
    c, h = scene()
    q = make_test(c, h)
    assert get_q(params={"crop_cycle_id": c["crop_cycle_id"]}, role=role).status_code == 403
    assert get_q(f"/{q['quality_test_id']}", role=role).status_code == 403


# @trace FR-QUAL-01
def test_list_and_detail_other_farm_unknown_and_malformed(get_q, world, scene, make_test):
    c, h = scene()
    q = make_test(c, h)
    for hd in (world["h_b"], world["h_lonely"]):
        assert get_q(params={"crop_cycle_id": c["crop_cycle_id"]}, headers=hd).status_code == 403
        assert get_q(f"/{q['quality_test_id']}", headers=hd).status_code == 403
    assert get_q("/00000000-0000-0000-0000-000000000000").status_code == 403
    assert get_q("/not-a-uuid").status_code == 404
    # a farm named in the query must be the cycle's farm
    assert get_q(params={"crop_cycle_id": c["crop_cycle_id"], "farm_business_id": str(world["fid_b"])}).status_code == 403


# @trace FR-QUAL-01
def test_list_without_cycle_needs_a_farm_and_checks_query_values(get_q, world, scene, make_test):
    c, h = scene()
    make_test(c, h)
    assert get_q().status_code == 400
    r = get_q(params={"farm_business_id": str(world["fid"])})
    assert r.status_code == 200 and r.json()["total"] >= 1
    assert get_q(params={"crop_cycle_id": "bad"}).status_code == 400
    assert get_q(params={"crop_cycle_id": c["crop_cycle_id"], "harvest_log_id": "bad"}).status_code == 400
    assert get_q(params={"crop_cycle_id": c["crop_cycle_id"], "limit": 501}).status_code in (400, 422)
    assert get_q(params={"crop_cycle_id": c["crop_cycle_id"], "limit": 1}).json()["limit"] == 1


# ---- quality-rates (IT) --------------------------------------------------------------------------------------------

# @trace FR-QUAL-03
@tc("TC-FR-QUAL-03-01-IT", "TC-FR-QUAL-03-07-IT")
@pytest.mark.parametrize("role", VIEWERS)
def test_quality_rates_use_harvest_log_raw_denominator(tc, role, rates, mk_cycle, mk_harvest, make_test):
    c = mk_cycle()
    h1 = mk_harvest(c, raw=5000, marketable=3800, non_marketable=200)
    mk_harvest(c, raw=1000, marketable=500, non_marketable=100, date="2027-05-12")
    # the test's own (sample) rates must never become the KPI
    make_test(c, h1, marketable_rate=99.0, defect_rate=0.5)
    r = rates(c["crop_cycle_id"], role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["crop_cycle_id"] == c["crop_cycle_id"]
    assert j["raw_harvest_qty_total"] == 6000 and j["marketable_qty_total"] == 4300
    assert j["non_marketable_qty_total"] == 300 and j["harvest_count"] == 2
    assert j["marketable_rate_pct"] == 71.7 and j["defect_rate_pct"] == 5.0  # 4300/6000, 300/6000 (1 decimal half up)
    assert j["null_reason"] is None
    s = j["sample_rates"]
    assert s["test_count"] == 1 and s["marketable_rate_avg"] == 99.0 and s["defect_rate_avg"] == 0.5
    assert s["whole_grain_rate_avg"] == 85.5 and s["is_reference_only"] is True


# @trace FR-QUAL-03
@tc("TC-FR-QUAL-03-07-IT")
def test_quality_rates_cancelled_harvest_and_cancelled_test_are_excluded(
    tc, client, world, rates, mk_cycle, mk_harvest, make_test
):
    c = mk_cycle()
    h = mk_harvest(c, raw=1000, marketable=800, non_marketable=100)
    mk_harvest(c, raw=9000, marketable=1, non_marketable=1, cancelled=True)
    q = make_test(c, h, marketable_rate=70)
    j = rates(c["crop_cycle_id"]).json()
    assert j["raw_harvest_qty_total"] == 1000 and j["harvest_count"] == 1
    assert j["marketable_rate_pct"] == 80.0 and j["defect_rate_pct"] == 10.0
    assert j["sample_rates"]["test_count"] == 1
    client.post(f"{QUALITY_TESTS}/{q['quality_test_id']}/cancel", json={"reason": "x"}, headers=world["h"]["FARM_OWNER"])
    j2 = rates(c["crop_cycle_id"]).json()
    assert j2["sample_rates"]["test_count"] == 0 and j2["sample_rates"]["marketable_rate_avg"] is None
    assert j2["marketable_rate_pct"] == 80.0  # the KPI never depended on the tests


# @trace FR-QUAL-03
@tc("TC-FR-QUAL-03-07-IT")
def test_quality_rates_without_harvest_are_null_with_reason(tc, rates, mk_cycle, mk_harvest):
    c = mk_cycle()
    j = rates(c["crop_cycle_id"]).json()
    assert j["marketable_rate_pct"] is None and j["defect_rate_pct"] is None
    assert j["null_reason"] == "NO_HARVEST" and j["raw_harvest_qty_total"] == 0 and j["harvest_count"] == 0
    c2 = mk_cycle()
    mk_harvest(c2, raw=1000, marketable=500, non_marketable=50, cancelled=True)  # only a cancelled harvest
    assert rates(c2["crop_cycle_id"]).json()["null_reason"] == "NO_HARVEST"


# @trace FR-QUAL-03
def test_quality_rates_report_harvests_without_classified_quantity(rates, mk_cycle, mk_harvest):
    c = mk_cycle()
    mk_harvest(c, raw=1000, marketable=600, non_marketable=None)
    mk_harvest(c, raw=1000, marketable=None, non_marketable=None, date="2027-05-12")
    j = rates(c["crop_cycle_id"]).json()
    assert j["raw_harvest_qty_total"] == 2000 and j["marketable_rate_pct"] == 30.0 and j["defect_rate_pct"] == 0.0
    assert j["marketable_missing_count"] == 1 and j["non_marketable_missing_count"] == 2


# @trace FR-QUAL-03
@tc("TC-FR-QUAL-03-02-IT")
@pytest.mark.parametrize("role", NON_VIEWERS)
def test_quality_rates_roles_without_view_are_403(tc, role, rates, mk_cycle):
    c = mk_cycle()
    r = rates(c["crop_cycle_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text


# @trace FR-QUAL-03
@tc("TC-FR-QUAL-03-02-IT")
def test_quality_rates_other_farm_unknown_cycle_and_malformed(tc, rates, world, mk_cycle):
    c = mk_cycle()
    for hd in (world["h_b"], world["h_lonely"]):
        assert rates(c["crop_cycle_id"], headers=hd).status_code == 403
    assert rates("2027-NOPE-RICE-X-Y-0001").status_code == 403
    assert rates("not-a-cycle").status_code == 404


# @trace FR-QUAL-03
def test_quality_rates_requires_a_token(client, mk_cycle):
    c = mk_cycle()
    assert client.get(f"{API}/crop-cycles/{c['crop_cycle_id']}/quality-rates").status_code == 401


# ---- public functions ----------------------------------------------------------------------------------------------

# @trace FR-QUAL-03
def test_public_service_functions(engine, mk_cycle, mk_harvest, make_test):
    from app.modules import quality

    assert set(quality.__all__) >= {"quality_summary_of_cycle", "get_quality_test", "quality_rates_of_cycle"}
    c = mk_cycle()
    h = mk_harvest(c, raw=2000, marketable=1500, non_marketable=100)
    q = make_test(c, h, moisture_percent=14.5)
    with engine.connect() as conn:
        got = quality.get_quality_test(conn, q["quality_test_id"])
        assert got["quality_test_id"] == q["quality_test_id"] and got["moisture_percent"] == 14.5
        kpi = quality.quality_rates_of_cycle(conn, c["crop_cycle_id"])
        assert kpi["marketable_rate_pct"] == 75.0 and kpi["defect_rate_pct"] == 5.0
        s = quality.quality_summary_of_cycle(conn, c["crop_cycle_id"])
        assert s["test_count"] == 1 and s["latest"]["quality_test_id"] == q["quality_test_id"]
        assert s["latest"]["moisture_percent"] == 14.5 and s["latest"]["test_date"] == "2027-05-10"
        empty = quality.quality_summary_of_cycle(conn, mk_cycle()["crop_cycle_id"])
        assert empty["test_count"] == 0 and empty["latest"] is None
    from app.core.errors import AppError

    with engine.connect() as conn:
        with pytest.raises(AppError) as e:
            quality.get_quality_test(conn, "00000000-0000-0000-0000-000000000000")
        assert e.value.error_code == "NOT_FOUND"
        with pytest.raises(AppError) as e2:
            quality.get_quality_test(conn, "not-a-uuid")
        assert e2.value.error_code == "NOT_FOUND"


# @trace FR-QUAL-03
def test_summary_latest_ignores_cancelled_tests(engine, client, world, mk_cycle, mk_harvest, make_test):
    from app.modules import quality

    c = mk_cycle()
    h = mk_harvest(c)
    first = make_test(c, h, test_date="2027-05-10")
    second = make_test(c, h, test_date="2027-05-20")
    client.post(f"{QUALITY_TESTS}/{second['quality_test_id']}/cancel", json={"reason": "x"},
                headers=world["h"]["FARM_OWNER"])
    with engine.connect() as conn:
        s = quality.quality_summary_of_cycle(conn, c["crop_cycle_id"])
    assert s["test_count"] == 1 and s["latest"]["quality_test_id"] == first["quality_test_id"]
    assert isinstance(Decimal(str(s["latest"]["moisture_percent"])), Decimal)
