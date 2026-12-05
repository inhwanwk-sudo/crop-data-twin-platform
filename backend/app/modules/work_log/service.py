"""Work-log logic (FR-WORK-01, FR-WORK-02, FR-WORK-05, FR-PLAN-03, FR-PLAN-04; ADR-0004/0018/0019/0043/0046/0064/0147/
0168).

The service never commits: the router commits once so the log row, the plan completion, the cycle start and the
``audit_log`` rows go together. Crop cycles and work plans are reached only through the public functions of
``app.modules.crop_cycle`` and ``app.modules.work_plan`` (PD-33).

Assumptions (RESULT-WO-203 section 5, auto-approved conservative defaults):
* ``is_exception_work`` is optional (default false) although the TC-FR-PLAN-03-02 text lists it as required: the
  minimal body of TC-FR-WORK-01-07 has only cycle, work code and date.
* ``is_exception_work=true`` together with a ``work_plan_id`` is 400 (an exception work has no plan, API spec 5).
  ``complete_plan=true`` without a plan is ignored (API spec 0.5.4 says the transition needs a plan).
* A plan of another cycle or an unknown plan id is 400 ``invalid_reference``; a CANCELLED plan takes no log (409).
  The work code of the log is not forced to equal the plan's.
* ``actual_qty`` is >= 0. A quantity without unit takes the plan's ``target_unit``, else 400; a unit without quantity
  is 400 (DDL 13 ``chk_work_log_actual_qty_unit``).
* Logs are refused (409 ``INVALID_STATE_TRANSITION``) on CLOSED, CANCELLED and FAILED crop cycles; the first live log of
  a PLANNED cycle moves it to IN_PROGRESS (reason names the log). Month lock by ``log_date`` and season lock by cycle.
* A repeat of the same ``client_temp_id`` key (user, cycle, date, work code, temp id; DDL 25 ``uq_work_log_sync_key``)
  is 409 ``CONFLICT`` here; the idempotent sync flow is WO-204.
* Lists leave cancelled logs out; ``GET /work-logs/{id}`` still shows them. FIELD_WORKER sees every log of the cycles
  they are currently assigned to (ADR-0168), not only their own.
"""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from app.core import audit, close_guard
from app.core.errors import (
    CONFLICT,
    INVALID_QUERY,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, authorize
from app.core.sensitive import must_hide_sensitive
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope, transition_status
from app.modules.work_log import rules, schemas
from app.modules.work_plan import complete_plan, get_work_plan, list_cycle_plans

_DENIED = "접근 권한이 없습니다"
_ZERO_UUID = uuid.UUID(int=0)

_SELECT = """SELECT wl.*, wc.work_code, wc.work_name
  FROM work_log wl LEFT JOIN work_code wc ON wc.work_code_id = wl.work_code_id"""

_ASSIGNED = """EXISTS (SELECT 1 FROM field_assignment fa WHERE fa.crop_cycle_id = wl.crop_cycle_id
                       AND fa.user_id = :uid AND fa.revoked_at IS NULL)"""


@dataclass(frozen=True)
class LogScope:
    """Where a work log lives; what later modules need to authorize a call about it."""

    work_log_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID | None
    field_id: uuid.UUID
    log_date: date
    work_plan_id: uuid.UUID | None
    user_id: uuid.UUID | None
    sync_status: str
    is_cancelled: bool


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


def _opt_uuid(v: Any) -> uuid.UUID | None:
    return None if v is None else uuid.UUID(str(v))


# ---- FIELD_WORKER and money (ADR-0176 sections 2 and 3; QA-D-041, QA-D-047) -----------------------------------------

_MONEY_INPUT = re.compile(r"^(unit_price|unit_rate)(?!_type|_basis)|_amount$|daily_rate")
_MONEY_KEY = re.compile(r"(price|cost|amount|daily_rate|unit_rate|rate_pct)")
_MONEY_FREE = frozenset({"unit_price_type", "pay_basis", "rate_basis", "unit_rate_basis"})


def reject_money_input(ctx: AuthzContext, names: Any) -> None:
    """Public (ADR-0176 section 2): a caller who is only FIELD_WORKER may not send a unit price, rate or amount; the
    server prices from the standard rates. 403 ``PERMISSION_DENIED`` with the field names in ``field_errors``. Other
    roles pass. ``names`` are the body fields the client really sent (``model_fields_set``)."""
    if not must_hide_sensitive(ctx.sensitive_roles):
        return
    bad = sorted(n for n in names if _MONEY_INPUT.search(n))
    if bad:
        raise AppError(
            PERMISSION_DENIED, "현장 작업자는 단가·일당·금액을 입력할 수 없습니다. 금액은 서버가 계산합니다.",
            field_errors=[FieldError(n, "money_not_allowed", "금액 입력 권한이 없습니다") for n in bad],
        )


def _is_money_conflict_key(key: str) -> bool:
    last = key.rsplit(".", 1)[-1]
    return last not in _MONEY_FREE and _MONEY_KEY.search(last) is not None


def hide_conflict_money(roles: Any, data: Any) -> Any:
    """Public (ADR-0176 section 3): for a caller who is only FIELD_WORKER, drop the money keys (``…unit_price_amount``,
    ``labor[x].unit_rate_amount``, ``*_cost_amount`` …, judged on the part after the last dot) from every
    ``sync_conflict_data`` and ``conflict_fields`` found in ``data`` (any depth). Other roles get ``data`` unchanged."""
    if not must_hide_sensitive(roles):
        return data

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            out: dict[str, Any] = {}
            for k, v in node.items():
                if k == "sync_conflict_data" and isinstance(v, dict):
                    out[k] = {ck: cv for ck, cv in v.items() if not _is_money_conflict_key(ck)}
                elif k == "conflict_fields" and isinstance(v, list):
                    out[k] = [f for f in v if not (isinstance(f, str) and _is_money_conflict_key(f))]
                else:
                    out[k] = walk(v)
            return out
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(data)


# ---- reads ----------------------------------------------------------------------------------------------------------

def _log_uuid(work_log_id: uuid.UUID | str) -> uuid.UUID:
    if isinstance(work_log_id, uuid.UUID):
        return work_log_id
    try:
        return uuid.UUID(str(work_log_id))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def fetch_log(conn: Connection, work_log_id: uuid.UUID | str, *, lock: bool = False) -> dict[str, Any]:
    """The work-log row with work code and name; ``NOT_FOUND`` when unknown. ``lock`` locks the row."""
    lid = _log_uuid(work_log_id)
    if lock:
        conn.execute(text("SELECT 1 FROM work_log WHERE work_log_id = :l FOR UPDATE"), {"l": lid})
    r = conn.execute(text(_SELECT + " WHERE wl.work_log_id = :l"), {"l": lid}).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def _comparisons(conn: Connection, plan_ids: set[uuid.UUID]) -> dict[str, dict[str, Any]]:
    """Plan versus actual for the given plans (live logs only, ADR-0057 cancelled rows drop out of aggregates)."""
    if not plan_ids:
        return {}
    ids = [str(p) for p in plan_ids]
    plans = conn.execute(
        text(
            """SELECT work_plan_id, planned_date, target_quantity, target_unit, status
                 FROM work_plan WHERE work_plan_id = ANY(CAST(:ids AS uuid[]))"""
        ),
        {"ids": ids},
    ).mappings()
    logs: dict[str, list[tuple[Decimal | None, str | None]]] = {}
    for r in conn.execute(
        text(
            """SELECT work_plan_id, actual_qty, actual_unit FROM work_log
                WHERE work_plan_id = ANY(CAST(:ids AS uuid[])) AND cancelled_at IS NULL"""
        ),
        {"ids": ids},
    ).mappings():
        logs.setdefault(str(r["work_plan_id"]), []).append((r["actual_qty"], r["actual_unit"]))
    out: dict[str, dict[str, Any]] = {}
    for p in plans:
        key = str(p["work_plan_id"])
        prog = rules.plan_progress(p["target_quantity"], p["target_unit"], logs.get(key, []))
        out[key] = _json({
            "work_plan_id": p["work_plan_id"], "plan_status": p["status"], "planned_date": p["planned_date"],
            "target_quantity": p["target_quantity"], "target_unit": p["target_unit"],
            "actual_log_count": prog.actual_log_count, "comparable_log_count": prog.comparable_log_count,
            "actual_total_qty": prog.actual_total_qty, "diff_qty": prog.diff_qty,
            "achievement_pct": prog.achievement_pct,
        })
    return out


def _present(conn: Connection, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """API shape: row + ``out_of_plan`` + ``plan_comparison`` (null for a log without plan, FR-PLAN-03/FR-WORK-05)."""
    plan_ids = {uuid.UUID(str(r["work_plan_id"])) for r in rows if r["work_plan_id"] is not None}
    cmp_ = _comparisons(conn, plan_ids)
    out = []
    for r in rows:
        item = _json(r)
        pid = r["work_plan_id"]
        item["out_of_plan"] = pid is None
        item["plan_comparison"] = None if pid is None else cmp_.get(str(pid))
        out.append(item)
    return out


def get_work_log(conn: Connection, work_log_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: the work log as an API-shaped dict (JSON-safe values, plan comparison included). 404 when unknown or not
    a work-log id. A cancelled log is returned too (``cancelled_at`` set)."""
    return _present(conn, [fetch_log(conn, work_log_id)])[0]


def get_work_log_scope(conn: Connection, work_log_id: uuid.UUID | str) -> LogScope:
    """Public: crop cycle, account, field, work date, plan, author and cancel flag of a work log. 404 when unknown."""
    lid = _log_uuid(work_log_id)
    r = conn.execute(
        text(
            """SELECT wl.work_log_id, wl.crop_cycle_id, COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id,
                      cc.field_id, wl.log_date, wl.work_plan_id, wl.user_id, wl.sync_status, wl.cancelled_at
                 FROM work_log wl JOIN crop_cycle cc ON cc.crop_cycle_id = wl.crop_cycle_id
                 JOIN field f ON f.field_id = cc.field_id WHERE wl.work_log_id = :l"""
        ),
        {"l": lid},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return LogScope(
        work_log_id=lid, crop_cycle_id=r.crop_cycle_id, farm_business_id=_opt_uuid(r.farm_id),
        field_id=uuid.UUID(str(r.field_id)), log_date=r.log_date, work_plan_id=_opt_uuid(r.work_plan_id),
        user_id=_opt_uuid(r.user_id), sync_status=r.sync_status, is_cancelled=r.cancelled_at is not None,
    )


def get_log_date(conn: Connection, work_log_id: uuid.UUID | str) -> date:
    """Public: the work date (``log_date``) that decides the closing month of a log and of its usage rows (ADR-0070)."""
    return get_work_log_scope(conn, work_log_id).log_date


def ensure_log_access(conn: Connection, ctx: AuthzContext, work_log_id: uuid.UUID | str) -> LogScope:
    """Public: 403 unless the log's account is one of the caller's granting accounts and, under ASSIGNED_FIELDS
    (FIELD_WORKER), the caller has a current assignment on the log's cycle (ADR-0168). Unknown id = the same 403."""
    try:
        scope = get_work_log_scope(conn, work_log_id)
    except AppError as exc:
        raise _deny() from exc
    try:
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
    except AppError as exc:
        raise _deny() from exc
    return scope


def count_live_logs_of_plan(
    conn: Connection, work_plan_id: uuid.UUID | str, *, exclude_work_log_id: uuid.UUID | str | None = None
) -> int:
    """Public: non-cancelled work logs linked to a plan (ADR-0064 section 5: no live log left -> the plan goes back)."""
    row = conn.execute(
        text(
            """SELECT count(*) FROM work_log WHERE work_plan_id = :p AND cancelled_at IS NULL
                  AND (CAST(:x AS uuid) IS NULL OR work_log_id <> :x)"""
        ),
        {"p": _log_uuid(work_plan_id), "x": None if exclude_work_log_id is None else _log_uuid(exclude_work_log_id)},
    ).scalar_one()
    return int(row)


def _farm_of_cycle(conn: Connection, crop_cycle_id: str) -> uuid.UUID:
    try:
        farm = get_cycle_scope(conn, crop_cycle_id).farm_business_id
    except AppError as exc:
        raise _deny() from exc
    if farm is None:
        raise _deny()
    return farm


def _duplicate_key() -> AppError:
    return AppError(
        CONFLICT, "같은 client_temp_id 로 이미 등록된 작업일지입니다.",
        field_errors=[FieldError("client_temp_id", "duplicate", "이미 등록된 임시 ID입니다")],
    )


# ---- create (FR-WORK-01, FR-WORK-02, FR-PLAN-03) ---------------------------------------------------------------------

def create_log(conn: Connection, ctx: AuthzContext, body: schemas.WorkLogCreate) -> dict[str, Any]:
    """The cycle decides the account. ``ctx`` came from a farm-agnostic or farm-named permission check; it is judged
    again for the cycle's account (a named account must be the cycle's, an unknown cycle is the same 403)."""
    cycle_id = body.crop_cycle_id
    farm = _farm_of_cycle(conn, cycle_id)
    if ctx.farm_business_id is not None and ctx.farm_business_id != farm:
        raise _deny()
    ctx_farm = authorize(conn, ctx.user_id, "WORK_LOG_CREATE", farm)
    ensure_cycle_access(conn, ctx_farm, cycle_id)
    conn.execute(text("SELECT 1 FROM crop_cycle WHERE crop_cycle_id = :c FOR UPDATE"), {"c": cycle_id})
    status = get_cycle_scope(conn, cycle_id).status
    close_guard.assert_open(conn, farm, year_month=body.log_date, crop_cycle_id=cycle_id)  # ADR-0178 #1: before status
    if status in rules.CYCLE_STATUSES_WITHOUT_NEW_LOGS:
        raise AppError(INVALID_STATE_TRANSITION, f"작형 상태({status})에서는 작업일지를 등록할 수 없습니다.")
    code = conn.execute(
        text("SELECT is_active FROM work_code WHERE work_code_id = :w"), {"w": body.work_code_id}
    ).first()
    if code is None or not code.is_active:
        raise _bad("work_code_id", "invalid_reference", "표준 작업코드가 아니거나 사용할 수 없는 코드입니다")

    plan_unit: str | None = None
    if body.work_plan_id is not None:
        if body.is_exception_work:
            raise _bad(
                "is_exception_work", "conflicts_with_plan", "계획에 연결한 작업은 계획 외 작업으로 표시할 수 없습니다"
            )
        try:
            plan: dict[str, Any] | None = get_work_plan(conn, body.work_plan_id)
        except AppError:
            plan = None
        if plan is None or plan["crop_cycle_id"] != cycle_id:
            raise _bad("work_plan_id", "invalid_reference", "이 작형의 작업계획이 아닙니다")
        if plan["status"] == "CANCELLED":
            raise AppError(INVALID_STATE_TRANSITION, "취소된 작업계획에는 작업일지를 등록할 수 없습니다.")
        if must_hide_sensitive(ctx_farm.sensitive_roles) and plan["assignee_id"] not in (None, str(ctx.user_id)):
            raise AppError(  # ADR-0176 section 2: a field worker links only his own or an unassigned plan
                PERMISSION_DENIED, "다른 담당자에게 배정된 작업계획에는 작업일지를 연결할 수 없습니다.",
                field_errors=[FieldError("work_plan_id", "not_your_plan", "본인 담당이 아닌 작업계획입니다")],
            )
        plan_unit = plan["target_unit"]

    qty, unit = body.actual_qty, body.actual_unit
    if qty is None and unit is not None:
        raise _bad("actual_qty", "required_with_unit", "실적 단위를 입력하려면 작업량(actual_qty)도 입력하세요")
    if qty is not None and unit is None:
        if plan_unit is None:
            raise _bad("actual_unit", "required_with_quantity", "작업량을 입력하려면 단위(actual_unit)도 입력하세요")
        unit = plan_unit

    if body.client_temp_id is not None and conn.execute(
        text(
            """SELECT 1 FROM work_log WHERE user_id = :u AND crop_cycle_id = :c AND log_date = :d
                  AND COALESCE(work_code_id, :z) = :w AND client_temp_id = :t LIMIT 1"""
        ),
        {"u": ctx.user_id, "c": cycle_id, "d": body.log_date, "w": body.work_code_id, "t": body.client_temp_id,
         "z": _ZERO_UUID},
    ).first():
        raise _duplicate_key()

    params = {
        "c": cycle_id, "p": body.work_plan_id, "w": body.work_code_id, "u": ctx.user_id, "d": body.log_date,
        "x": body.is_exception_work, "cat": body.category, "det": body.details, "t": body.client_temp_id,
        "e": None if body.extra_data is None else json.dumps(body.extra_data, ensure_ascii=False), "q": qty,
        "unit": unit,
    }
    try:
        with conn.begin_nested():
            lid = conn.execute(
                text(
                    """INSERT INTO work_log (crop_cycle_id, work_plan_id, work_code_id, user_id, log_date,
                                             is_exception_work, category, details, client_temp_id, sync_status,
                                             extra_data, actual_qty, actual_unit, created_by, updated_by)
                       VALUES (:c, :p, :w, :u, :d, :x, :cat, :det, :t, 'SYNCED', CAST(:e AS jsonb), :q, :unit, :u, :u)
                       RETURNING work_log_id"""
                ),
                params,
            ).scalar_one()
    except IntegrityError as exc:
        if "uq_work_log_sync_key" in str(exc):
            raise _duplicate_key() from None
        raise
    log_id = uuid.UUID(str(lid))
    role = actor_role(ctx_farm)
    audit.record(conn, "work_log", log_id, "CREATE", None, _json(fetch_log(conn, log_id)), None, ctx.user_id, role)
    if body.work_plan_id is not None and body.complete_plan:  # ADR-0064: PLANNED/DELAYED -> COMPLETED, else 409
        complete_plan(conn, work_plan_id=body.work_plan_id, work_log_id=log_id, actor_user=ctx.user_id, actor_role=role)
    if status == "PLANNED":  # the first work log starts the cycle (ADR-0010)
        transition_status(
            conn, crop_cycle_id=cycle_id, new_status="IN_PROGRESS", reason=f"첫 작업일지 {log_id} 등록으로 진행 시작",
            actor_user=ctx.user_id, actor_role=role,
        )
    return _present(conn, [fetch_log(conn, log_id)])[0]


# ---- list (FR-WORK-05) -----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class ListQuery:
    crop_cycle_id: str | None
    log_date: date | None
    sync_status: str | None
    include_cancelled: bool = False  # ADR-0177 #3: administrators only (the router checks the permission)


def _invalid(field: str, message: str) -> AppError:
    return AppError(INVALID_QUERY, message, field_errors=[FieldError(field, "invalid_value", message)])


def parse_list_query(
    *, crop_cycle_id: str | None, log_date: str | None, sync_status: str | None, include_cancelled: str | None = None
) -> ListQuery:
    """Validate the GET /work-logs query (API spec: a wrong parameter is 400 ``INVALID_QUERY``)."""
    if crop_cycle_id is not None and not schemas.CYCLE_ID_RE.match(crop_cycle_id):
        raise _invalid("crop_cycle_id", "crop_cycle_id has an invalid format")
    day: date | None = None
    if log_date is not None:
        try:
            if len(log_date) != 10:  # date.fromisoformat also reads compact forms such as 20270510
                raise ValueError(log_date)
            day = date.fromisoformat(log_date)
        except ValueError:
            raise _invalid("log_date", "log_date must be YYYY-MM-DD") from None
    if sync_status is not None and sync_status not in rules.SYNC_STATUSES:
        raise _invalid("sync_status", "sync_status must be one of " + ", ".join(rules.SYNC_STATUSES))
    flag = False
    if include_cancelled is not None:
        if include_cancelled.lower() not in ("true", "false"):
            raise _invalid("include_cancelled", "include_cancelled must be true or false")
        flag = include_cancelled.lower() == "true"
    return ListQuery(crop_cycle_id, day, sync_status, flag)


def list_logs(conn: Connection, ctx: AuthzContext, farm: uuid.UUID, q: ListQuery) -> list[dict[str, Any]]:
    """Live logs of an account in the caller's scope, newest work date first. FIELD_WORKER (ASSIGNED_FIELDS): only
    cycles with a current assignment."""
    restricted = farm in ctx.restricted_farm_ids
    rows = conn.execute(
        text(
            _SELECT
            + f""" JOIN crop_cycle cc ON cc.crop_cycle_id = wl.crop_cycle_id
                   JOIN field f ON f.field_id = cc.field_id
                  WHERE COALESCE(cc.farm_business_id, f.farm_business_id) = :farm
                    AND (:with_cancelled OR wl.cancelled_at IS NULL)
                    AND (CAST(:cycle AS text) IS NULL OR wl.crop_cycle_id = :cycle)
                    AND (CAST(:day AS date) IS NULL OR wl.log_date = :day)
                    AND (CAST(:st AS text) IS NULL OR wl.sync_status = :st)
                    AND (NOT :restricted OR {_ASSIGNED})
                  ORDER BY wl.log_date DESC, wl.created_at DESC, wl.work_log_id"""
        ),
        {"farm": farm, "cycle": q.crop_cycle_id, "day": q.log_date, "st": q.sync_status, "restricted": restricted,
         "uid": ctx.user_id, "with_cancelled": q.include_cancelled},
    ).mappings()
    return _present(conn, [dict(r) for r in rows])


# ---- plan KPI (FR-PLAN-04) -------------------------------------------------------------------------------------------

def plan_kpi(conn: Connection, ctx: AuthzContext, farm: uuid.UUID, crop_cycle_id: str) -> dict[str, Any]:
    """Completion, delay and on-time rates of the plans of one cycle (definition: ``rules``). FIELD_WORKER
    (ASSIGNED_FIELDS) is measured on the plans assigned to them, as in the plan list (WORK_PLAN_VIEW = own plans)."""
    plans = list_cycle_plans(conn, crop_cycle_id, include_cancelled=True)
    own_only = farm in ctx.restricted_farm_ids
    if own_only:
        plans = [p for p in plans if p["assignee_id"] == str(ctx.user_id)]
    done = [p["work_plan_id"] for p in plans if p["status"] == "COMPLETED"]
    last_day: dict[str, date] = {}
    if done:
        for r in conn.execute(
            text(
                """SELECT work_plan_id, max(log_date) AS last_day FROM work_log
                    WHERE work_plan_id = ANY(CAST(:ids AS uuid[])) AND cancelled_at IS NULL GROUP BY work_plan_id"""
            ),
            {"ids": done},
        ):
            last_day[str(r[0])] = r[1]
    facts = [
        rules.PlanFact(p["status"], date.fromisoformat(p["planned_date"]), last_day.get(p["work_plan_id"]))
        for p in plans
    ]
    k = rules.compute_kpi(facts, today=datetime.now(ZoneInfo("Asia/Seoul")).date())
    return _json({
        "crop_cycle_id": crop_cycle_id, "scope": "OWN_PLANS" if own_only else "ALL_PLANS", "total_plans": k.total_plans,
        "completed_count": k.completed_count, "delayed_count": k.delayed_count, "on_time_count": k.on_time_count,
        "cancelled_excluded": k.cancelled_excluded, "completion_rate_pct": k.completion_rate_pct,
        "delay_rate_pct": k.delay_rate_pct, "on_time_rate_pct": k.on_time_rate_pct,
    })
