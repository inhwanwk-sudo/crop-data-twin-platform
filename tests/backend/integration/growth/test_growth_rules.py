"""Pure rules of the growth module (WO-401; FR-GROW-03, FR-GROW-04: ADR-0056, ADR-0078).

No database: the stage table is ONE constant (``rules.STAGE_REQUIRED``, provisional per ADR-0078 section 4) and every
check works on plain values. UT cases of this FR live in this folder (W3 convention).
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from growth_tcmark import tc

pytestmark = pytest.mark.trace("FR-GROW-03", "FR-GROW-04")


def _rules():
    from app.modules.growth import rules

    return rules


@tc("TC-FR-GROW-04-08-UT")
@pytest.mark.parametrize(
    ("value", "ok"),
    [(Decimal(-1), False), (Decimal("-0.01"), False), (Decimal(0), True), (Decimal(100), True),
     (Decimal("100.1"), False), (Decimal("55.5"), True), (None, True)],
)
def test_heading_rate_boundaries(tc, value, ok):
    issue = _rules().heading_rate_issue(value)
    assert (issue is None) is ok
    if not ok:
        assert issue.field == "heading_rate_pct" and issue.code == "OUT_OF_RANGE"


def test_the_stage_table_is_one_constant_with_the_adr_0078_rows():
    r = _rules()
    assert r.STAGE_REQUIRED == {
        "RICE-STAGE-TILLERING": ("tiller_count",),
        "RICE-STAGE-PANICLE": ("plant_height_cm", "leaf_color"),
        "RICE-STAGE-HEADING": ("heading_date", "heading_rate_pct"),
        "RICE-STAGE-RIPENING": ("ripening_status", "lodging_yn"),
    }
    assert r.RIPENING_STATUSES == ("MILKY", "DOUGH", "RIPE")
    assert r.required_fields("RICE-STAGE-ROOTING") == () and r.required_fields(None) == ()


def test_has_measurement_counts_zero_false_and_ignores_blank_and_null():
    r = _rules()
    assert r.has_measurement({"plant_height_cm": Decimal(0)}) is True
    assert r.has_measurement({"lodging_yn": False}) is True
    assert r.has_measurement({"leaf_color": "연두"}) is True
    assert r.has_measurement({}) is False
    assert r.has_measurement({"plant_height_cm": None, "leaf_color": "  ", "lodging_yn": None}) is False
    assert r.has_measurement({"extra_data": {"measure_method": "표본"}}) is False  # metadata is no measurement


def test_stage_issues_name_every_missing_item():
    r = _rules()
    issues = r.stage_issues("RICE-STAGE-RIPENING", {"plant_height_cm": Decimal(70)})
    assert [(i.field, i.code) for i in issues] == [("ripening_status", "REQUIRED_BY_STAGE"),
                                                   ("lodging_yn", "REQUIRED_BY_STAGE")]
    assert r.stage_issues("RICE-STAGE-RIPENING", {"ripening_status": "RIPE", "lodging_yn": False}) == []
    assert r.stage_issues("RICE-STAGE-ROOTING", {"plant_height_cm": Decimal(1)}) == []
    # a blank leaf colour is a missing one
    assert [i.field for i in r.stage_issues("RICE-STAGE-PANICLE", {"plant_height_cm": Decimal(1), "leaf_color": " "})] \
        == ["leaf_color"]


def test_range_issues_collect_every_violation():
    r = _rules()
    got = r.range_issues({"plant_height_cm": Decimal(-1), "tiller_count": Decimal(-2), "heading_rate_pct": Decimal(101)})
    assert {(i.field, i.code) for i in got} == {("plant_height_cm", "OUT_OF_RANGE"), ("tiller_count", "OUT_OF_RANGE"),
                                                ("heading_rate_pct", "OUT_OF_RANGE")}
    assert r.range_issues({"plant_height_cm": Decimal(0), "tiller_count": Decimal(0), "heading_rate_pct": Decimal(0)}) == []


@pytest.mark.parametrize(
    ("field", "raw"),
    [("plant_height_cm", "abc"), ("plant_height_cm", True), ("tiller_count", ""), ("heading_date", "2027-02-30"),
     ("heading_date", "20270101"), ("ripening_status", "GREEN"), ("lodging_yn", "true"), ("lodging_yn", 1),
     ("extra_data", "x"), ("leaf_color", 3), ("observed_date", "2027-13-01"), ("growth_stage_detail_id", "nope")],
)
def test_parse_value_rejects_wrong_types_as_400(field, raw):
    from app.core.errors import AppError

    with pytest.raises(AppError) as e:
        _rules().parse_value(field, raw)
    assert e.value.error_code == "VALIDATION_FAILED" and e.value.status_code == 400
    assert e.value.field_errors[0].field == field


def test_parse_value_accepts_the_normal_forms():
    r = _rules()
    assert r.parse_value("plant_height_cm", "75.5") == Decimal("75.5")
    assert r.parse_value("tiller_count", 18) == Decimal(18)
    assert r.parse_value("lodging_yn", False) is False
    assert r.parse_value("ripening_status", "DOUGH") == "DOUGH"
    assert r.parse_value("extra_data", {"measure_method": "표본 20주"}) == {"measure_method": "표본 20주"}
