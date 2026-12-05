"""Disaster logs: register, correct, cancel, read, and the loss of a crop cycle.

FR-DISASTER-01, FR-DISASTER-02; ADR-0019, 0038, 0054, 0055, 0056, 0057, 0104, 0156 #7, 0168, 0176 #2, 0178 #1.

The service never commits (the router commits once, so the row, its photos and its ``audit_log`` row go together).
The crop cycle is reached only through the public functions of ``app.modules.crop_cycle`` (PD-33).

Assumptions (RESULT-WO-404 section 5; each one is the conservative default of the work order):
* A-1 The close month of a disaster is the month of ``start_date`` (the business date; the API spec names none), plus
  the month a correction moves it to, and the cycle's season close. The close check runs BEFORE the state check
  (ADR-0178 #1).
* A-2 No cycle status restriction is added: the spec names none, so a disaster may be recorded in any cycle status.
* A-3 ``end_date`` equal to ``start_date`` is allowed (a one-day disaster); an earlier end is 422.
* A-4 PATCH needs no ``updated_at`` lock (not an Extended money/approval endpoint, API spec 0.5); an optional
  ``expected_updated_at`` is honoured (409 ``CONCURRENT_UPDATE``) so a screen can opt in.
* A-5 A FIELD_WORKER corrects, cancels and adds photos only to a record they wrote (API spec Extended section 0).
* A-6 Cancelling a log keeps its evidence photos (the record stays for good, ADR-0019); cancelled logs drop out of
  every list and of the loss total.
"""
from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, cancel, close_guard, concurrency
from app.core.errors import (
    CONFLICT,
    INVALID_QUERY,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    UNPROCESSABLE,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, authorize
from app.core.sensitive import must_hide_sensitive
from app.integrations.storage import LocalStorage
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.disaster import codes, photos, rules

_DENIED = "접근 권한이 없습니다"
_PATCH_COLUMNS = ("field_id", "disaster_detail_id", "symptom_detail_id", "start_date", "end_date", "damaged_area_m2",
                  "estimated_loss_amount")  # fixed tuple: the only names that ever reach an UPDATE statement
_ROLE_ORDER = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")

_VIEW_SQL = """
SELECT l.disaster_log_id, l.crop_cycle_id, l.field_id, l.disaster_detail_id, l.symptom_detail_id, l.start_date,
       l.end_date, l.damaged_area_m2, l.estimated_loss_amount, l.created_at, l.created_by, l.updated_at,
       l.cancelled_at, l.cancelled_by, l.cancel_reason,
       d.detail_code AS disaster_detail_code, d.detail_name AS disaster_detail_name,
       s.detail_code AS symptom_detail_code, s.detail_name AS symptom_detail_name,
       (SELECT count(*) FROM evidence_photo e
         WHERE e.disaster_log_id = l.disaster_log_id AND e.cancelled_at IS NULL) AS evidence_photo_count
  FROM disaster_log l
  LEFT JOIN code_detail d ON d.detail_id = l.disaster_detail_id
  LEFT JOIN code_detail s ON s.detail_id = l.symptom_detail_id
"""


@dataclass(frozen=True)
class LogScope:
    """Where a disaster log lives; what the gate needs to authorize a call about it."""

    disaster_log_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID | None
    start_date: date | None
    created_by: uuid.UUID | None
    is_cancelled: bool
    created_at: datetime | None = None

    @property
    def close_month(self) -> date | None:
        """The date that picks the close month (A-1): the start of the disaster, else the day it was recorded."""
        return _month_date(self.start_date, self.created_at)


def deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def actor_role(ctx: AuthzContext) -> str | None:
    for r in _ROLE_ORDER:
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


def to_uuid(value: uuid.UUID | str) -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def _opt_str(value: Any) -> str | None:
    return None if value is None else str(value)


def _iso(value: Any) -> str | None:
    return None if value is None else value.isoformat()


def _num(value: Any) -> Any:
    return None if value is None else float(value) if isinstance(value, Decimal) else value


def _present(r: Mapping[str, Any]) -> dict[str, Any]:
    """API shape of a log row (money keys are removed by the router for a FIELD_WORKER)."""
    return {
        "disaster_log_id": str(r["disaster_log_id"]),
        "crop_cycle_id": r["crop_cycle_id"],
        "field_id": _opt_str(r["field_id"]),
        "disaster_detail_id": _opt_str(r["disaster_detail_id"]),
        "disaster_detail_code": r["disaster_detail_code"],
        "disaster_detail_name": r["disaster_detail_name"],
        "symptom_detail_id": _opt_str(r["symptom_detail_id"]),
        "symptom_detail_code": r["symptom_detail_code"],
        "symptom_detail_name": r["symptom_detail_name"],
        "start_date": _iso(r["start_date"]),
        "end_date": _iso(r["end_date"]),
        "is_ongoing": r["end_date"] is None,
        "damaged_area_m2": _num(r["damaged_area_m2"]),
        "estimated_loss_amount": _num(r["estimated_loss_amount"]),
        "is_estimate": True,  # a loss figure of a disaster is an estimate, in progress or not (ADR-0055, ADR-0104 #6)
        "evidence_photo_count": int(r["evidence_photo_count"]),
        "created_at": _iso(r["created_at"]),
        "created_by": _opt_str(r["created_by"]),
        "updated_at": _iso(r["updated_at"]),
        "cancelled_at": _iso(r["cancelled_at"]),
        "cancelled_by": _opt_str(r["cancelled_by"]),
        "cancel_reason": r["cancel_reason"],
    }


# ---- reads (public) -----------------------------------------------------------------------------------------

def _view_row(conn: Connection, log_id: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(text(_VIEW_SQL + " WHERE l.disaster_log_id = :l"), {"l": log_id}).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def _view_rows(conn: Connection, ids: list[uuid.UUID]) -> list[dict[str, Any]]:
    """QA-D-085 (WO-414): the view rows of a whole page in ONE statement (WO-313 pattern), in the order of ``ids``."""
    if not ids:
        return []
    found = {
        str(r["disaster_log_id"]): dict(r)
        for r in conn.execute(
            text(_VIEW_SQL + " WHERE l.disaster_log_id = ANY(CAST(:ids AS uuid[]))"), {"ids": [str(i) for i in ids]}
        ).mappings()
    }
    return [found[str(i)] for i in ids if str(i) in found]


def get_disaster_log(
    conn: Connection, disaster_log_id: uuid.UUID | str, *, with_photos: bool = True
) -> dict[str, Any]:
    """Public: one log as an API-shaped dict with its live evidence photos (``file_id``, never a storage key).
    404 when unknown or not an id; a cancelled log is returned too (``cancelled_at`` set). Money is not filtered."""
    lid = to_uuid(disaster_log_id)
    out = _present(_view_row(conn, lid))
    out["evidence_photos"] = photos.list_photos(conn, lid) if with_photos else []
    return out


def get_log_scope(conn: Connection, disaster_log_id: uuid.UUID | str) -> LogScope:
    lid = to_uuid(disaster_log_id)
    r = conn.execute(
        text(
            """SELECT l.disaster_log_id, l.crop_cycle_id, l.start_date, l.created_by, l.cancelled_at, l.created_at,
                      COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                 FROM disaster_log l JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id
                 JOIN field f ON f.field_id = cc.field_id WHERE l.disaster_log_id = :l"""
        ),
        {"l": lid},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return LogScope(
        lid, r.crop_cycle_id, None if r.farm_id is None else uuid.UUID(str(r.farm_id)), r.start_date,
        None if r.created_by is None else uuid.UUID(str(r.created_by)), r.cancelled_at is not None, r.created_at,
    )


def ensure_log_access(conn: Connection, ctx: AuthzContext, disaster_log_id: uuid.UUID | str) -> LogScope:
    """403 unless the caller may see the log's cycle (account + ASSIGNED_FIELDS, ADR-0168). Unknown id: same 403."""
    try:
        scope = get_log_scope(conn, disaster_log_id)
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
    except AppError as exc:
        raise deny() from exc
    return scope


def list_disaster_logs(
    conn: Connection, crop_cycle_id: str, *, include_cancelled: bool = False
) -> list[dict[str, Any]]:
    """Public: the logs of a cycle, oldest start first, API-shaped (with ``estimated_loss_amount``; whoever shows
    them to a FIELD_WORKER removes the money key). Cancelled logs only on request."""
    rows = conn.execute(
        text(
            _VIEW_SQL + """ WHERE l.crop_cycle_id = :c AND (:cancelled OR l.cancelled_at IS NULL)
                 ORDER BY l.start_date NULLS LAST, l.created_at, l.disaster_log_id"""
        ),
        {"c": crop_cycle_id, "cancelled": include_cancelled},
    ).mappings()
    return [_present(dict(r)) for r in rows]


# @trace FR-DISASTER-02
def disaster_loss_of_cycle(conn: Connection, crop_cycle_id: str) -> dict[str, Any]:
    """Public (WO-407 wires it into ``loss_factors``): the estimated disaster loss of a cycle.

    Sum of ``estimated_loss_amount`` of the live (not cancelled) logs, the same per disaster type, ``is_estimate``
    always true (ADR-0055). A log without an estimate counts in ``record_count`` / ``unestimated_count`` and adds
    nothing. It returns SUMS ONLY: the caller shows the figure beside the net profit and never subtracts it from it
    (ADR-0055). Whether the caller may see money is the caller's duty (a FIELD_WORKER gets none of ``MONEY_FIELDS``).
    Amounts are ``Decimal``."""
    rows = conn.execute(
        text(
            """SELECT l.disaster_detail_id, d.detail_code, d.detail_name, p.detail_code AS group_code,
                      count(*) AS n, count(l.estimated_loss_amount) AS estimated_n,
                      COALESCE(sum(l.estimated_loss_amount), 0) AS amount
                 FROM disaster_log l LEFT JOIN code_detail d ON d.detail_id = l.disaster_detail_id
                 LEFT JOIN code_detail p ON p.detail_id = d.parent_detail_id
                WHERE l.crop_cycle_id = :c AND l.cancelled_at IS NULL
                GROUP BY l.disaster_detail_id, d.detail_code, d.detail_name, p.detail_code
                ORDER BY amount DESC, d.detail_code NULLS LAST"""
        ),
        {"c": crop_cycle_id},
    ).mappings().all()
    by_type = [
        {
            "disaster_detail_id": _opt_str(r["disaster_detail_id"]),
            "disaster_code": r["detail_code"],
            "disaster_name": r["detail_name"] if r["detail_name"] is not None else "미분류",
            "category_code": r["group_code"],
            "record_count": int(r["n"]),
            "estimated_loss_amount": Decimal(r["amount"]),
        }
        for r in rows
    ]
    return {
        "crop_cycle_id": crop_cycle_id,
        "total_estimated_loss_amount": sum((t["estimated_loss_amount"] for t in by_type), Decimal(0)),
        "is_estimate": True,
        "record_count": sum(t["record_count"] for t in by_type),
        "unestimated_count": sum(int(r["n"]) - int(r["estimated_n"]) for r in rows),
        "by_disaster_type": by_type,
    }


# ---- list for the API (FR-DISASTER-01) -----------------------------------------------------------------------------

def _bool_param(name: str, raw: str | None) -> bool | None:
    if raw is None:
        return None
    if raw.lower() in ("true", "false"):
        return raw.lower() == "true"
    msg = f"{name} must be true or false"
    raise AppError(INVALID_QUERY, msg, field_errors=[FieldError(name, "invalid_value", msg)])


def _query_error(name: str, message: str) -> AppError:
    return AppError(INVALID_QUERY, message, field_errors=[FieldError(name, "invalid_value", message)])


@dataclass(frozen=True)
class ListFilter:
    crop_cycle_id: str | None
    ongoing: bool | None
    loss_missing: bool | None
    disaster_detail_id: uuid.UUID | None
    date_from: date | None
    date_to: date | None


def parse_list_query(
    *, crop_cycle_id: str | None, ongoing: str | None, loss_missing: str | None, disaster_detail_id: str | None,
    date_from: str | None, date_to: str | None,
) -> ListFilter:
    """API spec Extended 0.0.7 B: filters in progress (no ``end_date``), loss not entered, type, period.
    A wrong parameter is ``400 INVALID_QUERY``. The period keeps the logs whose span touches the given dates."""
    if crop_cycle_id is not None and not rules.CYCLE_ID_RE.match(crop_cycle_id):
        raise _query_error("crop_cycle_id", "crop_cycle_id has an invalid format")
    detail: uuid.UUID | None = None
    if disaster_detail_id is not None:
        try:
            detail = uuid.UUID(disaster_detail_id)
        except ValueError:
            raise _query_error("disaster_detail_id", "disaster_detail_id must be a UUID") from None
    dates: list[date | None] = []
    for name, raw in (("date_from", date_from), ("date_to", date_to)):
        try:
            dates.append(None if raw is None else rules.parse_date(name, raw))
        except AppError:
            raise _query_error(name, f"{name} must be YYYY-MM-DD") from None
    return ListFilter(
        crop_cycle_id, _bool_param("ongoing", ongoing), _bool_param("loss_missing", loss_missing), detail,
        dates[0], dates[1],
    )


def list_for_api(
    conn: Connection, ctx: AuthzContext, farm: uuid.UUID, f: ListFilter, *, limit: int, offset: int,
    include_cancelled: bool = False,
) -> dict[str, Any]:
    """Live logs of a cycle (or of the account, within the caller's scope) with ``total`` / ``limit`` / ``offset``;
    cancelled rows only with ``include_cancelled`` (QA-D-092 / ADR-0182 decision 3).
    FIELD_WORKER (ASSIGNED_FIELDS): only cycles with a current assignment."""
    where = """COALESCE(cc.farm_business_id, f.farm_business_id) = :farm AND (:inc OR l.cancelled_at IS NULL)
        AND (CAST(:cycle AS text) IS NULL OR l.crop_cycle_id = :cycle)
        AND (CAST(:ongoing AS boolean) IS NULL OR (l.end_date IS NULL) = :ongoing)
        AND (CAST(:missing AS boolean) IS NULL OR (l.estimated_loss_amount IS NULL) = :missing)
        AND (CAST(:detail AS uuid) IS NULL OR l.disaster_detail_id = :detail)
        AND (CAST(:dfrom AS date) IS NULL OR l.end_date IS NULL OR l.end_date >= :dfrom)
        AND (CAST(:dto AS date) IS NULL OR l.start_date <= :dto)
        AND (NOT :restricted OR EXISTS (SELECT 1 FROM field_assignment fa WHERE fa.crop_cycle_id = l.crop_cycle_id
                                         AND fa.user_id = :uid AND fa.revoked_at IS NULL))"""
    params = {
        "farm": farm, "cycle": f.crop_cycle_id, "ongoing": f.ongoing, "missing": f.loss_missing,
        "detail": f.disaster_detail_id, "dfrom": f.date_from, "dto": f.date_to,
        "restricted": farm in ctx.restricted_farm_ids, "uid": ctx.user_id, "inc": include_cancelled,
    }
    total = conn.execute(
        text(f"""SELECT count(*) FROM disaster_log l JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id
                  JOIN field f ON f.field_id = cc.field_id WHERE {where}"""), params
    ).scalar_one()
    rows = conn.execute(
        text(
            f"""SELECT l.disaster_log_id FROM disaster_log l JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id
                  JOIN field f ON f.field_id = cc.field_id WHERE {where}
                 ORDER BY l.start_date DESC NULLS LAST, l.created_at DESC, l.disaster_log_id
                 LIMIT :lim OFFSET :off"""
        ),
        {**params, "lim": limit, "off": offset},
    ).all()
    items = [_present(r) for r in _view_rows(conn, [uuid.UUID(str(r[0])) for r in rows])]
    return {"items": items, "total": int(total), "limit": limit, "offset": offset}


# ---- shared checks ------------------------------------------------------------------------------------------

def assert_may_write_record(ctx: AuthzContext, created_by: uuid.UUID | None) -> None:
    """API spec Extended section 0: a caller who is only FIELD_WORKER touches only the records they wrote."""
    if must_hide_sensitive(ctx.roles) and created_by != ctx.user_id:
        raise deny()


def reject_money_from_field_worker(ctx: AuthzContext, sent: bool) -> None:
    """ADR-0176 #2 (later than ADR-0056 / the spec's 422): a FIELD_WORKER who sends the loss estimate gets 403."""
    if sent and must_hide_sensitive(ctx.sensitive_roles):
        raise AppError(
            PERMISSION_DENIED, "현장 작업자는 손실추정액을 입력할 수 없습니다.",
            field_errors=[FieldError("estimated_loss_amount", "money_not_allowed", "금액 입력 권한이 없습니다")],
        )


def _unprocessable(field: str, code: str, message: str) -> AppError:
    return AppError(UNPROCESSABLE, message, field_errors=[FieldError(field, code, message)])


def _check_period(start: date | None, end: date | None) -> None:
    if rules.order_issue(start, end):
        raise _unprocessable("end_date", "before_start", "종료일은 시작일 이후여야 합니다")


def _check_field(conn: Connection, crop_cycle_id: str, field_id: uuid.UUID) -> None:
    if get_cycle_scope(conn, crop_cycle_id).field_id != field_id:
        raise _unprocessable("field_id", "not_cycle_field", "field_id 는 작형의 필지여야 합니다")


def _differs(old: Any, new: Any) -> bool:
    """A stored value against a parsed one (UUID columns may come back as text)."""
    if old is None or new is None:
        return old is not new
    if isinstance(new, uuid.UUID):
        return str(old) != str(new)
    return bool(old != new)


def _month_date(start: date | None, created_at: datetime | None) -> date | None:
    return start if start is not None else (None if created_at is None else created_at.date())


def _audit_row(conn: Connection, log_id: uuid.UUID) -> dict[str, Any]:
    """The row as audited (before / after): the view without the joined names and the photo count."""
    r = _view_row(conn, log_id)
    keys = ("disaster_log_id", "crop_cycle_id", "field_id", "disaster_detail_id", "symptom_detail_id", "start_date",
            "end_date", "damaged_area_m2", "estimated_loss_amount", "created_by", "cancelled_at", "cancelled_by",
            "cancel_reason")
    return {k: audit.to_jsonable(r[k]) for k in keys}


# ---- create (FR-DISASTER-01) --------------------------------------------------------------------------------

def _present_values(fields: Mapping[str, Any]) -> dict[str, Any]:
    """Parse the text fields of the create form; the optional ones are absent when blank."""
    rules.unknown_fields(fields.keys(), rules.CREATE_FIELDS)
    out: dict[str, Any] = {}
    for name, label in (("crop_cycle_id", "작형"), ("disaster_detail_id", "재해 원인"), ("start_date", "시작일"),
                        ("damaged_area_m2", "피해면적")):
        if rules.is_blank(fields.get(name)):
            raise rules.missing(name, label)
    out["crop_cycle_id"] = rules.parse_cycle_id("crop_cycle_id", fields["crop_cycle_id"])
    for name in ("disaster_detail_id", "start_date", "damaged_area_m2", "field_id", "symptom_detail_id", "end_date",
                 "estimated_loss_amount"):
        raw = fields.get(name)
        if not rules.is_blank(raw):
            out[name] = rules.parse_value(name, raw)
    out["channel"] = rules.parse_channel(fields.get("channel"), required=False)
    return out


def _check_photo_count(count: int, channel: str) -> None:
    if count < 1:
        raise rules.bad("evidence_photos", "required", "증빙사진을 1장 이상 첨부해야 합니다(최대 5장)")
    if count > rules.MAX_PHOTOS:
        raise rules.bad("evidence_photos", "PHOTO_LIMIT", f"증빙사진은 최대 {rules.MAX_PHOTOS}장입니다")
    if channel == "PC" and count > rules.MAX_PC_PHOTOS:
        raise AppError(
            CONFLICT, f"PC에서는 재해 기록당 사진을 {rules.MAX_PC_PHOTOS}장까지 등록할 수 있습니다.",
            field_errors=[FieldError("channel", "PC_PHOTO_LIMIT", f"PC 채널 사진은 {rules.MAX_PC_PHOTOS}장까지입니다")],
        )


# @trace FR-DISASTER-01, FR-DISASTER-04, FR-DISASTER-05
def create_disaster_log(
    conn: Connection, ctx: AuthzContext, fields: Mapping[str, Any], uploads: list[bytes], storage: LocalStorage
) -> tuple[dict[str, Any], AuthzContext]:
    """Register a disaster with 1..5 evidence photos. Order: format (400) -> photo count (400/409) -> account and
    assignment (403) -> FIELD_WORKER money (403) -> close period (409) -> codes and field (400/422) -> period (422) ->
    images (413/415) -> rows. Returns the log and the context judged for the cycle's account."""
    v = _present_values(fields)
    _check_photo_count(len(uploads), v["channel"])
    cycle_id: str = v["crop_cycle_id"]
    try:
        farm = get_cycle_scope(conn, cycle_id).farm_business_id
    except AppError as exc:
        raise deny() from exc
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise deny()
    ctx_farm = authorize(conn, ctx.user_id, "DISASTER_CREATE", farm)
    ensure_cycle_access(conn, ctx_farm, cycle_id)
    reject_money_from_field_worker(ctx_farm, "estimated_loss_amount" in v)
    close_guard.assert_open(conn, farm, year_month=v["start_date"], crop_cycle_id=cycle_id)
    codes.check_cause(conn, v["disaster_detail_id"])
    if "symptom_detail_id" in v:
        codes.check_symptom(conn, v["symptom_detail_id"])
    if "field_id" in v:
        _check_field(conn, cycle_id, v["field_id"])
    _check_period(v["start_date"], v.get("end_date"))
    processed = photos.process_all(uploads)
    field_id = v.get("field_id") or get_cycle_scope(conn, cycle_id).field_id
    log_id = conn.execute(
        text(
            """INSERT INTO disaster_log (crop_cycle_id, field_id, disaster_detail_id, symptom_detail_id, start_date,
                                         end_date, damaged_area_m2, estimated_loss_amount, created_by)
               VALUES (:c, :f, :d, :s, :sd, :ed, :a, :e, :u) RETURNING disaster_log_id"""
        ),
        {"c": cycle_id, "f": field_id, "d": v["disaster_detail_id"], "s": v.get("symptom_detail_id"),
         "sd": v["start_date"], "ed": v.get("end_date"), "a": v["damaged_area_m2"],
         "e": v.get("estimated_loss_amount"), "u": ctx.user_id},
    ).scalar_one()
    lid = uuid.UUID(str(log_id))
    photo_ids = photos.insert_photos(conn, lid, processed, v["channel"], ctx.user_id, storage)
    after = _audit_row(conn, lid)
    after["evidence_photo_ids"] = [str(p) for p in photo_ids]
    audit.record(conn, "disaster_log", lid, "CREATE", None, after, None, ctx.user_id, actor_role(ctx_farm))
    return get_disaster_log(conn, lid), ctx_farm


# ---- correction (FR-DISASTER-01) ----------------------------------------------------------------------------

def _lock_log(conn: Connection, log_id: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(
        text(
            """SELECT disaster_log_id, crop_cycle_id, field_id, disaster_detail_id, symptom_detail_id, start_date,
end_date, damaged_area_m2, estimated_loss_amount, created_at, created_by, updated_at, cancelled_at
                 FROM disaster_log WHERE disaster_log_id = :l FOR UPDATE"""
        ),
        {"l": log_id},
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def _parse_patch(body: Mapping[str, Any]) -> tuple[dict[str, Any], datetime | None, Any]:
    rules.unknown_fields(body.keys(), rules.PATCH_FIELDS | rules.PATCH_CONTROL)
    parsed: dict[str, Any] = {}
    for name in rules.PATCH_FIELDS:
        if name not in body:
            continue
        raw = body[name]
        if raw is None:
            if name in rules.NOT_NULL:
                raise rules.bad(name, "null_not_allowed", f"{name} 은(는) null 로 지울 수 없습니다")
            parsed[name] = None
        else:
            parsed[name] = rules.parse_value(name, raw)
    expected = body.get("expected_updated_at")
    reason = body.get("reason")
    if reason is not None and not isinstance(reason, str):
        raise rules.bad("reason", "invalid_type", "사유(reason)는 글자여야 합니다")
    return parsed, (None if expected is None else rules.parse_expected_updated_at(expected)), reason


# @trace FR-DISASTER-01, FR-DISASTER-04, FR-DISASTER-05
def update_disaster_log(
    conn: Connection, ctx: AuthzContext, disaster_log_id: uuid.UUID | str, body: Mapping[str, Any]
) -> dict[str, Any]:
    """Correct a log (ADR-0054 pattern B). ``reason`` is mandatory, except that the manager's FIRST loss estimate
    (no value -> a value, nothing else changed) needs none (ADR-0056). Ending an ongoing disaster is the ``end_date``
    input. Order: format (400) -> FIELD_WORKER money (403) -> own record (403) -> close period (409) -> optimistic lock
    (409) -> cancelled (409) -> reason (400) -> codes and period (400/422) -> update -> audit."""
    parsed, expected, reason_raw = _parse_patch(body)
    reject_money_from_field_worker(ctx, "estimated_loss_amount" in parsed)
    scope = ensure_log_access(conn, ctx, disaster_log_id)
    farm = scope.farm_business_id
    assert farm is not None
    row = _lock_log(conn, scope.disaster_log_id)
    assert_may_write_record(ctx, scope.created_by)
    old_month = _month_date(row["start_date"], row["created_at"])
    if old_month is not None:
        close_guard.assert_open(conn, farm, year_month=old_month, crop_cycle_id=scope.crop_cycle_id)
    new_start = parsed.get("start_date")
    if new_start is not None and new_start != row["start_date"]:
        close_guard.assert_open(conn, farm, year_month=new_start, crop_cycle_id=scope.crop_cycle_id)
    if expected is not None:
        concurrency.assert_unmodified(conn, "disaster_log", "disaster_log_id", scope.disaster_log_id, expected)
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 재해 기록은 수정할 수 없습니다.")
    changes = {k: v for k, v in parsed.items() if _differs(row[k], v)}
    if not changes:
        first = next(iter(parsed), "reason")
        raise rules.bad(first, "no_change" if parsed else "nothing_to_change", "수정할 내용이 없습니다")
    first_estimate = (
        set(changes) == {"estimated_loss_amount"} and row["estimated_loss_amount"] is None
        and changes["estimated_loss_amount"] is not None
    )
    reason: str | None = reason_raw.strip() if isinstance(reason_raw, str) and reason_raw.strip() else None
    if reason is None and not first_estimate:
        reason = cancel.require_reason({"reason": reason_raw})
    if "disaster_detail_id" in changes:
        codes.check_cause(conn, changes["disaster_detail_id"])
    if changes.get("symptom_detail_id") is not None:
        codes.check_symptom(conn, changes["symptom_detail_id"])
    if changes.get("field_id") is not None:
        _check_field(conn, scope.crop_cycle_id, changes["field_id"])
    _check_period(changes.get("start_date", row["start_date"]), changes.get("end_date", row["end_date"]))
    before = _audit_row(conn, scope.disaster_log_id)
    sets = ", ".join(f"{k} = :{k}" for k in changes if k in _PATCH_COLUMNS)  # names come from the fixed tuple only
    conn.execute(
        text(f"UPDATE disaster_log SET {sets}, updated_at = now() WHERE disaster_log_id = :l"),
        {**changes, "l": scope.disaster_log_id},
    )
    after = _audit_row(conn, scope.disaster_log_id)
    audit.record(conn, "disaster_log", scope.disaster_log_id, "UPDATE", before, after, reason, ctx.user_id,
                 actor_role(ctx))
    return get_disaster_log(conn, scope.disaster_log_id)


# ---- cancel (FR-DISASTER-01; ADR-0057 pattern: cancelled_at columns, DDL 3) ---------------------------------

# @trace FR-DISASTER-01
def cancel_disaster_log(
    conn: Connection, ctx: AuthzContext, disaster_log_id: uuid.UUID | str, body: Any
) -> dict[str, Any]:
    """Cancel a log: kept for good, out of every list and of the loss total. Reason mandatory, audited."""
    why = cancel.require_reason(body)
    scope = ensure_log_access(conn, ctx, disaster_log_id)
    farm = scope.farm_business_id
    assert farm is not None
    row = _lock_log(conn, scope.disaster_log_id)
    assert_may_write_record(ctx, scope.created_by)
    month = _month_date(row["start_date"], row["created_at"])
    if month is not None:
        close_guard.assert_open(conn, farm, year_month=month, crop_cycle_id=scope.crop_cycle_id)
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 재해 기록입니다. 취소는 되돌릴 수 없습니다.")
    cancel.cancel_with_columns(conn, "disaster_log", "disaster_log_id", scope.disaster_log_id, reason=why,
                               actor_user=ctx.user_id, actor_role=actor_role(ctx))
    return get_disaster_log(conn, scope.disaster_log_id)


def disaster_losses_of_cycles(conn: Connection, crop_cycle_ids: list[str]) -> dict[str, Decimal]:
    """Public (ADR-0183, WO-438): ``disaster_loss_of_cycle(...)["total_estimated_loss_amount"]`` of many cycles in ONE
    statement (no N+1). Only cycles with at least one live disaster log are present (``record_count > 0``), even when
    no log carries an estimate (then 0)."""
    if not crop_cycle_ids:
        return {}
    rows = conn.execute(
        text("""SELECT crop_cycle_id, COALESCE(sum(estimated_loss_amount), 0) FROM disaster_log
                 WHERE crop_cycle_id = ANY(CAST(:ids AS text[])) AND cancelled_at IS NULL
                 GROUP BY crop_cycle_id"""),
        {"ids": list(crop_cycle_ids)},
    )
    return {r[0]: Decimal(r[1]) for r in rows}
