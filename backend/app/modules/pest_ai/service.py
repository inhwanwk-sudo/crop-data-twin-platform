"""AI pest-disease advice: request, read, review, history, feedback, approval-list source (FR-PEST-02, FR-PEST-03).

ADR-0158 (provider, fallback, limits, masking, record), ADR-0103 (what may leave the server, requester != reviewer,
``source_ref``), ADR-0056 (review authority), BMD-0014 (advisory only), ADR-0178 #1 (close check
first); API spec Extended
v1.10 section 2.

Pest logs, growth stages, the crop cycle and notifications are reached only through the public functions of
``app.modules.pest`` / ``growth`` / ``crop_cycle`` / ``notification`` (PD-33). The one direct read
of another module's table
is gone: the scope of a pest log comes from ``pest.pest_scope`` (WO-413).

The router owns the HTTP side; this service commits where an outcome must survive a failure (the attempt trail), and
otherwise leaves the commit to the router.

Assumptions (RESULT-WO-403 section 5; each is the conservative default of the work order):
* A-1 Close month of an advice or a review = ``occurred_date`` of the pest log (plus the cycle's
season close); the close
  check runs before every other check except permission (ADR-0178 #1).
* A-2 A FIELD_WORKER asks advice only for a record they wrote (API spec Extended section 0).
* A-3 Asking again about the same record within ``DUPLICATE_WINDOW_SECONDS`` returns the earlier
advice (200, ``reused``);
  a request without an outcome younger than ``IN_FLIGHT_SECONDS`` is 409. ``Idempotency-Key`` is not required (not an
  API spec 0.5.3 endpoint).
* A-4 The attempt trail is ``audit_log`` rows on the pest log (REQUEST before the call, DONE or
FAILED after), so a failed
  call counts towards the limits and no new table is needed. The monthly budget is system-wide (one provider key).
* A-5 The review history is rebuilt from the ``audit_log`` rows with action ``REVIEW`` (no new table).
* A-6 A confident-sounding answer that contains an agrochemical claim is shown with confidence C at most.
"""
from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, NoReturn

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, close_guard, concurrency
from app.core.errors import (
    CONFLICT,
    HTTP_ERROR,
    INTERNAL_ERROR,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    RATE_LIMITED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, accessible_field_ids, authorize
from app.core.sensitive import must_hide_sensitive
from app.integrations.llm import LlmClient, LlmError
from app.modules.crop_cycle import get_cycle_scope
from app.modules.growth import growth_stage_at
from app.modules.notification import create_notification
from app.modules.pest import PestScope, link_ai_response, pest_context_for_ai, pest_scope
from app.modules.pest_ai import detect, limits, masking, parsing, prompts, rules, schemas

logger = logging.getLogger(__name__)
_DENIED = "접근 권한이 없습니다"
_ROLE_ORDER = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")


def deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def to_uuid(value: uuid.UUID | str) -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def actor_role(ctx: AuthzContext) -> str | None:
    for r in _ROLE_ORDER:
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


def _iso(value: Any) -> str | None:
    return None if value is None else value.isoformat()


def _opt_str(value: Any) -> str | None:
    return None if value is None else str(value)


# ---- scopes (the gates and the services share them) ------------------------------------------------------------------

@dataclass(frozen=True)
class ResponseScope:
    response_log_id: uuid.UUID
    response_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID
    requested_by: uuid.UUID | None
    review_status: str
    pest_log_id: uuid.UUID | None


def pest_log_scope(conn: Connection, pest_log_id: uuid.UUID, *, lock: bool = False) -> PestScope:
    """Where a pest log lives. 404 when unknown (the gate turns that into 403). Read through ``pest.pest_scope``."""
    return pest_scope(conn, pest_log_id, lock=lock)


def response_scope(conn: Connection, response_id: uuid.UUID, *, lock: bool = False) -> ResponseScope:
    r = conn.execute(
        text(
            """SELECT response_log_id, response_id, crop_cycle_id, user_id, review_status, referenced_entities
                 FROM ai_response_log WHERE response_id = :r AND feature_code = :f"""
            + (" FOR UPDATE" if lock else "")
        ),
        {"r": response_id, "f": rules.FEATURE_CODE},
    ).first()
    if r is None or r.crop_cycle_id is None:
        raise AppError(NOT_FOUND, "resource not found")
    farm = get_cycle_scope(conn, r.crop_cycle_id).farm_business_id
    if farm is None:
        raise AppError(NOT_FOUND, "resource not found")
    ref = r.referenced_entities if isinstance(r.referenced_entities, dict) else {}
    pest_id = ref.get("pest_log_id")
    return ResponseScope(
        uuid.UUID(str(r.response_log_id)), uuid.UUID(str(r.response_id)), r.crop_cycle_id, farm,
        None if r.user_id is None else uuid.UUID(str(r.user_id)), r.review_status,
        uuid.UUID(pest_id) if isinstance(pest_id, str) else None,
    )


# ---- presentation ---------------------------------------------------------------------------------------------------

_ROW_SQL = """SELECT response_log_id, response_id, user_id, crop_cycle_id, feature_code,
                     response_text, confidence_level,
                     review_status, status_tags, referenced_entities, created_at, updated_at
                FROM ai_response_log WHERE response_id = :r AND feature_code = :f"""


def _read_row(conn: Connection, response_id: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(text(_ROW_SQL), {"r": response_id, "f": rules.FEATURE_CODE}).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def _advice_of(row: Mapping[str, Any]) -> dict[str, Any]:
    try:
        data = json.loads(row["response_text"] or "{}")
    except ValueError:
        data = {}
    return {
        "summary": data.get("summary", ""), "probable_causes": list(data.get("probable_causes", [])),
        "checks": list(data.get("checks", [])),
    }


def present(row: Mapping[str, Any], *, reused: bool = False) -> dict[str, Any]:
    """API shape of an advice. Confidence, review status, the disclaimer and the reference-only flag are always there
    (NFR-PEST-01); agrochemical values carry ``is_confirmed_value`` (true only once REVIEWED,
    FR-PEST-03). No model name, token
    count or cost is shown."""
    ref = row["referenced_entities"] if isinstance(row["referenced_entities"], dict) else {}
    status = row["review_status"]
    tags = row["status_tags"] if isinstance(row["status_tags"], list) else []
    return {
        "response_id": str(row["response_id"]),
        "pest_log_id": ref.get("pest_log_id"),
        "crop_cycle_id": row["crop_cycle_id"],
        "feature_code": rules.FEATURE_CODE,
        "response_text": row["response_text"],
        "advice": _advice_of(row),
        "confidence_level": row["confidence_level"],
        "review_status": status,
        "status_tags": [rules.tag_view(t, status) for t in tags if isinstance(t, dict)],
        "review_source": ref.get("review_source") if status == rules.REVIEWED else None,
        "disclaimer": rules.DISCLAIMER,
        "is_reference_only": True,
        "reused": reused,
        "requested_by": _opt_str(row["user_id"]),
        "created_at": _iso(row["created_at"]),
        "updated_at": _iso(row["updated_at"]),
    }


def ai_summary(conn: Connection, ai_response_id: uuid.UUID) -> dict[str, Any] | None:
    """The summary the pest log detail shows (registered with ``pest.register_ai_summary_provider``)."""
    try:
        row = _read_row(conn, ai_response_id)
    except AppError:
        return None
    view = present(row)
    return {
        "response_id": view["response_id"], "summary": view["advice"]["summary"],
        "confidence_level": view["confidence_level"], "review_status": view["review_status"],
        "has_unreviewed_values": any(not t["is_confirmed_value"] for t in view["status_tags"]),
        "disclaimer": view["disclaimer"], "is_reference_only": True, "created_at": view["created_at"],
    }


def get_response(conn: Connection, response_id: uuid.UUID | str) -> dict[str, Any]:
    return present(_read_row(conn, to_uuid(response_id)))


# ---- request (FR-PEST-02) -------------------------------------------------------------------------------------------

def _unavailable(message: str = rules.MSG_UNAVAILABLE, code: str = "AI_UNAVAILABLE") -> AppError:
    return AppError(HTTP_ERROR, message, status_code=503, field_errors=[FieldError("ai", code, message)])


def _fail(conn: Connection, ctx: AuthzContext, pest_log_id: uuid.UUID, kind: str) -> NoReturn:
    """Record the failed attempt (it still counts towards the limits) and answer 503; the pest record is untouched."""
    audit.record(conn, "pest_disease_log", pest_log_id, rules.ACT_FAILED, None, {"kind": kind}, None, ctx.user_id,
                 actor_role(ctx))
    conn.commit()
    logger.warning("ai advice failed kind=%s", kind)
    raise _unavailable()


def _reusable(conn: Connection, pest_log_id: uuid.UUID) -> Mapping[str, Any] | None:
    row = conn.execute(
        text(
            """SELECT r.response_log_id, r.response_id, r.user_id, r.crop_cycle_id, r.feature_code, r.response_text,
                      r.confidence_level, r.review_status, r.status_tags, r.referenced_entities,
                      r.created_at, r.updated_at
                 FROM pest_disease_log l JOIN ai_response_log r ON r.response_id = l.ai_response_id
                WHERE l.pest_log_id = :l AND r.feature_code = :f AND r.created_at > now() - make_interval(secs => :s)"""
        ),
        {"l": pest_log_id, "f": rules.FEATURE_CODE, "s": limits.DUPLICATE_WINDOW_SECONDS},
    ).mappings().first()
    return None if row is None else dict(row)


def _in_flight(conn: Connection, pest_log_id: uuid.UUID) -> bool:
    row = conn.execute(
        text(
            """SELECT action_type, performed_at > now() - make_interval(secs => :s) AS fresh FROM audit_log
                WHERE entity_type = 'pest_disease_log' AND entity_id = :l AND action_type IN (:a, :b, :c)
                ORDER BY performed_at DESC, audit_log_id LIMIT 1"""
        ),
        {"l": pest_log_id, "s": limits.IN_FLIGHT_SECONDS, "a": rules.ACT_REQUEST, "b": rules.ACT_DONE,
         "c": rules.ACT_FAILED},
    ).first()
    return row is not None and row.action_type == rules.ACT_REQUEST and bool(row.fresh)


def _assert_within_limits(conn: Connection, ctx: AuthzContext, farm: uuid.UUID) -> None:
    per_user = conn.execute(
        text(
            """SELECT count(*) FROM audit_log WHERE action_type = :a AND performed_by = :u
                  AND performed_at > now() - make_interval(secs => 60)"""
        ),
        {"a": rules.ACT_REQUEST, "u": ctx.user_id},
    ).scalar_one()
    if per_user >= limits.USER_MINUTE_LIMIT:
        raise AppError(RATE_LIMITED, "AI 조언 요청이 너무 잦습니다. 잠시 후 다시 시도해 주세요.")
    per_farm = conn.execute(
        text(
            """SELECT count(*) FROM audit_log a JOIN pest_disease_log l ON l.pest_log_id = a.entity_id
                  JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id JOIN field f ON f.field_id = cc.field_id
                WHERE a.action_type = :a AND a.entity_type = 'pest_disease_log'
                  AND COALESCE(cc.farm_business_id, f.farm_business_id) = :farm
                  AND a.performed_at > now() - make_interval(secs => 86400)"""
        ),
        {"a": rules.ACT_REQUEST, "farm": farm},
    ).scalar_one()
    if per_farm >= limits.FARM_DAILY_LIMIT:
        raise AppError(RATE_LIMITED, "오늘 AI 조언 요청 가능 횟수를 모두 사용했습니다. 내일 다시 시도해 주세요.")


def _assert_within_budget(conn: Connection) -> None:
    budget = limits.monthly_budget_usd()
    if budget is None:
        return
    spent = conn.execute(
        text(
            """SELECT COALESCE(SUM(NULLIF(referenced_entities->>'cost_usd', '')::numeric), 0) FROM ai_response_log
                WHERE feature_code = :f AND created_at >= date_trunc('month', now())"""
        ),
        {"f": rules.FEATURE_CODE},
    ).scalar_one()
    if Decimal(spent) < Decimal(str(budget)):
        return
    already = conn.execute(
        text(
            """SELECT 1 FROM notification_log WHERE notification_type = 'AI_BUDGET_REACHED'
                  AND occurred_at >= date_trunc('month', now()) LIMIT 1"""
        )
    ).first()
    if already is None:
        admins = conn.execute(
            text("SELECT app_user_id FROM app_user WHERE primary_role_code = 'SYS_ADMIN' AND is_active")
        ).scalars().all()
        for admin_id in admins:
            create_notification(
                conn, recipient_user_id=uuid.UUID(str(admin_id)), trigger_domain="OTHER",
                notification_type="AI_BUDGET_REACHED", related_entity_type=None, related_entity_id=None,
                message=rules.BUDGET_NOTICE,
            )
    conn.commit()  # the notice must survive the refusal below
    logger.warning("ai advice refused: monthly budget reached")
    raise _unavailable(rules.MSG_BUDGET, "AI_BUDGET_REACHED")


def _assert_may_write_record(ctx: AuthzContext, created_by: uuid.UUID | None) -> None:
    """API spec Extended section 0: a caller who is only FIELD_WORKER touches only the records they wrote."""
    if must_hide_sensitive(ctx.roles) and created_by != ctx.user_id:
        raise deny()


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


# @trace FR-PEST-02, FR-PEST-03
def request_advice(
    conn: Connection, ctx: AuthzContext, pest_log_id: uuid.UUID | str, client: LlmClient
) -> tuple[dict[str, Any], bool]:
    """Ask for an advice about a pest log. Returns ``(advice, reused)``; ``reused`` means the earlier advice of the last
    minute was returned and nothing was sent. Order: record check (403) -> close period (409) -> state (409) -> reuse ->
    in-flight (409) -> limits (429) -> budget (503) -> mask + final check -> trail row -> model -> parse -> save."""
    lid = to_uuid(pest_log_id)
    scope = pest_log_scope(conn, lid, lock=True)  # the row lock serialises two requests for one record
    _assert_may_write_record(ctx, scope.created_by)
    close_guard.assert_open(conn, scope.farm_business_id, year_month=scope.occurred_date,
                            crop_cycle_id=scope.crop_cycle_id)
    context = dict(pest_context_for_ai(conn, lid))  # 409 for a cancelled record
    context["growth_stage_code"] = growth_stage_at(conn, scope.crop_cycle_id, scope.occurred_date)

    earlier = _reusable(conn, lid)
    if earlier is not None:
        return present(earlier, reused=True), True
    if _in_flight(conn, lid):
        raise AppError(CONFLICT, "이 병해충 기록의 AI 조언을 이미 요청하는 중입니다. 잠시 후 다시 확인해 주세요.")
    _assert_within_limits(conn, ctx, scope.farm_business_id)
    _assert_within_budget(conn)

    request_no = masking.new_request_no()
    payload = masking.build_payload(context, request_no=request_no)
    try:
        masking.check_payload(payload)
    except masking.PayloadRejected as exc:
        logger.error("ai advice payload rejected: %s", exc)  # the message names the kind, never the value
        raise AppError(INTERNAL_ERROR, "AI 요청 데이터 검사에 실패해 전송하지 않았습니다.") from None

    role = actor_role(ctx)
    audit.record(conn, "pest_disease_log", lid, rules.ACT_REQUEST, None, {"request_no": request_no}, None, ctx.user_id,
                 role)
    conn.commit()  # the trail row must exist even if the call fails; it also releases the row lock

    parsed: parsing.ParsedAdvice | None = None
    model_id = ""
    tokens_in = tokens_out = 0
    cost = 0.0
    attempts = 0
    for _ in range(2):  # a first parse failure is retried once (ADR-0158 #4)
        attempts += 1
        try:
            result = client.complete(payload)
        except LlmError as exc:
            _fail(conn, ctx, lid, exc.kind)
        except Exception:  # noqa: BLE001 - nothing an adapter raises may reach the client as a 500
            _fail(conn, ctx, lid, "ERROR")
        model_id = result.model_id
        tokens_in += result.prompt_tokens or 0
        tokens_out += result.completion_tokens or 0
        cost += result.cost_usd or 0.0
        try:
            parsed = parsing.parse_advice(result.text)
            break
        except parsing.AdviceParseError:
            continue
    if parsed is None:
        _fail(conn, ctx, lid, "PARSE")

    advice = parsed.as_dict()
    tags = [{"code": rules.TAG_CODE, **found} for found in detect.find_agrochemical_values(advice)]
    review_status = rules.OFFICIAL_SOURCE_REQUIRED if tags else rules.DRAFT
    confidence = "C" if tags else parsed.confidence_level  # A-6: never more certain than an unreviewed claim allows
    reference = {
        "pest_log_id": str(lid), "request_no": request_no, "model_id": model_id,
        "prompt_version": prompts.PROMPT_VERSION, "prompt_tokens": tokens_in, "completion_tokens": tokens_out,
        "cost_usd": cost, "attempts": attempts,
    }
    if confidence != parsed.confidence_level:
        reference["reported_confidence"] = parsed.confidence_level
    response_id = uuid.uuid4()
    log_id = conn.execute(
        text(
            """INSERT INTO ai_response_log (response_id, user_id, crop_cycle_id, feature_code,
               prompt_text, response_text,
                                            confidence_level, review_status, status_tags, referenced_entities,
                                            created_by, updated_by)
               VALUES (:rid, :u, :c, :f, :p, :t, :cl, :rs, CAST(:tags AS jsonb), CAST(:ref AS jsonb), :u, :u)
               RETURNING response_log_id"""
        ),
        {"rid": response_id, "u": ctx.user_id, "c": scope.crop_cycle_id, "f": rules.FEATURE_CODE,
         "p": _json({"request_no": request_no, "data": payload["data"]}), "t": _json(advice), "cl": confidence,
         "rs": review_status, "tags": _json(tags), "ref": _json(reference)},
    ).scalar_one()
    link_ai_response(conn, lid, response_id)
    audit.record(conn, "ai_response_log", uuid.UUID(str(log_id)), rules.ACT_CREATE, None,
                 {"response_id": str(response_id), "pest_log_id": str(lid), "review_status": review_status,
                  "confidence_level": confidence}, None, ctx.user_id, role)
    audit.record(conn, "pest_disease_log", lid, rules.ACT_DONE, None, {"response_id": str(response_id)}, None,
                 ctx.user_id, role)
    conn.commit()
    return present(_read_row(conn, response_id)), False


# ---- review (FR-PEST-03) --------------------------------------------------------------------------------------------

def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _review_view(status: str, source: Mapping[str, Any] | None) -> dict[str, Any]:
    return {"review_status": status, "review_source": None if status != rules.REVIEWED else source}


# @trace FR-PEST-03
def review_response(
    conn: Connection, ctx: AuthzContext, response_id: uuid.UUID | str, body: schemas.ReviewBody
) -> dict[str, Any]:
    """Change the review status. Order: body rule (400) -> close period (409) -> requester != reviewer (403) -> state
    (409) -> optimistic lock (409) -> update + audit. The router commits."""
    rid = to_uuid(response_id)
    target = body.review_status
    if target == rules.REVIEWED and body.source_ref is None:
        raise _bad("source_ref", "required", "검토 확정에는 기관명·자료명·확인일(source_ref)이 필요합니다")
    if target != rules.REVIEWED and body.source_ref is not None:
        raise _bad("source_ref", "not_allowed", "source_ref는 검토 확정(REVIEWED)에서만 보냅니다")
    scope = response_scope(conn, rid, lock=True)
    if scope.pest_log_id is not None:  # A-1: the business date of the advice is the pest log's date
        try:
            log = pest_log_scope(conn, scope.pest_log_id)
            close_guard.assert_open(conn, scope.farm_business_id, year_month=log.occurred_date,
                                    crop_cycle_id=scope.crop_cycle_id)
        except AppError as exc:
            if exc.error_code != NOT_FOUND:
                raise
    if scope.requested_by is not None and scope.requested_by == ctx.user_id:
        raise AppError(PERMISSION_DENIED, "본인이 요청한 AI 조언은 검토할 수 없습니다.")
    if scope.review_status == target:
        raise AppError(INVALID_STATE_TRANSITION, "이미 같은 검토 상태입니다.")
    if body.expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "ai_response_log", "response_log_id", scope.response_log_id,
                                      body.expected_updated_at)
    row = _read_row(conn, rid)
    ref = dict(row["referenced_entities"]) if isinstance(row["referenced_entities"], dict) else {}
    before = _review_view(row["review_status"], ref.get("review_source"))
    if target == rules.REVIEWED:
        assert body.source_ref is not None
        ref["review_source"] = {
            "institution": body.source_ref.institution, "document_name": body.source_ref.document_name,
            "confirmed_date": body.source_ref.confirmed_date.isoformat(),
        }
    else:
        ref.pop("review_source", None)  # no longer confirmed; the history keeps the earlier source
    conn.execute(
        text(
            """UPDATE ai_response_log SET review_status = :s, referenced_entities = CAST(:ref AS jsonb),
                      updated_at = now(), updated_by = :u WHERE response_log_id = :k"""
        ),
        {"s": target, "ref": _json(ref), "u": ctx.user_id, "k": scope.response_log_id},
    )
    after = _review_view(target, ref.get("review_source"))
    audit.record(conn, "ai_response_log", scope.response_log_id, rules.ACT_REVIEW, before, after, body.reason,
                 ctx.user_id, actor_role(ctx))
    return present(_read_row(conn, rid))


def review_history(
    conn: Connection, response_id: uuid.UUID | str, *, limit: int, offset: int
) -> dict[str, Any]:
    """Status changes of one advice, oldest first, rebuilt from ``audit_log`` (A-5)."""
    scope = response_scope(conn, to_uuid(response_id))
    params = {"k": scope.response_log_id, "a": rules.ACT_REVIEW}
    total = conn.execute(
        text("SELECT count(*) FROM audit_log WHERE entity_type = 'ai_response_log' "
             "AND entity_id = :k AND action_type = :a"),
        params,
    ).scalar_one()
    found = conn.execute(
        text(
            """SELECT before_value, after_value, reason, performed_by, actor_role, performed_at FROM audit_log
                WHERE entity_type = 'ai_response_log' AND entity_id = :k AND action_type = :a
                ORDER BY performed_at, audit_log_id LIMIT :limit OFFSET :offset"""
        ),
        {**params, "limit": limit, "offset": offset},
    ).mappings().all()
    items = []
    for r in found:
        before = r["before_value"] if isinstance(r["before_value"], dict) else {}
        after = r["after_value"] if isinstance(r["after_value"], dict) else {}
        items.append({
            "previous_status": before.get("review_status"), "new_status": after.get("review_status"),
            "reviewer_user_id": _opt_str(r["performed_by"]), "reviewer_role": r["actor_role"], "reason": r["reason"],
            "source_ref": after.get("review_source"), "changed_at": _iso(r["performed_at"]),
        })
    return {"items": items, "total": int(total), "limit": limit, "offset": offset}


# ---- feedback -------------------------------------------------------------------------------------------------------

def add_feedback(
    conn: Connection, ctx: AuthzContext, response_id: uuid.UUID | str, body: schemas.FeedbackBody
) -> dict[str, Any]:
    """Store the caller's rating. ``ai_feedback.response_id`` has no foreign key, so the existence check is here."""
    rid = to_uuid(response_id)
    _read_row(conn, rid)
    row = conn.execute(
        text(
            """INSERT INTO ai_feedback (response_id, user_id, rating, comment, created_by, updated_by)
               VALUES (:r, :u, :rating, :comment, :u, :u) RETURNING feedback_id, submitted_at"""
        ),
        {"r": rid, "u": ctx.user_id, "rating": body.rating, "comment": body.comment},
    ).one()
    return {"feedback_id": str(row.feedback_id), "response_id": str(rid), "rating": body.rating,
            "comment": body.comment, "submitted_at": _iso(row.submitted_at)}


# ---- approval list source (public; ``approvals/sources.py``) --------------------------------------------------------

def pending_for_caller(
    conn: Connection, ctx: AuthzContext, *, crop_cycle_id: str | None = None
) -> list[dict[str, Any]]:
    """Advice the caller may review now: the accounts where he holds PEST_DISEASE_APPROVE (role and data-scope
    intersection), only not-yet-REVIEWED ones, his own requests left out (ADR-0056, ADR-0103 #5). No money key."""
    try:
        grant = authorize(conn, ctx.user_id, "PEST_DISEASE_APPROVE", ctx.farm_business_id)
    except AppError as exc:
        if exc.error_code != PERMISSION_DENIED:
            raise
        return []
    if not grant.farm_business_ids:
        return []
    fields = accessible_field_ids(conn, grant)
    found = conn.execute(
        text(
            """SELECT r.response_id, r.user_id, r.crop_cycle_id, r.review_status, r.created_at,
                      COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                 FROM ai_response_log r JOIN crop_cycle cc ON cc.crop_cycle_id = r.crop_cycle_id
                 JOIN field f ON f.field_id = cc.field_id
                WHERE r.feature_code = :f AND r.review_status = ANY(CAST(:open AS text[]))
                  AND COALESCE(cc.farm_business_id, f.farm_business_id) = ANY(CAST(:farms AS uuid[]))
                  AND (CAST(:cycle AS text) IS NULL OR r.crop_cycle_id = :cycle)
                  AND (CAST(:fields AS uuid[]) IS NULL OR cc.field_id = ANY(CAST(:fields AS uuid[])))
                  AND r.user_id IS DISTINCT FROM CAST(:me AS uuid)
                ORDER BY r.created_at, r.response_id"""
        ),
        {"f": rules.FEATURE_CODE, "open": list(rules.UNREVIEWED_STATUSES),
         "farms": [str(x) for x in grant.farm_business_ids], "cycle": crop_cycle_id,
         "fields": None if fields is None else [str(x) for x in fields], "me": str(ctx.user_id)},
    ).mappings().all()
    return [
        {
            "type": rules.APPROVE_TYPE, "target_id": str(r["response_id"]), "title": "AI 병해충 조언 검토 대기",
            "crop_cycle_id": r["crop_cycle_id"], "requested_at": _iso(r["created_at"]),
            "requested_by": _opt_str(r["user_id"]), "farm_business_id": str(r["farm_id"]),
        }
        for r in found
    ]

