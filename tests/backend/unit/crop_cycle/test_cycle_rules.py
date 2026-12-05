"""Pure rules of the crop-cycle module (WO-201): id composition, sequence numbering, overlap and state table.

@trace FR-CYCLE-02, FR-CYCLE-03, FR-CYCLE-05, FR-CYCLE-08
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

import pytest
from app.modules.crop_cycle import rules

D = date
ID_RE = re.compile(r"^[0-9]{4}-[^-]+-[^-]+-[^-]+-[^-]+-[0-9]{4}$")  # DDL 20 chk_crop_cycle_id_format


def tc(*ids):
    return pytest.mark.parametrize("tc", ids)


# @trace FR-CYCLE-08
@tc("TC-FR-CYCLE-08-06-UT")
def test_compose_crop_cycle_id(tc):
    cid = rules.compose_crop_cycle_id(2027, "F01", "RICE", "SINDONGJIN", "TRANSPLANT_GENERAL", 1)
    assert cid == "2027-F01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0001"
    assert ID_RE.match(cid)
    assert rules.compose_crop_cycle_id(2027, "A01", "RICE", "SDJ", "DIRECT_WET", 123).endswith("-0123")


# @trace FR-CYCLE-08
@tc("TC-FR-CYCLE-08-06-UT")
@pytest.mark.parametrize("bad", [
    {"field_code": "F-01"}, {"crop_code": "RI-CE"}, {"variety_code": "SIN-DONG"}, {"cultivation_type": "DIRECT-WET"},
    {"field_code": ""}, {"crop_code": " "}, {"season_year": 999}, {"season_year": 10000}, {"cycle_seq": 0},
    {"cycle_seq": 10000},
])
def test_compose_rejects_components_that_break_the_format(tc, bad):
    args = {"season_year": 2027, "field_code": "F01", "crop_code": "RICE", "variety_code": "SDJ",
            "cultivation_type": "TRANSPLANT_GENERAL", "cycle_seq": 1}
    args.update(bad)
    with pytest.raises(ValueError):
        rules.compose_crop_cycle_id(**args)


# @trace FR-CYCLE-08
@tc("TC-FR-CYCLE-08-06-UT")
def test_hyphen_components_reports_the_names(tc):
    got = rules.hyphen_components(field_code="A01", crop_code="RICE", variety_code="X-Y", cultivation_type="D-W")
    assert got == ["variety_code", "cultivation_type"]
    assert rules.hyphen_components(field_code="A01", crop_code="RICE") == []


# @trace FR-CYCLE-02
@tc("TC-FR-CYCLE-02-07-UT")
def test_next_cycle_seq(tc):
    assert rules.next_cycle_seq([]) == 1
    assert rules.next_cycle_seq([1, 2, 3]) == 4  # existing 0001..0003 -> 0004
    # a cancelled cycle keeps its row (and its number) in the input, so its number is never reused
    assert rules.next_cycle_seq([1, 2, 3]) == 4
    assert rules.next_cycle_seq([1, 3]) == 4  # a gap is not refilled either
    assert rules.next_cycle_seq([9998]) == 9999


# @trace FR-CYCLE-02
@tc("TC-FR-CYCLE-02-07-UT")
def test_next_cycle_seq_exhausted(tc):
    with pytest.raises(rules.SequenceExhausted):
        rules.next_cycle_seq([9999])


# @trace FR-CYCLE-02
@tc("TC-FR-CYCLE-02-07-UT")
def test_seq_of_id(tc):
    assert rules.seq_of("2027-A01-RICE-SDJ-TRANSPLANT_GENERAL-0007") == 7
    assert rules.seq_of("garbage") is None


# ---- FR-CYCLE-05 boundaries: periods are half-open [start, end), area sum may equal the capacity -------------------

# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-08-UT")
@pytest.mark.parametrize("a,b,expected", [
    ((D(2027, 4, 1), D(2027, 9, 30)), (D(2027, 9, 30), D(2028, 3, 1)), False),   # end == next start: allowed
    ((D(2027, 4, 1), D(2027, 10, 1)), (D(2027, 9, 30), D(2028, 3, 1)), True),    # one day overlap: rejected
    ((D(2027, 4, 1), D(2027, 9, 30)), (D(2027, 10, 1), D(2028, 3, 1)), False),   # gap
    ((D(2027, 4, 1), D(2027, 9, 30)), (D(2027, 4, 1), D(2027, 9, 30)), True),    # identical
    ((D(2027, 4, 1), D(2027, 12, 31)), (D(2027, 5, 1), D(2027, 6, 1)), True),    # contained
    ((D(2027, 4, 1), None), (D(2027, 5, 1), D(2027, 6, 1)), False),              # unknown end: cannot judge
    ((None, D(2027, 4, 1)), (D(2027, 3, 1), D(2027, 6, 1)), False),              # unknown start: cannot judge
])
def test_periods_overlap_boundaries(tc, a, b, expected):
    assert rules.periods_overlap(*a, *b) is expected
    assert rules.periods_overlap(*b, *a) is expected  # symmetric


P1 = (D(2027, 4, 1), D(2027, 9, 30))
P2 = (D(2027, 9, 1), D(2027, 12, 31))
GAP = (D(2027, 10, 1), D(2027, 12, 31))


def occ(period, area):
    return rules.Occupancy(period[0], period[1], None if area is None else Decimal(area))


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-08-UT")
def test_area_sum_equal_to_capacity_is_allowed_and_above_is_rejected(tc):
    cap = Decimal(10000)
    assert rules.find_conflict(occ(P2, 5000), [occ(P1, 5000)], cap) is None          # sum == capacity
    c = rules.find_conflict(occ(P2, 5001), [occ(P1, 5000)], cap)                      # sum > capacity
    assert c is not None and c.total_area == Decimal(10001) and c.capacity == cap
    assert rules.find_conflict(occ(GAP, 9000), [occ(P1, 9000)], cap) is None          # no period overlap: area is free


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-08-UT")
def test_missing_area_counts_as_the_whole_capacity(tc):
    cap = Decimal(10000)
    assert rules.find_conflict(occ(P2, None), [occ(P1, 100)], cap) is not None
    assert rules.find_conflict(occ(P2, 100), [occ(P1, None)], cap) is not None
    assert rules.find_conflict(occ(GAP, None), [occ(P1, None)], cap) is None


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-08-UT")
def test_unknown_period_or_unknown_capacity(tc):
    cap = Decimal(10000)
    assert rules.find_conflict(rules.Occupancy(None, None, Decimal(9000)), [occ(P1, 9000)], cap) is None
    assert rules.find_conflict(occ(P2, 1), [occ(P1, 1)], None) is not None  # capacity unknown: period overlap rejects
    assert rules.find_conflict(occ(P2, 1), [], cap) is None


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-08-UT")
def test_several_overlapping_cycles_are_summed(tc):
    cap = Decimal(10000)
    others = [occ(P1, 3000), occ(P2, 3000), occ(GAP, 9000)]  # the third does not overlap the new period
    assert rules.find_conflict(occ((D(2027, 9, 15), D(2027, 9, 20)), 4000), others, cap) is None
    assert rules.find_conflict(occ((D(2027, 9, 15), D(2027, 9, 20)), 4001), others, cap) is not None


# @trace FR-CYCLE-05
@tc("TC-FR-CYCLE-05-08-UT")
def test_own_area_above_capacity(tc):
    assert rules.exceeds_capacity(Decimal(10001), Decimal(10000)) is True
    assert rules.exceeds_capacity(Decimal(10000), Decimal(10000)) is False
    assert rules.exceeds_capacity(Decimal(10), None) is False


# ---- FR-CYCLE-03 state table -----------------------------------------------------------------------------------------

# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-08-IT")
def test_state_table_covers_the_seven_states_and_the_documented_flow(tc):
    assert set(rules.STATUSES) == {"PLANNED", "IN_PROGRESS", "HARVESTED", "SETTLED", "CLOSED", "CANCELLED", "FAILED"}
    for a, b in [("PLANNED", "IN_PROGRESS"), ("IN_PROGRESS", "HARVESTED"), ("HARVESTED", "SETTLED"),
                 ("SETTLED", "CLOSED"), ("PLANNED", "CANCELLED"), ("IN_PROGRESS", "CANCELLED"),
                 ("PLANNED", "FAILED"), ("IN_PROGRESS", "FAILED")]:
        assert rules.is_allowed(a, b), (a, b)


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-09-IT")
def test_state_table_rejects_skips_reversals_and_terminal_exits(tc):
    for a, b in [("PLANNED", "SETTLED"), ("PLANNED", "HARVESTED"), ("PLANNED", "CLOSED"), ("IN_PROGRESS", "PLANNED"),
                 ("HARVESTED", "IN_PROGRESS"), ("SETTLED", "IN_PROGRESS"), ("CLOSED", "SETTLED"),
                 ("PLANNED", "PLANNED")]:
        assert not rules.is_allowed(a, b), (a, b)
    for terminal in ("CLOSED", "CANCELLED", "FAILED"):  # preserved for good (FR-CYCLE-06)
        assert all(not rules.is_allowed(terminal, to) for to in rules.STATUSES)
    assert not rules.is_allowed("PLANNED", "NOT_A_STATE")


# @trace FR-CYCLE-07
@tc("TC-FR-CYCLE-07-08-IT")
def test_targets_are_editable_only_while_planned(tc):
    assert rules.TARGET_EDITABLE_STATUSES == frozenset({"PLANNED"})
