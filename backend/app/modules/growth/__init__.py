"""Growth module (DOM-10, FR-GROW-01..04, WO-401).

Importing this package registers the growth owner check of ``GET /files/{file_id}`` through the pest module's
public hook (``observation_photo`` is shared with the pest logs, see ``owner_check``).

Public service functions (PD-33; import only these; each works on the caller's ``Connection`` and never commits):

* ``growth_stage_at(conn, crop_cycle_id, on_date) -> str | None``
      WO-403 sends it as the growth stage of an AI request: the ``detail_code`` (``RICE-STAGE-...``) of the stage of the
      latest live observation on or before ``on_date``; ``None`` when there is none.
* ``list_growth_observations(conn, crop_cycle_id, *, from_date=None, to_date=None, include_cancelled=False)``
      the observations of a cycle, oldest first, API-shaped with photos.
* ``get_growth_observation(conn, id)``       one observation with its live photos (404 when unknown).
"""
from app.modules.growth.owner_check import register_owner_check
from app.modules.growth.service import get_growth_observation, growth_stage_at, list_growth_observations

register_owner_check()

__all__ = ["get_growth_observation", "growth_stage_at", "list_growth_observations"]
