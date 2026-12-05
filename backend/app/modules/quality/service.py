"""Quality-test logic (FR-QUAL-01/02/03/05/06; ADR-0013, ADR-0043, ADR-0054, ADR-0055, ADR-0056, ADR-0057, ADR-0178;
API spec Extended v1.10 section 4, section 9).

The service never commits: the router commits once so the row and its ``audit_log`` row go together. The crop cycle and
the harvest are reached only through the public functions of ``app.modules.crop_cycle`` / ``app.modules.harvest``
(PD-33).

Assumptions (RESULT-WO-405 section 5, conservative defaults):
* A-1 Closing month = ``test_date`` (the spec names none; PPM supplement 2). The close check comes before every other
  validation and state check (ADR-0178 section 1).
* A-2 A grade must be a child of the ``OFFICIAL`` (resp. ``BUYER``) detail of ``QUALITY_GRADE_SYSTEM``, active and not
  DEPRECATED. A DRAFT grade is allowed (the four official grades are DRAFT seed rows) and is shown as not confirmed.
* A-3 An unknown harvest and another account's harvest are the same 400 on ``harvest_log_id``; a harvest that belongs
  to another cycle of the account is 422 (API spec); a cancelled harvest takes no test (409).
* A-4 ``inspection_org`` / ``certificate_no`` have no DDL column: refused with 400 (see schemas).
* A-5 PATCH needs no optimistic lock (API spec 0.5.3 lists money/approval endpoints only); a sent
  ``expected_updated_at`` is checked.
* A-6 Cancel is refused (409) while a grade-change request of the test is PENDING. The check is one read-only query on
  ``quality_test_history`` (WO-406 owns the flow and has no public function yet).
"""
from __future__ import annotations

import uuid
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
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, authorize
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.harvest import get_harvest
from app.modules.quality import rules, schemas

_DENIED = "접근 권한이 없습니다"
GRADE_GROUP = "QUALITY_GRADE_SYSTEM"
DEFAULT_LIMIT, MAX_LIMIT = 100, 500
_PATCH_COLS = ("test_date", "moisture_percent", "defect_rate", "marketable_rate", "whole_grain_rate")
_REQUIRED = ("test_date", "moisture_percent")  # an explicit null is a 400
_SYSTEM_OF = {"official_grade_detail_id": "OFFICIAL", "buyer_grade_detail_id": "BUYER"}


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _json(row: Any) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in dict(row).items()}


def actor_role(ctx: AuthzContext) -> str | None:
    for r in ("FARM_OWNER", "FARM_MANAGER"):  # the roles that hold QUALITY_CREATE
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


def _uuid(value: uuid.UUID | str) -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


# ---- reads (public) -------------------------------------------------------------------------------------------------

def _fetch(conn: Connection, quality_test_id: uuid.UUID | str, *, lock: bool = False) -> dict[str, Any]:
    row = conn.execute(
        text("SELECT * FROM quality_test WHERE quality_test_id = :q" + (" FOR UPDATE" if lock else "")),
        {"q": _uuid(quality_test_id)},
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


# @trace FR-QUAL-06
def _grade_views(conn: Connection, detail_ids: set[uuid.UUID]) -> dict[str, dict[str, Any]]:
    if not detail_ids:
        return {}
    found = conn.execute(
        text("SELECT detail_id, detail_code, detail_name, review_status FROM code_detail WHERE detail_id = ANY(:ids)"),
        {"ids": list(detail_ids)},
    ).mappings()
    return {
        str(r["detail_id"]): {
            "detail_id": str(r["detail_id"]), "detail_code": r["detail_code"], "detail_name": r["detail_name"],
            "review_status": r["review_status"],
            # FR-QUAL-06: criteria that are not confirmed (DRAFT/REVIEWED) are shown as such, never as a final value
            "is_confirmed": r["review_status"] == "APPROVED",
        }
        for r in found
    }


def _api_rows(conn: Connection, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ids = {r[k] for r in rows for k in _SYSTEM_OF if r.get(k) is not None}
    views = _grade_views(conn, {uuid.UUID(str(i)) for i in ids})
    out = []
    for r in rows:
        j = _json(r)
        j["official_grade"] = views.get(str(r["official_grade_detail_id"])) if r["official_grade_detail_id"] else None
        j["buyer_grade"] = views.get(str(r["buyer_grade_detail_id"])) if r["buyer_grade_detail_id"] else None
        out.append(j)
    return out


def get_quality_test(conn: Connection, quality_test_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: the quality test as an API-shaped dict with its grades (JSON-safe values). 404 when unknown or not an
    id. A cancelled row is returned too (``cancelled_at`` set)."""
    return _api_rows(conn, [_fetch(conn, quality_test_id)])[0]


def _cycle_tests(conn: Connection, crop_cycle_id: str) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute(
        text("""SELECT * FROM quality_test WHERE crop_cycle_id = :c AND cancelled_at IS NULL
                ORDER BY test_date, created_at, quality_test_id"""), {"c": crop_cycle_id}).mappings()]


# @trace FR-QUAL-05
def quality_rates_of_cycle(conn: Connection, crop_cycle_id: str) -> dict[str, Any]:
    """Public: KPI commercialization / defect rate of a cycle from its live harvests (raw-quantity denominator,
    ADR-0055) plus the test's own rates apart as ``sample_rates`` (reference only)."""
    harvests = conn.execute(
        text("""SELECT raw_harvest_qty, marketable_qty, non_marketable_qty FROM harvest_log
                 WHERE crop_cycle_id = :c AND cancelled_at IS NULL"""), {"c": crop_cycle_id}).all()
    k = rules.kpi_rates([rules.HarvestFact(r[0], r[1], r[2]) for r in harvests])
    s = rules.sample_rates([
        rules.SampleFact(t["marketable_rate"], t["defect_rate"], t["whole_grain_rate"], t["moisture_percent"])
        for t in _cycle_tests(conn, crop_cycle_id)])

    def f(v: Decimal | None) -> float | None:
        return None if v is None else float(v)

    return {
        "crop_cycle_id": crop_cycle_id,
        "raw_harvest_qty_total": float(k.raw_total), "marketable_qty_total": float(k.marketable_total),
        "non_marketable_qty_total": float(k.non_marketable_total), "harvest_count": k.harvest_count,
        "marketable_missing_count": k.marketable_missing_count,
        "non_marketable_missing_count": k.non_marketable_missing_count,
        "marketable_rate_pct": f(k.marketable_rate_pct), "defect_rate_pct": f(k.defect_rate_pct),
        "null_reason": k.null_reason, "basis": "HARVEST_LOG_RAW",
        "sample_rates": {
            "test_count": s.test_count, "marketable_rate_avg": f(s.marketable_rate_avg),
            "defect_rate_avg": f(s.defect_rate_avg), "whole_grain_rate_avg": f(s.whole_grain_rate_avg),
            "moisture_avg": f(s.moisture_avg), "is_reference_only": True,
        },
    }


def quality_summary_of_cycle(conn: Connection, crop_cycle_id: str) -> dict[str, Any]:
    """Public (growth-summary of WO-401): the live test count and the latest live test (latest ``test_date``)."""
    tests = _cycle_tests(conn, crop_cycle_id)
    if not tests:
        return {"crop_cycle_id": crop_cycle_id, "test_count": 0, "latest": None}
    latest = _api_rows(conn, [tests[-1]])[0]
    keep = ("quality_test_id", "harvest_log_id", "test_date", "moisture_percent", "defect_rate", "marketable_rate",
            "whole_grain_rate", "official_grade", "buyer_grade")
    return {"crop_cycle_id": crop_cycle_id, "test_count": len(tests), "latest": {k: latest[k] for k in keep}}


# ---- scope / access -------------------------------------------------------------------------------------------------

def get_quality_scope(conn: Connection, quality_test_id: uuid.UUID | str) -> tuple[uuid.UUID, str, uuid.UUID | None]:
    """(id, crop_cycle_id, farm) of a test. 404 when unknown."""
    row = _fetch(conn, quality_test_id)
    return row["quality_test_id"], row["crop_cycle_id"], get_cycle_scope(conn, row["crop_cycle_id"]).farm_business_id


def ensure_quality_access(conn: Connection, ctx: AuthzContext, quality_test_id: uuid.UUID | str) -> uuid.UUID:
    """403 unless the caller may see the test's cycle (account scope). Unknown id: the same 403. Returns the farm."""
    try:
        _, cycle_id, farm = get_quality_scope(conn, quality_test_id)
        ensure_cycle_access(conn, ctx, cycle_id)
    except AppError as exc:
        raise _deny() from exc
    if farm is None:
        raise _deny()
    return farm


# ---- list (FR-QUAL-01) ----------------------------------------------------------------------------------------------

def parse_list_query(*, crop_cycle_id: str | None, harvest_log_id: str | None) -> tuple[str | None, uuid.UUID | None]:
    """API spec: a wrong parameter is 400 ``INVALID_QUERY``."""
    if crop_cycle_id is not None and not schemas.CYCLE_ID_RE.match(crop_cycle_id):
        msg = "crop_cycle_id has an invalid format"
        raise AppError(INVALID_QUERY, msg, field_errors=[FieldError("crop_cycle_id", "invalid_value", msg)])
    harvest: uuid.UUID | None = None
    if harvest_log_id is not None:
        try:
            harvest = uuid.UUID(harvest_log_id)
        except ValueError:
            msg = "harvest_log_id must be a UUID"
            raise AppError(INVALID_QUERY, msg, field_errors=[FieldError("harvest_log_id", "invalid_value", msg)]) \
                from None
    return crop_cycle_id, harvest


def list_for_api(
    conn: Connection, farm: uuid.UUID, crop_cycle_id: str | None, harvest_log_id: uuid.UUID | None, *,
    include_cancelled: bool, limit: int, offset: int,
) -> dict[str, Any]:
    where = """COALESCE(cc.farm_business_id, f.farm_business_id) = :farm
               AND (CAST(:cycle AS text) IS NULL OR q.crop_cycle_id = :cycle)
               AND (CAST(:harvest AS uuid) IS NULL OR q.harvest_log_id = :harvest)
               AND (:inc OR q.cancelled_at IS NULL)"""
    params = {"farm": farm, "cycle": crop_cycle_id, "harvest": harvest_log_id, "inc": include_cancelled}
    frm = """FROM quality_test q JOIN crop_cycle cc ON cc.crop_cycle_id = q.crop_cycle_id
             JOIN field f ON f.field_id = cc.field_id"""
    total = conn.execute(text(f"SELECT count(*) {frm} WHERE {where}"), params).scalar_one()
    found = [dict(r) for r in conn.execute(
        text(f"""SELECT q.* {frm} WHERE {where}
                  ORDER BY q.test_date, q.created_at, q.quality_test_id LIMIT :limit OFFSET :offset"""),
        {**params, "limit": limit, "offset": offset}).mappings()]
    return {"items": _api_rows(conn, found), "total": total, "limit": limit, "offset": offset}


# ---- shared checks --------------------------------------------------------------------------------------------------

def _check_grade(conn: Connection, field: str, detail_id: uuid.UUID) -> None:
    system = _SYSTEM_OF[field]
    r = conn.execute(
        text(
            """SELECT d.is_active, d.review_status, c.category_group, p.detail_code AS parent_code
                 FROM code_detail d JOIN code_category c ON c.category_id = d.category_id
                 LEFT JOIN code_detail p ON p.detail_id = d.parent_detail_id
                WHERE d.detail_id = :d"""
        ),
        {"d": detail_id},
    ).first()
    if r is None or r.category_group != GRADE_GROUP:
        raise _bad(field, "invalid_reference", "품질등급 체계(QUALITY_GRADE_SYSTEM)의 등급 코드가 아닙니다")
    if r.parent_code != system:
        raise _bad(field, "wrong_grade_system", f"{system} 체계에 속한 등급 코드여야 합니다")
    if not r.is_active or r.review_status == "DEPRECATED":
        raise _bad(field, "inactive_code", "사용 중지된 등급 코드입니다")


def _pending_change(conn: Connection, quality_test_id: uuid.UUID) -> bool:
    """A-6: one read-only query; the change-request flow itself belongs to WO-406 (FR-QUAL-04)."""
    return conn.execute(
        text("SELECT 1 FROM quality_test_history WHERE quality_test_id = :q AND approval_status = 'PENDING' LIMIT 1"),
        {"q": quality_test_id},
    ).first() is not None


# ---- create (FR-QUAL-01, FR-QUAL-02) --------------------------------------------------------------------------------

def create_quality_test(conn: Connection, ctx: AuthzContext, body: schemas.QualityCreate) -> dict[str, Any]:
    """The cycle decides the account. ``ctx`` came from a farm-agnostic or farm-named permission check; it is judged
    again for the cycle's account (an unknown cycle and another account's cycle are the same 403)."""
    cycle_id = body.crop_cycle_id
    try:
        farm = get_cycle_scope(conn, cycle_id).farm_business_id
    except AppError as exc:
        raise _deny() from exc
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise _deny()
    ctx_farm = authorize(conn, ctx.user_id, "QUALITY_CREATE", farm)
    ensure_cycle_access(conn, ctx_farm, cycle_id)
    close_guard.assert_open(conn, farm, year_month=body.test_date, crop_cycle_id=cycle_id)
    try:
        harvest = get_harvest(conn, body.harvest_log_id)
        harvest_farm = get_cycle_scope(conn, harvest["crop_cycle_id"]).farm_business_id
    except AppError:
        harvest, harvest_farm = None, None
    if harvest is None or harvest_farm != farm:
        raise _bad("harvest_log_id", "invalid_reference", "수확 기록을 찾을 수 없습니다")
    if harvest["crop_cycle_id"] != cycle_id:
        raise AppError(UNPROCESSABLE, "crop_cycle_id가 수확 기록의 작형과 다릅니다",
                       field_errors=[FieldError("crop_cycle_id", "harvest_cycle_mismatch",
                                                "수확 기록의 작형과 같아야 합니다")])
    if harvest["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 수확 기록에는 품질검사를 등록할 수 없습니다.")
    for field in _SYSTEM_OF:
        value = getattr(body, field)
        if value is not None:
            _check_grade(conn, field, value)
    qid = conn.execute(
        text(
            """INSERT INTO quality_test (harvest_log_id, crop_cycle_id, test_date, official_grade_detail_id,
                                         buyer_grade_detail_id, moisture_percent, defect_rate, marketable_rate,
                                         whole_grain_rate, graded_by)
               VALUES (:h, :c, :d, :og, :bg, :mo, :df, :mk, :wg, :u) RETURNING quality_test_id"""
        ),
        {"h": body.harvest_log_id, "c": cycle_id, "d": body.test_date, "og": body.official_grade_detail_id,
         "bg": body.buyer_grade_detail_id, "mo": body.moisture_percent, "df": body.defect_rate,
         "mk": body.marketable_rate, "wg": body.whole_grain_rate, "u": ctx.user_id},
    ).scalar_one()
    row = _fetch(conn, qid)
    audit.record(conn, "quality_test", uuid.UUID(str(qid)), "CREATE", None, _json(row), None, ctx.user_id,
                 actor_role(ctx_farm))
    return get_quality_test(conn, qid)


# ---- correction (FR-QUAL-01; measured values only) --------------------------------------------------------

def update_quality_test(
    conn: Connection, ctx: AuthzContext, quality_test_id: uuid.UUID | str, patch: schemas.QualityPatch
) -> dict[str, Any]:
    """Public: correct the measured values before the close, with reason and audit (ADR-0054 pattern B). The grade
    fields are refused with 422: a grade changes only through the change request flow."""
    farm = ensure_quality_access(conn, ctx, quality_test_id)
    row = _fetch(conn, quality_test_id, lock=True)
    close_guard.assert_open(conn, farm, year_month=row["test_date"], crop_cycle_id=row["crop_cycle_id"])
    given = patch.model_fields_set
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 품질검사는 수정할 수 없습니다.")
    named = [n for n in schemas.GRADE_FIELDS if n in given]
    if named:
        raise AppError(
            UNPROCESSABLE, "등급은 이 API로 바꿀 수 없습니다. 등급 변경 요청(승인)으로 처리하세요.",
            field_errors=[FieldError(n, "grade_change_request_required", "등급 변경 요청으로만 바꿀 수 있습니다")
                          for n in named],
        )
    for name in _REQUIRED:
        if name in given and getattr(patch, name) is None:
            raise _bad(name, "null_not_allowed", f"{name} 은(는) null 로 지울 수 없습니다")
    wanted = {name: getattr(patch, name) for name in _PATCH_COLS if name in given}
    if not wanted:
        raise _bad("moisture_percent", "nothing_to_change", "수정할 값이 없습니다")
    new_date = wanted.get("test_date")
    if new_date is not None and new_date != row["test_date"]:
        close_guard.assert_open(conn, farm, year_month=new_date, crop_cycle_id=row["crop_cycle_id"])
    if patch.expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "quality_test", "quality_test_id", row["quality_test_id"],
                                      patch.expected_updated_at)
    changes = {k: v for k, v in wanted.items() if row[k] != v}
    if not changes:
        raise _bad("moisture_percent", "no_change", "현재 값과 같아 수정할 내용이 없습니다")
    before = _json(row)
    sets = ", ".join(f"{k} = :{k}" for k in changes)  # keys come from the fixed column tuple, never from input
    conn.execute(text(f"UPDATE quality_test SET {sets}, updated_at = now() WHERE quality_test_id = :q"),
                 {**changes, "q": row["quality_test_id"]})
    after = _json(_fetch(conn, row["quality_test_id"]))
    audit.record(conn, "quality_test", row["quality_test_id"], "UPDATE", before, after, patch.reason, ctx.user_id,
                 actor_role(ctx))
    return get_quality_test(conn, row["quality_test_id"])


# ---- cancel (FR-QUAL-01; ADR-0054 pattern A as cancelled_at columns, DDL 3) ------------------------------

def cancel_quality_test(
    conn: Connection, ctx: AuthzContext, quality_test_id: uuid.UUID | str, reason: str
) -> dict[str, Any]:
    """Public: cancel a quality test (kept for good, out of every list and sample figure)."""
    why = cancel.require_reason({"reason": reason})
    farm = ensure_quality_access(conn, ctx, quality_test_id)
    row = _fetch(conn, quality_test_id, lock=True)
    close_guard.assert_open(conn, farm, year_month=row["test_date"], crop_cycle_id=row["crop_cycle_id"])
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 품질검사입니다. 취소는 되돌릴 수 없습니다.")
    if _pending_change(conn, row["quality_test_id"]):
        raise AppError(CONFLICT, "대기 중인 등급 변경 요청이 있어 취소할 수 없습니다. 먼저 승인 또는 반려하세요.")
    cancel.cancel_with_columns(conn, "quality_test", "quality_test_id", row["quality_test_id"], reason=why,
                               actor_user=ctx.user_id, actor_role=actor_role(ctx))
    return get_quality_test(conn, row["quality_test_id"])

