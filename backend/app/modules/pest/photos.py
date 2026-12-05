"""Photos of a pest log, low level (FR-PEST-01; ADR-0056, ADR-0084, ADR-0087, ADR-0150, ADR-0157).

``observation_photo`` (DDL 001 + 14 + 21) is shared with the growth observations (WO-401): a row names exactly one of
``growth_observation_id`` / ``pest_log_id``. This file touches only the ``pest_log_id`` rows. ``file_id`` of the API is
the photo row's primary key (ADR-0157); the relative storage key never leaves the server. Nothing here commits.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import files
from app.integrations.storage import LocalStorage


def present(row: Any) -> dict[str, Any]:
    """API shape of a photo row: the primary key as ``file_id``; no storage key."""
    return {
        "file_id": str(row["photo_id"]),
        "pest_log_id": None if row["pest_log_id"] is None else str(row["pest_log_id"]),
        "upload_channel": row["upload_channel"],
        "description": row["description"],
        "created_at": None if row["created_at"] is None else row["created_at"].isoformat(),
        "created_by": None if row["created_by"] is None else str(row["created_by"]),
    }


def live_rows(conn: Connection, log_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(
            """SELECT photo_id, pest_log_id, upload_channel, description, created_at, created_by
                 FROM observation_photo WHERE pest_log_id = :l AND cancelled_at IS NULL
                ORDER BY created_at, photo_id"""
        ),
        {"l": log_id},
    ).mappings()
    return [dict(r) for r in rows]


def list_photos(conn: Connection, log_id: uuid.UUID) -> list[dict[str, Any]]:
    """The live (not cancelled) photos of a log, API-shaped."""
    return [present(r) for r in live_rows(conn, log_id)]


def lock_log_photos(conn: Connection, log_id: uuid.UUID) -> None:
    """Serialise the limit check: two parallel uploads must not both take the last slot."""
    conn.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"observation_photo:pest:{log_id}"}
    )


def insert_photo(
    conn: Connection, log_id: uuid.UUID, image: files.ProcessedImage, channel: str, description: str,
    user_id: uuid.UUID, storage: LocalStorage,
) -> uuid.UUID:
    """Write the file and insert the row (``created_at`` from the clock so the order of uploads is kept)."""
    key = files.make_relative_key(image.extension)
    storage.write(key, image.data)
    pid = conn.execute(
        text(
            """INSERT INTO observation_photo (pest_log_id, file_url, description, upload_channel, created_by,
                                          created_at)
               VALUES (:l, :k, :d, :c, :u, clock_timestamp()) RETURNING photo_id"""
        ),
        {"l": log_id, "k": key, "d": description, "c": channel, "u": user_id},
    ).scalar_one()
    return uuid.UUID(str(pid))
