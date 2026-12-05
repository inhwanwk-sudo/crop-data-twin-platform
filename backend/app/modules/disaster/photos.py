"""Evidence photos of a disaster log, low level (FR-DISASTER-01; ADR-0084, 0087, 0104, 0106, 0150).

``evidence_photo`` (DDL 11 + 14) is shared with the stock-event evidence of the storage module: a row names exactly
one of ``disaster_log_id`` / ``inventory_txn_id``. This file touches only the ``disaster_log_id`` rows. ``file_id`` of
the API is the photo row's primary key (ADR-0157); the relative storage key never leaves the server. The service
never commits.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import files
from app.integrations.storage import LocalStorage
from app.modules.disaster import rules


def present(row: Any) -> dict[str, Any]:
    """API shape of a photo row: the primary key as ``file_id``; no storage key."""
    return {
        "file_id": str(row["evidence_photo_id"]),
        "disaster_log_id": None if row["disaster_log_id"] is None else str(row["disaster_log_id"]),
        "upload_channel": row["upload_channel"],
        "description": row.get("description") if isinstance(row, dict) else row["description"],
        "created_at": None if row["created_at"] is None else row["created_at"].isoformat(),
        "created_by": None if row["created_by"] is None else str(row["created_by"]),
    }


def live_rows(conn: Connection, log_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(
            """SELECT evidence_photo_id, disaster_log_id, upload_channel, description, created_at, created_by
                 FROM evidence_photo WHERE disaster_log_id = :l AND cancelled_at IS NULL
                ORDER BY created_at, evidence_photo_id"""
        ),
        {"l": log_id},
    ).mappings()
    return [dict(r) for r in rows]


def list_photos(conn: Connection, log_id: uuid.UUID) -> list[dict[str, Any]]:
    """The live (not cancelled) evidence photos of a log, API-shaped."""
    return [present(r) for r in live_rows(conn, log_id)]


def process_all(uploads: list[bytes]) -> list[files.ProcessedImage]:
    """Validate and clean every image BEFORE anything is written (413 / 415 leave no row and no file)."""
    out = []
    for data in uploads:
        if not data:
            raise rules.bad("evidence_photos", "empty_file", "빈 파일은 등록할 수 없습니다")
        out.append(files.process_image(data))
    return out


def lock_log_photos(conn: Connection, log_id: uuid.UUID) -> None:
    """Serialise the limit check: two parallel uploads must not both take the last slot."""
    key = f"evidence_photo:disaster:{log_id}"
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": key})


def insert_photos(
    conn: Connection, log_id: uuid.UUID, processed: list[files.ProcessedImage], channel: str, user_id: uuid.UUID,
    storage: LocalStorage, description: str | None = None,
) -> list[uuid.UUID]:
    """Write the files and insert one row each (``created_at`` from the clock so the order of a batch is kept).
    ``description`` is stored in ``evidence_photo.description`` (DDL 29; QA-D-091 / ADR-0182 decision 4)."""
    ids: list[uuid.UUID] = []
    for image in processed:
        key = files.make_relative_key(image.extension)
        storage.write(key, image.data)
        pid = conn.execute(
            text(
                """INSERT INTO evidence_photo (disaster_log_id, file_url, upload_channel, description, created_by,
                                              created_at)
                   VALUES (:l, :k, :c, :d, :u, clock_timestamp()) RETURNING evidence_photo_id"""
            ),
            {"l": log_id, "k": key, "c": channel, "d": description, "u": user_id},
        ).scalar_one()
        ids.append(uuid.UUID(str(pid)))
    return ids
