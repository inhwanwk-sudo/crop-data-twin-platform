"""Quality module (DOM-14, FR-QUAL-01/02/03/05/06, WO-405).

Public service functions for the modules built after this one (PD-33: WO-401 growth-summary, WO-406 grade changes).
Import only these names, never the router, the gates, the rules or the schemas directly; every function works on the
caller's ``Connection`` and never commits.

* ``get_quality_test(conn, id)``                 the test as an API-shaped dict with ``official_grade`` /
                                                 ``buyer_grade`` (404 when unknown; a cancelled test too)
* ``quality_rates_of_cycle(conn, cycle_id)``     KPI commercialization / defect rate from ``harvest_log`` (raw
                                                 denominator, ADR-0055) + ``sample_rates`` (reference only)
* ``quality_summary_of_cycle(conn, cycle_id)``   ``{test_count, latest}`` of the live tests (growth-summary)

Grade fields are never changed by this module after registration: the change request / approval flow (WO-406) is the
only writer of the grade columns and of ``quality_test_history``.
"""
from app.modules.quality.service import get_quality_test, quality_rates_of_cycle, quality_summary_of_cycle

__all__ = ["get_quality_test", "quality_rates_of_cycle", "quality_summary_of_cycle"]
