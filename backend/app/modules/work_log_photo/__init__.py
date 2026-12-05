"""Work-log photo module (DOM-05, FR-WORK-10, WO-210).

Importing this package registers the ``GET /files/{file_id}`` owner check for ``work_log_photo`` (application start).

Public service functions (PD-33; import only these, every one works on the caller's ``Connection`` and never commits):

* ``list_photos(conn, work_log_id)``        the live photos of a work log, API-shaped (``file_id``, no storage key)
* ``count_live_photos(conn, work_log_id)``  non-cancelled photos of a work log
* ``cancel_photos_for_work_log(conn, work_log_id, reason, actor_user, actor_role=None)``
                                            cancel every live photo of a cancelled work log (ADR-0176 section 5)
"""
from app.modules.work_log_photo.owner_check import register_owner_check
from app.modules.work_log_photo.service import cancel_photos_for_work_log, count_live_photos, list_photos

register_owner_check()

__all__ = ["cancel_photos_for_work_log", "count_live_photos", "list_photos"]
