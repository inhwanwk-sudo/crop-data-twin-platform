"""Reads of growth observations: list, detail, stages, summary, public functions, offline (WO-401; FR-GROW-01..03:
ADR-0065, ADR-0078, ADR-0168; API spec Extended v1.10 section 1)."""
from __future__ import annotations

from datetime import date

import pytest
from growth_tcmark import NO_VIEW_ROLES, OBS, VIEW_ROLES, tc

# ---- list -----------------------------------------------------------------------------------------------------------

@tc("TC-FR-GROW-02-02-IT")
@pytest.mark.parametrize("role", VIEW_ROLES)
def test_list_is_a_date_ordered_time_series_with_photos(tc, mk_row, get_g, scene, role, add_photo, mk_obs):
    cycle = scene()
    mk_row(cycle, observed=date(2027, 6, 20), plant_height_cm=50)
    mk_row(cycle, observed=date(2027, 5, 10), plant_height_cm=20)
    obs = mk_obs(cycle, observed_date="2027-06-01")
    add_photo(obs["observation_id"])
    r = get_g("", {"crop_cycle_id": cycle["crop_cycle_id"]}, role=role)
    assert r.status_code == 200, r.text
    b = r.json()
    assert [i["observed_date"] for i in b["items"]] == ["2027-05-10", "2027-06-01", "2027-06-20"]
    assert b["total"] == 3 and b["limit"] == 100 and b["offset"] == 0
    mid = b["items"][1]
    assert mid["photo_count"] == 1 and mid["photos"][0]["upload_channel"] == "MOBILE" and "file_url" not in mid["photos"][0]


@pytest.mark.trace("FR-GROW-02")
def test_list_filters_from_to_and_paginates(mk_row, get_g, scene):
    cycle = scene()
    for d in (1, 5, 10, 15):
        mk_row(cycle, observed=date(2027, 6, d), plant_height_cm=d)
    cid = cycle["crop_cycle_id"]
    r = get_g("", {"crop_cycle_id": cid, "from": "2027-06-05", "to": "2027-06-10"}).json()
    assert [i["observed_date"] for i in r["items"]] == ["2027-06-05", "2027-06-10"] and r["total"] == 2
    page = get_g("", {"crop_cycle_id": cid, "limit": 2, "offset": 1}).json()
    assert [i["observed_date"] for i in page["items"]] == ["2027-06-05", "2027-06-10"] and page["total"] == 4
    for bad in ({"from": "x"}, {"to": "2027-02-30"}, {"from": "2027-07-01", "to": "2027-06-01"},
                {"crop_cycle_id": "nope"}):
        r = get_g("", {"crop_cycle_id": cid, **bad} if "crop_cycle_id" not in bad else bad)
        assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY", bad
    assert get_g("", {"crop_cycle_id": cid, "limit": 501}).status_code == 400 or \
        get_g("", {"crop_cycle_id": cid, "limit": 501}).status_code == 422


@pytest.mark.trace("FR-GROW-02")
def test_list_needs_a_farm_or_a_cycle_and_respects_scope(mk_row, get_g, scene, mk_cycle, world):
    cycle, hidden = scene(), mk_cycle()
    mk_row(cycle)
    mk_row(hidden)
    no_scope = get_g("")
    assert no_scope.status_code == 400 and no_scope.json()["error_code"] == "VALIDATION_FAILED"
    farm = {"farm_business_id": str(world["fid"])}
    assert get_g("", farm).json()["total"] >= 2
    fw = get_g("", farm, role="FIELD_WORKER").json()  # a worker sees only the assigned cycles
    assert {i["crop_cycle_id"] for i in fw["items"]} >= {cycle["crop_cycle_id"]}
    assert hidden["crop_cycle_id"] not in {i["crop_cycle_id"] for i in fw["items"]}
    assert get_g("", {"crop_cycle_id": hidden["crop_cycle_id"]}, role="FIELD_WORKER").status_code == 403
    for role in NO_VIEW_ROLES:
        assert get_g("", {"crop_cycle_id": cycle["crop_cycle_id"]}, role=role).status_code == 403
    for h in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert get_g("", {"crop_cycle_id": cycle["crop_cycle_id"]}, headers=h).status_code == 403
    assert get_g("", {"crop_cycle_id": cycle["crop_cycle_id"], "farm_business_id": str(world["fid_b"])}).status_code == 403


@pytest.mark.trace("FR-GROW-02")
def test_detail_has_stage_names_photos_and_scope(mk_obs, add_photo, get_g, scene, world):
    cycle = scene()
    oid = mk_obs(cycle)["observation_id"]
    add_photo(oid, channel="PC")
    d = get_g(f"/{oid}")
    assert d.status_code == 200
    b = d.json()
    assert b["growth_stage_name"] == "활착기" and [p["upload_channel"] for p in b["photos"]] == ["PC"]
    assert b["photos"][0]["description"] == "출수 상태" and b["photo_count"] == 1
    for role in NO_VIEW_ROLES:
        assert get_g(f"/{oid}", role=role).status_code == 403
    assert get_g(f"/{oid}", headers=world["h_b"]).status_code == 403
    assert get_g(f"/{oid}", headers=world["h_fw2"]).status_code == 403
    assert get_g("/not-a-uuid").status_code == 404
    assert get_g("/00000000-0000-4000-8000-000000000000").status_code == 403


# ---- stages ---------------------------------------------------------------------------------------------------------

@pytest.mark.trace("FR-GROW-04")
def test_growth_stages_list_with_required_item_meta(get_stages):
    from app.modules.growth import rules

    r = get_stages()
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    codes = [i["code"] for i in items]
    assert codes[:3] == ["RICE-STAGE-PLAN", "RICE-STAGE-SEED", "RICE-STAGE-FIELD"] and len(items) == 10
    by = {i["code"]: i for i in items}
    for code, req in rules.STAGE_REQUIRED.items():
        assert by[code]["required_fields"] == list(req)
    assert by["RICE-STAGE-ROOTING"]["required_fields"] == [] and by["RICE-STAGE-HEADING"]["name"] == "출수기"
    assert all(i["growth_stage_detail_id"] for i in items) and r.json()["is_provisional"] is True
    for role in ("FIELD_WORKER", "CONSULTANT", "FARM_MANAGER"):
        assert get_stages(role=role).status_code == 200
    for role in NO_VIEW_ROLES:
        assert get_stages(role=role).status_code == 403


# ---- summary --------------------------------------------------------------------------------------------------------

@tc("TC-FR-GROW-02-01-IT")
@pytest.mark.parametrize("role", VIEW_ROLES)
def test_growth_summary_series_harvest_and_quality_side_by_side(
    tc, mk_row, mk_harvest, mk_quality, get_summary, scene, role
):
    cycle = scene()
    mk_row(cycle, observed=date(2027, 5, 10), plant_height_cm=20)
    mk_row(cycle, stage_code="HEADING", observed=date(2027, 8, 20), heading_date=date(2027, 8, 18),
           heading_rate_pct=45)
    h = mk_harvest(cycle, raw=1000, marketable=900)
    mk_harvest(cycle, raw=500, marketable=450, date="2027-10-02")
    mk_harvest(cycle, raw=999, cancelled=True)
    mk_quality(cycle, h, test_date="2027-10-05")
    r = get_summary(cycle["crop_cycle_id"], role=role)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["crop_cycle_id"] == cycle["crop_cycle_id"] and b["observation_count"] == 2
    assert [o["observed_date"] for o in b["observations"]] == ["2027-05-10", "2027-08-20"]
    assert b["harvest"]["harvest_count"] == 2 and b["harvest"]["raw_harvest_qty_total"] == 1500.0
    assert b["harvest"]["marketable_qty_total"] == 1350.0 and b["harvest"]["period"]["end"] == "2027-10-02"
    assert b["quality"]["test_count"] == 1 and b["quality"]["latest"]["test_date"] == "2027-10-05"
    assert not any("amount" in k or "price" in k for k in b)  # no money key


@tc("TC-FR-GROW-02-07-IT")
def test_summary_is_reference_only_with_latest_values_per_stage(tc, mk_row, get_summary, scene):
    cycle = scene()
    mk_row(cycle, stage_code="TILLERING", observed=date(2027, 6, 1), tiller_count=10)
    mk_row(cycle, stage_code="TILLERING", observed=date(2027, 6, 15), tiller_count=18)
    mk_row(cycle, stage_code="TILLERING", observed=date(2027, 6, 20), tiller_count=99, cancelled=True)
    mk_row(cycle, stage_code="PANICLE", observed=date(2027, 7, 10), plant_height_cm=80, leaf_color="진녹색")
    b = get_summary(cycle["crop_cycle_id"]).json()
    assert b["is_reference_only"] is True  # a reference, not a confirmed forecast (no prediction is computed)
    stages = {s["code"]: s for s in b["latest_by_stage"]}
    assert set(stages) == {"RICE-STAGE-TILLERING", "RICE-STAGE-PANICLE"}
    til = stages["RICE-STAGE-TILLERING"]
    assert til["observed_date"] == "2027-06-15" and float(til["tiller_count"]) == 18.0
    assert [s["code"] for s in b["latest_by_stage"]] == ["RICE-STAGE-TILLERING", "RICE-STAGE-PANICLE"]  # lifecycle order
    assert "forecast" not in b and "predicted_yield" not in b


@pytest.mark.trace("FR-GROW-02")
def test_summary_is_null_safe_without_harvest_quality_or_observations(get_summary, scene):
    cycle = scene()
    b = get_summary(cycle["crop_cycle_id"]).json()
    assert b["observations"] == [] and b["observation_count"] == 0 and b["latest_by_stage"] == []
    assert b["harvest"] is None and b["quality"] is None


@tc("TC-FR-GROW-02-03-IT")
@pytest.mark.parametrize("role", NO_VIEW_ROLES)
def test_summary_denied_for_roles_without_growth_view(tc, get_summary, scene, role):
    r = get_summary(scene()["crop_cycle_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


@tc("TC-FR-GROW-02-03-IT")
def test_summary_denied_outside_account_and_assignment(tc, get_summary, scene, mk_cycle, world):
    cycle = scene()
    cid = cycle["crop_cycle_id"]
    for h in (world["h_b"], world["h_lonely"], world["h_fw_b"], world["h_fw2"]):
        assert get_summary(cid, headers=h).status_code == 403
    assert get_summary(mk_cycle()["crop_cycle_id"], role="FIELD_WORKER").status_code == 403  # not assigned
    assert get_summary(cid, params={"farm_business_id": str(world["fid_b"])}).status_code == 403
    assert get_summary("bad id").status_code == 404
    assert get_summary("2027-NOPE-RICE-V1-TRANSPLANT_GENERAL-0001").status_code == 403


# ---- public service functions (PD-33) -----------------------------------------------------------------------------

@pytest.mark.trace("FR-GROW-02")
def test_public_functions_growth_stage_at_and_list(mk_row, scene, engine):
    from app.modules import growth

    assert {"growth_stage_at", "list_growth_observations", "get_growth_observation"} <= set(growth.__all__)
    cycle = scene()
    cid = cycle["crop_cycle_id"]
    mk_row(cycle, stage_code="TILLERING", observed=date(2027, 6, 1), tiller_count=10)
    mk_row(cycle, stage_code="HEADING", observed=date(2027, 8, 20), heading_rate_pct=10, heading_date=date(2027, 8, 19))
    mk_row(cycle, stage_code="RIPENING", observed=date(2027, 9, 5), cancelled=True, ripening_status="MILKY",
           lodging_yn=False)
    with engine.connect() as conn:
        assert growth.growth_stage_at(conn, cid, date(2027, 5, 31)) is None  # nothing recorded yet
        assert growth.growth_stage_at(conn, cid, date(2027, 6, 1)) == "RICE-STAGE-TILLERING"
        assert growth.growth_stage_at(conn, cid, date(2027, 7, 15)) == "RICE-STAGE-TILLERING"
        assert growth.growth_stage_at(conn, cid, date(2027, 9, 30)) == "RICE-STAGE-HEADING"  # cancelled row ignored
        assert growth.growth_stage_at(conn, "2027-NOPE-RICE-V1-TRANSPLANT_GENERAL-0001", date(2027, 9, 30)) is None
        items = growth.list_growth_observations(conn, cid)
        assert [i["observed_date"] for i in items] == ["2027-06-01", "2027-08-20"]
        assert len(growth.list_growth_observations(conn, cid, include_cancelled=True)) == 3
        assert growth.get_growth_observation(conn, items[0]["observation_id"])["growth_stage_code"] == "RICE-STAGE-TILLERING"


# ---- offline (ADR-0065) ---------------------------------------------------------------------------------------------

@pytest.mark.trace("FR-GROW-01")
def test_growth_is_online_only_and_not_accepted_by_sync(client, world, scene, stage, rows):
    cycle = scene()
    n = rows("SELECT count(*) AS n FROM growth_observation")[0]["n"]
    h = world["h"]["FARM_OWNER"]
    item = {"client_temp_id": "t-1", "crop_cycle_id": cycle["crop_cycle_id"], "type": "GROWTH",
            "growth_stage_detail_id": stage("ROOTING"), "observed_date": "2027-05-10", "plant_height_cm": 10}
    r = client.post("/api/v1/work-logs/sync", json={"items": [item]}, headers=h)
    assert r.status_code == 200 and r.json()["summary"]["synced"] == 0 and r.json()["summary"]["error"] == 1, r.text
    for path in (f"{OBS}/sync", f"{OBS}/batch"):
        s = client.post(path, json={"items": [item]}, headers=h)
        assert 400 <= s.status_code < 500
    assert rows("SELECT count(*) AS n FROM growth_observation")[0]["n"] == n
