"""Photos of a growth observation, low level (FR-GROW-01; ADR-0056, 0084, 0087, 0150).

``observation_photo`` (DDL 001 + 14 + 21) is shared with the pest logs: a row names exactly one of
``growth_observation_id`` / ``pest_log_id``. This file touches only the ``growth_observation_id`` rows.
``file_id`` of the
API is the photo row's primary key ``photo_id`` (ADR-0157); the relative storage key never leaves the server. Nothing
here commits.
"""
from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import files
from app.integrations.storage import LocalStorage


def present(row: Any) -> dict[str, Any]:
    """API shape of a photo row: the primary key as ``file_id``; no storage key."""
    return {
        "file_id": str(row["photo_id"]),
        "growth_observation_id": None if row["growth_observation_id"] is None else str(row["growth_observation_id"]),
        "description": row["description"],
        "upload_channel": row["upload_channel"],
        "created_at": None if row["created_at"] is None else row["created_at"].isoformat(),
        "created_by": None if row["created_by"] is None else str(row["created_by"]),
    }


_COLS = "photo_id, growth_observation_id, description, upload_channel, created_at, created_by"


def live_rows(conn: Connection, obs_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(f"""SELECT {_COLS} FROM observation_photo WHERE growth_observation_id = :o AND cancelled_at IS NULL
                  ORDER BY created_at, photo_id"""),
        {"o": obs_id},
    ).mappings()
    return [dict(r) for r in rows]


def live_by_observation(conn: Connection, obs_ids: Iterable[uuid.UUID]) -> dict[str, list[dict[str, Any]]]:
    """The live photos of several observations at once, API-shaped, keyed by the observation id (text)."""
    ids = list(obs_ids)
    out: dict[str, list[dict[str, Any]]] = {str(i): [] for i in ids}
    if not ids:
        return out
    rows = conn.execute(
        text(f"""SELECT {_COLS} FROM observation_photo WHERE growth_observation_id = ANY(:ids) AND cancelled_at IS NULL
                  ORDER BY created_at, photo_id"""),
        {"ids": ids},
    ).mappings()
    for r in rows:
        out[str(r["growth_observation_id"])].append(present(r))
    return out


def lock_photos(conn: Connection, obs_id: uuid.UUID) -> None:
    """Serialise the limit check: two parallel uploads must not both take the last slot."""
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
                 {"k": f"observation_photo:growth:{obs_id}"})


def insert_photo(
    conn: Connection, obs_id: uuid.UUID, image: files.ProcessedImage, description: str, channel: str,
    user_id: uuid.UUID, storage: LocalStorage,
) -> uuid.UUID:
    key = files.make_relative_key(image.extension)
    storage.write(key, image.data)
    pid = conn.execute(
        text(
            """INSERT INTO observation_photo (growth_observation_id, file_url, description, upload_channel, created_by,
                                              created_at)
               VALUES (:o, :k, :d, :c, :u, clock_timestamp()) RETURNING photo_id"""
        ),
        {"o": obs_id, "k": key, "d": description, "c": channel, "u": user_id},
    ).scalar_one()
    return uuid.UUID(str(pid))
