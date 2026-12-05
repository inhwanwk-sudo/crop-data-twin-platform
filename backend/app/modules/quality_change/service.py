"""Quality grade-change requests and their approval (FR-QUAL-04; ADR-0013, ADR-0054, ADR-0056, ADR-0059, ADR-0063,
ADR-0105 HG-06, ADR-0178 section 1, BMD-0017; API spec Extended v1.10 section 4).

The service never commits: the router commits once so the history row, the grade and the ``audit_log`` row go together.
The quality test and the crop cycle are reached through public functions of ``app.modules.quality`` /
``app.modules.crop_cycle`` (PD-33). This module is the only writer of ``quality_test_history`` and, after the
registration of WO-405, of the two grade columns of ``quality_test``.

Assumptions (RESULT-WO-406 section 5, conservative defaults):
* A-1 Closing month = ``test_date`` of the quality test (PPM supplement 2). ``close_guard.assert_open`` (month and the
  cycle's season) runs before every other check, also before the state check (ADR-0178 section 1).
* A-2 Order after the close check: requester != approver (403), then the state (409), then the optimistic lock.
* A-3 A request for the grade the test already has is 422; a cancelled test takes no request and no decision (409
  ``INVALID_STATE_TRANSITION``); an unusable grade code (wrong system, inactive, DEPRECATED) is 400 on
  ``new_grade_detail_id``. A DRAFT grade is allowed (the four official grades are DRAFT seed rows, as in WO-405).
* A-4 The reject reason goes to ``audit_log.reason``; ``quality_test_history.reason`` keeps the request reason.
* A-5 Approval writes the grade column, ``quality_test.approved_by`` and ``updated_at``; it never touches ``sales_log``
  (ADR-0105 HG-06: ``affects_existing_sales`` is always false).
* A-6 One PENDING request per test and ``grade_type`` is kept by locking the test row (no unique index exists).
"""
from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, close_guard, concurrency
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
from app.core.permissions import AuthzContext, accessible_field_ids, authorize, require_distinct_actors
from app.modules.crop_cycle import get_cycle_scope
from app.modules.quality import get_quality_test
from app.modules.quality_change import rules, schemas

_DENIED = "접근 권한이 없습니다"
PENDING_TYPE = "QUALITY_APPROVE"
GRADE_GROUP = "QUALITY_GRADE_SYSTEM"
DEFAULT_LIMIT, MAX_LIMIT = 100, 500
_GRADE_COLUMN = {"OFFICIAL": "official_grade_detail_id", "BUYER": "buyer_grade_detail_id"}  # fixed, never from input
_STATUSES = ("PENDING", "APPROVED", "REJECTED")


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _json(row: Any) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in dict(row).items()}


def actor_role(ctx: AuthzContext) -> str | None:
    for r in ("FARM_OWNER", "FARM_MANAGER"):  # the roles that hold QUALITY_CREATE / QUALITY_APPROVE
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


def _uuid(value: uuid.UUID | str) -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def _api_row(row: Any) -> dict[str, Any]:
    """A history row as the API shows it; ``requested_by`` / ``requested_at`` are the request's owner and time."""
    j = _json(row)
    j["requested_by"] = j.get("changed_by")
    j["requested_at"] = j.get("changed_at")
    return j


# ---- public reads ---------------------------------------------------------------------------------------------------

def has_pending_change(conn: Connection, quality_test_id: uuid.UUID | str) -> bool:
    """Public: the quality test has a PENDING grade-change request (the rule that blocks cancelling a test, WO-405 A-6).
    A key that is not an id has none."""
    try:
        key = _uuid(quality_test_id)
    except AppError:
        return False
    return conn.execute(
        text("SELECT 1 FROM quality_test_history WHERE quality_test_id = :q AND approval_status = 'PENDING' LIMIT 1"),
        {"q": key},
    ).first() is not None


def pending_grade_changes(
    conn: Connection, farm_business_ids: Iterable[uuid.UUID], *, crop_cycle_id: str | None = None,
    field_ids: Iterable[uuid.UUID] | None = None, exclude_requester: uuid.UUID | None = None,
) -> list[dict[str, Any]]:
    """PENDING requests of live tests of the given accounts as approval items (ADR-0063 item shape), oldest first.
    ``exclude_requester`` leaves out that user's own requests (ADR-0056). No money key exists on these items."""
    farms = [str(f) for f in farm_business_ids]
    if not farms:
        return []
    fields = None if field_ids is None else [str(f) for f in field_ids]
    found = conn.execute(
        text("""SELECT h.history_id, h.grade_type, h.new_grade_code, h.changed_by, h.changed_at, q.crop_cycle_id,
                       COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                  FROM quality_test_history h JOIN quality_test q ON q.quality_test_id = h.quality_test_id
                  JOIN crop_cycle cc ON cc.crop_cycle_id = q.crop_cycle_id
                  JOIN field f ON f.field_id = cc.field_id
                 WHERE h.approval_status = 'PENDING' AND q.cancelled_at IS NULL
                   AND COALESCE(cc.farm_business_id, f.farm_business_id) = ANY(CAST(:farms AS uuid[]))
                   AND (CAST(:cycle AS text) IS NULL OR q.crop_cycle_id = :cycle)
                   AND (CAST(:fields AS uuid[]) IS NULL OR cc.field_id = ANY(CAST(:fields AS uuid[])))
                   AND (CAST(:me AS uuid) IS NULL OR h.changed_by IS DISTINCT FROM CAST(:me AS uuid))
                 ORDER BY h.changed_at, h.history_id"""),
        {"farms": farms, "cycle": crop_cycle_id, "fields": fields,
         "me": None if exclude_requester is None else str(exclude_requester)},
    ).mappings().all()
    return [
        {
            "type": PENDING_TYPE, "target_id": str(r["history_id"]),
            "title": f"품질등급 변경 승인 대기 - {'공식' if r['grade_type'] == 'OFFICIAL' else '거래처'} "
                     f"{r['new_grade_code'] or ''}".rstrip(),
            "crop_cycle_id": r["crop_cycle_id"], "requested_at": audit.to_jsonable(r["changed_at"]),
            "requested_by": audit.to_jsonable(r["changed_by"]), "farm_business_id": str(r["farm_id"]),
        }
        for r in found
    ]


def pending_grade_changes_for_caller(
    conn: Connection, ctx: AuthzContext, *, crop_cycle_id: str | None = None
) -> list[dict[str, Any]]:
    """Public (``approvals`` source ``QUALITY_APPROVE``): the requests the caller may approve now: the accounts where he
    holds QUALITY_APPROVE (role and data-scope intersection, ASSIGNED_FIELDS applied), his own requests left out."""
    try:
        grant = authorize(conn, ctx.user_id, "QUALITY_APPROVE", ctx.farm_business_id)
    except AppError as exc:
        if exc.error_code != PERMISSION_DENIED:
            raise
        return []
    if not grant.farm_business_ids:
        return []
    return pending_grade_changes(
        conn, grant.farm_business_ids, crop_cycle_id=crop_cycle_id, field_ids=accessible_field_ids(conn, grant),
        exclude_requester=ctx.user_id)


# ---- reads for the API ----------------------------------------------------------------------------------------------

def parse_status(status: str | None) -> str:
    if status is None:
        return "PENDING"
    if status not in _STATUSES:
        msg = "status must be one of " + ", ".join(_STATUSES)
        raise AppError(INVALID_QUERY, msg, field_errors=[FieldError("status", "invalid_value", msg)])
    return status


def list_for_api(
    conn: Connection, ctx: AuthzContext, farm: uuid.UUID, status: str, *, limit: int, offset: int
) -> dict[str, Any]:
    fields = accessible_field_ids(conn, ctx)
    params = {"farm": farm, "status": status, "fields": None if fields is None else [str(f) for f in fields]}
    frm = """FROM quality_test_history h JOIN quality_test q ON q.quality_test_id = h.quality_test_id
             JOIN crop_cycle cc ON cc.crop_cycle_id = q.crop_cycle_id JOIN field f ON f.field_id = cc.field_id
             WHERE COALESCE(cc.farm_business_id, f.farm_business_id) = :farm AND h.approval_status = :status
               AND (CAST(:fields AS uuid[]) IS NULL OR cc.field_id = ANY(CAST(:fields AS uuid[])))"""
    total = conn.execute(text(f"SELECT count(*) {frm}"), params).scalar_one()
    found = conn.execute(
        text(f"""SELECT h.*, q.crop_cycle_id, q.test_date {frm} ORDER BY h.changed_at, h.history_id
                 LIMIT :limit OFFSET :offset"""), {**params, "limit": limit, "offset": offset}).mappings().all()
    return {"items": [_api_row(r) for r in found], "total": total, "limit": limit, "offset": offset}


def history_for_api(conn: Connection, quality_test_id: uuid.UUID, *, limit: int, offset: int) -> dict[str, Any]:
    total = conn.execute(text("SELECT count(*) FROM quality_test_history WHERE quality_test_id = :q"),
                         {"q": quality_test_id}).scalar_one()
    found = conn.execute(
        text("""SELECT * FROM quality_test_history WHERE quality_test_id = :q ORDER BY changed_at, history_id
                LIMIT :limit OFFSET :offset"""),
        {"q": quality_test_id, "limit": limit, "offset": offset}).mappings().all()
    return {"items": [_api_row(r) for r in found], "total": total, "limit": limit, "offset": offset}


# ---- shared helpers -------------------------------------------------------------------------------------------------

def _lock_test(conn: Connection, quality_test_id: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(text("SELECT * FROM quality_test WHERE quality_test_id = :q FOR UPDATE"),
                       {"q": quality_test_id}).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def _farm_of(conn: Connection, test: dict[str, Any]) -> uuid.UUID:
    farm = get_cycle_scope(conn, test["crop_cycle_id"]).farm_business_id
    if farm is None:
        raise _deny()
    return farm


def _close_check(conn: Connection, test: dict[str, Any]) -> None:
    """A-1: month of ``test_date`` and the cycle's season; before every other check (ADR-0178 section 1)."""
    close_guard.assert_open(conn, _farm_of(conn, test), year_month=test["test_date"],
                            crop_cycle_id=test["crop_cycle_id"])


def _check_grade(conn: Connection, grade_type: str, detail_id: uuid.UUID) -> str:
    """The new grade must be an active, not deprecated child of the grade type's system. Returns its code."""
    r = conn.execute(
        text(
            """SELECT d.detail_code, d.is_active, d.review_status, c.category_group, p.detail_code AS parent_code
                 FROM code_detail d JOIN code_category c ON c.category_id = d.category_id
                 LEFT JOIN code_detail p ON p.detail_id = d.parent_detail_id
                WHERE d.detail_id = :d"""
        ),
        {"d": detail_id},
    ).first()
    if r is None or r.category_group != GRADE_GROUP:
        raise _bad("new_grade_detail_id", "invalid_reference",
                   "품질등급 체계(QUALITY_GRADE_SYSTEM)의 등급 코드가 아닙니다")
    if r.parent_code != grade_type:
        raise _bad("new_grade_detail_id", "wrong_grade_system", f"{grade_type} 체계에 속한 등급 코드여야 합니다")
    if not r.is_active or r.review_status == "DEPRECATED":
        raise _bad("new_grade_detail_id", "inactive_code", "사용 중지된 등급 코드입니다")
    return str(r.detail_code)


def _code_of(conn: Connection, detail_id: uuid.UUID | None) -> str | None:
    if detail_id is None:
        return None
    return conn.execute(text("SELECT detail_code FROM code_detail WHERE detail_id = :d"), {"d": detail_id}).scalar()


def _fetch_history(conn: Connection, history_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    row = conn.execute(
        text("SELECT * FROM quality_test_history WHERE history_id = :h" + (" FOR UPDATE" if lock else "")),
        {"h": history_id}).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


# ---- request (TC-FR-QUAL-04-10/11/12) -------------------------------------------------------------------------------

def create_grade_change(
    conn: Connection, ctx: AuthzContext, quality_test_id: uuid.UUID | str, body: schemas.GradeChangeCreate
) -> dict[str, Any]:
    test = _lock_test(conn, _uuid(quality_test_id))  # the lock serializes requests of one test (A-6)
    _close_check(conn, test)
    if test["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 품질검사에는 등급 변경을 요청할 수 없습니다.")
    new_code = _check_grade(conn, body.grade_type, body.new_grade_detail_id)
    previous = test[_GRADE_COLUMN[body.grade_type]]
    if previous is not None and previous == body.new_grade_detail_id:
        raise AppError(UNPROCESSABLE, "현재 등급과 같은 등급으로는 변경을 요청할 수 없습니다.",
                       field_errors=[FieldError("new_grade_detail_id", "same_as_current", "현재 등급과 같습니다")])
    dup = conn.execute(
        text("""SELECT 1 FROM quality_test_history
                 WHERE quality_test_id = :q AND grade_type = :t AND approval_status = 'PENDING' LIMIT 1"""),
        {"q": test["quality_test_id"], "t": body.grade_type}).first()
    if dup is not None:
        raise AppError(CONFLICT, "같은 검사·같은 등급 구분에 승인 대기 중인 변경 요청이 이미 있습니다.")
    hid = conn.execute(
        text(
            """INSERT INTO quality_test_history (quality_test_id, grade_type, previous_grade_detail_id,
                       new_grade_detail_id, previous_grade_code, new_grade_code, reason, approval_status, changed_by)
               VALUES (:q, :t, :pg, :ng, :pc, :nc, :r, 'PENDING', :u) RETURNING history_id"""
        ),
        {"q": test["quality_test_id"], "t": body.grade_type, "pg": previous, "ng": body.new_grade_detail_id,
         "pc": _code_of(conn, previous), "nc": new_code, "r": body.reason, "u": ctx.user_id},
    ).scalar_one()
    row = _fetch_history(conn, hid)
    audit.record(conn, "quality_test_history", uuid.UUID(str(hid)), "CREATE", None, _json(row), body.reason,
                 ctx.user_id, actor_role(ctx))
    return _api_row(row)


# ---- approve / reject (TC-FR-QUAL-04-04..09, -17, -18) --------------------------------------------------------------

def _decide(
    conn: Connection, ctx: AuthzContext, history_id: uuid.UUID | str, *, approve: bool, reason: str | None,
    expected_updated_at: Any = None,
) -> dict[str, Any]:
    hid = _uuid(history_id)
    test_id = _fetch_history(conn, hid)["quality_test_id"]
    test = _lock_test(conn, test_id)  # test row first, then the request: the same order as a new request
    hist = _fetch_history(conn, hid, lock=True)
    _close_check(conn, test)  # A-1: before the identity check and the state check
    if hist["changed_by"] is not None:
        require_distinct_actors(hist["changed_by"], ctx.user_id)  # ADR-0056 / BMD-0017: two identities
    if not rules.can_decide(hist["approval_status"]):
        raise AppError(INVALID_STATE_TRANSITION,
                       f"승인 대기(PENDING) 변경 요청만 처리할 수 있습니다(현재 {hist['approval_status']}).")
    if test["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 품질검사의 변경 요청은 처리할 수 없습니다.")
    if approve and (hist["new_grade_detail_id"] is None or hist["grade_type"] not in _GRADE_COLUMN):
        raise AppError(INVALID_STATE_TRANSITION, "새 등급 코드가 더 이상 없어 승인할 수 없습니다. 반려하세요.")
    if expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "quality_test", "quality_test_id", test["quality_test_id"],
                                      expected_updated_at)
    before = _json(hist)
    status = "APPROVED" if approve else "REJECTED"
    if approve:
        column = _GRADE_COLUMN[hist["grade_type"]]  # fixed mapping, never user input
        conn.execute(
            text(f"""UPDATE quality_test SET {column} = :g, approved_by = :u, updated_at = now()
                      WHERE quality_test_id = :q"""),
            {"g": hist["new_grade_detail_id"], "u": ctx.user_id, "q": test["quality_test_id"]})
    conn.execute(
        text("""UPDATE quality_test_history SET approval_status = :s, approved_by = :u, approved_at = now()
                 WHERE history_id = :h"""), {"s": status, "u": ctx.user_id, "h": hid})
    after = _fetch_history(conn, hid)
    audit.record(conn, "quality_test_history", hid, "APPROVE" if approve else "REJECT", before, _json(after), reason,
                 ctx.user_id, actor_role(ctx))
    out = _api_row(after)
    out["affects_existing_sales"] = False  # ADR-0105 HG-06: sales already registered keep their price
    out["quality_test"] = get_quality_test(conn, test["quality_test_id"])
    return out


def approve_grade_change(
    conn: Connection, ctx: AuthzContext, history_id: uuid.UUID | str, body: schemas.ApproveBody | None
) -> dict[str, Any]:
    return _decide(conn, ctx, history_id, approve=True, reason=None if body is None else body.comment,
                   expected_updated_at=None if body is None else body.expected_updated_at)


def reject_grade_change(
    conn: Connection, ctx: AuthzContext, history_id: uuid.UUID | str, body: schemas.RejectBody
) -> dict[str, Any]:
    return _decide(conn, ctx, history_id, approve=False, reason=body.reason)
