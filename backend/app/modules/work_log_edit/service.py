"""Work-log correction logic (FR-WORK-06, FR-WORK-07, FR-WORK-08; ADR-0045, ADR-0054 B, ADR-0057, ADR-0064 5, ADR-0148).

The service never commits: the router commits once, so the log row, its history rows, the cascade over usage, cost and
stock, the plan transition and the ``audit_log`` rows go together or not at all. Other modules are reached only through
their public functions (PD-33): the usage modules cancel their own rows, ``work_plan`` moves its own status.

Assumptions (RESULT-WO-209 section 5, auto-approved conservative defaults):
* PATCH changes ``details``, ``category`` and ``extra_data`` only; the reason is required; an explicit null, an empty
  value, an unknown field or values equal to the current ones (nothing to change) is 400. One ``work_log_history`` row
  per field that really changed (``changed_at`` is the insert time so the rows keep their order) and one audit row.
* FIELD_WORKER corrects and cancels only logs he wrote, in a cycle he is currently assigned to; FARM_OWNER and
  FARM_MANAGER do it for every log of their account. A cancelled log is final (409).
* A field named in a pending ``sync_conflict_data`` cannot be edited (409) until the conflict is resolved.
* Cancel: usage (material, labor, equipment) -> cost rows -> stock deduction -> photos (ADR-0176 section 5), then the
  log, then the plan. A plan
  that is COMPLETED and has no other live log goes back to PLANNED. Cancelling only ever raises stock, so no
  shortage alert (``material_stock.notify_after_decrease``) is due.
* ``resolve-conflict``: administrators only; ``reason`` is optional (ADR-0176 section 4); KEEP_LOCAL writes the
  local value of every field in the conflict (a relinked plan is checked like the create rules, an orphaned
  COMPLETED old plan goes back to PLANNED, the new plan's state is not touched), KEEP_SERVER keeps the
  values; both write one history row per conflict field that carries the discarded value in its text, then
  SYNCED + the data cleared. A cancelled log is 409.
"""
from __future__ import annotations

import json
import uuid
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, cancel, close_guard, concurrency
from app.core.errors import (
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext
from app.modules.equipment import cancel_equipment_for_work_log
from app.modules.labor import cancel_labor_for_work_log
from app.modules.material_usage import cancel_usages_for_work_log
from app.modules.work_log import (
    LogScope,
    count_live_logs_of_plan,
    ensure_log_access,
    get_work_log,
)
from app.modules.work_log_photo import cancel_photos_for_work_log
from app.modules.work_plan import get_work_plan, revert_plan_completion

_DENIED = "접근 권한이 없습니다"
EDITABLE_FIELDS = ("details", "category", "extra_data")
CONFLICT_FIELDS = (
    "work_plan_id", "is_exception_work", "category", "details", "actual_qty", "actual_unit", "extra_data",
)


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def actor_role(ctx: AuthzContext) -> str | None:
    for r in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT",
              "SYS_ADMIN"):
        if r in ctx.roles:
            return r
    return None


def _log_uuid(work_log_id: uuid.UUID | str) -> uuid.UUID:
    if isinstance(work_log_id, uuid.UUID):
        return work_log_id
    try:
        return uuid.UUID(str(work_log_id))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def _txt(value: Any) -> str | None:
    """The text form of a value for ``work_log_history`` before/after columns."""
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dict | list):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def _snapshot(conn: Connection, log_id: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(text("SELECT to_jsonb(t) FROM work_log t WHERE work_log_id = :l"), {"l": log_id}).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    snap: dict[str, Any] = row[0]
    return snap


def _lock(conn: Connection, log_id: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(
        text("SELECT * FROM work_log WHERE work_log_id = :l FOR UPDATE"), {"l": log_id}
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def _scope_for_write(conn: Connection, ctx: AuthzContext, work_log_id: uuid.UUID | str) -> LogScope:
    """Account + ASSIGNED_FIELDS access is judged again here; FIELD_WORKER writes only his own log (A7)."""
    scope = ensure_log_access(conn, ctx, work_log_id)
    if scope.farm_business_id is None:
        raise _deny()
    if scope.farm_business_id in ctx.restricted_farm_ids and (scope.user_id is None or scope.user_id != ctx.user_id):
        raise _deny()
    return scope


def _guard(conn: Connection, scope: LogScope, expected_updated_at: Any) -> dict[str, Any]:
    """Lock the log; closed month/season -> 409 CLOSED_PERIOD; optimistic lock when the client sent its read time.
    Returns the locked row. The cancelled/conflict state is judged by the caller."""
    assert scope.farm_business_id is not None
    row = _lock(conn, scope.work_log_id)
    close_guard.assert_open(
        conn, scope.farm_business_id, year_month=row["log_date"], crop_cycle_id=row["crop_cycle_id"]
    )
    if expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "work_log", "work_log_id", scope.work_log_id, expected_updated_at)
    return row


def _history(conn: Connection, log_id: uuid.UUID, field: str, before: Any, after: Any, reason: str,
             actor: uuid.UUID) -> None:
    conn.execute(
        text(
            """INSERT INTO work_log_history (work_log_id, changed_field, before_value, after_value, change_reason,
                                             changed_by, changed_at)
               VALUES (:l, :f, :b, :a, :r, :u, clock_timestamp())"""
        ),
        {"l": log_id, "f": field, "b": _txt(before), "a": _txt(after), "r": reason, "u": actor},
    )


# ---- reads ----------------------------------------------------------------------------------------------------------

def list_history(conn: Connection, work_log_id: uuid.UUID | str) -> list[dict[str, Any]]:
    """Public (FR-WORK-08): the correction history of a work log in change order (a cancelled log keeps its history).
    404 when unknown. No permission check here: the caller's gate judged the log."""
    lid = _log_uuid(work_log_id)
    exists = conn.execute(text("SELECT 1 FROM work_log WHERE work_log_id = :l"), {"l": lid}).first()
    if exists is None:
        raise AppError(NOT_FOUND, "resource not found")
    rows = conn.execute(
        text(
            """SELECT history_id, work_log_id, changed_field, before_value, after_value, change_reason, changed_by,
                      changed_at FROM work_log_history WHERE work_log_id = :l ORDER BY changed_at, history_id"""
        ),
        {"l": lid},
    ).mappings()
    return [{k: audit.to_jsonable(v) for k, v in r.items()} for r in rows]


# ---- PATCH (FR-WORK-06 administrators, FR-WORK-07 own log of a field worker) ---------------------------------------

def _reason_of(reason: str | None, change_reason: str | None) -> str:
    if reason is not None and change_reason is not None and reason != change_reason:
        raise _bad("reason", "ambiguous", "reason 과 change_reason 은 같은 값이어야 합니다")
    value = reason if reason is not None else change_reason
    if value is None:
        raise _bad("reason", "required", "사유(reason)는 필수입니다")
    return cancel.require_reason({"reason": value})


def update_work_log(conn: Connection, ctx: AuthzContext, work_log_id: uuid.UUID | str, patch: Any) -> dict[str, Any]:
    """Public: correct details / category / extra_data of a log before the close, with reason, history and audit."""
    given = patch.model_fields_set
    for name in EDITABLE_FIELDS:
        if name in given and getattr(patch, name) is None:
            raise _bad(name, "null_not_allowed", f"{name} 은(는) null 로 지울 수 없습니다")
    reason = _reason_of(patch.reason, patch.change_reason)
    wanted = {name: getattr(patch, name) for name in EDITABLE_FIELDS if name in given}
    if not wanted:
        raise _bad("details", "nothing_to_change", "수정할 값(details, category, extra_data)이 없습니다")
    scope = _scope_for_write(conn, ctx, work_log_id)
    row = _guard(conn, scope, patch.expected_updated_at)
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 작업일지는 수정할 수 없습니다.")
    pending = row["sync_conflict_data"] if isinstance(row["sync_conflict_data"], dict) else {}
    blocked = sorted(set(wanted) & set(pending))
    if blocked:
        raise AppError(
            INVALID_STATE_TRANSITION,
            f"동기화 충돌이 남아 있는 항목({', '.join(blocked)})은 충돌을 먼저 해결해야 합니다.",
        )
    changes = {k: v for k, v in wanted.items() if _txt(v) != _txt(row[k])}
    if not changes:
        raise _bad("details", "no_change", "현재 값과 같아 수정할 내용이 없습니다")
    before = _snapshot(conn, scope.work_log_id)
    with conn.begin_nested():
        for field, value in changes.items():
            conn.execute(
                text(f"UPDATE work_log SET {field} = " + ("CAST(:v AS jsonb)" if field == "extra_data" else ":v")
                     + " WHERE work_log_id = :l"),
                {"v": json.dumps(value, ensure_ascii=False) if field == "extra_data" else value,
                 "l": scope.work_log_id},
            )
        conn.execute(
            text("UPDATE work_log SET updated_at = now(), updated_by = :u WHERE work_log_id = :l"),
            {"u": ctx.user_id, "l": scope.work_log_id},
        )
        for field, value in changes.items():
            _history(conn, scope.work_log_id, field, row[field], value, reason, ctx.user_id)
        audit.record(conn, "work_log", scope.work_log_id, "UPDATE", before, _snapshot(conn, scope.work_log_id), reason,
                     ctx.user_id, actor_role(ctx))
    return get_work_log(conn, scope.work_log_id)


# ---- cancel (FR-WORK-06, FR-WORK-07) -------------------------------------------------------------------------------

def cancel_work_log(
    conn: Connection, ctx: AuthzContext, work_log_id: uuid.UUID | str, reason: str, expected_updated_at: Any = None
) -> dict[str, Any]:
    """Public: cancel a log and, in the same unit of work, its usage rows, their cost rows and the stock deduction;
    a plan completed by it goes back to PLANNED when no live log is left (API spec 0.5.4)."""
    why = cancel.require_reason({"reason": reason})
    scope = _scope_for_write(conn, ctx, work_log_id)
    row = _guard(conn, scope, expected_updated_at)
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 작업일지입니다. 취소는 되돌릴 수 없습니다.")
    role = actor_role(ctx)
    lid = scope.work_log_id
    plan_reverted = False
    with conn.begin_nested():
        materials = cancel_usages_for_work_log(conn, lid, why, ctx.user_id, actor_role=role)
        labor = cancel_labor_for_work_log(conn, lid, why, ctx.user_id, actor_role=role)
        equipment = cancel_equipment_for_work_log(conn, lid, why, ctx.user_id, actor_role=role)
        photos = cancel_photos_for_work_log(conn, lid, why, ctx.user_id, actor_role=role)  # ADR-0176 section 5
        cancel.cancel_with_columns(conn, "work_log", "work_log_id", lid, reason=why, actor_user=ctx.user_id,
                                   actor_role=role)
        plan_id = row["work_plan_id"]
        if plan_id is not None:
            plan = get_work_plan(conn, plan_id)
            if plan["status"] == "COMPLETED" and count_live_logs_of_plan(conn, plan_id, exclude_work_log_id=lid) == 0:
                revert_plan_completion(conn, work_plan_id=plan_id, work_log_id=lid, actor_user=ctx.user_id,
                                       actor_role=role)
                plan_reverted = True
    out = get_work_log(conn, lid)
    out["cascade"] = {"materials": len(materials), "labor": len(labor), "equipment": len(equipment),
                      "photos": len(photos), "plan_reverted": plan_reverted}
    return out


# ---- resolve-conflict (FR-WORK-06; ADR-0148) -----------------------------------------------------------------------

def _decimal(field: str, value: Any) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise _bad(field, "invalid_value", "숫자여야 합니다")
    try:
        d = Decimal(str(value))
    except InvalidOperation:
        raise _bad(field, "invalid_value", "숫자여야 합니다") from None
    if not d.is_finite() or d < 0:
        raise _bad(field, "invalid_value", "0 이상의 숫자여야 합니다")
    return d


def _local_value(conn: Connection, row: dict[str, Any], field: str, value: Any) -> Any:
    """The local value of a conflict field, typed for the column; 400 when it can not be written."""
    if field == "work_plan_id":
        if value is None:
            return None
        try:
            pid = uuid.UUID(str(value))
            plan = get_work_plan(conn, pid)
        except (ValueError, AppError):
            raise _bad("work_plan_id", "invalid_reference", "이 작형의 작업계획이 아닙니다") from None
        if plan["crop_cycle_id"] != row["crop_cycle_id"]:
            raise _bad("work_plan_id", "invalid_reference", "이 작형의 작업계획이 아닙니다")
        if plan["status"] == "CANCELLED":
            raise _bad("work_plan_id", "invalid_reference", "취소된 작업계획에는 연결할 수 없습니다")
        return pid
    if field == "is_exception_work":
        if not isinstance(value, bool):
            raise _bad(field, "invalid_value", "true/false 여야 합니다")
        return value
    if field in ("details", "category", "actual_unit"):
        if value is not None and not isinstance(value, str):
            raise _bad(field, "invalid_value", "문자열이어야 합니다")
        return value
    if field == "actual_qty":
        return _decimal(field, value)
    if field == "extra_data":
        if value is not None and not isinstance(value, dict):
            raise _bad(field, "invalid_value", "객체여야 합니다")
        return value
    raise _bad(field, "unknown_field", "해결할 수 없는 항목입니다")


def resolve_conflict(
    conn: Connection, ctx: AuthzContext, work_log_id: uuid.UUID | str, resolution: str, reason: str | None = None,
    expected_updated_at: Any = None,
) -> dict[str, Any]:
    """Public: an administrator picks the local or the server side of a sync conflict (ADR-0148). ``sync_conflict_data``
    must be set (else 409). One history row per conflict field, one audit row; the log ends ``SYNCED`` with the data
    cleared."""
    if resolution not in ("KEEP_LOCAL", "KEEP_SERVER"):
        raise _bad("resolution", "invalid_value", "resolution 은 KEEP_LOCAL 또는 KEEP_SERVER 여야 합니다")
    extra = None if reason is None else cancel.require_reason({"reason": reason})  # optional, but never blank
    scope = ensure_log_access(conn, ctx, work_log_id)
    if scope.farm_business_id is None or scope.farm_business_id in ctx.restricted_farm_ids:
        raise _deny()  # administrators only (API spec: SCR-WORK-01, ADR-0065 'resolved on the PC')
    row = _guard(conn, scope, expected_updated_at)
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 작업일지의 충돌은 해결할 수 없습니다.")
    data = row["sync_conflict_data"]
    if not isinstance(data, dict) or not data:
        raise AppError(
            INVALID_STATE_TRANSITION, "해결할 동기화 충돌이 없습니다(이미 해결되었거나 충돌이 없는 작업일지).",
        )
    fields = [f for f in CONFLICT_FIELDS if f in data]
    for f in data:
        if f not in CONFLICT_FIELDS:
            raise _bad(f, "unknown_field", "해결할 수 없는 항목입니다")
    keep_local = resolution == "KEEP_LOCAL"
    role = actor_role(ctx)
    lid = scope.work_log_id
    new_values: dict[str, Any] = dict(row)
    local_typed: dict[str, Any] = {}
    for f in fields:
        pair = data[f] if isinstance(data[f], dict) else {}
        local_typed[f] = _local_value(conn, row, f, pair.get("local"))
        if keep_local:
            new_values[f] = local_typed[f]
    if keep_local:
        if new_values["actual_qty"] is not None and new_values["actual_unit"] is None:
            raise _bad("actual_unit", "required_with_quantity", "작업량에는 단위가 필요합니다")
        if new_values["is_exception_work"] and new_values["work_plan_id"] is not None:
            raise _bad("is_exception_work", "conflicts_with_plan", "계획에 연결한 작업은 계획 외 작업일 수 없습니다")
    before = _snapshot(conn, lid)
    label = "로컬 값 유지" if keep_local else "서버 값 유지"
    why = f"동기화 충돌 해결: {label}" if extra is None else extra  # audit reason
    other = "대체된 서버 값" if keep_local else "폐기된 로컬 값"
    with conn.begin_nested():
        sets = ["sync_status = 'SYNCED'", "sync_conflict_data = NULL", "updated_at = now()", "updated_by = :u"]
        params: dict[str, Any] = {"u": ctx.user_id, "l": lid}
        if keep_local:
            for f in fields:
                if f == "extra_data":
                    sets.append("extra_data = CAST(:p_extra AS jsonb)")
                    params["p_extra"] = None if new_values[f] is None else json.dumps(new_values[f], ensure_ascii=False)
                else:
                    sets.append(f"{f} = :p_{f}")
                    params[f"p_{f}"] = new_values[f]
        conn.execute(text("UPDATE work_log SET " + ", ".join(sets) + " WHERE work_log_id = :l"), params)
        for f in fields:
            discarded = row[f] if keep_local else local_typed[f]
            note = f"동기화 충돌 해결: {label} ({other}: {_txt(discarded)})" + ("" if extra is None else f" — {extra}")
            _history(conn, lid, f, row[f], new_values[f], note, ctx.user_id)
        old_plan = None if row["work_plan_id"] is None else uuid.UUID(str(row["work_plan_id"]))
        new_plan = None if new_values["work_plan_id"] is None else uuid.UUID(str(new_values["work_plan_id"]))
        if keep_local and "work_plan_id" in fields and old_plan is not None and new_plan != old_plan:
            plan = get_work_plan(conn, old_plan)
            if plan["status"] == "COMPLETED" and count_live_logs_of_plan(conn, old_plan, exclude_work_log_id=lid) == 0:
                revert_plan_completion(conn, work_plan_id=old_plan, work_log_id=lid, actor_user=ctx.user_id,
                                       actor_role=role)
        audit.record(conn, "work_log", lid, "UPDATE", before, _snapshot(conn, lid), why, ctx.user_id, role)
    return get_work_log(conn, lid)


__all__ = ["cancel_work_log", "list_history", "resolve_conflict", "update_work_log"]
