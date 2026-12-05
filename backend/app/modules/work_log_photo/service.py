"""Work-log photos (FR-WORK-10; ADR-0084, ADR-0087, ADR-0149, ADR-0150, ADR-0157 section 2, ADR-0163 section 3).

The service never commits (the router does, once). The work log is reached only through the public functions of
``app.modules.work_log`` (PD-33).

Rules and assumptions (RESULT-WO-210 section 5, conservative defaults):
* Limits per work log, cancelled photos excluded: 5 in total, and at most 3 with ``upload_channel = 'PC'`` (ADR-0150).
  The count runs under an advisory lock per log so two parallel uploads cannot both take the last slot. Both overruns
  are ``409 CONFLICT`` with a field error whose code is ``PHOTO_LIMIT`` / ``PC_PHOTO_LIMIT`` (the spec names the labels
  but the error-code registry of ``core.errors`` has no such codes; a shared-file change request is in the RESULT).
* Who may add: a FIELD_WORKER-only caller only to a log they wrote; any other granting role (FARM_OWNER, FARM_MANAGER)
  to any log of the account (API spec: "PC is not limited to the author, it is the admin screen"). A cancelled work log
  takes no photo (409 INVALID_STATE_TRANSITION); the month of ``log_date`` and a season close lock the call (409).
* Who may cancel: the author of the log or the person who added the photo, with a reason, before close.
* The file is validated and cleaned by ``core.files.process_image`` BEFORE the limit is checked (so a bad file keeps its
  415/413 also on a full log) and written only after the limit passed, so a refused upload leaves no orphan file.
* Responses carry ``file_id`` (= the photo primary key, ADR-0157) and never the storage key.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, cancel, close_guard, files
from app.core.errors import (
    CONFLICT,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext
from app.integrations.storage import LocalStorage
from app.modules.work_log import LogScope, get_work_log_scope

MAX_PHOTOS = 5
MAX_PC_PHOTOS = 3
CHANNELS = ("MOBILE", "PC")
MAX_DESCRIPTION = 500
_ROLE_ORDER = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, "접근 권한이 없습니다")


def bad_field(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _role(ctx: AuthzContext) -> str | None:
    return next((r for r in _ROLE_ORDER if r in ctx.roles), None)


def _present(row: dict[str, Any]) -> dict[str, Any]:
    """API shape of a photo row: the primary key is exposed as ``file_id``; the storage key never leaves."""
    out: dict[str, Any] = {
        "file_id": str(row["photo_id"]),
        "work_log_id": str(row["work_log_id"]),
        "description": row["description"],
        "upload_channel": row["upload_channel"],
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
        "created_by": None if row["created_by"] is None else str(row["created_by"]),
    }
    if row.get("cancelled_at") is not None:
        out["cancelled_at"] = row["cancelled_at"].isoformat()
        out["cancel_reason"] = row["cancel_reason"]
    return out


def _live_rows(conn: Connection, log_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(
            """SELECT * FROM work_log_photo WHERE work_log_id = :l AND cancelled_at IS NULL
               ORDER BY created_at, photo_id"""
        ),
        {"l": log_id},
    ).mappings()
    return [dict(r) for r in rows]


# ---- public functions (other modules: PD-33) --------------------------------------------------------------------

def list_photos(conn: Connection, work_log_id: uuid.UUID | str) -> list[dict[str, Any]]:
    """Public: the live (not cancelled) photos of a work log, API-shaped. 404 when the log is unknown."""
    scope = get_work_log_scope(conn, work_log_id)
    return [_present(r) for r in _live_rows(conn, scope.work_log_id)]


def count_live_photos(conn: Connection, work_log_id: uuid.UUID | str) -> int:
    """Public: non-cancelled photos of a work log (the 5-per-log limit counts exactly these)."""
    scope = get_work_log_scope(conn, work_log_id)
    return len(_live_rows(conn, scope.work_log_id))


# ---- upload -------------------------------------------------------------------------------------------------------

def check_may_add(conn: Connection, ctx: AuthzContext, scope: LogScope) -> None:
    """Author rule, cancelled log and closed period (in this order; permission was checked by the gate)."""
    if ctx.roles <= {"FIELD_WORKER"} and scope.user_id != ctx.user_id:
        raise _deny()
    if scope.is_cancelled:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 작업일지에는 사진을 등록할 수 없습니다.")
    _assert_open(conn, scope)


def _assert_open(conn: Connection, scope: LogScope) -> None:
    if scope.farm_business_id is None:
        raise _deny()
    close_guard.assert_open(
        conn, scope.farm_business_id, year_month=scope.log_date, crop_cycle_id=scope.crop_cycle_id
    )


def parse_channel(channel: str | None) -> str:
    if channel is None or not channel.strip():
        raise bad_field("channel", "required", "채널(channel)은 필수입니다(MOBILE 또는 PC)")
    if channel not in CHANNELS:
        raise bad_field("channel", "invalid_choice", "채널(channel)은 MOBILE 또는 PC여야 합니다")
    return channel


def parse_description(description: str | None) -> str | None:
    if description is None:
        return None
    value = description.strip()
    if not value:
        raise bad_field("description", "blank", "설명(description)을 보내려면 내용이 있어야 합니다")
    if len(value) > MAX_DESCRIPTION:
        raise bad_field("description", "too_long", f"설명은 {MAX_DESCRIPTION}자 이하여야 합니다")
    return value


def add_photo(
    conn: Connection, ctx: AuthzContext, scope: LogScope, *, data: bytes, channel: str, description: str | None,
    storage: LocalStorage,
) -> dict[str, Any]:
    """Validate and clean the image, take the limit under a lock, write the file, insert the row and audit it."""
    processed = files.process_image(data)  # 413 / 415 before anything is counted or written
    conn.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"work_log_photo:{scope.work_log_id}"}
    )
    live = _live_rows(conn, scope.work_log_id)
    if channel == "PC" and sum(1 for r in live if r["upload_channel"] == "PC") >= MAX_PC_PHOTOS:
        raise AppError(
            CONFLICT, f"PC에서는 작업일지당 사진을 {MAX_PC_PHOTOS}장까지 등록할 수 있습니다.",
            field_errors=[FieldError("channel", "PC_PHOTO_LIMIT", f"PC 채널 사진은 {MAX_PC_PHOTOS}장까지입니다")],
        )
    if len(live) >= MAX_PHOTOS:
        raise AppError(
            CONFLICT, f"작업일지당 사진은 {MAX_PHOTOS}장까지 등록할 수 있습니다.",
            field_errors=[FieldError("file", "PHOTO_LIMIT", f"사진은 최대 {MAX_PHOTOS}장입니다")],
        )
    key = files.make_relative_key(processed.extension)
    storage.write(key, processed.data)
    row = conn.execute(
        text(
            """INSERT INTO work_log_photo (work_log_id, user_id, file_url, description, upload_channel,
                                           created_by, updated_by)
               VALUES (:l, :u, :k, :d, :c, :u, :u) RETURNING *"""
        ),
        {"l": scope.work_log_id, "u": ctx.user_id, "k": key, "d": description, "c": channel},
    ).mappings().one()
    audit.record(
        conn, "work_log_photo", row["photo_id"], "CREATE", None,
        {k: audit.to_jsonable(v) for k, v in row.items()}, None, ctx.user_id, _role(ctx),
    )
    return _present(dict(row))


# ---- cancel -------------------------------------------------------------------------------------------------------

def cancel_photo(
    conn: Connection, ctx: AuthzContext, scope: LogScope, photo_id: uuid.UUID, body: Any
) -> dict[str, Any]:
    """Author of the log or adder of the photo, reason required, before close; no physical delete (ADR-0019/0087)."""
    photo = conn.execute(
        text("SELECT * FROM work_log_photo WHERE photo_id = :p AND work_log_id = :l"),
        {"p": photo_id, "l": scope.work_log_id},
    ).mappings().first()
    if photo is None:
        raise AppError(NOT_FOUND, "resource not found")
    if ctx.user_id not in (scope.user_id, photo["created_by"]):
        raise _deny()
    reason = cancel.require_reason(body)
    _assert_open(conn, scope)
    cancel.cancel_with_columns(
        conn, "work_log_photo", "photo_id", photo_id, reason=reason, actor_user=ctx.user_id, actor_role=_role(ctx)
    )
    row = conn.execute(
        text("SELECT * FROM work_log_photo WHERE photo_id = :p"), {"p": photo_id}
    ).mappings().one()
    return _present(dict(row))


def cancel_photos_for_work_log(
    conn: Connection, work_log_id: uuid.UUID | str, reason: str, actor_user: uuid.UUID, *, actor_role: str | None = None
) -> list[dict[str, Any]]:
    """Public (WO-209b, ADR-0176 section 5): cancel every live photo of a cancelled work log with the log's reason (set
    ``cancelled_at/by/cancel_reason``, one ``CANCEL`` audit row each; ``GET /files/{file_id}`` is 404 afterwards).
    Earlier cancelled photos keep their own reason. No permission or close check: the caller judged the work log. Same
    transaction as the caller; never commits. Returns the cancelled photos, API-shaped."""
    lid = work_log_id if isinstance(work_log_id, uuid.UUID) else uuid.UUID(str(work_log_id))
    ids = [
        uuid.UUID(str(r.photo_id))
        for r in conn.execute(
            text(
                """SELECT photo_id FROM work_log_photo WHERE work_log_id = :l AND cancelled_at IS NULL
                    ORDER BY created_at, photo_id FOR UPDATE"""
            ),
            {"l": lid},
        )
    ]
    done: list[dict[str, Any]] = []
    for pid in ids:
        cancel.cancel_with_columns(
            conn, "work_log_photo", "photo_id", pid, reason=reason, actor_user=actor_user, actor_role=actor_role
        )
        row = conn.execute(text("SELECT * FROM work_log_photo WHERE photo_id = :p"), {"p": pid}).mappings().one()
        done.append(_present(dict(row)))
    return done
