"""Pest / disease module (DOM-11, FR-PEST-01 and FR-PEST-04, WO-402).

Importing this package registers the ``GET /files/{file_id}`` owner check for ``observation_photo`` (application start).

Public service functions (PD-33; import only these; each works on the caller's ``Connection`` and never commits):

* ``get_pest_log(conn, ctx, pest_log_id) -> dict``
      One log with its live photos (``file_id``, ``upload_channel``) and ``ai_advice`` (None until a provider is
      registered); 403 unless ``ctx`` may see the log's cycle, 404 for an id that is not a UUID.
* ``pest_context_for_ai(conn, pest_log_id) -> dict``
      WO-403 input before masking: exactly ``crop_code``, ``growth_stage_code`` (always None here), ``pest_code``,
      ``severity_level``, ``occurred_month`` (YYYY-MM), ``damaged_area_m2``. Never a field / cycle / user identifier,
      coordinate, action text or photo (ADR-0103). 404 unknown, 409 cancelled log.
* ``link_ai_response(conn, pest_log_id, response_id)``
      Sets ``pest_disease_log.ai_response_id``. ``updated_at`` and the close period are not touched. 404 / 409 / 422.
* ``pest_scope(conn, pest_log_id, *, lock=False) -> PestScope``
      Where a log lives: ``pest_log_id``, ``crop_cycle_id``, ``farm_business_id``, ``occurred_date``, ``created_by``,
      ``is_cancelled`` (WO-413; the AI module uses it instead of reading ``pest_disease_log``). ``lock=True`` takes a
      row lock for the caller's transaction. 404 unknown or malformed id.
* ``register_ai_summary_provider(fn)``
      WO-403 registers ``fn(conn, ai_response_id) -> dict | None`` once; its result is ``ai_advice`` in ``GET
      /pest-logs/{id}``.
* ``register_observation_target_check("growth_observation", fn)``
      The owner check of growth-observation photos (WO-401): ``observation_photo`` is shared and ``core.files`` allows
      one check per table, so the pest check dispatches on the row. WO-401 must call this instead of
      ``files.register_file_owner_check("observation_photo", ...)``.
"""
from app.modules.pest.owner_check import register_observation_target_check, register_owner_check
from app.modules.pest.service import (
    PestScope,
    get_pest_log,
    link_ai_response,
    pest_context_for_ai,
    pest_scope,
    register_ai_summary_provider,
)

register_owner_check()

__all__ = [
    "PestScope",
    "get_pest_log",
    "link_ai_response",
    "pest_context_for_ai",
    "pest_scope",
    "register_ai_summary_provider",
    "register_observation_target_check",
]
