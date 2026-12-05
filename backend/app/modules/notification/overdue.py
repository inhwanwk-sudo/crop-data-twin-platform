"""Overdue work plans: the query behind ``GET /work-plans/overdue`` and the ``overdue_plan_alert`` scan
(FR-PLAN-06; ADR-0052, ADR-0064, ADR-0083, ADR-0173).

A plan is overdue when its ``planned_date`` is before today (Asia/Seoul), its status is not COMPLETED/CANCELLED and no
live (non-cancelled) ``work_log`` is linked to it. The scan marks a PLANNED plan DELAYED (through the work-plan module's
public ``mark_delayed``) and creates ONE notification for its assignee; the unique index of DDL 25 makes a second one
impossible, also across several worker processes. Plans of a season-closed cycle cannot change status (ADR-0043) and
are skipped. Reading ``work_plan``/``work_log`` rows here is read-only; every write goes through the owning module.
"""
from __future__ import annotations

import logging
import uuid
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import AppError
from app.modules.notification import repo, rules
from app.modules.work_plan import mark_delayed

log = logging.getLogger(__name__)

SEOUL = ZoneInfo("Asia/Seoul")

_BASE = """
  FROM work_plan wp
  JOIN work_code wc ON wc.work_code_id = wp.work_code_id
  JOIN crop_cycle cc ON cc.crop_cycle_id = wp.crop_cycle_id
  JOIN field f ON f.field_id = cc.field_id
 WHERE wp.planned_date < :today
   AND wp.status NOT IN ('COMPLETED', 'CANCELLED')
   AND NOT EXISTS (SELECT 1 FROM work_log wl WHERE wl.work_plan_id = wp.work_plan_id AND wl.cancelled_at IS NULL)
"""


def seoul_today(now: datetime) -> date:
    return now.astimezone(SEOUL).date()


def list_overdue_plans(
    conn: Connection, *, today: date, farm_ids: Collection[uuid.UUID], restricted_farm_ids: Collection[uuid.UUID] = (),
    user_id: uuid.UUID | None = None, crop_cycle_id: str | None = None,
) -> list[dict[str, object]]:
    """Overdue plans of the given accounts, most overdue first. In a ``restricted_farm_ids`` account (FIELD_WORKER,
    ASSIGNED_FIELDS) only the caller's own plans of cycles with a current assignment are returned. No money field."""
    if not farm_ids:
        return []
    rows = conn.execute(
        text(
            """SELECT wp.work_plan_id, wp.crop_cycle_id, wc.work_code, wc.work_name, wp.planned_date, wp.assignee_id,
                      wp.status, CAST(:today AS date) - wp.planned_date AS overdue_days, cc.field_id """
            + _BASE
            + """ AND COALESCE(cc.farm_business_id, f.farm_business_id) = ANY(CAST(:farms AS uuid[]))
                  AND (CAST(:cycle AS text) IS NULL OR wp.crop_cycle_id = :cycle)
                  AND (COALESCE(cc.farm_business_id, f.farm_business_id) <> ALL(CAST(:restricted AS uuid[]))
                       OR (wp.assignee_id = :uid
                           AND EXISTS (SELECT 1 FROM field_assignment fa WHERE fa.crop_cycle_id = wp.crop_cycle_id
                                                  AND fa.user_id = :uid AND fa.revoked_at IS NULL)))
                ORDER BY overdue_days DESC, wp.work_plan_id"""
        ),
        {"today": today, "farms": [str(x) for x in farm_ids], "restricted": [str(x) for x in restricted_farm_ids],
         "cycle": crop_cycle_id, "uid": user_id},
    ).mappings()
    return [
        {
            "work_plan_id": str(r["work_plan_id"]), "crop_cycle_id": r["crop_cycle_id"], "work_code": r["work_code"],
            "work_name": r["work_name"], "planned_date": r["planned_date"].isoformat(),
            "assignee_id": None if r["assignee_id"] is None else str(r["assignee_id"]), "status": r["status"],
            "overdue_days": int(r["overdue_days"]),
        }
        for r in rows
    ]


@dataclass
class ScanResult:
    found: int = 0
    delayed: int = 0
    notified: int = 0
    skipped: int = 0  # plans that could not be processed (closed season etc.), the scan goes on


def scan_overdue_plans(conn: Connection, now: datetime) -> ScanResult:
    """The body of ``overdue_plan_alert`` (ADR-0083): see the module docstring. Idempotent per plan and assignee."""
    today = seoul_today(now)
    plans = conn.execute(
        text(
            """SELECT wp.work_plan_id, wp.crop_cycle_id, wc.work_name, wp.planned_date, wp.assignee_id, wp.status,
                      cc.field_id, CAST(:today AS date) - wp.planned_date AS overdue_days """
            + _BASE
            + " ORDER BY wp.planned_date, wp.work_plan_id"
        ),
        {"today": today},
    ).mappings().all()
    result = ScanResult(found=len(plans))
    for p in plans:
        try:
            with conn.begin_nested():  # one plan's failure must not undo the others
                if p["status"] == "PLANNED":
                    mark_delayed(conn, work_plan_id=p["work_plan_id"], actor_user=None, actor_role="SYSTEM")
                    result.delayed += 1
                if p["assignee_id"] is None:
                    continue  # nobody to notify; the plan is DELAYED and shows up in GET /work-plans/overdue
                if not repo.is_active_user(conn, p["assignee_id"]):
                    continue
                days = int(p["overdue_days"])
                created = repo.create_notification(
                    conn, recipient_user_id=p["assignee_id"], trigger_domain=rules.OVERDUE_DOMAIN,
                    notification_type=rules.OVERDUE_TYPE, related_entity_type="work_plan",
                    related_entity_id=p["work_plan_id"], field_id=p["field_id"],
                    message=rules.overdue_message(p["work_name"], p["planned_date"], days),
                    related_data={"work_plan_id": str(p["work_plan_id"]), "crop_cycle_id": p["crop_cycle_id"],
                                  "planned_date": p["planned_date"].isoformat(), "overdue_days": days},
                    dedupe=True,
                )
                if created is not None:
                    result.notified += 1
        except AppError as exc:
            result.skipped += 1
            log.info("overdue_plan_alert skipped a plan: %s", exc.error_code)
    log.info(
        "overdue_plan_alert found=%s delayed=%s notified=%s skipped=%s", result.found, result.delayed, result.notified,
        result.skipped,
    )
    return result
