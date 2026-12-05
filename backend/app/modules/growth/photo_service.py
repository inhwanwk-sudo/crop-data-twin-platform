"""Add one photo to an existing growth observation (FR-GROW-01; ADR-0056, ADR-0150, ADR-0177 #1).

Rules: 5 live photos in total and at most 3 of channel PC (a 6th photo or a 4th PC photo is ``409 CONFLICT`` with
the field codes ``PHOTO_LIMIT`` / ``PC_PHOTO_LIMIT``, as for the disaster / work-log photos); ``channel``,
``description`` and the file are required. Check order: access (gate) -> own record -> format (400) -> close period ->
cancelled (409) -> image (413 / 415) -> limits (409) -> write. The service never commits.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.engine import Connection

from app.core import audit, close_guard, files
from app.core.errors import CONFLICT, INVALID_STATE_TRANSITION, AppError, FieldError
from app.core.permissions import AuthzContext
from app.integrations.storage import LocalStorage
from app.modules.growth import photos, rules, service


def parse_inputs(data: bytes | None, channel: Any, description: Any) -> tuple[str, str]:
    """Format checks of the upload (400): the channel, the description and a non-empty file."""
    chan = rules.parse_channel(channel)
    desc = rules.parse_description(description)
    if data is None:
        raise rules.missing("file", "파일")
    if not data:
        raise rules.bad("file", "required", "빈 파일은 등록할 수 없습니다")
    return chan, desc


# @trace FR-GROW-01
def add_photo(
    conn: Connection, ctx: AuthzContext, observation_id: uuid.UUID | str, *, data: bytes | None, channel: Any,
    description: Any, storage: LocalStorage,
) -> dict[str, Any]:
    scope = service.ensure_obs_access(conn, ctx, observation_id)
    service.assert_may_write_record(ctx, scope.created_by)
    chan, desc = parse_inputs(data, channel, description)
    assert data is not None
    farm = scope.farm_business_id
    assert farm is not None
    close_guard.assert_open(conn, farm, year_month=scope.observed_date, crop_cycle_id=scope.crop_cycle_id)
    if scope.is_cancelled:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 생육조사에는 사진을 등록할 수 없습니다.")
    image = files.process_image(data)  # 413 / 415 before anything is counted or written
    photos.lock_photos(conn, scope.observation_id)
    live = photos.live_rows(conn, scope.observation_id)
    if chan == "PC" and sum(1 for r in live if r["upload_channel"] == "PC") >= rules.MAX_PC_PHOTOS:
        raise AppError(
            CONFLICT, f"PC에서는 생육조사당 사진을 {rules.MAX_PC_PHOTOS}장까지 등록할 수 있습니다.",
            field_errors=[FieldError("channel", "PC_PHOTO_LIMIT", f"PC 채널 사진은 {rules.MAX_PC_PHOTOS}장까지입니다")],
        )
    if len(live) >= rules.MAX_PHOTOS:
        raise AppError(
            CONFLICT, f"생육조사당 사진은 {rules.MAX_PHOTOS}장까지 등록할 수 있습니다.",
            field_errors=[FieldError("file", "PHOTO_LIMIT", f"사진은 최대 {rules.MAX_PHOTOS}장입니다")],
        )
    pid = photos.insert_photo(conn, scope.observation_id, image, desc, chan, ctx.user_id, storage)
    row = next(r for r in photos.live_rows(conn, scope.observation_id) if str(r["photo_id"]) == str(pid))
    out = photos.present(row)
    audit.record(conn, "observation_photo", pid, "CREATE", None, out, None, ctx.user_id, service.actor_role(ctx))
    return out
