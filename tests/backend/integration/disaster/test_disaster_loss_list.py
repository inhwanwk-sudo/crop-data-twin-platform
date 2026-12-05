"""Disaster loss of a crop cycle, the list/detail reads and the public service functions (WO-404; FR-DISASTER-01, 02:
ADR-0055, ADR-0056, ADR-0104 #6, ADR-0176 section 2).

The loss is shown as a loss FACTOR: it never reduces ``net_profit_amount`` (ADR-0055). The wiring of ``loss_factors`` into
the profit view is WO-407; here the public function and the endpoint are proved and the profit view is checked not to be
reduced by a disaster loss.
"""
from __future__ import annotations

from datetime import date

import pytest
from disaster_tcmark import ADMIN_ROLES, DENIED_ROLES, WRITE_ROLES, tc

API_CYCLES = "/api/v1/crop-cycles"


def _seed(mk_row, cycle):
    """TYPHOON 1000 + 500, FLOOD 200, one without an estimate, one cancelled (9999) -> total 1700, 4 live records."""
    mk_row(cycle, "TYPHOON", amount=1000)
    mk_row(cycle, "TYPHOON", amount=500, start=date(2027, 6, 1), end=date(2027, 6, 2))
    mk_row(cycle, "FLOOD", amount=200)
    mk_row(cycle, "DROUGHT", amount=None)
    mk_row(cycle, "HEAT", amount=9999, cancelled=True)


@tc("TC-FR-DISASTER-02-01-IT")
@pytest.mark.parametrize("role", ADMIN_ROLES)
def test_disaster_loss_totals_and_by_type(tc, get_loss, mk_row, scene, role, code):
    cycle = scene()
    _seed(mk_row, cycle)
    r = get_loss(cycle["crop_cycle_id"], role=role)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["crop_cycle_id"] == cycle["crop_cycle_id"] and body["is_estimate"] is True
    assert float(body["total_estimated_loss_amount"]) == 1700.0  # the cancelled row and the empty one are not summed
    assert body["record_count"] == 4 and body["unestimated_count"] == 1
    by = {t["disaster_code"]: t for t in body["by_disaster_type"]}
    assert set(by) == {"TYPHOON", "FLOOD", "DROUGHT"}  # the cancelled HEAT row is gone
    assert float(by["TYPHOON"]["estimated_loss_amount"]) == 1500.0 and by["TYPHOON"]["record_count"] == 2
    assert float(by["FLOOD"]["estimated_loss_amount"]) == 200.0 and float(by["DROUGHT"]["estimated_loss_amount"]) == 0
    assert by["TYPHOON"]["disaster_detail_id"] == code("TYPHOON") and by["TYPHOON"]["disaster_name"] == "태풍"
    assert sum(float(t["estimated_loss_amount"]) for t in body["by_disaster_type"]) == 1700.0


@tc("TC-FR-DISASTER-02-01-IT")
def test_disaster_loss_without_records_is_zero_and_still_an_estimate(tc, get_loss, scene):
    r = get_loss(scene()["crop_cycle_id"])
    assert r.status_code == 200
    assert float(r.json()["total_estimated_loss_amount"]) == 0 and r.json()["by_disaster_type"] == []
    assert r.json()["is_estimate"] is True and r.json()["record_count"] == 0


def test_field_worker_gets_no_amount_keys(get_loss, mk_row, scene):
    cycle = scene()
    _seed(mk_row, cycle)
    r = get_loss(cycle["crop_cycle_id"], role="FIELD_WORKER")
    assert r.status_code == 200
    text = r.text
    assert "estimated_loss_amount" not in text and "total_estimated_loss_amount" not in text  # the keys are gone
    assert r.json()["record_count"] == 4 and r.json()["is_estimate"] is True


@tc("TC-FR-DISASTER-02-03-IT")
@pytest.mark.parametrize("role", DENIED_ROLES)
def test_disaster_loss_denied_for_roles_without_the_view_permission(tc, get_loss, scene, role):
    cycle = scene()
    r = get_loss(cycle["crop_cycle_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


@tc("TC-FR-DISASTER-02-03-IT")
def test_disaster_loss_denied_outside_the_account_or_assignment(tc, get_loss, scene, world, mk_cycle, mk_row):
    cycle = scene()
    mk_row(cycle, amount=100)
    assert get_loss(cycle["crop_cycle_id"], headers=world["h_b"]).status_code == 403
    assert get_loss(cycle["crop_cycle_id"], headers=world["h_lonely"]).status_code == 403
    assert get_loss(cycle["crop_cycle_id"], headers=world["h_fw_b"]).status_code == 403
    assert get_loss(cycle["crop_cycle_id"], headers=world["h_fw2"]).status_code == 403  # not assigned
    unassigned = mk_cycle()
    assert get_loss(unassigned["crop_cycle_id"], role="FIELD_WORKER").status_code == 403
    assert get_loss(cycle["crop_cycle_id"], params={"farm_business_id": str(world["fid_b"])}).status_code == 403
    ghost = get_loss("2099-F99999-RICE-V99999-TRANSPLANT_GENERAL-0001")
    assert ghost.status_code == 403  # unknown looks like another account's cycle
    assert get_loss("not-a-cycle-id").status_code == 404


@tc("TC-FR-DISASTER-02-02-IT")
def test_profit_summary_still_answers_and_is_not_reduced_by_the_disaster_loss(
    tc, client, world, scene, mk_row, get_loss
):
    """FR-DISASTER-02 / ADR-0055: the loss is a loss FACTOR; ``net_profit_amount`` does not change when a disaster loss
    is recorded. (The ``loss_factors`` object itself is wired by WO-407; when it is already there it must agree.)"""
    cycle = scene()
    url = f"{API_CYCLES}/{cycle['crop_cycle_id']}/profit-summary"
    h = world["h"]["FARM_OWNER"]
    before = client.get(url, headers=h)
    assert before.status_code == 200, before.text
    for key in ("breakeven_qty_kg", "breakeven_price_per_kg", "target_gap", "net_profit_amount"):
        assert key in before.json(), key
    mk_row(cycle, "TYPHOON", amount=123456)
    after = client.get(url, headers=h)
    assert after.status_code == 200
    assert after.json()["net_profit_amount"] == before.json()["net_profit_amount"]
    assert float(get_loss(cycle["crop_cycle_id"]).json()["total_estimated_loss_amount"]) == 123456.0
    factors = after.json().get("loss_factors")  # W3 answers an empty list; WO-407 turns it into the object
    if isinstance(factors, dict):  # once wired: the same number, flagged as an estimate
        assert float(factors["disaster_estimated_loss_amount"]) == 123456.0 and factors["disaster_is_estimate"] is True


@tc("TC-FR-DISASTER-02-07-IT")
def test_loss_is_linked_as_a_loss_factor_through_the_public_function(tc, engine, scene, mk_row, rows):
    from app.modules.disaster import disaster_loss_of_cycle
    from sqlalchemy import text

    cycle = scene()
    _seed(mk_row, cycle)
    with engine.connect() as conn:
        out = disaster_loss_of_cycle(conn, cycle["crop_cycle_id"])
        n_audit = conn.execute(text("SELECT count(*) FROM audit_log")).scalar_one()
    assert float(out["total_estimated_loss_amount"]) == 1700.0 and out["is_estimate"] is True
    assert out["record_count"] == 4 and out["unestimated_count"] == 1
    assert {t["disaster_code"] for t in out["by_disaster_type"]} == {"TYPHOON", "FLOOD", "DROUGHT"}
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n_audit  # a read: nothing written
    empty = scene()
    with engine.connect() as conn:
        zero = disaster_loss_of_cycle(conn, empty["crop_cycle_id"])
    assert float(zero["total_estimated_loss_amount"]) == 0 and zero["is_estimate"] is True
    assert zero["by_disaster_type"] == [] and zero["record_count"] == 0


# ---- GET /disaster-logs, GET /disaster-logs/{id} ----------------------------------------------------------------------

@pytest.mark.parametrize("role", WRITE_ROLES)
def test_list_returns_the_cycle_logs_with_page_fields(get_d, mk_row, scene, role):
    cycle = scene()
    _seed(mk_row, cycle)
    r = get_d("", params={"crop_cycle_id": cycle["crop_cycle_id"]}, role=role)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 4 and len(body["items"]) == 4 and body["limit"] == 100 and body["offset"] == 0
    assert all(i["cancelled_at"] is None for i in body["items"])  # cancelled rows are not listed
    page = get_d("", params={"crop_cycle_id": cycle["crop_cycle_id"], "limit": 2, "offset": 3}, role=role).json()
    assert page["total"] == 4 and len(page["items"]) == 1
    assert get_d("", params={"crop_cycle_id": cycle["crop_cycle_id"], "limit": 501}, role=role).status_code == 400
    assert get_d("", params={"crop_cycle_id": cycle["crop_cycle_id"], "offset": -1}, role=role).status_code == 400


def test_list_filters(get_d, mk_row, scene, code):
    cycle = scene()
    c = {"crop_cycle_id": cycle["crop_cycle_id"]}
    mk_row(cycle, "TYPHOON", amount=1000, start=date(2027, 5, 10))  # in progress, with an estimate
    mk_row(cycle, "FLOOD", amount=None, start=date(2027, 6, 1), end=date(2027, 6, 5))  # ended, no estimate
    mk_row(cycle, "DROUGHT", amount=None, start=date(2027, 7, 1))  # in progress, no estimate

    def codes(**f) -> set[str]:
        r = get_d("", params={**c, **f})
        assert r.status_code == 200, r.text
        return {i["disaster_detail_code"] for i in r.json()["items"]}

    assert codes(ongoing="true") == {"TYPHOON", "DROUGHT"}
    assert codes(ongoing="false") == {"FLOOD"}
    assert codes(loss_missing="true") == {"FLOOD", "DROUGHT"}
    assert codes(loss_missing="true", ongoing="true") == {"DROUGHT"}
    assert codes(disaster_detail_id=code("TYPHOON")) == {"TYPHOON"}
    assert codes(date_from="2027-06-03", date_to="2027-06-30") == {"FLOOD", "TYPHOON"}  # TYPHOON is still going on
    assert codes(date_from="2027-06-10", date_to="2027-06-30") == {"TYPHOON"}
    assert codes(date_to="2027-05-31") == {"TYPHOON"}
    for bad in ({"ongoing": "maybe"}, {"date_from": "x"}, {"disaster_detail_id": "x"}, {"loss_missing": "2"}):
        r = get_d("", params={**c, **bad})
        assert r.status_code == 400 and r.json()["error_code"] in ("INVALID_QUERY", "VALIDATION_FAILED"), bad


def test_list_scope_rules(get_d, mk_row, scene, mk_cycle, world):
    cycle = scene()
    mk_row(cycle, amount=10)
    other = mk_cycle()  # field worker has no assignment here
    mk_row(other, amount=20)
    assert get_d("", params={"crop_cycle_id": cycle["crop_cycle_id"]}, headers=world["h_b"]).status_code == 403
    assert get_d("", params={"crop_cycle_id": other["crop_cycle_id"]}, role="FIELD_WORKER").status_code == 403
    assert get_d("", params={"crop_cycle_id": "bad"}).status_code == 400
    for role in DENIED_ROLES:
        assert get_d("", params={"crop_cycle_id": cycle["crop_cycle_id"]}, role=role).status_code == 403
    # without a cycle the farm is named; a field worker sees only the assigned cycles
    no_scope = get_d("")
    assert no_scope.status_code == 400
    farm = {"farm_business_id": str(world["fid"])}
    owner_all = get_d("", params=farm).json()
    assert {i["crop_cycle_id"] for i in owner_all["items"]} >= {cycle["crop_cycle_id"], other["crop_cycle_id"]}
    fw = get_d("", params=farm, role="FIELD_WORKER").json()
    ids = {i["crop_cycle_id"] for i in fw["items"]}
    assert cycle["crop_cycle_id"] in ids and other["crop_cycle_id"] not in ids


def test_field_worker_may_not_filter_by_the_money_field(get_d, mk_row, scene):
    cycle = scene()
    mk_row(cycle, amount=None)
    r = get_d("", params={"crop_cycle_id": cycle["crop_cycle_id"], "loss_missing": "true"}, role="FIELD_WORKER")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert get_d("", params={"crop_cycle_id": cycle["crop_cycle_id"], "loss_missing": "true"},
                 role="FARM_MANAGER").status_code == 200


def test_detail_shape(get_d, mk_row, scene, code):
    cycle = scene()
    row = mk_row(cycle, "TYPHOON", amount=500, symptom="LODGING")
    r = get_d(f"/{row['disaster_log_id']}", role="FARM_MANAGER")
    assert r.status_code == 200
    d = r.json()
    assert d["disaster_log_id"] == str(row["disaster_log_id"]) and d["disaster_detail_code"] == "TYPHOON"
    assert d["symptom_detail_code"] == "LODGING" and d["symptom_detail_name"] == "도복"
    assert float(d["estimated_loss_amount"]) == 500.0 and d["is_ongoing"] is True and d["evidence_photos"] == []
    assert d["is_estimate"] is True  # in progress: the figure is an estimate (ADR-0104 #6)
    fw = get_d(f"/{row['disaster_log_id']}", role="FIELD_WORKER").json()
    assert "estimated_loss_amount" not in fw and fw["disaster_detail_code"] == "TYPHOON"


def test_list_disaster_logs_public_function(engine, scene, mk_row):
    from app.modules.disaster import list_disaster_logs

    cycle = scene()
    _seed(mk_row, cycle)
    with engine.connect() as conn:
        live = list_disaster_logs(conn, cycle["crop_cycle_id"])
        every = list_disaster_logs(conn, cycle["crop_cycle_id"], include_cancelled=True)
    assert len(live) == 4 and len(every) == 5
    assert {x["disaster_detail_code"] for x in live} == {"TYPHOON", "FLOOD", "DROUGHT"}
    assert all("estimated_loss_amount" in x for x in live)  # money filtering is the caller's duty
