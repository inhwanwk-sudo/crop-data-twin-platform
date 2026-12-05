"""AI pest-disease advice (DOM-11, FR-PEST-02 and FR-PEST-03, WO-403).

The only approved AI feature (BMD-0014): advisory only, never a confirmed diagnosis or treatment
order. Every advice carries
``confidence_level`` (A/B/C), ``review_status`` and the disclaimer; product / dose claims are shown
as unreviewed until a
FARM_OWNER / FARM_MANAGER (not the requester) confirms them with a source. Only the six ADR-0103 items leave the server
(``masking``), through the adapters of ``app.integrations.llm`` (stub mode without configuration;
real calls locked until
the data-collection opt-out is verified, ADR-0158 #7).

Importing this package registers the advice summary shown in ``GET /pest-logs/{id}``
(``pest.register_ai_summary_provider``).

Public service functions (PD-33; import only these; each works on the caller's ``Connection``):

* ``pending_for_caller(conn, ctx, *, crop_cycle_id=None) -> list[dict]``
      Advice the caller may review now (source ``PEST_DISEASE_APPROVE`` of ``GET /approvals/pending``); the caller's own
      requests are left out.
"""
from app.modules.pest import register_ai_summary_provider
from app.modules.pest_ai.service import ai_summary, pending_for_caller

register_ai_summary_provider(ai_summary)

__all__ = ["pending_for_caller"]
