"""Period and area overlap inside one field / plot (FR-CYCLE-05; ADR-0156 section 2).

Rule under test (RESULT-WO-201 section 5): periods are half-open [start, end); overlapping cycles of the same scope
(the plot when one is given, else the whole field) may use at most the scope's area together (a missing area counts as
the whole scope); CANCELLED and FAILED cycles do not occupy; a period with an unknown date is not judged. Violation = 409
CONFLICT, one cycle larger than its scope = 422 UNPROCESSABLE.

@trace FR-CYCLE-05
"""
from __future__ import annotations

from cycle_tcmark import API, field_errors, tc


def _plot(client, world, field_id, code, area):
    r = client.post(f"/api/v1/fields/{field_id}/plots", json={"plot_code": code, "area_m2": area},
                    headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 201, r.text
    return r.json()


def _p(post_cycle, body, f, v, start, end, area=None, **over):
    extra = {"planned_start_date": start, "end_date": end, **over}
    if area is not None:
        extra["cultivation_area_m2"] = area
    return post_cycle(body(f, v, **extra))


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-06-IT")
def test_overlapping_period_in_the_same_field_is_rejected_with_the_reason(tc, new_field, new_variety, body, post_cycle,
                                                                          rows):
    f = new_field(10000)
    rice, onion = new_variety("RICE"), new_variety("ONION")
    assert _p(post_cycle, body, f, rice, "2027-04-01", "2027-09-30", 6000).status_code == 201
    r = _p(post_cycle, body, f, onion, "2027-09-01", "2027-12-31", 6000)  # 12000 > 10000 in the overlap
    assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", r.text
    assert {"planned_start_date", "end_date", "cultivation_area_m2"} & field_errors(r)
    assert "겹" in r.json()["message"] or "중복" in r.json()["message"]
    assert rows("SELECT count(*) AS n FROM crop_cycle WHERE field_id=%s", (f["field_id"],))[0]["n"] == 1
    # no overlap in time: created
    assert _p(post_cycle, body, f, onion, "2027-10-01", "2028-05-31", 6000).status_code == 201
    # overlapping in time but the areas fit together: created
    assert _p(post_cycle, body, f, new_variety("GARLIC"), "2027-05-01", "2027-06-01", 4000).status_code == 201


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-06-IT")
def test_without_areas_an_overlap_is_rejected_because_each_cycle_takes_the_whole_field(tc, new_field, new_variety,
                                                                                       body, post_cycle):
    f = new_field()
    v = new_variety()
    assert _p(post_cycle, body, f, v, "2027-04-01", "2027-09-30").status_code == 201
    r = _p(post_cycle, body, f, new_variety(), "2027-09-29", "2027-12-31")
    assert r.status_code == 409, r.text
    # a cycle without dates is not judged (FR-CYCLE-01 asks for no dates)
    assert post_cycle(body(f, new_variety())).status_code == 201


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-07-IT")
def test_plot_scope_area_sum_and_other_plot(tc, new_field, new_variety, body, post_cycle, client, world):
    f = new_field(20000)
    a = _plot(client, world, f["field_id"], "A", 6000)
    b = _plot(client, world, f["field_id"], "B", 6000)
    rice, onion = new_variety("RICE"), new_variety("ONION")
    first = _p(post_cycle, body, f, rice, "2027-04-01", "2027-10-31", 4000, field_plot_id=a["plot_id"])
    assert first.status_code == 201, first.text
    second = _p(post_cycle, body, f, onion, "2027-06-01", "2027-12-31", 4000, field_plot_id=a["plot_id"])
    assert second.status_code == 409, second.text  # 4000 + 4000 > 6000 (cases allow 409 or 422)
    other = _p(post_cycle, body, f, onion, "2027-06-01", "2027-12-31", 4000, field_plot_id=b["plot_id"])
    assert other.status_code == 201, other.text  # plot B is judged on its own
    # a cycle of the whole field is judged against every cycle of the field (4000 + 4000 + 9000 <= 20000)
    whole = _p(post_cycle, body, f, new_variety("GARLIC"), "2027-06-01", "2027-12-31", 9000)
    assert whole.status_code == 201, whole.text


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-07-IT")
def test_one_cycle_larger_than_its_plot_or_field_is_422(tc, new_field, new_variety, body, post_cycle, client, world):
    f = new_field(10000)
    p = _plot(client, world, f["field_id"], "A", 6000)
    v = new_variety()
    r = post_cycle(body(f, v, field_plot_id=p["plot_id"], cultivation_area_m2=6001))
    assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE", r.text
    assert "cultivation_area_m2" in field_errors(r)
    assert post_cycle(body(f, v, field_plot_id=p["plot_id"], cultivation_area_m2=6000)).status_code == 201
    r = post_cycle(body(f, new_variety(), cultivation_area_m2=10001))
    assert r.status_code == 422, r.text
    assert post_cycle(body(f, new_variety(), cultivation_area_m2=10000)).status_code == 201


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-08-UT")
def test_boundaries_end_equals_next_start_and_one_day_overlap(tc, new_field, new_variety, body, post_cycle):
    f = new_field(10000)
    assert _p(post_cycle, body, f, new_variety(), "2027-04-01", "2027-09-30", 10000).status_code == 201
    assert _p(post_cycle, body, f, new_variety(), "2027-09-30", "2028-03-01", 10000).status_code == 201  # end == start
    assert _p(post_cycle, body, f, new_variety(), "2027-09-29", "2027-10-01", 10000).status_code == 409  # overlap
    # areas: the sum may equal the field area, not exceed it
    g = new_field(10000)
    assert _p(post_cycle, body, g, new_variety(), "2027-04-01", "2027-09-30", 4000).status_code == 201
    assert _p(post_cycle, body, g, new_variety(), "2027-04-01", "2027-09-30", 6000).status_code == 201
    assert _p(post_cycle, body, g, new_variety(), "2027-04-01", "2027-09-30", 1).status_code == 409


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-06-IT")
def test_period_must_be_ordered(tc, new_field, new_variety, body, post_cycle):
    f = new_field()
    r = _p(post_cycle, body, f, new_variety(), "2027-09-30", "2027-04-01")
    assert r.status_code == 400 and "end_date" in field_errors(r), r.text
    r = post_cycle(body(f, new_variety(), planned_start_date="2027-13-01"))
    assert r.status_code == 400 and "planned_start_date" in field_errors(r), r.text


# @trace FR-CYCLE-05, FR-CYCLE-06
@tc("TC-FR-CYCLE-05-06-IT")
def test_cancelled_and_failed_cycles_free_their_period(tc, new_field, new_variety, body, post_cycle, client, world):
    f = new_field(10000)
    h = world["h"]["FARM_OWNER"]
    a = _p(post_cycle, body, f, new_variety(), "2027-04-01", "2027-09-30", 10000).json()
    assert _p(post_cycle, body, f, new_variety(), "2027-05-01", "2027-06-01", 10000).status_code == 409
    client.post(f"{API}/{a['crop_cycle_id']}/transitions", json={"new_status": "CANCELLED", "reason": "취소"}, headers=h)
    b = _p(post_cycle, body, f, new_variety(), "2027-05-01", "2027-06-01", 10000)
    assert b.status_code == 201, b.text
    client.post(f"{API}/{b.json()['crop_cycle_id']}/transitions", json={"new_status": "FAILED", "reason": "냉해"},
                headers=h)
    assert _p(post_cycle, body, f, new_variety(), "2027-05-01", "2027-06-01", 10000).status_code == 201
    # an in-progress cycle keeps occupying
    c = _p(post_cycle, body, f, new_variety(), "2028-01-01", "2028-02-01", 10000).json()
    client.post(f"{API}/{c['crop_cycle_id']}/transitions", json={"new_status": "IN_PROGRESS", "reason": "착수"},
                headers=h)
    assert _p(post_cycle, body, f, new_variety(), "2028-01-15", "2028-02-15", 10000).status_code == 409


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-06-IT")
def test_concurrent_overlapping_requests_admit_only_one(tc, new_field, new_variety, body, post_cycle):
    """The field row is locked while a cycle is registered, so two parallel overlapping requests cannot both pass."""
    import threading

    f = new_field(10000)
    out: list[int] = []

    def go():
        out.append(_p(post_cycle, body, f, new_variety(), "2027-04-01", "2027-09-30", 10000).status_code)

    ts = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(out) == [201] + [409] * 5, out
