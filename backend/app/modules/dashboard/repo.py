"""Read-only lookups of the dashboard (the grouping dimensions and work-log counts; WO-309).

The crop-cycle module has no public listing function yet, so the cycles of an account and season year are read here
(RESULT-WO-309 asks for a public one). Money never comes from this file: it comes from the owning modules' batch
functions (ADR-0183).
"""
from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection


def list_cycles(conn: Connection, farm: uuid.UUID, year: int) -> list[dict[str, Any]]:
    """Cycles of the account and season year with their field / crop names, cancelled cycles left out."""
    rows = conn.execute(
        text(
            """SELECT cc.crop_cycle_id, cc.field_id, f.name AS field_name, cc.crop_id, cm.name AS crop_name, cc.status
                 FROM crop_cycle cc JOIN field f ON f.field_id = cc.field_id
                 JOIN crop_master cm ON cm.crop_id = cc.crop_id
                WHERE COALESCE(cc.farm_business_id, f.farm_business_id) = :farm AND cc.season_year = :year
                  AND cc.status <> 'CANCELLED'
                ORDER BY cc.crop_cycle_id"""
        ),
        {"farm": farm, "year": year},
    ).mappings()
    return [{**dict(r), "field_id": str(r["field_id"]), "crop_id": str(r["crop_id"])} for r in rows]


def live_log_counts(conn: Connection, cycle_ids: Sequence[str], user_id: uuid.UUID | None = None) -> dict[str, int]:
    """Work logs that are not cancelled, per cycle (only those of ``user_id`` when given)."""
    if not cycle_ids:
        return {}
    rows = conn.execute(
        text(
            """SELECT crop_cycle_id, count(*) AS n FROM work_log
                WHERE crop_cycle_id = ANY(CAST(:ids AS text[])) AND cancelled_at IS NULL
                  AND (CAST(:uid AS uuid) IS NULL OR user_id = :uid)
                GROUP BY crop_cycle_id"""
        ),
        {"ids": list(cycle_ids), "uid": user_id},
    )
    return {r[0]: int(r[1]) for r in rows}
