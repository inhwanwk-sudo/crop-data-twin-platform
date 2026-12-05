"""Growth observations: register, correct, cancel, read, summary (FR-GROW-01..04).

ADR-0019, 0054, 0056, 0057, 0065, 0077, 0078, 0168, 0178 section 1; API spec Extended v1.10 section 1.

The service never commits (the router commits once, so the row and its ``audit_log`` row go together). The crop cycle,
the harvest and the quality tests are reached only through the public functions of their modules (PD-33).

Assumptions (RESULT-WO-401 section 5; each one is a conservative default of the work order):
* A-1 The close month of an observation is the month of ``observed_date`` (the spec names none), plus the month a
  correction moves it to, and the cycle's season close. The close check runs BEFORE every other validation of the
  stored record and BEFORE the state check (ADR-0178 section 1).
* A-2 No cycle status restriction (the spec names none).
* A-3 Status codes: missing / malformed input and "no measurement at all" are 400; a violation of the stage table
  (ADR-0078) or of a range is 422 with the field code ``REQUIRED_BY_STAGE`` / ``OUT_OF_RANGE``.
* A-4 PATCH needs no ``updated_at`` lock (not a 0.5.3 endpoint); a sent ``expected_updated_at`` is checked.
* A-5 A FIELD_WORKER corrects, cancels and adds photos only to a record they wrote (API spec Extended section 0).
* A-6 Cancelling an observation keeps its photos (the record stays for good, ADR-0019).
"""
from __future__ import annotations

import json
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
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.growth import photos, rules
from app.modules.harvest import total_harvest_qty
from app.modules.quality import quality_summary_of_cycle

_DENIED = "접근 권한이 없습니다"
_STAGE_GROUP = "GROWTH_STAGE"
_ROLE_ORDER = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")
_UPDATE_COLUMNS = ("growth_stage_detail_id", "observed_date", "extra_data", *rules.MEASUREMENT_FIELDS)  # fixed names

_VIEW_SQL = """
SELECT g.observation_id, g.crop_cycle_id, g.work_log_id, g.growth_stage_detail_id, g.observed_date, g.plant_height_cm,
       g.tiller_count, g.leaf_color, g.heading_date, g.heading_rate_pct, g.ripening_status, g.lodging_yn, g.extra_data,
       g.created_at, g.created_by, g.updated_at, g.cancelled_at, g.cancelled_by, g.cancel_reason,
       s.detail_code AS growth_stage_code, s.detail_name AS growth_stage_name
  FROM growth_observation g
  LEFT JOIN code_detail s ON s.detail_id = g.growth_stage_detail_id
"""


@dataclass(frozen=True)
class ObsScope:
    """Where an observation lives; what the gate needs to authorize a call about it."""

    observation_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID | None
    observed_date: date
    created_by: uuid.UUID | None
    is_cancelled: bool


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
    """API shape of an observation row (no photos)."""
    return {
        "observation_id": str(r["observation_id"]),
        "crop_cycle_id": r["crop_cycle_id"],
        "work_log_id": _opt_str(r["work_log_id"]),
        "growth_stage_detail_id": _opt_str(r["growth_stage_detail_id"]),
        "growth_stage_code": r["growth_stage_code"],
        "growth_stage_name": r["growth_stage_name"],
        "observed_date": _iso(r["observed_date"]),
        "plant_height_cm": _num(r["plant_height_cm"]),
        "tiller_count": _num(r["tiller_count"]),
        "leaf_color": r["leaf_color"],
        "heading_date": _iso(r["heading_date"]),
        "heading_rate_pct": _num(r["heading_rate_pct"]),
        "ripening_status": r["ripening_status"],
        "lodging_yn": r["lodging_yn"],
        "extra_data": r["extra_data"],
        "created_at": _iso(r["created_at"]),
        "created_by": _opt_str(r["created_by"]),
        "updated_at": _iso(r["updated_at"]),
        "cancelled_at": _iso(r["cancelled_at"]),
        "cancelled_by": _opt_str(r["cancelled_by"]),
        "cancel_reason": r["cancel_reason"],
    }


def _with_photos(items: list[dict[str, Any]], by_obs: Mapping[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    for it in items:
        it["photos"] = by_obs.get(it["observation_id"], [])
        it["photo_count"] = len(it["photos"])
    return items


# ---- reads (public) -------------------------------------------------------------------------------------------

def _view_row(conn: Connection, obs_id: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(text(_VIEW_SQL + " WHERE g.observation_id = :o"), {"o": obs_id}).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def _view_rows(conn: Connection, ids: list[uuid.UUID]) -> list[dict[str, Any]]:
    """QA-D-085 (WO-414): the view rows of a whole page in ONE statement (WO-313 pattern), in the order of ``ids``."""
    if not ids:
        return []
    found = {
        str(r["observation_id"]): dict(r)
        for r in conn.execute(
            text(_VIEW_SQL + " WHERE g.observation_id = ANY(CAST(:ids AS uuid[]))"), {"ids": [str(i) for i in ids]}
        ).mappings()
    }
    return [found[str(i)] for i in ids if str(i) in found]


def get_growth_observation(conn: Connection, observation_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: one observation as an API-shaped dict with its live photos (``file_id``, never a storage key). 404
    when unknown or not an id; a cancelled observation is returned too (``cancelled_at`` set)."""
    oid = to_uuid(observation_id)
    out = _present(_view_row(conn, oid))
    return _with_photos([out], photos.live_by_observation(conn, [oid]))[0]


def list_growth_observations(
    conn: Connection, crop_cycle_id: str, *, from_date: date | None = None, to_date: date | None = None,
    include_cancelled: bool = False,
) -> list[dict[str, Any]]:
    """Public: the observations of a cycle, oldest ``observed_date`` first (a time series), API-shaped with photos.
    Cancelled rows only on request."""
    rows = conn.execute(
        text(
            _VIEW_SQL + """ WHERE g.crop_cycle_id = :c AND (:inc OR g.cancelled_at IS NULL)
                  AND (CAST(:f AS date) IS NULL OR g.observed_date >= :f)
                  AND (CAST(:t AS date) IS NULL OR g.observed_date <= :t)
                ORDER BY g.observed_date, g.created_at, g.observation_id"""
        ),
        {"c": crop_cycle_id, "inc": include_cancelled, "f": from_date, "t": to_date},
    ).mappings()
    items = [_present(dict(r)) for r in rows]
    return _with_photos(items, photos.live_by_observation(conn, [uuid.UUID(i["observation_id"]) for i in items]))


def growth_stage_at(conn: Connection, crop_cycle_id: str, on_date: date) -> str | None:
    """Public (WO-403 sends it as the growth stage of an AI request): the ``detail_code`` of the stage of the latest
    live observation of the cycle on or before ``on_date``; ``None`` when there is none (or the cycle is unknown)."""
    code = conn.execute(
        text(
            """SELECT s.detail_code FROM growth_observation g
                 JOIN code_detail s ON s.detail_id = g.growth_stage_detail_id
                WHERE g.crop_cycle_id = :c AND g.cancelled_at IS NULL AND g.observed_date <= :d
                ORDER BY g.observed_date DESC, g.created_at DESC, g.observation_id LIMIT 1"""
        ),
        {"c": crop_cycle_id, "d": on_date},
    ).scalar()
    return None if code is None else str(code)


def get_obs_scope(conn: Connection, observation_id: uuid.UUID | str) -> ObsScope:
    oid = to_uuid(observation_id)
    r = conn.execute(
        text(
            """SELECT g.observation_id, g.crop_cycle_id, g.observed_date, g.created_by, g.cancelled_at,
                      COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                 FROM growth_observation g JOIN crop_cycle cc ON cc.crop_cycle_id = g.crop_cycle_id
                 JOIN field f ON f.field_id = cc.field_id WHERE g.observation_id = :o"""
        ),
        {"o": oid},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return ObsScope(
        oid, r.crop_cycle_id, None if r.farm_id is None else uuid.UUID(str(r.farm_id)), r.observed_date,
        None if r.created_by is None else uuid.UUID(str(r.created_by)), r.cancelled_at is not None,
    )


def ensure_obs_access(conn: Connection, ctx: AuthzContext, observation_id: uuid.UUID | str) -> ObsScope:
    """403 unless the caller may see the observation's cycle (account + ASSIGNED_FIELDS, ADR-0168); unknown id: same."""
    try:
        scope = get_obs_scope(conn, observation_id)
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
    except AppError as exc:
        raise deny() from exc
    return scope


# ---- stages ---------------------------------------------------------------------------------------------------

def _stage_rank(code: str | None) -> int:
    return rules.STAGE_ORDER.index(code) if code in rules.STAGE_ORDER else len(rules.STAGE_ORDER)


def list_stages(conn: Connection) -> dict[str, Any]:
    """GG-01: the selectable GROWTH_STAGE codes with the items each stage requires (ADR-0078, provisional)."""
    rows = conn.execute(
        text(
            """SELECT d.detail_id, d.detail_code, d.detail_name, d.review_status
                 FROM code_detail d JOIN code_category c ON c.category_id = d.category_id
                WHERE c.category_group = :g AND c.is_active AND d.is_active AND d.review_status <> 'DEPRECATED'"""
        ),
        {"g": _STAGE_GROUP},
    ).all()
    items = [
        {"growth_stage_detail_id": str(r.detail_id), "code": r.detail_code, "name": r.detail_name,
         "review_status": r.review_status, "required_fields": list(rules.required_fields(r.detail_code))}
        for r in sorted(rows, key=lambda r: (_stage_rank(r.detail_code), r.detail_name))
    ]
    return {
        "items": items, "is_provisional": True, "basis": "ADR-0078",
        "note": "단계별 필수 조사 항목은 공식 기준서 검증 전 잠정 기준입니다.",
        "measurement_fields": list(rules.MEASUREMENT_FIELDS),
    }


def _resolve_stage(conn: Connection, stage_id: uuid.UUID) -> str:
    """The ``detail_code`` of a selectable GROWTH_STAGE detail: unknown id 400, not selectable 422."""
    r = conn.execute(
        text(
            """SELECT d.detail_code, d.is_active, d.review_status, c.category_group, c.is_active AS category_active
                 FROM code_detail d JOIN code_category c ON c.category_id = d.category_id WHERE d.detail_id = :d"""
        ),
        {"d": stage_id},
    ).first()
    if r is None:
        raise rules.bad("growth_stage_detail_id", "invalid_reference", "존재하지 않는 생육단계 코드입니다")
    if r.category_group != _STAGE_GROUP or not r.is_active or not r.category_active or r.review_status == "DEPRECATED":
        msg = "사용할 수 없는 생육단계 코드입니다(생육단계가 아니거나 사용중지됨)"
        raise AppError(UNPROCESSABLE, msg, field_errors=[FieldError("growth_stage_detail_id", "not_selectable", msg)])
    return str(r.detail_code)


def _raise_issues(issues: list[rules.Issue]) -> None:
    if issues:
        # 422 with the VALIDATION_FAILED error code (API spec Extended v1.10 section 1, ADR-0078 section 3)
        err = AppError("VALIDATION_FAILED", "생육조사 값이 규칙에 맞지 않습니다", status_code=422,
                       field_errors=[FieldError(i.field, i.code, i.message) for i in issues])
        raise err


def _check_values(stage_code: str | None, values: Mapping[str, Any]) -> None:
    _raise_issues(rules.range_issues(values) + rules.stage_issues(stage_code, values))


# ---- audit ----------------------------------------------------------------------------------------------------

_AUDIT_KEYS = ("observation_id", "crop_cycle_id", "work_log_id", "growth_stage_detail_id", "observed_date",
               *rules.MEASUREMENT_FIELDS, "extra_data", "created_by", "cancelled_at", "cancelled_by", "cancel_reason")


def _audit_row(conn: Connection, obs_id: uuid.UUID) -> dict[str, Any]:
    r = _view_row(conn, obs_id)
    return {k: audit.to_jsonable(r[k]) for k in _AUDIT_KEYS}


# ---- shared checks --------------------------------------------------------------------------------------------

def assert_may_write_record(ctx: AuthzContext, created_by: uuid.UUID | None) -> None:
    """API spec Extended section 0: a caller who is only FIELD_WORKER touches only the records they wrote."""
    if must_hide_sensitive(ctx.roles) and created_by != ctx.user_id:
        raise deny()


def _differs(old: Any, new: Any) -> bool:
    if old is None or new is None:
        return old is not new
    if isinstance(new, uuid.UUID):
        return str(old) != str(new)
    return bool(old != new)


# ---- create (FR-GROW-01, 03, 04) ------------------------------------------------------------------------------

def _parse_create(body: Any) -> dict[str, Any]:
    if not isinstance(body, dict):
        raise rules.bad("body", "invalid_type", "요청 본문은 JSON 객체여야 합니다")
    rules.unknown_fields(body.keys(), rules.CREATE_FIELDS)
    for name, label in (("crop_cycle_id", "작형"), ("growth_stage_detail_id", "생육단계"), ("observed_date", "조사일")):
        if rules.is_blank(body.get(name)):
            raise rules.missing(name, label)
    out: dict[str, Any] = {"crop_cycle_id": rules.parse_cycle_id("crop_cycle_id", body["crop_cycle_id"])}
    for name in ("growth_stage_detail_id", "observed_date", "work_log_id", "extra_data", *rules.MEASUREMENT_FIELDS):
        raw = body.get(name)
        if raw is None:
            continue
        value = rules.parse_value(name, raw)
        if value is not None:
            out[name] = value
    if not rules.has_measurement(out):
        raise rules.measurement_error()
    return out


def _check_work_log(conn: Connection, crop_cycle_id: str, work_log_id: uuid.UUID) -> None:
    row = conn.execute(text("SELECT crop_cycle_id FROM work_log WHERE work_log_id = :w"), {"w": work_log_id}).first()
    if row is None:
        raise rules.bad("work_log_id", "invalid_reference", "존재하지 않는 작업일지입니다")
    if row.crop_cycle_id != crop_cycle_id:
        msg = "작업일지가 같은 작형의 것이 아닙니다"
        raise AppError(UNPROCESSABLE, msg, field_errors=[FieldError("work_log_id", "not_same_cycle", msg)])


# @trace FR-GROW-01, FR-GROW-03, FR-GROW-04
def create_growth_observation(
    conn: Connection, ctx: AuthzContext, body: Any
) -> tuple[dict[str, Any], AuthzContext]:
    """Register an observation. Order: format and "one measurement" (400) -> account and assignment (403) -> close
    period (409) -> stage code (400/422) -> stage table and ranges (422) -> work log (400/422) -> row. Returns the
    observation and the context judged for the cycle's account."""
    v = _parse_create(body)
    cycle_id: str = v["crop_cycle_id"]
    try:
        farm = get_cycle_scope(conn, cycle_id).farm_business_id
    except AppError as exc:
        raise deny() from exc
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise deny()
    ctx_farm = authorize(conn, ctx.user_id, "GROWTH_CREATE", farm)
    ensure_cycle_access(conn, ctx_farm, cycle_id)
    close_guard.assert_open(conn, farm, year_month=v["observed_date"], crop_cycle_id=cycle_id)
    stage_code = _resolve_stage(conn, v["growth_stage_detail_id"])
    _check_values(stage_code, v)
    if "work_log_id" in v:
        _check_work_log(conn, cycle_id, v["work_log_id"])
    cols = ["crop_cycle_id", "growth_stage_detail_id", "observed_date", "work_log_id", "extra_data",
            *rules.MEASUREMENT_FIELDS]
    params = {c: v.get(c) for c in cols}
    if params["extra_data"] is not None:
        params["extra_data"] = json.dumps(params["extra_data"], ensure_ascii=False)
    params["created_by"] = ctx.user_id
    placeholders = ", ".join("CAST(:extra_data AS jsonb)" if c == "extra_data" else f":{c}" for c in cols)
    oid = conn.execute(
        text(
            f"""INSERT INTO growth_observation ({", ".join(cols)}, created_by)
                VALUES ({placeholders}, :created_by) RETURNING observation_id"""  # column names: fixed list above
        ),
        params,
    ).scalar_one()
    obs_id = uuid.UUID(str(oid))
    audit.record(conn, "growth_observation", obs_id, "CREATE", None, _audit_row(conn, obs_id), None, ctx.user_id,
                 actor_role(ctx_farm))
    return get_growth_observation(conn, obs_id), ctx_farm


# ---- correction (FR-GROW-01, FR-AUTH-25) ----------------------------------------------------------------------

def _lock_row(conn: Connection, obs_id: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(
        text(_VIEW_SQL + " WHERE g.observation_id = :o FOR UPDATE OF g"), {"o": obs_id}
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def _parse_patch(body: Any) -> tuple[dict[str, Any], datetime | None, Any]:
    if not isinstance(body, dict):
        raise rules.bad("body", "invalid_type", "요청 본문은 JSON 객체여야 합니다")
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
    return parsed, (None if expected is None else rules.parse_expected_updated_at(expected)), body.get("reason")


# @trace FR-GROW-01, FR-GROW-03, FR-GROW-04
def update_growth_observation(
    conn: Connection, ctx: AuthzContext, observation_id: uuid.UUID | str, body: Any
) -> dict[str, Any]:
    """Correct an observation (ADR-0054 pattern B; ``reason`` mandatory). Order: format (400) -> access and own
    record (403) -> close period (409, old and new month) -> optimistic lock (409, when sent) -> cancelled (409) ->
    no change / reason (400) -> "one measurement" (400) -> stage table and ranges on the MERGED values (422)."""
    parsed, expected, reason_raw = _parse_patch(body)
    scope = ensure_obs_access(conn, ctx, observation_id)
    farm = scope.farm_business_id
    assert farm is not None
    row = _lock_row(conn, scope.observation_id)
    assert_may_write_record(ctx, scope.created_by)
    close_guard.assert_open(conn, farm, year_month=row["observed_date"], crop_cycle_id=scope.crop_cycle_id)
    new_date = parsed.get("observed_date")
    if new_date is not None and new_date != row["observed_date"]:
        close_guard.assert_open(conn, farm, year_month=new_date, crop_cycle_id=scope.crop_cycle_id)
    if expected is not None:
        concurrency.assert_unmodified(conn, "growth_observation", "observation_id", scope.observation_id, expected)
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 생육조사는 수정할 수 없습니다.")
    changes = {k: v for k, v in parsed.items() if _differs(row[k], v)}
    if not changes:
        first = next(iter(parsed), "reason")
        raise rules.bad(first, "no_change" if parsed else "nothing_to_change", "수정할 내용이 없습니다")
    reason = cancel.require_reason({"reason": reason_raw})
    merged = {**row, **changes}
    stage_code = row["growth_stage_code"]
    if "growth_stage_detail_id" in changes:
        stage_code = _resolve_stage(conn, changes["growth_stage_detail_id"])
    if not rules.has_measurement(merged):
        raise rules.measurement_error()
    _check_values(stage_code, merged)
    before = _audit_row(conn, scope.observation_id)
    sets = ", ".join(
        f"{k} = CAST(:{k} AS jsonb)" if k == "extra_data" else f"{k} = :{k}" for k in changes if k in _UPDATE_COLUMNS
    )  # names come from the fixed tuple only
    params = dict(changes)
    if "extra_data" in params and params["extra_data"] is not None:
        params["extra_data"] = json.dumps(params["extra_data"], ensure_ascii=False)
    conn.execute(
        text(f"UPDATE growth_observation SET {sets}, updated_at = now() WHERE observation_id = :o"),
        {**params, "o": scope.observation_id},
    )
    after = _audit_row(conn, scope.observation_id)
    audit.record(conn, "growth_observation", scope.observation_id, "UPDATE", before, after, reason, ctx.user_id,
                 actor_role(ctx))
    return get_growth_observation(conn, scope.observation_id)


# ---- cancel (FR-GROW-01; ADR-0057 pattern A: cancelled_at columns) ---------------------------------------------

# @trace FR-GROW-01
def cancel_growth_observation(
    conn: Connection, ctx: AuthzContext, observation_id: uuid.UUID | str, body: Any
) -> dict[str, Any]:
    """Cancel an observation: kept for good, out of every list and of the summary. Reason mandatory, audited."""
    why = cancel.require_reason(body)
    scope = ensure_obs_access(conn, ctx, observation_id)
    farm = scope.farm_business_id
    assert farm is not None
    row = _lock_row(conn, scope.observation_id)
    assert_may_write_record(ctx, scope.created_by)
    close_guard.assert_open(conn, farm, year_month=row["observed_date"], crop_cycle_id=scope.crop_cycle_id)
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 생육조사입니다. 취소는 되돌릴 수 없습니다.")
    cancel.cancel_with_columns(conn, "growth_observation", "observation_id", scope.observation_id, reason=why,
                               actor_user=ctx.user_id, actor_role=actor_role(ctx))
    return get_growth_observation(conn, scope.observation_id)


# ---- list for the API (FR-GROW-02) ----------------------------------------------------------------------------

def _query_error(name: str, message: str) -> AppError:
    return AppError(INVALID_QUERY, message, field_errors=[FieldError(name, "invalid_value", message)])


@dataclass(frozen=True)
class ListFilter:
    crop_cycle_id: str | None
    date_from: date | None
    date_to: date | None


def parse_list_query(*, crop_cycle_id: str | None, date_from: str | None, date_to: str | None) -> ListFilter:
    """A wrong parameter is ``400 INVALID_QUERY`` (``from`` after ``to`` too)."""
    if crop_cycle_id is not None and not rules.CYCLE_ID_RE.match(crop_cycle_id):
        raise _query_error("crop_cycle_id", "crop_cycle_id has an invalid format")
    dates: list[date | None] = []
    for name, raw in (("from", date_from), ("to", date_to)):
        try:
            dates.append(None if raw is None else rules.parse_date(name, raw))
        except AppError:
            raise _query_error(name, f"{name} must be YYYY-MM-DD") from None
    if dates[0] is not None and dates[1] is not None and dates[0] > dates[1]:
        raise _query_error("from", "from must not be after to")
    return ListFilter(crop_cycle_id, dates[0], dates[1])


def list_for_api(
    conn: Connection, ctx: AuthzContext, farm: uuid.UUID, f: ListFilter, *, limit: int, offset: int,
    include_cancelled: bool = False,
) -> dict[str, Any]:
    """Live observations of a cycle (or of the account within the caller's scope), oldest first, with photos; cancelled
    rows only with ``include_cancelled`` (QA-D-092 / ADR-0182 decision 3).
    FIELD_WORKER (ASSIGNED_FIELDS): only cycles with a current assignment."""
    where = """COALESCE(cc.farm_business_id, fl.farm_business_id) = :farm AND (:inc OR g.cancelled_at IS NULL)
        AND (CAST(:cycle AS text) IS NULL OR g.crop_cycle_id = :cycle)
        AND (CAST(:dfrom AS date) IS NULL OR g.observed_date >= :dfrom)
        AND (CAST(:dto AS date) IS NULL OR g.observed_date <= :dto)
        AND (NOT :restricted OR EXISTS (SELECT 1 FROM field_assignment fa WHERE fa.crop_cycle_id = g.crop_cycle_id
                                         AND fa.user_id = :uid AND fa.revoked_at IS NULL))"""
    frm = """FROM growth_observation g JOIN crop_cycle cc ON cc.crop_cycle_id = g.crop_cycle_id
             JOIN field fl ON fl.field_id = cc.field_id"""
    params = {"farm": farm, "cycle": f.crop_cycle_id, "dfrom": f.date_from, "dto": f.date_to,
              "restricted": farm in ctx.restricted_farm_ids, "uid": ctx.user_id, "inc": include_cancelled}
    total = conn.execute(text(f"SELECT count(*) {frm} WHERE {where}"), params).scalar_one()
    ids = [uuid.UUID(str(r[0])) for r in conn.execute(
        text(f"""SELECT g.observation_id {frm} WHERE {where}
                  ORDER BY g.observed_date, g.created_at, g.observation_id LIMIT :lim OFFSET :off"""),
        {**params, "lim": limit, "off": offset}).all()]
    by_photo = photos.live_by_observation(conn, ids)
    items = [_present(r) for r in _view_rows(conn, ids)]
    return {"items": _with_photos(items, by_photo), "total": int(total), "limit": limit, "offset": offset}


# ---- summary (FR-GROW-02) -------------------------------------------------------------------------------------

_MEASURE_KEYS = ("plant_height_cm", "tiller_count", "leaf_color", "heading_date", "heading_rate_pct", "ripening_status",
                 "lodging_yn")


def growth_summary(conn: Connection, crop_cycle_id: str) -> dict[str, Any]:
    """The growth series, the latest values per stage, the harvest totals and the quality summary of one cycle, side by
    side. A reference for the harvest and quality outlook, NOT a forecast (``is_reference_only``; nothing is
    predicted). No money key. Harvest or quality without rows is ``None`` (NULL-safe)."""
    obs = list_growth_observations(conn, crop_cycle_id)
    latest: dict[str, dict[str, Any]] = {}
    for o in obs:  # ascending: a later row replaces the earlier one of the same stage
        code = o["growth_stage_code"] or ""
        latest[code] = {
            "growth_stage_detail_id": o["growth_stage_detail_id"], "code": o["growth_stage_code"],
            "name": o["growth_stage_name"], "observation_id": o["observation_id"], "observed_date": o["observed_date"],
            **{k: o[k] for k in _MEASURE_KEYS},
        }
    by_stage = sorted(latest.values(), key=lambda s: (_stage_rank(s["code"]), s["name"] or ""))
    h = total_harvest_qty(conn, crop_cycle_id)
    harvest = None if h.count == 0 else {
        "harvest_count": h.count,
        "period": {"start": _iso(h.period_start), "end": _iso(h.period_end or h.period_start)},
        "raw_harvest_qty_total": float(h.raw_total), "dried_qty_total": float(h.dried_total),
        "processed_qty_total": float(h.processed_total), "marketable_qty_total": float(h.marketable_total),
        "non_marketable_qty_total": float(h.non_marketable_total),
    }
    q = quality_summary_of_cycle(conn, crop_cycle_id)
    quality = None if not q.get("test_count") else {"test_count": q["test_count"], "latest": q["latest"]}
    series = [{k: v for k, v in o.items() if k not in ("photos",)} for o in obs]
    return {
        "crop_cycle_id": crop_cycle_id, "is_reference_only": True,
        "note": "수확·품질 예측의 참고자료입니다. 예측 확정값이 아닙니다.",
        "observation_count": len(obs), "observations": series, "latest_by_stage": by_stage,
        "harvest": harvest, "quality": quality,
    }
