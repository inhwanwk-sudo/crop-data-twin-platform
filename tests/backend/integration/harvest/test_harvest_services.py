"""Public service functions of the harvest module for the modules built after it (PD-33: WO-304 direct sales deduction,
WO-308 profit) and the route / permission matrix of the harvest routes (FR-HARV-01, FR-HARV-02, FR-HARV-05).

@trace FR-HARV-01, FR-HARV-02, FR-HARV-05
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from harv_tcmark import NOBODY, tc


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-08-IT")
def test_total_harvest_qty_sums_live_rows_only(tc, engine, scene, mk_harvest, cancel_h):
    from app.modules import harvest

    c = scene()
    mk_harvest(c, "2027-10-15")
    gone = mk_harvest(c, "2027-10-18")
    mk_harvest(c, "2027-10-25", raw_harvest_qty=70, dried_qty=None, processed_qty=None, marketable_qty=60,
               non_marketable_qty=None)
    assert cancel_h(gone["harvest_log_id"], {"reason": "x"}).status_code == 200
    with engine.connect() as conn:
        t = harvest.total_harvest_qty(conn, c["crop_cycle_id"])
        assert (t.count, t.raw_total, t.marketable_total, t.dried_total) == (2, Decimal(5070), Decimal(3860),
                                                                             Decimal(4200))
        assert (t.period_start, t.period_end) == (date(2027, 10, 15), date(2027, 10, 25))
        assert harvest.marketable_qty_total(conn, c["crop_cycle_id"]) == Decimal(3860)
        rows = harvest.list_harvests_of_cycle(conn, c["crop_cycle_id"])
        assert [r["harvest_date"] for r in rows] == ["2027-10-15", "2027-10-25"]
        with_cancelled = harvest.list_harvests_of_cycle(conn, c["crop_cycle_id"], include_cancelled=True)
        assert len(with_cancelled) == 3
        one = harvest.get_harvest(conn, gone["harvest_log_id"])  # a cancelled row is still readable by id
        assert one["cancelled_at"] is not None and one["raw_harvest_qty"] == 5000


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-07-IT")
def test_total_of_a_cycle_without_harvest_is_zero_and_has_no_period(tc, engine, scene):
    from app.modules import harvest

    c = scene()
    with engine.connect() as conn:
        t = harvest.total_harvest_qty(conn, c["crop_cycle_id"])
        assert (t.count, t.raw_total, t.marketable_total, t.period_start, t.period_end) == (0, Decimal(0), Decimal(0),
                                                                                           None, None)
        assert harvest.list_harvests_of_cycle(conn, c["crop_cycle_id"]) == []


# @trace FR-HARV-02
@tc("TC-FR-HARV-02-01-IT")
def test_get_harvest_of_an_unknown_or_malformed_id_is_404(tc, engine):
    from app.core.errors import AppError
    from app.modules import harvest

    with engine.connect() as conn:
        for bad in (NOBODY, "not-a-uuid"):
            with pytest.raises(AppError) as exc:
                harvest.get_harvest(conn, bad)
            assert exc.value.status_code == 404


# @trace FR-HARV-01, FR-HARV-05
@tc("TC-FR-HARV-01-03-IT")
def test_public_api_is_exactly_the_documented_set(tc):
    from app.modules import harvest

    assert set(harvest.__all__) == {"HarvestTotals", "get_harvest", "list_harvests_of_cycle", "marketable_qty_total",
                                    "total_harvest_qty", "marketable_qty_of_cycles"}  # + ADR-0183 batch read (WO-438)


# @trace FR-HARV-01, FR-HARV-02, FR-HARV-05
@tc("TC-FR-HARV-01-03-IT")
def test_every_harvest_route_declares_its_permission_and_there_is_no_delete(tc, client):
    from app.core.permissions import collect_route_permissions

    perms = collect_route_permissions(client.app)
    got = {k: v for k, v in perms.items() if "/harvest-logs" in k}
    assert got == {
        "/api/v1/harvest-logs": {"HARVEST_CREATE", "HARVEST_VIEW"},
        "/api/v1/harvest-logs/{harvest_log_id}": {"HARVEST_CREATE"},
        "/api/v1/harvest-logs/{harvest_log_id}/cancel": {"HARVEST_CREATE"},
    }, got
    methods: set[str] = set()
    for route in client.app.routes:
        flatten = getattr(route, "effective_route_contexts", None)
        for item in (list(flatten()) if callable(flatten) else [route]):
            if "/harvest-logs" in getattr(item, "path", ""):
                methods |= set(getattr(item, "methods", None) or ())
    assert methods == {"GET", "POST", "PATCH"}, methods
