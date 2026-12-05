"""Field, plot, lease and assignment logic (FR-FIELD-01~05, FR-AUTH-02; ADR-0019/0049/0054/0057/0094/0108/0156/0159).

The service never commits: the router commits once so business rows and ``audit_log`` rows go together.

Assumptions (RESULT-WO-107, auto-approved conservative defaults):
* ``field_code``: server numbering ``A01``..``Z99`` per account, never reused, no hyphen (PD-30, ADR-0159).
* ``field_assignment`` is per crop cycle in DDL 11, while ADR-0108 / the API say per field: a row is created for one
  crop cycle OF the field; the "one current row per user and field" rule of ADR-0108 is checked at field level.
"""
from __future__ import annotations

import json
import re
import uuid
from collections.abc import Collection
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, cancel
from app.core.errors import (
    CONFLICT,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    UNPROCESSABLE,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, accessible_field_ids
from app.modules.field import schemas

RUNNING_CYCLE_STATUSES = ("PLANNED", "IN_PROGRESS", "HARVESTED")  # API spec: "진행 중 작형"
OWNER_CHANGE_ROLES = frozenset({"FARM_OWNER", "SYS_ADMIN"})  # ADR-0156 section 3
ASSIGNEE_ROLES = ("FIELD_WORKER", "FARM_MANAGER")  # DDL 11 comment (ADR-0096 candidates)
_ROLE_PRIORITY = ("SYS_ADMIN", "FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER", "SALES_MANAGER", "FIELD_WORKER",
                  "CONSULTANT")
_CODE_RE = re.compile(r"^([A-Z])([0-9]{2})$")
_PER_LETTER = 99  # 01..99

_FIELD_SQL = """SELECT field_id, farm_business_id, field_code, name,
       CAST(ST_AsGeoJSON(location) AS jsonb) AS location, address, lot_number, area_m2, soil_type, irrigation_type,
       drainage_type, ownership_type, owner_id, created_at, created_by, updated_at, updated_by,
       cancelled_at, cancelled_by, cancel_reason
  FROM field WHERE field_id = :id"""


def actor_role(ctx: AuthzContext, prefer: Collection[str] = ()) -> str | None:
    for r in (*prefer, *_ROLE_PRIORITY):
        if r in ctx.roles:
            return r
    return None


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _json(row: dict[str, Any]) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in row.items()}


def may_change_owner(roles: Collection[str]) -> bool:
    """FARM_OWNER and SYS_ADMIN only; FIELD_UPDATE alone (FARM_MANAGER) is not enough (ADR-0156 section 3)."""
    return bool(OWNER_CHANGE_ROLES & set(roles))


# ---- fields ---------------------------------------------------------------------------------------------------------

def fetch_field(conn: Connection, field_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    if lock:  # lock the base row only (the SELECT below has a cast expression)
        conn.execute(text("SELECT 1 FROM field WHERE field_id = :id FOR UPDATE"), {"id": field_id})
    r = conn.execute(text(_FIELD_SQL), {"id": field_id}).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def _geojson(loc: schemas.GeoPolygon) -> str:
    return json.dumps(loc.model_dump(), ensure_ascii=False)


def _assert_valid_geometry(conn: Connection, loc: schemas.GeoPolygon) -> None:
    ok = conn.execute(
        text("SELECT ST_IsValid(ST_SetSRID(ST_GeomFromGeoJSON(CAST(:g AS text)), 4326))"), {"g": _geojson(loc)}
    ).scalar()
    if not ok:
        raise _bad("location", "invalid_geometry", "위치(location)가 올바른 다각형이 아닙니다(자기 교차 등)")


def next_field_code(conn: Connection, farm_id: uuid.UUID) -> str:
    """Next ``A01``..``Z99`` of the account (cancelled fields keep their code). Serialised by the account row lock."""
    conn.execute(text("SELECT 1 FROM farm_business WHERE farm_business_id = :f FOR UPDATE"), {"f": farm_id})
    used = [
        r[0] for r in conn.execute(text("SELECT field_code FROM field WHERE farm_business_id = :f"), {"f": farm_id})
    ]
    top = -1
    for code in used:
        m = _CODE_RE.match(code)
        if m and m.group(2) != "00":
            top = max(top, (ord(m.group(1)) - 65) * _PER_LETTER + int(m.group(2)) - 1)
    nxt = top + 1
    if nxt >= 26 * _PER_LETTER:
        raise AppError(UNPROCESSABLE, "필지코드(A01~Z99)를 모두 사용했습니다.")
    return f"{chr(65 + nxt // _PER_LETTER)}{nxt % _PER_LETTER + 1:02d}"


def is_active_member(conn: Connection, farm_id: uuid.UUID, *, login_id: str | None = None,
                     app_user_id: uuid.UUID | None = None, roles: Collection[str] | None = None) -> uuid.UUID | None:
    """app_user_id of an ACTIVE member of the account holding an unrevoked role (any of ``roles`` if given)."""
    row = conn.execute(
        text(
            """SELECT u.app_user_id FROM app_user u
                 JOIN user_farm_business ub ON ub.user_id = u.app_user_id AND ub.farm_business_id = :f
                                           AND ub.status = 'ACTIVE'
                WHERE u.is_active AND (u.user_id = :login OR u.app_user_id = :uid)
                  AND EXISTS (SELECT 1 FROM user_farm_role r WHERE r.user_id = u.app_user_id
                                 AND r.farm_business_id = :f AND r.revoked_at IS NULL
                                 AND (CAST(:roles AS text[]) IS NULL OR r.role_code = ANY(CAST(:roles AS text[]))))"""
        ),
        {"f": farm_id, "login": login_id, "uid": app_user_id, "roles": list(roles) if roles else None},
    ).first()
    return uuid.UUID(str(row[0])) if row else None


def list_fields(
    conn: Connection, ctx: AuthzContext, farm_id: uuid.UUID, include_cancelled: bool
) -> list[dict[str, Any]]:
    allowed = accessible_field_ids(conn, ctx)  # ASSIGNED_FIELDS narrows the rows (FR-AUTH-02)
    rows = conn.execute(
        text(
            """SELECT field_id FROM field WHERE farm_business_id = :f AND (:inc OR cancelled_at IS NULL)
                ORDER BY field_code, field_id"""
        ),
        {"f": farm_id, "inc": include_cancelled},
    ).all()
    ids = [uuid.UUID(str(r[0])) for r in rows]
    if allowed is not None:
        ids = [i for i in ids if i in allowed]
    return [_json(fetch_field(conn, i)) for i in ids]


def create_field(conn: Connection, ctx: AuthzContext, farm_id: uuid.UUID, body: schemas.FieldCreate) -> dict[str, Any]:
    if body.farm_business_id is not None and body.farm_business_id != farm_id:
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    rep = conn.execute(
        text("SELECT representative_user_id FROM farm_business WHERE farm_business_id = :f"), {"f": farm_id}
    ).scalar()
    owner = body.owner_id or str(rep)
    if body.owner_id is not None and body.owner_id != rep:
        if not may_change_owner(ctx.roles):  # naming an owner other than the default is an owner decision
            raise AppError(PERMISSION_DENIED, "소유자 지정은 FARM_OWNER·SYS_ADMIN만 할 수 있습니다")
        if is_active_member(conn, farm_id, login_id=body.owner_id) is None:
            raise AppError(UNPROCESSABLE, "소유자는 같은 영농경영계정의 활성 구성원이어야 합니다.")
    _assert_valid_geometry(conn, body.location)
    code = next_field_code(conn, farm_id)
    new_id = conn.execute(
        text(
            """INSERT INTO field (farm_business_id, owner_id, field_code, name, location, address, lot_number, area_m2,
                                  soil_type, irrigation_type, drainage_type, ownership_type, created_by, updated_by)
               VALUES (:f, :owner, :code, :name, ST_SetSRID(ST_GeomFromGeoJSON(CAST(:loc AS text)), 4326), :addr, :lot,
                       :area, :soil, :irr, :drain, :own, :u, :u) RETURNING field_id"""
        ),
        {"f": farm_id, "owner": owner, "code": code, "name": body.name, "loc": _geojson(body.location),
         "addr": body.address, "lot": body.lot_number, "area": body.area_m2, "soil": body.soil_type,
         "irr": body.irrigation_type, "drain": body.drainage_type, "own": body.ownership_type, "u": ctx.user_id},
    ).scalar_one()
    after = fetch_field(conn, new_id)
    audit.record(conn, "field", new_id, "CREATE", None, _json(after), None, ctx.user_id, actor_role(ctx))
    return _json(after)


def update_field(conn: Connection, ctx: AuthzContext, field_id: uuid.UUID, body: schemas.FieldPatch) -> dict[str, Any]:
    before = fetch_field(conn, field_id, lock=True)
    changes = {k: getattr(body, k) for k in body.model_fields_set if k not in ("reason", "owner_id")}
    owner_change = body.owner_id is not None and body.owner_id != before["owner_id"]
    if owner_change:
        if not may_change_owner(ctx.roles):
            raise AppError(PERMISSION_DENIED, "소유자 변경은 FARM_OWNER·SYS_ADMIN만 할 수 있습니다")
    # QA-D-090 / ADR-0182 decision 1: every field correction needs a reason (ADR-0054 B), not only an owner change
    reason = cancel.require_reason(body)
    if before["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 필지는 수정할 수 없습니다.")
    if owner_change and is_active_member(conn, before["farm_business_id"], login_id=body.owner_id) is None:
        raise AppError(UNPROCESSABLE, "소유자는 같은 영농경영계정의 활성 구성원이어야 합니다.")
    sets: list[str] = []
    params: dict[str, Any] = {"id": field_id, "u": ctx.user_id}
    for key, val in changes.items():
        if key == "location":
            assert val is not None
            _assert_valid_geometry(conn, val)
            sets.append("location = ST_SetSRID(ST_GeomFromGeoJSON(CAST(:loc AS text)), 4326)")
            params["loc"] = _geojson(val)
        elif _differs(before.get(key), val):
            sets.append(f"{key} = :{key}")
            params[key] = val
    if owner_change:
        sets.append("owner_id = :owner")
        params["owner"] = body.owner_id
    if not sets:
        return _json(before)
    conn.execute(
        text(f"UPDATE field SET {', '.join(sets)}, updated_at = now(), updated_by = :u WHERE field_id = :id"), params
    )
    after = fetch_field(conn, field_id)
    audit.record(conn, "field", field_id, "UPDATE", _json(before), _json(after), reason, ctx.user_id,
                 actor_role(ctx, prefer=tuple(OWNER_CHANGE_ROLES) if owner_change else ()))
    return _json(after)


def _differs(old: Any, new: Any) -> bool:
    return old != new


def cancel_field(conn: Connection, ctx: AuthzContext, field_id: uuid.UUID, reason: str) -> dict[str, Any]:
    before = fetch_field(conn, field_id, lock=True)
    if before["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 기록입니다. 취소는 되돌릴 수 없습니다.")
    if conn.execute(
        text("SELECT 1 FROM crop_cycle WHERE field_id = :f AND status = ANY(:st) LIMIT 1"),
        {"f": field_id, "st": list(RUNNING_CYCLE_STATUSES)},
    ).first():
        raise AppError(INVALID_STATE_TRANSITION, "진행 중인 작형(계획·진행·수확)이 있는 필지는 취소할 수 없습니다.")
    cancel.cancel_with_columns(conn, "field", "field_id", field_id, reason=reason, actor_user=ctx.user_id,
                               actor_role=actor_role(ctx))
    return _json(fetch_field(conn, field_id))


# ---- plots ----------------------------------------------------------------------------------------------------------

def _plot(conn: Connection, plot_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    r = conn.execute(
        text("SELECT * FROM field_plot WHERE plot_id = :p" + (" FOR UPDATE" if lock else "")), {"p": plot_id}
    ).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def _check_plot_sum(conn: Connection, field_id: uuid.UUID, area: Decimal, exclude: uuid.UUID | None) -> None:
    field_area = conn.execute(text("SELECT area_m2 FROM field WHERE field_id = :f"), {"f": field_id}).scalar()
    if field_area is None:
        raise AppError(UNPROCESSABLE, "필지 면적이 없어 구획을 등록할 수 없습니다.")
    others = conn.execute(
        text("""SELECT COALESCE(sum(area_m2), 0) FROM field_plot
                 WHERE field_id = :f AND cancelled_at IS NULL AND (CAST(:x AS uuid) IS NULL OR plot_id <> :x)"""),
        {"f": field_id, "x": exclude},
    ).scalar_one()
    if Decimal(others) + area > Decimal(field_area):
        raise AppError(UNPROCESSABLE, "구획 면적의 합이 필지 면적을 넘을 수 없습니다.",
                       field_errors=[FieldError("area_m2", "exceeds_field_area", "구획 면적 합 초과")])


def list_plots(conn: Connection, field_id: uuid.UUID, include_cancelled: bool) -> list[dict[str, Any]]:
    rows = conn.execute(
        text("""SELECT * FROM field_plot WHERE field_id = :f AND (:inc OR cancelled_at IS NULL)
                 ORDER BY plot_code, plot_id"""),
        {"f": field_id, "inc": include_cancelled},
    ).mappings()
    return [_json(dict(r)) for r in rows]


def create_plot(conn: Connection, ctx: AuthzContext, field_id: uuid.UUID, body: schemas.PlotCreate) -> dict[str, Any]:
    field = fetch_field(conn, field_id, lock=True)
    if field["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 필지에는 구획을 등록할 수 없습니다.")
    if conn.execute(
        text("SELECT 1 FROM field_plot WHERE field_id = :f AND plot_code = :c AND cancelled_at IS NULL"),
        {"f": field_id, "c": body.plot_code},
    ).first():
        raise AppError(CONFLICT, "이 필지에 이미 있는 구획 코드입니다.",
                       field_errors=[FieldError("plot_code", "duplicate", "이미 있는 구획 코드입니다")])
    _check_plot_sum(conn, field_id, body.area_m2, None)
    new_id = conn.execute(
        text("""INSERT INTO field_plot (field_id, plot_code, plot_name, area_m2, created_by)
                VALUES (:f, :c, :n, :a, :u) RETURNING plot_id"""),
        {"f": field_id, "c": body.plot_code, "n": body.plot_name, "a": body.area_m2, "u": ctx.user_id},
    ).scalar_one()
    after = _json(_plot(conn, new_id))
    audit.record(conn, "field_plot", new_id, "CREATE", None, after, None, ctx.user_id, actor_role(ctx))
    return after


def update_plot(conn: Connection, ctx: AuthzContext, plot_id: uuid.UUID, body: schemas.PlotPatch) -> dict[str, Any]:
    reason = cancel.require_reason(body)
    before = _plot(conn, plot_id, lock=True)
    fetch_field(conn, before["field_id"], lock=True)  # serialises the area sum of the field
    if before["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 구획은 수정할 수 없습니다.")
    sets: list[str] = []
    params: dict[str, Any] = {"p": plot_id}
    if "plot_name" in body.model_fields_set and body.plot_name != before["plot_name"]:
        sets.append("plot_name = :n")
        params["n"] = body.plot_name
    if body.area_m2 is not None and body.area_m2 != before["area_m2"]:
        _check_plot_sum(conn, before["field_id"], body.area_m2, plot_id)
        in_use = conn.execute(
            text("""SELECT COALESCE(sum(cultivation_area_m2), 0) FROM crop_cycle
                     WHERE field_plot_id = :p AND status = ANY(:st)"""),
            {"p": plot_id, "st": list(RUNNING_CYCLE_STATUSES)},
        ).scalar_one()
        if body.area_m2 < Decimal(in_use):
            raise AppError(UNPROCESSABLE, "구획 면적이 소속 작형의 재배면적 합보다 작을 수 없습니다.",
                           field_errors=[FieldError("area_m2", "below_cycle_area", "소속 작형 면적 합보다 작습니다")])
        sets.append("area_m2 = :a")
        params["a"] = body.area_m2
    if not sets:
        return _json(before)
    conn.execute(text(f"UPDATE field_plot SET {', '.join(sets)}, updated_at = now() WHERE plot_id = :p"), params)
    after = _json(_plot(conn, plot_id))
    audit.record(conn, "field_plot", plot_id, "UPDATE", _json(before), after, reason, ctx.user_id, actor_role(ctx))
    return after


def cancel_plot(conn: Connection, ctx: AuthzContext, plot_id: uuid.UUID, reason: str) -> dict[str, Any]:
    before = _plot(conn, plot_id, lock=True)
    if before["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 기록입니다. 취소는 되돌릴 수 없습니다.")
    if conn.execute(
        text("SELECT 1 FROM crop_cycle WHERE field_plot_id = :p AND status = ANY(:st) LIMIT 1"),
        {"p": plot_id, "st": list(RUNNING_CYCLE_STATUSES)},
    ).first():
        raise AppError(INVALID_STATE_TRANSITION, "진행 중인 작형(계획·진행·수확)이 있는 구획은 취소할 수 없습니다.")
    cancel.cancel_with_columns(conn, "field_plot", "plot_id", plot_id, reason=reason, actor_user=ctx.user_id,
                               actor_role=actor_role(ctx))
    return _json(_plot(conn, plot_id))


# ---- lease contracts ------------------------------------------------------------------------------------------------

def _lease(conn: Connection, lease_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    r = conn.execute(
        text("SELECT * FROM field_lease_contract WHERE lease_contract_id = :c" + (" FOR UPDATE" if lock else "")),
        {"c": lease_id},
    ).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def list_leases(conn: Connection, field_id: uuid.UUID, include_cancelled: bool) -> list[dict[str, Any]]:
    rows = conn.execute(
        text("""SELECT * FROM field_lease_contract WHERE field_id = :f AND (:inc OR cancelled_at IS NULL)
                 ORDER BY contract_start_date, created_at, lease_contract_id"""),
        {"f": field_id, "inc": include_cancelled},
    ).mappings()
    return [_json(dict(r)) for r in rows]


def create_lease(conn: Connection, ctx: AuthzContext, field_id: uuid.UUID, body: schemas.LeaseCreate) -> dict[str, Any]:
    field = fetch_field(conn, field_id, lock=True)
    if field["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 필지에는 계약을 등록할 수 없습니다.")
    if field["ownership_type"] != "LEASED":
        raise AppError(UNPROCESSABLE, "임대 필지(소유형태 LEASED)에만 임대차 계약을 등록할 수 있습니다.")
    new_id = conn.execute(
        text("""INSERT INTO field_lease_contract (field_id, lessor_name, contract_start_date, contract_end_date,
                                                  rent_amount, is_renewed, created_by)
                VALUES (:f, :l, :s, :e, :r, :ren, :u) RETURNING lease_contract_id"""),
        {"f": field_id, "l": body.lessor_name, "s": body.contract_start_date, "e": body.contract_end_date,
         "r": body.rent_amount, "ren": body.is_renewed, "u": ctx.user_id},
    ).scalar_one()
    after = _json(_lease(conn, new_id))
    audit.record(conn, "field_lease_contract", new_id, "CREATE", None, after, None, ctx.user_id, actor_role(ctx))
    return after


def update_lease(conn: Connection, ctx: AuthzContext, lease_id: uuid.UUID, body: schemas.LeasePatch) -> dict[str, Any]:
    reason = cancel.require_reason(body)  # QA-D-090 / ADR-0182 decision 1
    before = _lease(conn, lease_id, lock=True)
    if before["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 계약은 수정할 수 없습니다.")
    sets: list[str] = []
    params: dict[str, Any] = {"c": lease_id}
    if body.is_renewed is not None and body.is_renewed != before["is_renewed"]:
        sets.append("is_renewed = :ren")
        params["ren"] = body.is_renewed
    if body.contract_end_date is not None and body.contract_end_date != before["contract_end_date"]:
        start = before["contract_start_date"]
        if start is not None and body.contract_end_date < start:
            raise _bad("contract_end_date", "before_start", "계약 종료일은 시작일보다 빠를 수 없습니다")
        sets.append("contract_end_date = :e")
        params["e"] = body.contract_end_date
    if not sets:
        return _json(before)
    conn.execute(text(f"UPDATE field_lease_contract SET {', '.join(sets)} WHERE lease_contract_id = :c"), params)
    after = _json(_lease(conn, lease_id))
    audit.record(conn, "field_lease_contract", lease_id, "UPDATE", _json(before), after, reason, ctx.user_id,
                 actor_role(ctx))
    return after


def cancel_lease(conn: Connection, ctx: AuthzContext, lease_id: uuid.UUID, reason: str) -> dict[str, Any]:
    cancel.cancel_with_columns(conn, "field_lease_contract", "lease_contract_id", lease_id, reason=reason,
                               actor_user=ctx.user_id, actor_role=actor_role(ctx))
    return _json(_lease(conn, lease_id))


# ---- assignments (PD-11 helper) -------------------------------------------------------------------------------------

_ASSIGN_SQL = """SELECT fa.field_assignment_id, cc.field_id, fa.crop_cycle_id, u.app_user_id, u.user_id AS user_id,
       u.username, fa.assigned_at, fa.assigned_by, fa.revoked_at AS ended_at, fa.revoked_by AS ended_by,
       fa.revoke_reason AS end_reason, (fa.revoked_at IS NULL) AS is_current
  FROM field_assignment fa JOIN crop_cycle cc ON cc.crop_cycle_id = fa.crop_cycle_id
  JOIN app_user u ON u.app_user_id = fa.user_id"""


def _assignment(conn: Connection, assignment_id: uuid.UUID) -> dict[str, Any]:
    r = conn.execute(text(_ASSIGN_SQL + " WHERE fa.field_assignment_id = :a"), {"a": assignment_id}).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return _json(dict(r))


def list_assignments(conn: Connection, field_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(_ASSIGN_SQL + " WHERE cc.field_id = :f ORDER BY fa.assigned_at, fa.field_assignment_id"), {"f": field_id}
    ).mappings()
    return [_json(dict(r)) for r in rows]


def create_assignment(conn: Connection, ctx: AuthzContext, field_id: uuid.UUID, body: schemas.AssignmentCreate
                      ) -> dict[str, Any]:
    field = fetch_field(conn, field_id, lock=True)
    if field["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 필지에는 배정할 수 없습니다.")
    farm_id = field["farm_business_id"]
    target = is_active_member(conn, farm_id, login_id=body.user_id, app_user_id=body.app_user_id, roles=ASSIGNEE_ROLES)
    if target is None:
        raise AppError(UNPROCESSABLE, "배정 대상은 같은 계정의 활성 구성원(FIELD_WORKER·FARM_MANAGER)이어야 합니다.")
    cycle_ok = conn.execute(
        text("SELECT 1 FROM crop_cycle WHERE crop_cycle_id = :c AND field_id = :f"),
        {"c": body.crop_cycle_id, "f": field_id},
    ).first()
    if cycle_ok is None:
        raise AppError(UNPROCESSABLE, "이 필지의 작형이 아닙니다.",
                       field_errors=[FieldError("crop_cycle_id", "not_in_field", "이 필지의 작형이 아닙니다")])
    if conn.execute(
        text("""SELECT 1 FROM field_assignment fa JOIN crop_cycle cc ON cc.crop_cycle_id = fa.crop_cycle_id
                 WHERE cc.field_id = :f AND fa.user_id = :u AND fa.revoked_at IS NULL"""),
        {"f": field_id, "u": target},
    ).first():
        raise AppError(CONFLICT, "같은 사용자의 현재 배정이 이미 있습니다.")
    new_id = conn.execute(
        text("""INSERT INTO field_assignment (crop_cycle_id, user_id, assigned_by) VALUES (:c, :u, :by)
                RETURNING field_assignment_id"""),
        {"c": body.crop_cycle_id, "u": target, "by": ctx.user_id},
    ).scalar_one()
    after = _assignment(conn, new_id)
    audit.record(conn, "field_assignment", new_id, "CREATE", None, after, None, ctx.user_id, actor_role(ctx))
    return after


def end_assignment(conn: Connection, ctx: AuthzContext, assignment_id: uuid.UUID, reason: str) -> dict[str, Any]:
    _assignment(conn, assignment_id)  # 404 when unknown
    conn.execute(text("SELECT 1 FROM field_assignment WHERE field_assignment_id = :a FOR UPDATE"), {"a": assignment_id})
    before = _assignment(conn, assignment_id)
    if before["ended_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 종료된 배정입니다.")
    conn.execute(
        text("""UPDATE field_assignment SET revoked_at = now(), revoked_by = :u, revoke_reason = :r
                 WHERE field_assignment_id = :a"""),
        {"u": ctx.user_id, "r": reason, "a": assignment_id},
    )
    after = _assignment(conn, assignment_id)
    audit.record(conn, "field_assignment", assignment_id, "REVOKE", before, after, reason, ctx.user_id, actor_role(ctx))
    return after
