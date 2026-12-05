"""Pest / disease occurrence logs: register, correct, cancel, read (FR-PEST-01).

ADR-0019, 0048, 0054, 0056, 0057, 0103, 0156 #8, 0168, 0178 #1; API spec Extended v1.10 section 2 (DOM-11).

The service never commits (the router commits once, so the row and its ``audit_log`` row go together). The crop
cycle and the work log are reached only through the public functions of ``app.modules.crop_cycle`` /
``app.modules.work_log`` (PD-33). AI advice itself (FR-PEST-02/03) belongs to WO-403: this module only keeps
``ai_response_id`` and offers ``link_ai_response`` / ``pest_context_for_ai`` / ``register_ai_summary_provider``.

Assumptions (RESULT-WO-402 section 5; each one is the conservative default of the work order):
* A-1 The close month of a log is the month of ``occurred_date`` (the business date; the API spec names none), plus the
  month a correction moves it to, plus the cycle's season close. The close check runs BEFORE the state check
  (ADR-0178 #1) and before every code / field / work-log check.
* A-2 No cycle status restriction is added (the spec names none).
* A-3 PATCH is not a money/approval endpoint (API spec 0.5.3), so ``updated_at`` is an optional lock: a sent
  ``expected_updated_at`` is honoured (409 ``CONCURRENT_UPDATE``).
* A-4 A FIELD_WORKER corrects, cancels and adds photos only to a record they wrote (API spec Extended section 0).
* A-5 Cancelling keeps the photos and the linked AI advice (reference history; ADR-0019); cancelled logs drop out of the
  lists unless asked for, and out of every aggregate.
* A-6 ``pest_detail_id`` must be a detail code of ``PEST_TYPE`` (not a major class, not DEPRECATED / inactive): 422.
* A-7 ``work_log_id`` must be a live log of the same cycle: unknown or another account's id 400, another cycle 422,
  cancelled 409.
"""
from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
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
from app.modules.pest import codes, photos, rules, schemas
from app.modules.work_log import get_work_log_scope

_DENIED = "접근 권한이 없습니다"
_PATCH_COLUMNS = ("pest_detail_id", "occurred_date", "severity_level", "damaged_area_m2", "action_taken", "field_id",
                  "work_log_id")  # fixed tuple: the only names that ever reach an UPDATE statement
_REQUIRED = ("pest_detail_id", "occurred_date", "severity_level", "field_id")  # an explicit null is a 400
_ROLE_ORDER = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")  # the roles that hold PEST_DISEASE_CREATE

_VIEW_SQL = """
SELECT l.pest_log_id, l.crop_cycle_id, l.field_id, l.work_log_id, l.pest_detail_id, l.occurred_date, l.severity_level,
       l.damaged_area_m2, l.action_taken, l.ai_response_id, l.created_at, l.created_by, l.updated_at, l.cancelled_at,
       l.cancelled_by, l.cancel_reason,
       d.detail_code AS pest_detail_code, d.detail_name AS pest_detail_name,
       p.detail_code AS pest_category_code, p.detail_name AS pest_category_name,
       (SELECT count(*) FROM observation_photo o
         WHERE o.pest_log_id = l.pest_log_id AND o.cancelled_at IS NULL) AS photo_count
  FROM pest_disease_log l
  LEFT JOIN code_detail d ON d.detail_id = l.pest_detail_id
  LEFT JOIN code_detail p ON p.detail_id = d.parent_detail_id
"""

# The AI module (WO-403) registers how a linked advice is summarised in the detail response; None until then.
AiSummaryProvider = Callable[[Connection, uuid.UUID], Mapping[str, Any] | None]
_ai_summary_provider: AiSummaryProvider | None = None


def register_ai_summary_provider(provider: AiSummaryProvider) -> None:
    """Public: ``provider(conn, ai_response_id) -> summary dict | None`` fills ``ai_advice`` of the detail response.
    One provider; a second call is a ``ValueError``."""
    global _ai_summary_provider
    if _ai_summary_provider is not None:
        raise ValueError("an AI summary provider is already registered")
    _ai_summary_provider = provider


@dataclass(frozen=True)
class LogScope:
    """Where a pest log lives; what the gate needs to authorize a call about it."""

    pest_log_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID | None
    occurred_date: date
    created_by: uuid.UUID | None
    is_cancelled: bool

    @property
    def close_month(self) -> date:
        """The date that picks the close month (A-1)."""
        return self.occurred_date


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
    """API shape of a log row. There is no money field in a pest log."""
    return {
        "pest_log_id": str(r["pest_log_id"]),
        "crop_cycle_id": r["crop_cycle_id"],
        "field_id": _opt_str(r["field_id"]),
        "work_log_id": _opt_str(r["work_log_id"]),
        "pest_detail_id": _opt_str(r["pest_detail_id"]),
        "pest_detail_code": r["pest_detail_code"],
        "pest_detail_name": r["pest_detail_name"],
        "pest_category_code": r["pest_category_code"],
        "pest_category_name": r["pest_category_name"],
        "occurred_date": _iso(r["occurred_date"]),
        "severity_level": r["severity_level"],
        "damaged_area_m2": _num(r["damaged_area_m2"]),
        "action_taken": r["action_taken"],
        "ai_response_id": _opt_str(r["ai_response_id"]),
        "ai_advice": None,
        "photo_count": int(r["photo_count"]),
        "photos": [],
        "created_at": _iso(r["created_at"]),
        "created_by": _opt_str(r["created_by"]),
        "updated_at": _iso(r["updated_at"]),
        "cancelled_at": _iso(r["cancelled_at"]),
        "cancelled_by": _opt_str(r["cancelled_by"]),
        "cancel_reason": r["cancel_reason"],
    }


# ---- reads --------------------

def _view_row(conn: Connection, log_id: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(text(_VIEW_SQL + " WHERE l.pest_log_id = :l"), {"l": log_id}).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def _view_rows(conn: Connection, ids: list[uuid.UUID]) -> list[dict[str, Any]]:
    """QA-D-085 (WO-414): the view rows of a whole page in ONE statement (WO-313 pattern), in the order of ``ids``."""
    if not ids:
        return []
    found = {
        str(r["pest_log_id"]): dict(r)
        for r in conn.execute(
            text(_VIEW_SQL + " WHERE l.pest_log_id = ANY(CAST(:ids AS uuid[]))"), {"ids": [str(i) for i in ids]}
        ).mappings()
    }
    return [found[str(i)] for i in ids if str(i) in found]


def read_pest_log(conn: Connection, pest_log_id: uuid.UUID | str) -> dict[str, Any]:
    """One log as an API-shaped dict with its live photos (``file_id``, never a storage key) and, when the AI module has
    registered a summary provider and an advice is linked, ``ai_advice``. 404 when unknown or not an id; a cancelled
    log is returned too. No access check (the caller's gate did it)."""
    lid = to_uuid(pest_log_id)
    row = _view_row(conn, lid)
    out = _present(row)
    out["photos"] = photos.list_photos(conn, lid)
    if row["ai_response_id"] is not None and _ai_summary_provider is not None:
        summary = _ai_summary_provider(conn, uuid.UUID(str(row["ai_response_id"])))
        out["ai_advice"] = None if summary is None else dict(summary)
    return out


def get_pest_log(conn: Connection, ctx: AuthzContext, pest_log_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: the log as ``read_pest_log`` shapes it, after the access check (403 unless the caller may see the log's
    cycle: account + ASSIGNED_FIELDS; an unknown id is the same 403)."""
    ensure_log_access(conn, ctx, pest_log_id)
    return read_pest_log(conn, pest_log_id)


def get_log_scope(conn: Connection, pest_log_id: uuid.UUID | str) -> LogScope:
    lid = to_uuid(pest_log_id)
    r = conn.execute(
        text(
            """SELECT l.pest_log_id, l.crop_cycle_id, l.occurred_date, l.created_by, l.cancelled_at,
                      COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                 FROM pest_disease_log l JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id
                 JOIN field f ON f.field_id = cc.field_id WHERE l.pest_log_id = :l"""
        ),
        {"l": lid},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return LogScope(
        lid, r.crop_cycle_id, None if r.farm_id is None else uuid.UUID(str(r.farm_id)), r.occurred_date,
        None if r.created_by is None else uuid.UUID(str(r.created_by)), r.cancelled_at is not None,
    )


@dataclass(frozen=True)
class PestScope:
    """Public scope of a pest log for another module (the AI module, WO-413): the five columns it needs and the farm."""

    pest_log_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID
    occurred_date: date
    created_by: uuid.UUID | None
    is_cancelled: bool


def pest_scope(conn: Connection, pest_log_id: uuid.UUID | str, *, lock: bool = False) -> PestScope:
    """Public: where a pest log lives (WO-413; PD-33). ``lock=True`` keeps a row lock (``FOR UPDATE``) until the
    caller's transaction ends. 404 for an unknown or malformed id, or a log whose cycle has no farm. Never commits."""
    lid = to_uuid(pest_log_id)
    r = conn.execute(
        text(
            """SELECT l.pest_log_id, l.crop_cycle_id, l.occurred_date, l.created_by, l.cancelled_at
                 FROM pest_disease_log l
                WHERE l.pest_log_id = :l""" + (" FOR UPDATE OF l" if lock else "")
        ),
        {"l": lid},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    farm = get_cycle_scope(conn, r.crop_cycle_id).farm_business_id
    if farm is None:
        raise AppError(NOT_FOUND, "resource not found")
    return PestScope(
        lid, r.crop_cycle_id, farm, r.occurred_date,
        None if r.created_by is None else uuid.UUID(str(r.created_by)), r.cancelled_at is not None,
    )


def ensure_log_access(conn: Connection, ctx: AuthzContext, pest_log_id: uuid.UUID | str) -> LogScope:
    """403 unless the caller may see the log's cycle (account + ASSIGNED_FIELDS, ADR-0168). Unknown id: same 403."""
    try:
        scope = get_log_scope(conn, pest_log_id)
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
    except AppError as exc:
        raise deny() from exc
    return scope


# ---- AI hooks (public; WO-403) --------------------

def pest_context_for_ai(conn: Connection, pest_log_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: the values an AI advice request may carry (``rules.AI_KEYS``, ADR-0103): crop, pest code, severity, month
    of occurrence, damaged area; ``growth_stage_code`` is None here (the AI module fills it from the growth module).
    No field, cycle or user identifier, coordinate, action text or photo is returned. 404 when unknown, 409 when
    cancelled. Takes the caller's ``Connection`` like every public function (the work order wrote it without one)."""
    lid = to_uuid(pest_log_id)
    r = conn.execute(
        text(
            """SELECT l.severity_level, l.occurred_date, l.damaged_area_m2, l.cancelled_at,
                      d.detail_code AS pest_code, cm.crop_code
                 FROM pest_disease_log l
                 LEFT JOIN code_detail d ON d.detail_id = l.pest_detail_id
                 LEFT JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id
                 LEFT JOIN crop_master cm ON cm.crop_id = cc.crop_id
                WHERE l.pest_log_id = :l"""
        ),
        {"l": lid},
    ).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    if r["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 병해충 기록에는 AI 조언을 요청할 수 없습니다.")
    return rules.build_ai_context(dict(r))


def link_ai_response(conn: Connection, pest_log_id: uuid.UUID | str, response_id: uuid.UUID | str) -> None:
    """Public (WO-403): connect an ``ai_response_log.response_id`` to the log. Only ``ai_response_id`` changes: it is
    not a user correction, so ``updated_at`` (the lock token) and the close period are left alone; the AI module
    audits its own action. 404 unknown log, 409 cancelled log, 422 unknown response."""
    lid = to_uuid(pest_log_id)
    rid = response_id if isinstance(response_id, uuid.UUID) else _parse_response_id(response_id)
    row = conn.execute(
        text("SELECT cancelled_at FROM pest_disease_log WHERE pest_log_id = :l FOR UPDATE"), {"l": lid}
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    if row.cancelled_at is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 병해충 기록에는 AI 조언을 연결할 수 없습니다.")
    found = conn.execute(text("SELECT 1 FROM ai_response_log WHERE response_id = :r"), {"r": rid}).first()
    if found is None:
        raise AppError(UNPROCESSABLE, "AI 응답을 찾을 수 없습니다",
                       field_errors=[FieldError("response_id", "invalid_reference", "AI 응답을 찾을 수 없습니다")])
    conn.execute(text("UPDATE pest_disease_log SET ai_response_id = :r WHERE pest_log_id = :l"), {"r": rid, "l": lid})


def _parse_response_id(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise AppError(UNPROCESSABLE, "AI 응답을 찾을 수 없습니다",
                       field_errors=[FieldError("response_id", "invalid_reference", "AI 응답을 찾을 수 없습니다")]) \
            from None


# ---- list --------------------

def _query_error(name: str, message: str) -> AppError:
    return AppError(INVALID_QUERY, message, field_errors=[FieldError(name, "invalid_value", message)])


def parse_list_query(*, crop_cycle_id: str | None, pest_detail_id: str | None) -> tuple[str | None, uuid.UUID | None]:
    """API spec: a wrong parameter is ``400 INVALID_QUERY``."""
    if crop_cycle_id is not None and not rules.CYCLE_ID_RE.match(crop_cycle_id):
        raise _query_error("crop_cycle_id", "crop_cycle_id has an invalid format")
    detail: uuid.UUID | None = None
    if pest_detail_id is not None:
        try:
            detail = uuid.UUID(pest_detail_id)
        except ValueError:
            raise _query_error("pest_detail_id", "pest_detail_id must be a UUID") from None
    return crop_cycle_id, detail


def list_for_api(
    conn: Connection, ctx: AuthzContext, farm: uuid.UUID, crop_cycle_id: str | None, pest_detail_id: uuid.UUID | None,
    *, include_cancelled: bool, limit: int, offset: int,
) -> dict[str, Any]:
    """Logs of a cycle (or of the account, within the caller's scope), newest first, with ``total`` / ``limit`` /
    ``offset``. FIELD_WORKER (ASSIGNED_FIELDS): only cycles with a current assignment."""
    where = """COALESCE(cc.farm_business_id, f.farm_business_id) = :farm
        AND (CAST(:cycle AS text) IS NULL OR l.crop_cycle_id = :cycle)
        AND (CAST(:detail AS uuid) IS NULL OR l.pest_detail_id = :detail)
        AND (:inc OR l.cancelled_at IS NULL)
        AND (NOT :restricted OR EXISTS (SELECT 1 FROM field_assignment fa WHERE fa.crop_cycle_id = l.crop_cycle_id
                                         AND fa.user_id = :uid AND fa.revoked_at IS NULL))"""
    frm = """FROM pest_disease_log l JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id
             JOIN field f ON f.field_id = cc.field_id"""
    params = {
        "farm": farm, "cycle": crop_cycle_id, "detail": pest_detail_id, "inc": include_cancelled,
        "restricted": farm in ctx.restricted_farm_ids, "uid": ctx.user_id,
    }
    total = conn.execute(text(f"SELECT count(*) {frm} WHERE {where}"), params).scalar_one()
    found = conn.execute(
        text(f"""SELECT l.pest_log_id {frm} WHERE {where}
                  ORDER BY l.occurred_date DESC, l.created_at DESC, l.pest_log_id LIMIT :lim OFFSET :off"""),
        {**params, "lim": limit, "off": offset},
    ).all()
    items = [_present(r) for r in _view_rows(conn, [uuid.UUID(str(r[0])) for r in found])]
    return {"items": items, "total": int(total), "limit": limit, "offset": offset}


# ---- shared checks --------------------

def assert_may_write_record(ctx: AuthzContext, created_by: uuid.UUID | None) -> None:
    """API spec Extended section 0: a caller who is only FIELD_WORKER touches only the records they wrote."""
    if must_hide_sensitive(ctx.roles) and created_by != ctx.user_id:
        raise deny()


def _unprocessable(field: str, code: str, message: str) -> AppError:
    return AppError(UNPROCESSABLE, message, field_errors=[FieldError(field, code, message)])


def _check_field(conn: Connection, crop_cycle_id: str, field_id: uuid.UUID) -> None:
    if get_cycle_scope(conn, crop_cycle_id).field_id != field_id:
        raise _unprocessable("field_id", "not_cycle_field", "field_id 는 작형의 필지여야 합니다")


def _check_work_log(conn: Connection, farm: uuid.UUID, crop_cycle_id: str, work_log_id: uuid.UUID) -> None:
    try:
        scope = get_work_log_scope(conn, work_log_id)
    except AppError:
        scope = None
    if scope is None or scope.farm_business_id != farm:  # unknown and another account's id: the same answer
        raise rules.bad("work_log_id", "invalid_reference", "작업일지를 찾을 수 없습니다")
    if scope.crop_cycle_id != crop_cycle_id:
        raise _unprocessable("work_log_id", "work_log_cycle_mismatch", "작업일지가 같은 작형의 것이어야 합니다")
    if scope.is_cancelled:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 작업일지는 연결할 수 없습니다.")


def _differs(old: Any, new: Any) -> bool:
    """A stored value against a parsed one (UUID columns may come back as text)."""
    if old is None or new is None:
        return old is not new
    if isinstance(new, uuid.UUID):
        return str(old) != str(new)
    return bool(old != new)


def _action_text(value: str | None) -> str | None:
    return value if value else None  # blank text is no text


def _audit_row(conn: Connection, log_id: uuid.UUID) -> dict[str, Any]:
    """The row as audited (before / after): the table columns without the joined names and the photo count."""
    r = _view_row(conn, log_id)
    keys = ("pest_log_id", "crop_cycle_id", "field_id", "work_log_id", "pest_detail_id", "occurred_date",
            "severity_level", "damaged_area_m2", "action_taken", "ai_response_id", "created_by", "cancelled_at",
            "cancelled_by", "cancel_reason")
    return {k: audit.to_jsonable(r[k]) for k in keys}


# ---- create (FR-PEST-01) --------------------

# @trace FR-PEST-01
def create_pest_log(
    conn: Connection, ctx: AuthzContext, body: schemas.PestCreate
) -> tuple[dict[str, Any], AuthzContext]:
    """Register a log. Order: format (400, before this function) -> account and assignment (403) -> close period (409)
    -> code, field, work log (422 / 400 / 409) -> row + audit. The cycle decides the account: ``ctx`` came from a
    farm-agnostic or farm-named permission check and is judged again for the cycle's account (an unknown cycle and
    another account's cycle are the same 403). Returns the log and the context judged for the cycle's account."""
    cycle_id = body.crop_cycle_id
    try:
        scope = get_cycle_scope(conn, cycle_id)
    except AppError as exc:
        raise deny() from exc
    farm = scope.farm_business_id
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise deny()
    ctx_farm = authorize(conn, ctx.user_id, "PEST_DISEASE_CREATE", farm)
    ensure_cycle_access(conn, ctx_farm, cycle_id)
    close_guard.assert_open(conn, farm, year_month=body.occurred_date, crop_cycle_id=cycle_id)
    codes.check_pest_detail(conn, body.pest_detail_id)
    if body.field_id is not None:
        _check_field(conn, cycle_id, body.field_id)
    if body.work_log_id is not None:
        _check_work_log(conn, farm, cycle_id, body.work_log_id)
    log_id = conn.execute(
        text(
            """INSERT INTO pest_disease_log (crop_cycle_id, field_id, work_log_id, pest_detail_id, occurred_date,
                                             severity_level, damaged_area_m2, action_taken, created_by)
               VALUES (:c, :f, :w, :d, :o, :s, :a, :t, :u) RETURNING pest_log_id"""
        ),
        {"c": cycle_id, "f": body.field_id or scope.field_id, "w": body.work_log_id, "d": body.pest_detail_id,
         "o": body.occurred_date, "s": body.severity_level, "a": body.damaged_area_m2,
         "t": _action_text(body.action_taken), "u": ctx.user_id},
    ).scalar_one()
    lid = uuid.UUID(str(log_id))
    audit.record(conn, "pest_disease_log", lid, "CREATE", None, _audit_row(conn, lid), None, ctx.user_id,
                 actor_role(ctx_farm))
    return read_pest_log(conn, lid), ctx_farm


# ---- correction (ADR-0054 pattern B) --------------------

def _lock_log(conn: Connection, log_id: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(
        text(
            """SELECT pest_log_id, crop_cycle_id, field_id, work_log_id, pest_detail_id, occurred_date, severity_level,
                      damaged_area_m2, action_taken, created_by, updated_at, cancelled_at
                 FROM pest_disease_log WHERE pest_log_id = :l FOR UPDATE"""
        ),
        {"l": log_id},
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


# @trace FR-PEST-01
def update_pest_log(
    conn: Connection, ctx: AuthzContext, pest_log_id: uuid.UUID | str, body: schemas.PestPatch
) -> dict[str, Any]:
    """Correct a log; ``reason`` is mandatory (checked by the body model), ``crop_cycle_id`` cannot be sent. Order:
    account and assignment (403) -> own record (403) -> close period, old month then new month (409) -> optimistic lock
    (409) -> cancelled (409) -> required nulls and no-change (400) -> code, field, work log -> update -> audit."""
    scope = ensure_log_access(conn, ctx, pest_log_id)
    farm = scope.farm_business_id
    assert farm is not None
    row = _lock_log(conn, scope.pest_log_id)
    assert_may_write_record(ctx, scope.created_by)
    given = body.model_fields_set - {"reason", "expected_updated_at"}
    close_guard.assert_open(conn, farm, year_month=row["occurred_date"], crop_cycle_id=scope.crop_cycle_id)
    new_date = body.occurred_date if "occurred_date" in given else None
    if new_date is not None and new_date != row["occurred_date"]:
        close_guard.assert_open(conn, farm, year_month=new_date, crop_cycle_id=scope.crop_cycle_id)
    if body.expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "pest_disease_log", "pest_log_id", scope.pest_log_id,
                                      body.expected_updated_at)
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 병해충 기록은 수정할 수 없습니다.")
    for name in _REQUIRED:
        if name in given and getattr(body, name) is None:
            raise rules.bad(name, "null_not_allowed", f"{name} 은(는) null 로 지울 수 없습니다")
    wanted = {name: getattr(body, name) for name in _PATCH_COLUMNS if name in given}
    if "action_taken" in wanted:
        wanted["action_taken"] = _action_text(wanted["action_taken"])
    changes = {k: v for k, v in wanted.items() if _differs(row[k], v)}
    if not changes:
        first = next(iter(wanted), "reason")
        raise rules.bad(first, "no_change" if wanted else "nothing_to_change", "수정할 내용이 없습니다")
    if "pest_detail_id" in changes:
        codes.check_pest_detail(conn, changes["pest_detail_id"])
    if changes.get("field_id") is not None:
        _check_field(conn, scope.crop_cycle_id, changes["field_id"])
    if changes.get("work_log_id") is not None:
        _check_work_log(conn, farm, scope.crop_cycle_id, changes["work_log_id"])
    before = _audit_row(conn, scope.pest_log_id)
    sets = ", ".join(f"{k} = :{k}" for k in changes if k in _PATCH_COLUMNS)  # names come from the fixed tuple only
    conn.execute(
        text(f"UPDATE pest_disease_log SET {sets}, updated_at = now() WHERE pest_log_id = :l"),
        {**changes, "l": scope.pest_log_id},
    )
    after = _audit_row(conn, scope.pest_log_id)
    audit.record(conn, "pest_disease_log", scope.pest_log_id, "UPDATE", before, after, body.reason, ctx.user_id,
                 actor_role(ctx))
    return read_pest_log(conn, scope.pest_log_id)


# ---- cancel (ADR-0057 pattern: cancelled_at columns, DDL 3) --------------------

# @trace FR-PEST-01
def cancel_pest_log(
    conn: Connection, ctx: AuthzContext, pest_log_id: uuid.UUID | str, body: schemas.CancelBody
) -> dict[str, Any]:
    """Cancel a log: kept for good, out of every list and aggregate; photos and the linked AI advice stay (A-5).
    Reason mandatory, audited by the cancel helper (before / after, actor role)."""
    why = cancel.require_reason(body)
    scope = ensure_log_access(conn, ctx, pest_log_id)
    farm = scope.farm_business_id
    assert farm is not None
    row = _lock_log(conn, scope.pest_log_id)
    assert_may_write_record(ctx, scope.created_by)
    close_guard.assert_open(conn, farm, year_month=row["occurred_date"], crop_cycle_id=scope.crop_cycle_id)
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 병해충 기록입니다. 취소는 되돌릴 수 없습니다.")
    cancel.cancel_with_columns(conn, "pest_disease_log", "pest_log_id", scope.pest_log_id, reason=why,
                               actor_user=ctx.user_id, actor_role=actor_role(ctx))
    return read_pest_log(conn, scope.pest_log_id)
