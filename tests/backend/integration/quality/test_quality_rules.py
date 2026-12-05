"""Pure calculation rules of the quality KPI (no database): commercialization rate = marketable / raw harvest,
defect rate = non-marketable / raw harvest, from live ``harvest_log`` rows only (FR-QUAL-03; ADR-0055).

@trace FR-QUAL-03
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from qual_tcmark import tc


def _facts(*rows):
    from app.modules.quality.rules import HarvestFact

    return [HarvestFact(Decimal(str(r[0])), None if r[1] is None else Decimal(str(r[1])),
                        None if r[2] is None else Decimal(str(r[2])), len(r) > 3 and r[3]) for r in rows]


# @trace FR-QUAL-03
@tc("TC-FR-QUAL-03-06-UT")
def test_rates_of_the_documented_example(tc):
    from app.modules.quality.rules import kpi_rates

    k = kpi_rates(_facts((5000, 3800, 200)))
    assert (k.marketable_rate_pct, k.defect_rate_pct) == (Decimal("76.0"), Decimal("4.0"))
    assert k.raw_total == Decimal(5000) and k.marketable_total == Decimal(3800) and k.null_reason is None


# @trace FR-QUAL-03
@tc("TC-FR-QUAL-03-03-UT")
@pytest.mark.parametrize(
    ("data", "marketable", "defect", "reason"),
    [
        ([], None, None, "NO_HARVEST"),  # no harvest
        ([(1000, 800, 100, True)], None, None, "NO_HARVEST"),  # only a cancelled harvest
        ([(0, 0, 0)], None, None, "NO_HARVEST"),  # zero denominator is never a division
        ([(1000, 0, 0)], "0.0", "0.0", None),  # zero numerators are real zeros
        ([(1000, 1000, 0)], "100.0", "0.0", None),  # upper bound
        ([(1000, 0, 1000)], "0.0", "100.0", None),
        ([(3, 1, 1)], "33.3", "33.3", None),  # 1 decimal, half up
        ([(8, 1, 1)], "12.5", "12.5", None),
        ([(2000, 1, 3)], "0.1", "0.2", None),  # 0.05 -> 0.1 and 0.15 -> 0.2: half up, not banker's
        ([(1000, 800, 100), (1000, 600, 100, True)], "80.0", "10.0", None),  # cancelled row excluded everywhere
        ([(1000, 500, 50), (3000, 1500, 150)], "50.0", "5.0", None),  # pooled sums, not a mean of the two rates
        ([(1000, None, None)], "0.0", "0.0", None),  # unentered classified quantities count as 0 in the numerator
    ],
)
def test_boundaries_zero_and_cancelled_rows(tc, data, marketable, defect, reason):
    from app.modules.quality.rules import kpi_rates

    k = kpi_rates(_facts(*data))
    assert k.null_reason == reason
    assert k.marketable_rate_pct == (None if marketable is None else Decimal(marketable))
    assert k.defect_rate_pct == (None if defect is None else Decimal(defect))


# @trace FR-QUAL-03
@tc("TC-FR-QUAL-03-03-UT")
def test_denominator_is_raw_quantity_and_missing_classification_is_counted(tc):
    from app.modules.quality.rules import kpi_rates

    k = kpi_rates(_facts((1000, 600, None), (1000, None, None), (500, 100, 20, True)))
    assert k.raw_total == Decimal(2000) and k.harvest_count == 2
    assert k.marketable_missing_count == 1 and k.non_marketable_missing_count == 2


# @trace FR-QUAL-03
@tc("TC-FR-QUAL-03-03-UT")
def test_sample_rates_are_means_of_the_entered_values_only(tc):
    from app.modules.quality.rules import SampleFact, sample_rates

    s = sample_rates([SampleFact(Decimal(90), Decimal(4), Decimal(80), Decimal(15)),
                      SampleFact(Decimal(80), None, Decimal(90), Decimal(16)),
                      SampleFact(Decimal(1), Decimal(1), Decimal(1), Decimal(1), True)])  # cancelled
    assert s.test_count == 2
    assert (s.marketable_rate_avg, s.defect_rate_avg, s.whole_grain_rate_avg, s.moisture_avg) == (
        Decimal("85.0"), Decimal("4.0"), Decimal("85.0"), Decimal("15.5"))
    none = sample_rates([])
    assert none.test_count == 0 and none.marketable_rate_avg is None and none.moisture_avg is None
