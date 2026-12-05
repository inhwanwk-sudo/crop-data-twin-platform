"""Work-plan logic (FR-PLAN-01, FR-PLAN-02, FR-PLAN-05; ADR-0004/0019/0043/0051/0052/0064/0096/0108/0142/0168).

The service never commits: the router commits once so the plan row, its ``work_plan_history`` rows and the
``audit_log`` row go together. Crop cycles are reached only through the public functions of ``app.modules.crop_cycle``
(PD-33). Money fields: ``expected_cost_amount`` is hidden from FIELD_WORKER (RESULT-WO-202 assumption A-5).

Assumptions (RESULT-WO-202 section 5, auto-approved conservative defaults):
* An assignee must be a candidate (ADR-0096/0108/0168): a current ``field_assignment`` row on THIS cycle, an active
  membership of the cycle's account, and an active role FIELD_WORKER or FARM_MANAGER there. A non-candidate is 422
  ``UNPROCESSABLE`` (API spec Core v1.26 section 0.0.15 C; the case TC-FR-PLAN-02-12 text says 400, reported).
* A plan is "executed" when a non-cancelled ``work_log`` is linked to it: reassignment is then 409 (TC-FR-PLAN-05-09).
* PATCH needs PLANNED or DELAYED; the reason is mandatory on PATCH, cancel and reassign (ADR-0182 #1).
* Plan writes check the season lock of their cycle (``close_guard`` ``crop_cycle_id``); plans have no month of their
  own in the monthly close list (ADR-0069/0070).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, cast
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, cancel, close_guard
from app.core.errors import (
    INVALID_QUERY,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    UNPROCESSABLE,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, authorize
from app.core.sensitive import must_hide_sensitive
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.work_plan import rules, schemas
from app.modules.work_plan.rules import STATUSES

_DENIED = "접근 권한이 없습니다"
COST_FIELDS = frozenset({"expected_cost_amount"})  # hidden from FIELD_WORKER (assumption A-5)

_SELECT = """SELECT wp.*, wc.work_code, wc.work_name
  FROM work_plan wp JOIN work_code wc ON wc.work_code_id = wp.work_code_id"""

_ASSIGNED = """EXISTS (SELECT 1 FROM field_assignment fa WHERE fa.crop_cycle_id = wp.crop_cycle_id
                       AND fa.user_id = :uid AND fa.revoked_at IS NULL)"""


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _json(row: dict[str, Any]) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in row.items()}


def actor_role(ctx: AuthzContext) -> str | None:
    for r in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT",
              "SYS_ADMIN"):
        if r in ctx.roles:
            return r
    return None


def must_hide_cost(ctx: AuthzContext) -> bool:
    """True when the caller's granting roles are FIELD_WORKER only (the cost estimate is not shown, assumption A-5)."""
    return must_hide_sensitive(ctx.roles)


def _txt(v: Any) -> str | None:
    """History text of a value: ISO date, plain decimal without trailing zeros, text as is."""
    if v is None:
        return None
    if isinstance(v, Decimal):
        return format(v.normalize(), "f")
    if isinstance(v, date):
        return v.isoformat()
    return str(v)


def _same(old: Any, new: Any) -> bool:
    if old is None or new is None:
        return old is new
    if isinstance(old, Decimal | int | float) or isinstance(new, Decimal | int | float):
        return Decimal(str(old)) == Decimal(str(new))
    return bool(old == new)


# ---- reads ----------------------------------------------------------------------------------------------------------

def _plan_uuid(plan_id: uuid.UUID | str) -> uuid.UUID:
    if isinstance(plan_id, uuid.UUID):
        return plan_id
    try:
        return uuid.UUID(str(plan_id))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def fetch_plan(conn: Connection, plan_id: uuid.UUID | str, *, lock: bool = False) -> dict[str, Any]:
    """The plan row with work code and name; ``NOT_FOUND`` when unknown. ``lock`` locks the plan row."""
    pid = _plan_uuid(plan_id)
    if lock:
        conn.execute(text("SELECT 1 FROM work_plan WHERE work_plan_id = :p FOR UPDATE"), {"p": pid})
    r = conn.execute(text(_SELECT + " WHERE wp.work_plan_id = :p"), {"p": pid}).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def get_work_plan(conn: Connection, work_plan_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: the plan as an API-shaped dict (JSON-safe values). 404 when unknown or not a plan id."""
    return _json(fetch_plan(conn, work_plan_id))


def list_cycle_plans(conn: Connection, crop_cycle_id: str, *, include_cancelled: bool = False) -> list[dict[str, Any]]:
    """Public: the plans of one crop cycle ordered by planned date (KPI use, FR-PLAN-04). Cancelled plans are left out
    unless ``include_cancelled``. All fields are returned: the caller applies the field-level rules of its endpoint."""
    rows = conn.execute(
        text(
            _SELECT + """ WHERE wp.crop_cycle_id = :c AND (:inc OR wp.status <> 'CANCELLED')
                          ORDER BY wp.planned_date, wp.work_plan_id"""
        ),
        {"c": crop_cycle_id, "inc": include_cancelled},
    ).mappings()
    return [_json(dict(r)) for r in rows]


def list_plans_of_cycles(
    conn: Connection, crop_cycle_ids: list[str], *, assignee_id: uuid.UUID | None = None
) -> dict[str, list[dict[str, Any]]]:
    """Public (ADR-0183, WO-438): ``list_cycle_plans`` for many cycles in ONE statement (no N+1; the dashboard). Live
    plans only, ordered by planned date like the single-cycle form; every given id is a key (empty list when it has no
    plan). ``assignee_id`` keeps only the plans assigned to that user."""
    out: dict[str, list[dict[str, Any]]] = {cid: [] for cid in crop_cycle_ids}
    if not out:
        return out
    rows = conn.execute(
        text(
            _SELECT + """ WHERE wp.crop_cycle_id = ANY(CAST(:ids AS text[])) AND wp.status <> 'CANCELLED'
                          AND (CAST(:uid AS uuid) IS NULL OR wp.assignee_id = :uid)
                          ORDER BY wp.planned_date, wp.work_plan_id"""
        ),
        {"ids": list(out), "uid": assignee_id},
    ).mappings()
    for r in rows:
        out[r["crop_cycle_id"]].append(_json(dict(r)))
    return out


def is_assignee_candidate(
    conn: Connection, crop_cycle_id: str, farm_business_id: uuid.UUID, user_id: uuid.UUID
) -> bool:
    """Public: ADR-0096/0108/0168 candidate rule. True when the user has a current (not revoked) assignment on this
    cycle, an ACTIVE membership of the account and an active FIELD_WORKER or FARM_MANAGER role in it."""
    row = conn.execute(
        text(
            """SELECT 1
                 FROM field_assignment fa
                 JOIN app_user u ON u.app_user_id = fa.user_id AND u.is_active
                 JOIN user_farm_business ub ON ub.user_id = fa.user_id AND ub.farm_business_id = :farm
                                           AND ub.status = 'ACTIVE'
                 JOIN user_farm_role ur ON ur.user_id = fa.user_id AND ur.farm_business_id = :farm
                                       AND ur.revoked_at IS NULL AND ur.role_code = ANY(CAST(:roles AS text[]))
                WHERE fa.crop_cycle_id = :c AND fa.user_id = :u AND fa.revoked_at IS NULL
                LIMIT 1"""
        ),
        {"farm": farm_business_id, "roles": list(rules.CANDIDATE_ROLES), "c": crop_cycle_id, "u": user_id},
    ).first()
    return row is not None


def _farm_of_cycle(conn: Connection, crop_cycle_id: str) -> uuid.UUID:
    try:
        farm = get_cycle_scope(conn, crop_cycle_id).farm_business_id
    except AppError as exc:
        raise _deny() from exc
    if farm is None:
        raise _deny()
    return farm


def _check_assignee(conn: Connection, field: str, crop_cycle_id: str, farm: uuid.UUID, user_id: uuid.UUID) -> None:
    if not is_assignee_candidate(conn, crop_cycle_id, farm, user_id):
        raise AppError(
            UNPROCESSABLE, "담당자는 이 작형에 현재 배정된 작업자(FIELD_WORKER) 또는 관리자(FARM_MANAGER)여야 합니다.",
            field_errors=[FieldError(field, "not_a_candidate", "이 작형에 배정된 작업자·관리자가 아닙니다")],
        )


# ---- list ------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class ListQuery:
    crop_cycle_id: str | None
    assignee_id: uuid.UUID | None
    planned_date: date | None
    date_from: date | None
    date_to: date | None
    status: str | None


def _invalid(field: str, message: str) -> AppError:
    return AppError(INVALID_QUERY, message, field_errors=[FieldError(field, "invalid_value", message)])


def _q_date(field: str, raw: str | None) -> date | None:
    if raw is None:
        return None
    try:
        if len(raw) != 10:  # date.fromisoformat also reads compact forms such as 20270510
            raise ValueError(raw)
        return date.fromisoformat(raw)
    except ValueError:
        raise _invalid(field, f"{field} must be YYYY-MM-DD") from None


def parse_list_query(
    *, crop_cycle_id: str | None, assignee_id: str | None, planned_date: str | None, date_from: str | None,
    date_to: str | None, status: str | None,
) -> ListQuery:
    """Validate the GET /work-plans query (API spec: a wrong parameter is 400 ``INVALID_QUERY``)."""
    if crop_cycle_id is not None and not schemas.CYCLE_ID_RE.match(crop_cycle_id):
        raise _invalid("crop_cycle_id", "crop_cycle_id has an invalid format")
    who: uuid.UUID | None = None
    if assignee_id is not None:
        try:
            who = uuid.UUID(assignee_id)
        except ValueError:
            raise _invalid("assignee_id", "assignee_id must be a UUID") from None
    if status is not None and status not in STATUSES:
        raise _invalid("status", "status must be one of " + ", ".join(STATUSES))
    day, dfrom, dto = _q_date("planned_date", planned_date), _q_date("from", date_from), _q_date("to", date_to)
    if day is not None and (dfrom is not None or dto is not None):
        raise _invalid("planned_date", "planned_date cannot be combined with from/to")
    if dfrom is not None and dto is not None and dfrom > dto:
        raise _invalid("from", "from must not be after to")
    return ListQuery(crop_cycle_id, who, day, dfrom, dto, status)


def list_plans(conn: Connection, ctx: AuthzContext, farm: uuid.UUID, q: ListQuery) -> list[dict[str, Any]]:
    """The plans of an account in the caller's scope. FIELD_WORKER (ASSIGNED_FIELDS): only own plans of cycles with a
    current assignment; naming another assignee is 403. Cancelled plans are left out unless ``status=CANCELLED``."""
    restricted = farm in ctx.restricted_farm_ids
    assignee = q.assignee_id
    if restricted:
        if assignee is not None and assignee != ctx.user_id:
            raise _deny()
        assignee = ctx.user_id
    rows = conn.execute(
        text(
            _SELECT
            + f""" JOIN crop_cycle cc ON cc.crop_cycle_id = wp.crop_cycle_id
                   JOIN field f ON f.field_id = cc.field_id
                  WHERE COALESCE(cc.farm_business_id, f.farm_business_id) = :farm
                    AND (CAST(:cycle AS text) IS NULL OR wp.crop_cycle_id = :cycle)
                    AND (CAST(:assignee AS uuid) IS NULL OR wp.assignee_id = :assignee)
                    AND (CAST(:day AS date) IS NULL OR wp.planned_date = :day)
                    AND (CAST(:dfrom AS date) IS NULL OR wp.planned_date >= :dfrom)
                    AND (CAST(:dto AS date) IS NULL OR wp.planned_date <= :dto)
                    AND ((CAST(:st AS text) IS NULL AND wp.status <> 'CANCELLED') OR wp.status = :st)
                    AND (NOT :restricted OR {_ASSIGNED})
                  ORDER BY wp.planned_date, wp.work_plan_id"""
        ),
        {"farm": farm, "cycle": q.crop_cycle_id, "assignee": assignee, "day": q.planned_date, "dfrom": q.date_from,
         "dto": q.date_to, "st": q.status, "restricted": restricted, "uid": ctx.user_id},
    ).mappings()
    return [_json(dict(r)) for r in rows]


def list_history(conn: Connection, plan_id: uuid.UUID | str, *, hide_cost: bool) -> dict[str, Any]:
    pid = _plan_uuid(plan_id)
    rows = conn.execute(
        text(
            """SELECT history_id, work_plan_id, changed_field, before_value, after_value, reason, changed_by,
                      changed_at
                 FROM work_plan_history WHERE work_plan_id = :p ORDER BY changed_at, history_id"""
        ),
        {"p": pid},
    ).mappings()
    items = [_json(dict(r)) for r in rows if not (hide_cost and r["changed_field"] in COST_FIELDS)]
    return {"work_plan_id": str(pid), "items": items}


def _history(
    conn: Connection, plan_id: uuid.UUID, field: str, before: str | None, after: str | None, reason: str | None,
    actor_user: uuid.UUID | None,
) -> None:
    conn.execute(
        text(
            """INSERT INTO work_plan_history (work_plan_id, changed_field, before_value, after_value, reason,
                                              changed_by, changed_at)
               VALUES (:p, :f, :b, :a, :r, :u, clock_timestamp())"""
        ),
        {"p": plan_id, "f": field, "b": before, "a": after, "r": reason, "u": actor_user},
    )


# ---- create (FR-PLAN-01) ---------------------------------------------------------------------------------------------

def create_plan(conn: Connection, ctx: AuthzContext, body: schemas.PlanCreate) -> dict[str, Any]:
    """The cycle decides the account. ``ctx`` came from a farm-agnostic or farm-named permission check; it is judged
    again for the cycle's account (a named account must be the cycle's, an unknown cycle is the same 403)."""
    cycle_id = body.crop_cycle_id
    farm = _farm_of_cycle(conn, cycle_id)
    if ctx.farm_business_id is not None and ctx.farm_business_id != farm:
        raise _deny()
    ctx_farm = authorize(conn, ctx.user_id, "WORK_PLAN_CREATE", farm)
    ensure_cycle_access(conn, ctx_farm, cycle_id)
    conn.execute(text("SELECT 1 FROM crop_cycle WHERE crop_cycle_id = :c FOR SHARE"), {"c": cycle_id})
    status = get_cycle_scope(conn, cycle_id).status
    if status in rules.CYCLE_STATUSES_WITHOUT_NEW_PLANS:
        raise AppError(INVALID_STATE_TRANSITION, f"작형 상태({status})에서는 작업계획을 등록할 수 없습니다.")
    close_guard.assert_open(conn, farm, crop_cycle_id=cycle_id)
    code = conn.execute(
        text("SELECT is_active FROM work_code WHERE work_code_id = :w"), {"w": body.work_code_id}
    ).first()
    if code is None or not code.is_active:
        raise _bad("work_code_id", "invalid_reference", "표준 작업코드가 아니거나 사용할 수 없는 코드입니다")
    if body.assignee_id is not None:
        _check_assignee(conn, "assignee_id", cycle_id, farm, body.assignee_id)
    pid = conn.execute(
        text(
            """INSERT INTO work_plan (crop_cycle_id, work_code_id, planned_date, target_quantity, target_unit,
                                      expected_cost_amount, assignee_id, created_by, updated_by)
               VALUES (:c, :w, :d, :q, :unit, :cost, :a, :u, :u) RETURNING work_plan_id"""
        ),
        {"c": cycle_id, "w": body.work_code_id, "d": body.planned_date, "q": body.target_quantity,
         "unit": body.target_unit, "cost": body.expected_cost_amount, "a": body.assignee_id, "u": ctx.user_id},
    ).scalar_one()
    after = _json(fetch_plan(conn, pid))
    audit.record(conn, "work_plan", uuid.UUID(str(pid)), "CREATE", None, after, None, ctx.user_id, actor_role(ctx_farm))
    return after


# ---- update (FR-PLAN-02) ---------------------------------------------------------------------------------------------

def update_plan(
    conn: Connection, ctx: AuthzContext, plan_id: uuid.UUID | str, body: schemas.PlanPatch
) -> dict[str, Any]:
    reason = cancel.require_reason(body)  # QA-D-090 / ADR-0182 decision 1: a correction always carries its reason
    changes: dict[str, Any] = {k: getattr(body, k) for k in rules.PATCH_FIELDS if k in body.model_fields_set}
    for required in ("planned_date", "target_quantity"):
        if required in changes and changes[required] is None:
            raise _bad(required, "null_not_allowed", f"{required} 는 비울 수 없습니다")
    if not changes:
        raise _bad(
            "body", "nothing_to_change",
            "변경할 값(planned_date, target_quantity, target_unit, expected_cost_amount)이 없습니다. "
            "담당자 변경은 reassign 을 사용하세요",
        )
    before = fetch_plan(conn, plan_id, lock=True)
    pid = uuid.UUID(str(before["work_plan_id"]))
    close_guard.assert_open(conn, _farm_of_cycle(conn, before["crop_cycle_id"]), crop_cycle_id=before["crop_cycle_id"])
    if before["status"] not in rules.EDITABLE_FROM:
        raise AppError(INVALID_STATE_TRANSITION, f"현재 계획 상태({before['status']})에서는 수정할 수 없습니다.")
    diff = {k: v for k, v in changes.items() if not _same(before.get(k), v)}
    if not diff:
        return _json(before)
    # FR-PLAN-06 / RESULT-WO-202 open item 8: a DELAYED plan moved to today or later is no longer late -> PLANNED.
    back_to_planned = (
        before["status"] == "DELAYED" and "planned_date" in diff and diff["planned_date"] >= today_seoul()
    )
    column_changes: dict[str, Any] = {**diff, "status": "PLANNED"} if back_to_planned else dict(diff)
    sets = ", ".join(f"{k} = :{k}" for k in column_changes)
    conn.execute(
        text(f"UPDATE work_plan SET {sets}, updated_at = now(), updated_by = :u WHERE work_plan_id = :p"),
        {**column_changes, "u": ctx.user_id, "p": pid},
    )
    for k in rules.PATCH_FIELDS:
        if k in diff:
            _history(conn, pid, k, _txt(before.get(k)), _txt(diff[k]), reason, ctx.user_id)
    if back_to_planned:
        _history(conn, pid, "status", "DELAYED", "PLANNED", reason or "예정일 변경으로 지연 해소", ctx.user_id)
    after = _json(fetch_plan(conn, pid))
    audit.record(conn, "work_plan", pid, "UPDATE", _json(before), after, reason, ctx.user_id, actor_role(ctx))
    return after


# ---- cancel (FR-PLAN-02) ---------------------------------------------------------------------------------------------

def cancel_plan(conn: Connection, ctx: AuthzContext, plan_id: uuid.UUID | str, reason: str) -> dict[str, Any]:
    before = fetch_plan(conn, plan_id, lock=True)
    pid = uuid.UUID(str(before["work_plan_id"]))
    close_guard.assert_open(conn, _farm_of_cycle(conn, before["crop_cycle_id"]), crop_cycle_id=before["crop_cycle_id"])
    cancel.cancel_with_status(  # pattern A: status CANCELLED, audit action CANCEL, never a delete (ADR-0019)
        conn, "work_plan", "work_plan_id", pid, status_column="status", to_status="CANCELLED",
        allowed_from=rules.CANCELLABLE_FROM, reason=reason, actor_user=ctx.user_id, actor_role=actor_role(ctx),
    )
    conn.execute(text("UPDATE work_plan SET updated_by = :u WHERE work_plan_id = :p"), {"u": ctx.user_id, "p": pid})
    _history(conn, pid, "status", before["status"], "CANCELLED", reason.strip(), ctx.user_id)
    return _json(fetch_plan(conn, pid))


# ---- reassign (FR-PLAN-05, ADR-0051) ---------------------------------------------------------------------------------

def reassign_plan(
    conn: Connection, ctx: AuthzContext, plan_id: uuid.UUID | str, body: schemas.ReassignBody
) -> dict[str, Any]:
    """Changes ``work_plan.assignee_id`` only. ``work_log`` is never read for writing here (ADR-0051)."""
    before = fetch_plan(conn, plan_id, lock=True)
    pid = uuid.UUID(str(before["work_plan_id"]))
    cycle_id = before["crop_cycle_id"]
    farm = _farm_of_cycle(conn, cycle_id)
    close_guard.assert_open(conn, farm, crop_cycle_id=cycle_id)
    if before["status"] not in rules.REASSIGNABLE_FROM:
        raise AppError(INVALID_STATE_TRANSITION, f"현재 계획 상태({before['status']})에서는 재할당할 수 없습니다.")
    if conn.execute(
        text("SELECT 1 FROM work_log WHERE work_plan_id = :p AND cancelled_at IS NULL LIMIT 1"), {"p": pid}
    ).first():
        raise AppError(
            INVALID_STATE_TRANSITION,
            "이미 작업일지가 등록된 계획은 재할당할 수 없습니다(작성자는 정정 절차로만 바꿉니다).",
        )
    new = body.new_assignee_id
    if before["assignee_id"] is not None and uuid.UUID(str(before["assignee_id"])) == new:
        raise _bad("new_assignee_id", "unchanged", "현재 담당자와 같습니다")
    _check_assignee(conn, "new_assignee_id", cycle_id, farm, new)
    conn.execute(
        text("UPDATE work_plan SET assignee_id = :a, updated_at = now(), updated_by = :u WHERE work_plan_id = :p"),
        {"a": new, "u": ctx.user_id, "p": pid},
    )
    _history(conn, pid, "assignee_id", _txt(before["assignee_id"]), str(new), body.reason, ctx.user_id)
    after = _json(fetch_plan(conn, pid))
    audit.record(conn, "work_plan", pid, "UPDATE", _json(before), after, body.reason, ctx.user_id, actor_role(ctx))
    return after


# ---- completion transitions for the work-log module (ADR-0064) -------------------------------------------------------

def _transition(
    conn: Connection, plan_id: uuid.UUID | str, *, allowed_from: tuple[str, ...], to_status: str, reason: str,
    actor_user: uuid.UUID | None, actor_role_code: str | None,
) -> dict[str, Any]:
    before = fetch_plan(conn, plan_id, lock=True)
    pid = uuid.UUID(str(before["work_plan_id"]))
    close_guard.assert_open(conn, _farm_of_cycle(conn, before["crop_cycle_id"]), crop_cycle_id=before["crop_cycle_id"])
    if before["status"] not in allowed_from:
        raise AppError(
            INVALID_STATE_TRANSITION, f"계획 상태를 {before['status']}에서 {to_status}(으)로 바꿀 수 없습니다.",
        )
    conn.execute(
        text("UPDATE work_plan SET status = :s, updated_at = now(), updated_by = :u WHERE work_plan_id = :p"),
        {"s": to_status, "u": actor_user, "p": pid},
    )
    _history(conn, pid, "status", before["status"], to_status, reason, actor_user)
    after = _json(fetch_plan(conn, pid))
    # performed_by is nullable (DDL): a system actor (the overdue batch) leaves it empty
    audit.record(conn, "work_plan", pid, "UPDATE", _json(before), after, reason, cast(uuid.UUID, actor_user),
                 actor_role_code)
    return after


def today_seoul() -> date:
    """Today in Asia/Seoul (the plan dates are Korean calendar days)."""
    return datetime.now(ZoneInfo("Asia/Seoul")).date()


def mark_delayed(
    conn: Connection, *, work_plan_id: uuid.UUID | str, actor_user: uuid.UUID | None = None,
    actor_role: str | None = None,
) -> dict[str, Any]:
    """Public (FR-PLAN-06, ADR-0052/0064 section 6): PLANNED -> DELAYED with history and audit, same transaction, no
    commit. The overdue batch calls it with ``actor_user=None`` (system). Any other state is 409
    ``INVALID_STATE_TRANSITION``; a season-closed cycle is 409 ``CLOSED_PERIOD``."""
    return _transition(
        conn, work_plan_id, allowed_from=("PLANNED",), to_status="DELAYED",
        reason="예정일이 지났으나 작업일지가 없어 지연으로 판정", actor_user=actor_user, actor_role_code=actor_role,
    )


def complete_plan(
    conn: Connection, *, work_plan_id: uuid.UUID | str, work_log_id: uuid.UUID | str, actor_user: uuid.UUID,
    actor_role: str | None = None,
) -> dict[str, Any]:
    """Public (ADR-0064 section 2-3): PLANNED or DELAYED -> COMPLETED for a work log, same transaction, no commit.
    Any other state is 409 ``INVALID_STATE_TRANSITION``; the reason is filled in as '작업일지 {id}로 완료 기록'."""
    return _transition(
        conn, work_plan_id, allowed_from=rules.COMPLETABLE_FROM, to_status="COMPLETED",
        reason=f"작업일지 {work_log_id}로 완료 기록", actor_user=actor_user, actor_role_code=actor_role,
    )


def revert_plan_completion(
    conn: Connection, *, work_plan_id: uuid.UUID | str, work_log_id: uuid.UUID | str, actor_user: uuid.UUID,
    actor_role: str | None = None,
) -> dict[str, Any]:
    """Public (ADR-0064 section 5): COMPLETED -> PLANNED after the last work log of the plan was cancelled. The caller
    decides that no live work log remains. Any other state is 409 ``INVALID_STATE_TRANSITION``."""
    return _transition(
        conn, work_plan_id, allowed_from=rules.REVERTABLE_FROM, to_status="PLANNED",
        reason=f"작업일지 {work_log_id} 취소로 완료 되돌림", actor_user=actor_user, actor_role_code=actor_role,
    )
