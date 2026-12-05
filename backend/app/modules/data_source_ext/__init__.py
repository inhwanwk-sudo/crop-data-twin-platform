"""External data-source registry, Extended part (WO-410; FR-DATASRC-01, FR-DATASRC-02; ADR-0002/0056).

Public service functions (PD-33: other modules import only these)::

    source_badge(conn, source_id) -> dict | None     # name, license, review status, scope, restriction (for display)
    source_object(conn, source_id) -> dict | None    # the fixed ``source`` response object (spec section 7)
    source_objects(conn, source_ids) -> dict         # the same for many ids in one statement (QA-D-085)
    assert_selectable(conn, source_id, field=...)    # PROHIBITED -> 400 VALIDATION_FAILED, unknown -> 404

Manual entry only: nothing here fetches data from any external source (ADR-0002, FR-RISK-03).
"""
from app.modules.data_source_ext.service import assert_selectable, source_badge, source_object, source_objects

__all__ = ["assert_selectable", "source_badge", "source_object", "source_objects"]
