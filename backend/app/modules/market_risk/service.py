"""Market-risk logic (DOM-22; FR-RISK-01, FR-RISK-02, FR-RISK-04; ADR-0016, 0052, 0054, 0056, 0107, 0176, 0178, 0180).

The service never commits: the router commits once so a row, its ``audit_log`` row and the alert rows go together.
Other modules are reached only through their public functions (PD-33): ``crop_cycle`` (scope), ``harvest``
(marketable quantity), ``profit`` (total cost), ``data_source_ext`` (source object, ``assert_selectable``) and
``notification`` (``create_notification``).

Assumptions (RESULT-WO-411 section 5, conservative defaults, none of them a new table, column or code):
* A-1 (ADR-0181, DDL 29) ``market_risk_log.farm_business_id`` is the record's account: stored at creation (the cycle's
  account when there is a cycle, otherwise the caller's single or named account), and the only key for visibility,
  the data-scope rule and the alert recipients. A cycle of another account than the one the caller names is a 400.
* A-2 Close-period date = ``observed_date`` (and the cycle's season close); judged before any state check (ADR-0178).
* A-3 ``reference_gap`` is computed on read (``rules.reference_gap``), not stored.
* A-4 Unit costs are rounded to 2 decimals half up (``rules.q2``).
* A-5 PATCH may clear ``note`` and ``decision_action`` (null); null for ``risk_level``, ``market_price`` and
  ``price_source_id`` is a 400; a PATCH that changes nothing is a 400. ``assert_selectable`` is applied only when the
  source is changed, so a source that became PROHIBITED later never blocks an unrelated correction.

@trace FR-RISK-01, FR-RISK-02, FR-RISK-04
"""
from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection, RowMapping

from app.core import audit, cancel, close_guard
from app.core.errors import (
    INVALID_QUERY,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, authorize
from app.core.sensitive import filter_sensitive, must_hide_sensitive
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope, visible_cycle_ids
from app.modules.data_source_ext import assert_selectable, source_object, source_objects
from app.modules.harvest import marketable_qty_total
from app.modules.market_risk import rules, schemas
from app.modules.notification import create_notification
from app.modules.profit import list_profit_summaries

_DENIED = "접근 권한이 없습니다"
VIEW = "MARKET_RISK_VIEW"
CREATE = "MARKET_RISK_CREATE"
_PATCHABLE = ("risk_level", "decision_action", "note", "market_price", "price_source_id")
_NOT_NULL = ("risk_level", "market_price", "price_source_id")  # an explicit null is a 400
_ASSIGNED = """EXISTS (SELECT 1 FROM field_assignment fa WHERE fa.crop_cycle_id = m.crop_cycle_id
                       AND fa.user_id = :uid AND fa.revoked_at IS NULL)"""


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _uuid(value: uuid.UUID | str) -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def _dec(value: Any) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def actor_role(ctx: AuthzContext) -> str | None:
    for r in rules.ALERT_ROLES:  # the roles that hold MARKET_RISK_CREATE / MARKET_RISK_VIEW
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


# ---- money guards (FR-AUTH-04, ADR-0176 section 2) -----------------------------------------------------------------

def reject_money_input(ctx: AuthzContext, names: Any) -> None:
    """A caller who is only FIELD_WORKER may not send a price or cost: 403 ``PERMISSION_DENIED``
    (``money_not_allowed``)."""
    if not must_hide_sensitive(ctx.sensitive_roles):
        return
    bad = sorted(n for n in names if n in rules.MONEY_INPUT_FIELDS)
    if bad:
        raise AppError(
            PERMISSION_DENIED, "현장 작업자는 시장가·원가·목표가를 입력할 수 없습니다.",
            field_errors=[FieldError(n, "money_not_allowed", "금액 입력 권한이 없습니다") for n in bad],
        )


def hide_money(ctx: AuthzContext, data: Any) -> Any:
    """The amount keys are removed (not blanked) from a response for a caller who is only FIELD_WORKER."""
    return filter_sensitive(ctx.sensitive_roles, data, rules.MONEY_FIELDS)


# ---- rows and scope ------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class RiskScope:
    """Where a record lives: its cycle, the accounts that can see it, its month and state."""

    risk_id: uuid.UUID
    crop_cycle_id: str | None
    farm_ids: tuple[uuid.UUID, ...]
    observed_date: date
    is_cancelled: bool


def _fetch(conn: Connection, risk_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    row = conn.execute(
        text("SELECT * FROM market_risk_log WHERE risk_id = :r" + (" FOR UPDATE" if lock else "")), {"r": risk_id}
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def get_risk_scope(conn: Connection, risk_id: uuid.UUID | str) -> RiskScope:
    rid = _uuid(risk_id)
    r = conn.execute(
        text("SELECT crop_cycle_id, observed_date, cancelled_at, farm_business_id "
             "FROM market_risk_log WHERE risk_id = :r"),
        {"r": rid},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    farms = (uuid.UUID(str(r.farm_business_id)),)  # ADR-0181: the record's own account column
    return RiskScope(rid, r.crop_cycle_id, farms, r.observed_date, r.cancelled_at is not None)


def scope_or_deny(conn: Connection, risk_id: uuid.UUID | str) -> RiskScope:
    """The scope of a record; a malformed id is a plain 404 (nothing to disclose), an unknown id the same 403 as another
    account's record (no hint about existence across accounts)."""
    try:
        return get_risk_scope(conn, risk_id)
    except AppError as exc:
        if not _is_uuid(risk_id):
            raise
        raise _deny() from exc


def authorize_for_risk(
    conn: Connection, user_id: uuid.UUID, permission: str, scope: RiskScope, named_farm: uuid.UUID | None
) -> AuthzContext:
    """The account is the record's; a named account must be one of them. 403 for an unknown record, another account's
    record and a caller without the permission there (one answer, no hint about existence)."""
    farms = scope.farm_ids
    if named_farm is not None:
        if named_farm not in farms:
            raise _deny()
        farms = (named_farm,)
    for farm in farms:
        try:
            ctx = authorize(conn, user_id, permission, farm)
        except AppError as exc:
            if exc.error_code != PERMISSION_DENIED:
                raise
            continue
        if scope.crop_cycle_id is not None:
            ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
        return ctx
    raise _deny()


def _farm_of(conn: Connection, ctx: AuthzContext, permission: str, crop_cycle_id: str | None) -> AuthzContext:
    """The account of a call that is not about an existing row: the cycle's, the named one, or the only one."""
    farm: uuid.UUID | None
    if crop_cycle_id is not None:
        try:
            farm = get_cycle_scope(conn, crop_cycle_id).farm_business_id
        except AppError as exc:
            raise _deny() from exc
        if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
            raise _deny()
    elif ctx.farm_business_id is not None:
        farm = ctx.farm_business_id
    elif len(ctx.farm_business_ids) == 1:
        farm = next(iter(ctx.farm_business_ids))
    else:
        raise AppError(
            VALIDATION_FAILED, "farm_business_id is required",
            field_errors=[FieldError("farm_business_id", "required", "농가(영농경영계정)를 지정하세요")],
        )
    ctx_farm = authorize(conn, ctx.user_id, permission, farm)
    if crop_cycle_id is not None:
        ensure_cycle_access(conn, ctx_farm, crop_cycle_id)
    return ctx_farm


def _assert_cycle_farm_matches(conn: Connection, ctx: AuthzContext, crop_cycle_id: str | None) -> None:
    """A caller who names an account (``farm_business_id``) and a cycle of ANOTHER account of theirs gets a 400 (the
    record would belong to two accounts); a cycle the caller cannot reach stays the one 403 of ``_farm_of``."""
    if crop_cycle_id is None or ctx.farm_business_id is None:
        return
    try:
        cycle_farm = get_cycle_scope(conn, crop_cycle_id).farm_business_id
    except AppError:
        return  # unknown cycle: _farm_of answers 403
    if cycle_farm is None or cycle_farm == ctx.farm_business_id:
        return
    try:
        authorize(conn, ctx.user_id, CREATE, cycle_farm)  # the caller holds the permission in the cycle's account too
    except AppError as exc:
        if exc.error_code != PERMISSION_DENIED:
            raise
        return  # not reachable for the caller: _farm_of answers the one 403
    raise _bad("crop_cycle_id", "cycle_farm_mismatch", "작형이 지정한 농가(영농경영계정)의 작형이 아닙니다")


def _present(
    conn: Connection, row: Mapping[str, Any] | RowMapping, sources: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """``sources`` (list endpoint, QA-D-085): the ``source`` objects of the whole page, fetched in one statement."""
    out = {k: audit.to_jsonable(v) for k, v in dict(row).items()}
    sid = row["price_source_id"]
    out["source"] = source_object(conn, sid) if sources is None else sources.get(str(sid)) if sid is not None else None
    gap = rules.reference_gap(_dec(row["market_price"]), _dec(row["internal_cost_per_kg"]), _dec(row["target_price"]))
    out["reference_gap"] = {k: audit.to_jsonable(v) for k, v in gap.items()}
    return out


def _snapshot(row: Mapping[str, Any] | RowMapping) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in dict(row).items()}


# ---- alert (FR-RISK-04, ADR-0052) ----------------------------------------------------------------------------------

def _alert(conn: Connection, farm: uuid.UUID, row: Mapping[str, Any] | RowMapping) -> int:
    """One PENDING push notification per active holder of an alert role in the account (the push itself is sent by the
    ``notification_dispatch`` job). The body names no amount (ADR-0086 #5)."""
    recipients = conn.execute(
        text(
            """SELECT DISTINCT ur.user_id FROM user_farm_role ur
                 JOIN user_farm_business ub ON ub.user_id = ur.user_id AND ub.farm_business_id = ur.farm_business_id
                                           AND ub.status = 'ACTIVE'
                 JOIN app_user u ON u.app_user_id = ur.user_id AND u.is_active
                WHERE ur.farm_business_id = :f AND ur.revoked_at IS NULL AND ur.role_code = ANY(CAST(:roles AS text[]))
                ORDER BY ur.user_id"""
        ),
        {"f": farm, "roles": list(rules.ALERT_ROLES)},
    ).all()
    for (user_id,) in recipients:
        create_notification(
            conn, recipient_user_id=uuid.UUID(str(user_id)), trigger_domain=rules.ALERT_DOMAIN,
            notification_type=rules.ALERT_TYPE, related_entity_type=rules.ALERT_ENTITY_TYPE,
            related_entity_id=uuid.UUID(str(row["risk_id"])), message=rules.ALERT_MESSAGE,
            related_data={"risk_level": rules.ALERT_LEVEL, "crop_cycle_id": row["crop_cycle_id"]},
        )
    return len(recipients)


# ---- reads (public) ------------------------------------------------------------------------------------------------

def get_market_risk(conn: Connection, ctx: AuthzContext, risk_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: one record with its ``source`` object and ``reference_gap`` (403 for another account's or an unknown id,
    404 when ``risk_id`` is not a UUID). A cancelled record is returned with its cancel columns."""
    scope = scope_or_deny(conn, risk_id)
    ctx_row = authorize_for_risk(conn, ctx.user_id, VIEW, scope, ctx.farm_business_id)
    return hide_money(ctx_row, _present(conn, _fetch(conn, scope.risk_id)))


def _is_uuid(value: object) -> bool:
    try:
        uuid.UUID(str(value))
    except ValueError:
        return False
    return True


def _query_error(field: str, message: str) -> AppError:
    return AppError(INVALID_QUERY, message, field_errors=[FieldError(field, "invalid_value", message)])


def list_market_risks(
    conn: Connection, ctx: AuthzContext, *, crop_cycle_id: str | None = None, crop_id: str | None = None,
    risk_level: str | None = None, limit: int = rules.DEFAULT_PAGE, offset: int = 0, include_cancelled: bool = False,
) -> dict[str, Any]:
    """Public: live (not cancelled) records of the caller's account, newest observation first, with ``total``; cancelled
    rows only with ``include_cancelled`` (QA-D-092 / ADR-0182 decision 3)."""
    if crop_cycle_id is not None and not schemas.CYCLE_ID_RE.match(crop_cycle_id):
        raise _query_error("crop_cycle_id", "crop_cycle_id has an invalid format")
    crop: uuid.UUID | None = None
    if crop_id is not None:
        try:
            crop = uuid.UUID(str(crop_id))
        except ValueError:
            raise _query_error("crop_id", "crop_id must be a UUID") from None
    if risk_level is not None and risk_level not in rules.RISK_LEVELS:
        raise _query_error("risk_level", "risk_level must be LOW, MEDIUM or HIGH")
    if not 1 <= limit <= rules.MAX_PAGE:
        raise _query_error("limit", f"limit must be 1..{rules.MAX_PAGE}")
    if offset < 0:
        raise _query_error("offset", "offset must not be negative")
    ctx_farm = _farm_of(conn, ctx, VIEW, crop_cycle_id)
    farm = ctx_farm.farm_business_id
    restricted = farm in ctx_farm.restricted_farm_ids
    where = """m.farm_business_id = :farm AND (NOT :restricted
                 OR (m.crop_cycle_id IS NOT NULL AND """ + _ASSIGNED + """)
                 OR (m.crop_cycle_id IS NULL AND m.created_by = :uid))
               AND (:inc OR m.cancelled_at IS NULL)
               AND (CAST(:cycle AS text) IS NULL OR m.crop_cycle_id = :cycle)
               AND (CAST(:crop AS uuid) IS NULL OR m.crop_id = :crop)
               AND (CAST(:level AS text) IS NULL OR m.risk_level = :level)"""
    params = {"farm": farm, "restricted": restricted, "uid": ctx_farm.user_id, "cycle": crop_cycle_id, "crop": crop,
              "level": risk_level, "inc": include_cancelled}
    base = "FROM market_risk_log m WHERE " + where
    total = conn.execute(text("SELECT count(*) " + base), params).scalar_one()
    found = conn.execute(
        text("SELECT m.* " + base
             + " ORDER BY m.observed_date DESC, m.created_at DESC, m.risk_id LIMIT :lim OFFSET :off"),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    page_sources = source_objects(conn, [r["price_source_id"] for r in found])
    items = [_present(conn, r, page_sources) for r in found]
    return hide_money(ctx_farm, {"items": items, "total": int(total), "limit": limit, "offset": offset})


# ---- create (FR-RISK-01, FR-RISK-02, FR-RISK-04) ---------------------------------------------------------------------

def create_risk(conn: Connection, ctx: AuthzContext, body: schemas.RiskCreate) -> dict[str, Any]:
    cycle_id = body.crop_cycle_id
    _assert_cycle_farm_matches(conn, ctx, cycle_id)
    ctx_farm = _farm_of(conn, ctx, CREATE, cycle_id)
    farm = ctx_farm.farm_business_id
    assert farm is not None
    reject_money_input(ctx_farm, body.model_fields_set)
    close_guard.assert_open(conn, farm, year_month=body.observed_date, crop_cycle_id=cycle_id)  # before any other check
    crop_id = body.crop_id
    if cycle_id is not None:
        cycle_crop = conn.execute(
            text("SELECT crop_id FROM crop_cycle WHERE crop_cycle_id = :c"), {"c": cycle_id}).scalar_one()
        if crop_id is not None and str(crop_id) != str(cycle_crop):
            raise _bad("crop_id", "crop_cycle_mismatch", "crop_id가 작형의 작물과 다릅니다")
        crop_id = uuid.UUID(str(cycle_crop))
    if crop_id is None:
        raise _bad("crop_id", "required", "crop_id 또는 crop_cycle_id가 필요합니다")
    if conn.execute(text("SELECT 1 FROM crop_master WHERE crop_id = :c"), {"c": crop_id}).first() is None:
        raise _bad("crop_id", "unknown_crop", "알 수 없는 작물입니다")
    assert_selectable(conn, body.price_source_id)  # PROHIBITED -> 400, unknown -> 404 (ADR-0002, ADR-0056)
    row = conn.execute(
        text(
            """INSERT INTO market_risk_log (crop_cycle_id, crop_id, observed_date, market_price, price_source,
                                            price_source_id, internal_cost_per_kg, target_price, risk_type, risk_level,
                                            decision_action, note, created_by, farm_business_id)
               VALUES (:cycle, :crop, :d, :price, :src, :sid, :cost, :target, :rtype, :level, :action, :note, :u, :farm)
               RETURNING *"""
        ),
        {"cycle": cycle_id, "crop": crop_id, "d": body.observed_date, "price": body.market_price,
         "src": body.price_source, "sid": body.price_source_id, "cost": body.internal_cost_per_kg,
         "target": body.target_price, "rtype": body.risk_type, "level": body.risk_level,
         "action": body.decision_action, "note": body.note, "u": ctx_farm.user_id, "farm": farm},
    ).mappings().one()
    audit.record(conn, "market_risk_log", uuid.UUID(str(row["risk_id"])), "CREATE", None, _snapshot(row), None,
                 ctx_farm.user_id, actor_role(ctx_farm))
    if rules.becomes_high(None, row["risk_level"]):
        _alert(conn, uuid.UUID(str(row["farm_business_id"])), row)
    return hide_money(ctx_farm, _present(conn, row))


# ---- correction (FR-RISK-02, FR-RISK-04; ADR-0054 pattern B) ---------------------------------------------------------

def update_risk(
    conn: Connection, ctx: AuthzContext, risk_id: uuid.UUID | str, patch: schemas.RiskPatch
) -> dict[str, Any]:
    """Correct a record with a reason and audit. ``ctx`` is the gate's context for the record's account."""
    given = patch.model_fields_set - {"reason"}
    nulls = [n for n in _NOT_NULL if n in given and getattr(patch, n) is None]
    if nulls:
        raise AppError(VALIDATION_FAILED, "null 로 지울 수 없는 항목입니다", field_errors=[
            FieldError(n, "null_not_allowed", f"{n} 은(는) null 로 지울 수 없습니다") for n in nulls])
    reject_money_input(ctx, given)
    scope = get_risk_scope(conn, risk_id)
    farm = ctx.farm_business_id
    assert farm is not None
    row = _fetch(conn, scope.risk_id, lock=True)
    close_guard.assert_open(conn, farm, year_month=row["observed_date"], crop_cycle_id=row["crop_cycle_id"])
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 시장위험 기록은 수정할 수 없습니다.")
    wanted = {n: getattr(patch, n) for n in _PATCHABLE if n in given}
    changes = {k: v for k, v in wanted.items() if row[k] != v}
    if not changes:
        raise _bad("risk_level", "no_change", "현재 값과 같아 수정할 내용이 없습니다")
    if "price_source_id" in changes:
        assert_selectable(conn, changes["price_source_id"])
    before = _snapshot(row)
    sets = ", ".join(f"{k} = :{k}" for k in changes)  # keys come from the fixed tuple, never from input
    after = conn.execute(
        text(f"UPDATE market_risk_log SET {sets} WHERE risk_id = :_id RETURNING *"), {**changes, "_id": scope.risk_id}
    ).mappings().one()
    audit.record(conn, "market_risk_log", scope.risk_id, "UPDATE", before, _snapshot(after), patch.reason,
                 ctx.user_id, actor_role(ctx))
    if rules.becomes_high(row["risk_level"], after["risk_level"]):
        _alert(conn, uuid.UUID(str(after["farm_business_id"])), after)
    return hide_money(ctx, _present(conn, after))


def cancel_risk(conn: Connection, ctx: AuthzContext, risk_id: uuid.UUID | str, reason: str) -> dict[str, Any]:
    """Cancel (pattern A columns). Alerts already issued stay."""
    why = cancel.require_reason({"reason": reason})
    scope = get_risk_scope(conn, risk_id)
    farm = ctx.farm_business_id
    assert farm is not None
    row = _fetch(conn, scope.risk_id, lock=True)
    close_guard.assert_open(conn, farm, year_month=row["observed_date"], crop_cycle_id=row["crop_cycle_id"])
    cancel.cancel_with_columns(conn, "market_risk_log", "risk_id", scope.risk_id, reason=why,
                               actor_user=ctx.user_id, actor_role=actor_role(ctx))
    return hide_money(ctx, _present(conn, _fetch(conn, scope.risk_id)))


# ---- internal cost (FR-RISK-01, ADR-0107) ----------------------------------------------------------------------------

def _cycle_cost(conn: Connection, crop_cycle_ids: list[str]) -> list[rules.CycleCost]:
    summaries = list_profit_summaries(conn, crop_cycle_ids)  # total_cost_amount: net of the operating offset (ADR-0156)
    return [
        rules.CycleCost(cid, Decimal(str(s["total_cost_amount"])), marketable_qty_total(conn, cid))
        for cid, s in zip(crop_cycle_ids, summaries, strict=True)
    ]


def unit_cost_of_cycle(conn: Connection, ctx: AuthzContext, crop_cycle_id: str) -> dict[str, Any]:
    """Public: ``internal_cost_per_kg`` of one cycle = profit total cost / sum of the live marketable quantity
    (``None`` without a quantity). The profit figure is read-through; nothing is committed here."""
    if not schemas.CYCLE_ID_RE.match(crop_cycle_id):
        raise _deny()
    ctx_farm = _farm_of(conn, ctx, VIEW, crop_cycle_id)
    (c,) = _cycle_cost(conn, [crop_cycle_id])
    return hide_money(ctx_farm, {
        "crop_cycle_id": crop_cycle_id,
        "basis": "MANAGEMENT",
        "total_cost_amount": audit.to_jsonable(c.total_cost),
        "marketable_qty": audit.to_jsonable(c.marketable_qty),
        "internal_cost_per_kg": audit.to_jsonable(rules.unit_cost(c.total_cost, c.marketable_qty)),
    })


def unit_cost_of_crop(conn: Connection, ctx: AuthzContext, crop_id: str) -> dict[str, Any]:
    """Public: the production-weighted internal cost of one crop in the caller's account (ADR-0107): sum of the cycle
    costs / sum of the cycle quantities; cycles without marketable quantity are left out (``excluded_cycle_count``)."""
    cid = _uuid(crop_id)
    ctx_farm = _farm_of(conn, ctx, VIEW, None)
    farm = ctx_farm.farm_business_id
    assert farm is not None
    if conn.execute(text("SELECT 1 FROM crop_master WHERE crop_id = :c"), {"c": cid}).first() is None:
        raise AppError(NOT_FOUND, "crop not found")
    found = conn.execute(
        text(
            """SELECT cc.crop_cycle_id, cc.status FROM crop_cycle cc JOIN field f ON f.field_id = cc.field_id
                WHERE cc.crop_id = :crop AND COALESCE(cc.farm_business_id, f.farm_business_id) = :farm
                ORDER BY cc.crop_cycle_id"""
        ),
        {"crop": cid, "farm": farm},
    ).all()
    visible = visible_cycle_ids(conn, ctx_farm)
    cycles = [(str(r[0]), str(r[1])) for r in found if visible is None or str(r[0]) in visible]
    costs = _cycle_cost(conn, [c for c, _ in cycles])
    flagged = [rules.CycleCost(c.crop_cycle_id, c.total_cost, c.marketable_qty, cancelled=status == "CANCELLED")
               for c, (_, status) in zip(costs, cycles, strict=True)]
    w = rules.weighted_unit_cost(flagged)
    included = [c for c in flagged if not c.cancelled and c.marketable_qty > rules.ZERO]
    return hide_money(ctx_farm, {
        "crop_id": str(cid),
        "farm_business_id": str(farm),
        "basis": "MANAGEMENT",
        "internal_cost_per_kg": audit.to_jsonable(w.unit_cost),
        "total_cost_amount": audit.to_jsonable(w.total_cost),
        "total_marketable_qty": audit.to_jsonable(w.total_qty),
        "included_cycle_count": w.included_cycle_count,
        "excluded_cycle_count": w.excluded_cycle_count,
        "cycles": [{"crop_cycle_id": c.crop_cycle_id, "total_cost_amount": audit.to_jsonable(c.total_cost),
                    "marketable_qty": audit.to_jsonable(c.marketable_qty),
                    "internal_cost_per_kg": audit.to_jsonable(rules.unit_cost(c.total_cost, c.marketable_qty))}
                   for c in included],
    })
