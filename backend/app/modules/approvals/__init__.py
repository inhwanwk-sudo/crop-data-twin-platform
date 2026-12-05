"""Unified approval-pending list (DOM-16, FR-SALE-04; ADR-0063, WO-305).

``GET /approvals/pending`` merges the read functions of the approval sources (``sources.py``). Public:

* ``source_types()``   the approval types that have a source at this point
"""
from app.modules.approvals.sources import KNOWN_TYPES, source_types

__all__ = ["KNOWN_TYPES", "source_types"]
