"""Farm business account operations (WO-104; FR-AUTH-06/07/09/15/23, ADR-0030/0032/0044/0094/0117).

All functions run on the request's connection; the router commits once at the end, so the business change, the
membership/role rows and their ``audit_log`` rows land together or not at all.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, concurrency
from app.core.errors import (
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.modules.farm_business.schemas import (
    PREP_TYPE,
    FarmBusinessConvert,
    FarmBusinessCreate,
    FarmBusinessPatch,
)

OWNER_ROLE = "FARM_OWNER"
SYS_ADMIN_ROLE = "SYS_ADMIN"

_SELECT = """
SELECT fb.farm_business_id, fb.business_name, fb.business_type, fb.is_active, fb.labor_hours_per_day,
       CASE WHEN fb.location IS NULL THEN NULL ELSE ST_Y(CAST(fb.location AS geometry)) END AS latitude,
       CASE WHEN fb.location IS NULL THEN NULL ELSE ST_X(CAST(fb.location AS geometry)) END AS longitude,
       fb.representative_user_id, rep.username AS representative_username,
       rep.phone_number AS representative_phone_number,
       (SELECT v.verification_status FROM farm_business_verification v
         WHERE v.farm_business_id = fb.farm_business_id ORDER BY v.created_at DESC, v.verification_id DESC LIMIT 1)
           AS verification_status,
       fb.created_at, fb.created_by, fb.updated_at, fb.updated_by
  FROM farm_business fb
  LEFT JOIN app_user rep ON rep.user_id = fb.representative_user_id
"""


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def to_body(row: Any) -> dict[str, Any]:
    """JSON shape of a farm business row. Never carries an identifier value (FR-AUTH-14), only a status summary."""
    r = row._mapping if hasattr(row, "_mapping") else row
    location = None
    if r["latitude"] is not None and r["longitude"] is not None:
        location = {"latitude": float(r["latitude"]), "longitude": float(r["longitude"])}
    return {
        "farm_business_id": str(r["farm_business_id"]),
        "business_name": r["business_name"],
        "business_type": r["business_type"],
        "is_active": r["is_active"],
        "location": location,
        "labor_hours_per_day": None if r["labor_hours_per_day"] is None else float(r["labor_hours_per_day"]),
        # ADR-0094: name and contact come from the representative's user row, nothing is copied onto the account
        "representative": {
            "user_id": r["representative_user_id"],
            "username": r["representative_username"],
            "phone_number": r["representative_phone_number"],
        },
        "verification_status": r["verification_status"],
        "created_at": audit.to_jsonable(r["created_at"]),
        "updated_at": audit.to_jsonable(r["updated_at"]),
    }


def labor_view(body: dict[str, Any]) -> dict[str, Any]:
    """The part of an account a LABOR_MANAGE-only caller may see (ADR-0177 #5): the hours field and its version."""
    return {k: body[k] for k in ("farm_business_id", "labor_hours_per_day", "updated_at")}


def audit_view(row: Any) -> dict[str, Any]:
    """The part of a farm row worth keeping in before/after (no contact data)."""
    b = to_body(row)
    return {
        "business_name": b["business_name"],
        "business_type": b["business_type"],
        "location": b["location"],
        "labor_hours_per_day": b["labor_hours_per_day"],
        "representative_user_id": b["representative"]["user_id"],
        "is_active": b["is_active"],
    }


def fetch(conn: Connection, farm_id: uuid.UUID, *, lock: bool = False) -> Any:
    sql = _SELECT + " WHERE fb.farm_business_id = :f" + (" FOR UPDATE OF fb" if lock else "")
    row = conn.execute(text(sql), {"f": farm_id}).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return row


def login_id_of(conn: Connection, app_user_id: uuid.UUID) -> str:
    value = conn.execute(text("SELECT user_id FROM app_user WHERE app_user_id = :u"), {"u": app_user_id}).scalar()
    if value is None:
        raise AppError(NOT_FOUND, "resource not found")
    return str(value)


def is_platform_admin(conn: Connection, app_user_id: uuid.UUID) -> bool:
    """Active user whose display role is SYS_ADMIN: the global-view rule of PD-31 (no new Permission code)."""
    return bool(
        conn.execute(
            text("SELECT 1 FROM app_user WHERE app_user_id = :u AND is_active AND primary_role_code = 'SYS_ADMIN'"),
            {"u": app_user_id},
        ).first()
    )


def _is_active_owner_member(conn: Connection, farm_id: uuid.UUID, login_id: str) -> bool:
    """ADR-0094 #2: the representative is an ACTIVE member holding an unrevoked FARM_OWNER role."""
    return bool(
        conn.execute(
            text(
                """SELECT 1 FROM app_user u
                     JOIN user_farm_business ub ON ub.user_id = u.app_user_id AND ub.farm_business_id = :f
                                               AND ub.status = 'ACTIVE'
                     JOIN user_farm_role ur ON ur.user_id = u.app_user_id AND ur.farm_business_id = :f
                                           AND ur.role_code = 'FARM_OWNER' AND ur.revoked_at IS NULL
                    WHERE u.user_id = :l AND u.is_active"""
            ),
            {"f": farm_id, "l": login_id},
        ).first()
    )


# ---- list -------------------------------------------------------------------------------------------------------

def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def list_accounts(
    conn: Connection, app_user_id: uuid.UUID, *, everything: bool, only_farm: uuid.UUID | None, q: str | None,
    business_type: str | None, verification_status: str | None,
) -> list[dict[str, Any]]:
    """Accounts the caller belongs to (ACTIVE membership with an unrevoked role, N:M); all active accounts for a
    platform SYS_ADMIN (API spec 14, PD-31)."""
    sql = _SELECT + """
     WHERE fb.is_active
       AND (CAST(:only AS uuid) IS NULL OR fb.farm_business_id = CAST(:only AS uuid))
       AND (:everything OR fb.farm_business_id IN (
              SELECT ub.farm_business_id FROM user_farm_business ub
               WHERE ub.user_id = :u AND ub.status = 'ACTIVE'
                 AND EXISTS (SELECT 1 FROM user_farm_role ur WHERE ur.user_id = ub.user_id
                                AND ur.farm_business_id = ub.farm_business_id AND ur.revoked_at IS NULL)))
       AND (CAST(:q AS text) IS NULL OR fb.business_name ILIKE CAST(:q AS text) ESCAPE '\\')
       AND (CAST(:bt AS text) IS NULL OR fb.business_type = CAST(:bt AS text))
       AND (CAST(:vs AS text) IS NULL OR (SELECT v.verification_status FROM farm_business_verification v
                                           WHERE v.farm_business_id = fb.farm_business_id
                                           ORDER BY v.created_at DESC, v.verification_id DESC LIMIT 1)
                                          = CAST(:vs AS text))
     ORDER BY fb.business_name, fb.farm_business_id"""
    rows = conn.execute(
        text(sql),
        {"everything": everything, "only": only_farm, "u": app_user_id, "q": _like(q) if q else None,
         "bt": business_type, "vs": verification_status},
    ).all()
    return [to_body(r) for r in rows]


# ---- members (ADR-0170 #1) -------------------------------------------------------------------------------------

_MEMBERS_SQL = text(
    """
    SELECT u.app_user_id, u.user_id, u.username, u.phone_number, u.is_active, ub.status AS member_status,
           ur.user_farm_role_id, ur.role_code, ur.granted_at, ur.revoked_at
      FROM user_farm_business ub
      JOIN app_user u ON u.app_user_id = ub.user_id
      LEFT JOIN user_farm_role ur ON ur.user_id = ub.user_id AND ur.farm_business_id = ub.farm_business_id
     WHERE ub.farm_business_id = :f
     ORDER BY u.username, u.app_user_id, ur.revoked_at IS NOT NULL, ur.role_code
    """
)


def list_members(conn: Connection, farm_id: uuid.UUID) -> list[dict[str, Any]]:
    """Members of ONE account with their role rows. ``status``: INVITED / REMOVED as stored, INACTIVE for a
    deactivated user, else ACTIVE. Each role row is ACTIVE or REVOKED (history kept, never merged into one role).
    Phone numbers are masked; nothing else about the user is returned."""
    from app.core.masking import mask_phone

    out: dict[uuid.UUID, dict[str, Any]] = {}
    for r in conn.execute(_MEMBERS_SQL, {"f": farm_id}).mappings():
        uid = uuid.UUID(str(r["app_user_id"]))
        m = out.get(uid)
        if m is None:
            status = r["member_status"] if r["member_status"] in ("INVITED", "REMOVED") else (
                "ACTIVE" if r["is_active"] else "INACTIVE")
            m = out[uid] = {
                "app_user_id": str(uid), "user_id": r["user_id"], "display_name": r["username"],
                "phone_number": mask_phone(r["phone_number"]), "status": status, "roles": [],
            }
        if r["user_farm_role_id"] is not None:
            m["roles"].append({
                "user_farm_role_id": str(r["user_farm_role_id"]), "role_code": r["role_code"],
                "status": "REVOKED" if r["revoked_at"] is not None else "ACTIVE",
                "granted_at": audit.to_jsonable(r["granted_at"]),
            })
    return list(out.values())


# ---- create (FR-AUTH-23) ----------------------------------------------------------------------------------------

def _location_params(loc: Any) -> dict[str, Any]:
    return {"lat": None if loc is None else loc.latitude, "lng": None if loc is None else loc.longitude}


_LOCATION_SQL = (
    "CASE WHEN CAST(:lat AS float8) IS NULL THEN NULL ELSE CAST("
    "ST_SetSRID(ST_MakePoint(CAST(:lng AS float8), CAST(:lat AS float8)), 4326) AS geography) END"
)


def create_account(conn: Connection, user_id: uuid.UUID, body: FarmBusinessCreate) -> dict[str, Any]:
    """New account + ACTIVE membership + FARM_OWNER role + representative = the creator, in the caller's transaction.

    The role is fixed by the rule (ADR-0044), never read from the request, and ``app_user.primary_role_code`` is not
    touched (PD-27 #4)."""
    login = login_id_of(conn, user_id)
    if body.representative_user_id is not None and body.representative_user_id != login:
        # a new account has exactly one member, so no other user can be an active FARM_OWNER member of it (ADR-0094 #2)
        raise _bad("representative_user_id", "not_active_owner",
                   "대표자는 해당 계정의 활성 FARM_OWNER 구성원이어야 합니다(생성자가 대표자가 됩니다)")
    labor = body.labor_hours_per_day
    farm_id = conn.execute(
        text(
            f"""INSERT INTO farm_business (business_name, business_type, location, labor_hours_per_day,
                                           representative_user_id, created_by, updated_by)
                VALUES (:n, :t, {_LOCATION_SQL}, COALESCE(:l, 8), :rep, :u, :u) RETURNING farm_business_id"""
        ),
        {"n": body.business_name, "t": body.business_type, **_location_params(body.location),
         "l": labor, "rep": login, "u": user_id},
    ).scalar_one()
    conn.execute(
        text("INSERT INTO user_farm_business (user_id, farm_business_id, status) VALUES (:u, :f, 'ACTIVE')"),
        {"u": user_id, "f": farm_id},
    )
    role_id = conn.execute(
        text(
            """INSERT INTO user_farm_role (user_id, farm_business_id, role_code, granted_by)
               VALUES (:u, :f, 'FARM_OWNER', :u) RETURNING user_farm_role_id"""
        ),
        {"u": user_id, "f": farm_id},
    ).scalar_one()
    row = fetch(conn, farm_id)
    audit.record(conn, "farm_business", farm_id, "CREATE", None, audit_view(row), None, user_id, OWNER_ROLE)
    audit.record(
        conn, "user_farm_role", role_id, "GRANT", None,
        {"user_id": str(user_id), "farm_business_id": str(farm_id), "role_code": OWNER_ROLE, "revoked_at": None},
        "영농경영계정 최초 생성: FARM_OWNER 자동 부여", user_id, OWNER_ROLE,
    )
    return to_body(row)


# ---- update (FR-AUTH-06/07/09) ----------------------------------------------------------------------------------

def update_account(
    conn: Connection, farm_id: uuid.UUID, actor: uuid.UUID, actor_role: str, body: FarmBusinessPatch, reason: str
) -> dict[str, Any]:
    before_row = fetch(conn, farm_id, lock=True)
    if body.expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "farm_business", "farm_business_id", farm_id, body.expected_updated_at)
    before = audit_view(before_row)
    sets = body.model_fields_set - {"reason", "expected_updated_at"}
    params: dict[str, Any] = {"_f": farm_id, "_u": actor}
    cols: list[str] = []

    if "business_name" in sets and body.business_name != before["business_name"]:
        cols.append("business_name = :business_name")
        params["business_name"] = body.business_name
    if "business_type" in sets and body.business_type != before["business_type"]:
        # leaving the prep type is the convert endpoint's job (verification-backed, once); going back is impossible
        if body.business_type == PREP_TYPE or before["business_type"] == PREP_TYPE:
            raise AppError(
                INVALID_STATE_TRANSITION,
                "준비 계정 유형은 PATCH로 바꿀 수 없습니다(전환은 /convert, 정식 계정에서 되돌릴 수 없음)",
            )
        cols.append("business_type = :business_type")
        params["business_type"] = body.business_type
    if "labor_hours_per_day" in sets and (
        before["labor_hours_per_day"] is None or float(body.labor_hours_per_day or 0) != before["labor_hours_per_day"]
    ):
        cols.append("labor_hours_per_day = :labor")
        params["labor"] = body.labor_hours_per_day
    if "location" in sets:
        new_loc = None if body.location is None else {"latitude": body.location.latitude,
                                                      "longitude": body.location.longitude}
        if new_loc != before["location"]:
            cols.append(f"location = {_LOCATION_SQL}")
            params.update(_location_params(body.location))
    if "representative_user_id" in sets and body.representative_user_id != before["representative_user_id"]:
        # only the representative of record hands the role over (API spec 14, ADR-0094 #8)
        if login_id_of(conn, actor) != before["representative_user_id"]:
            raise AppError(PERMISSION_DENIED, "대표자 변경은 현재 대표자만 할 수 있습니다")
        assert body.representative_user_id is not None
        if not _is_active_owner_member(conn, farm_id, body.representative_user_id):
            raise _bad("representative_user_id", "not_active_owner",
                       "새 대표자는 이 계정의 활성 FARM_OWNER 구성원이어야 합니다")
        cols.append("representative_user_id = :rep")
        params["rep"] = body.representative_user_id

    if not cols:  # only a reason: nothing to change, nothing to audit
        return to_body(before_row)
    conn.execute(
        # ``cols`` holds fixed literals chosen above, never request text
        text(f"UPDATE farm_business SET {', '.join(cols)}, updated_at = now(), updated_by = :_u "
             "WHERE farm_business_id = :_f"),
        params,
    )
    after_row = fetch(conn, farm_id)
    audit.record(conn, "farm_business", farm_id, "UPDATE", before, audit_view(after_row), reason, actor, actor_role)
    return to_body(after_row)


# ---- convert (FR-AUTH-15) ---------------------------------------------------------------------------------------

def convert_account(
    conn: Connection, farm_id: uuid.UUID, actor: uuid.UUID, actor_role: str, body: FarmBusinessConvert
) -> dict[str, Any]:
    """Prep account -> one formal type, once (ADR-0032). The history is the CONVERT audit row (before/after)."""
    before_row = fetch(conn, farm_id, lock=True)
    before = audit_view(before_row)
    if before["business_type"] != PREP_TYPE:
        raise AppError(INVALID_STATE_TRANSITION, "이미 정식 계정입니다. 전환은 준비 계정에만, 한 번만 할 수 있습니다.")
    conn.execute(
        text("UPDATE farm_business SET business_type = :t, updated_at = now(), updated_by = :u "
             "WHERE farm_business_id = :f"),
        {"t": body.business_type, "u": actor, "f": farm_id},
    )
    after_row = fetch(conn, farm_id)
    reason = body.reason.strip() if body.reason and body.reason.strip() else None
    audit.record(conn, "farm_business", farm_id, "CONVERT", before, audit_view(after_row), reason, actor, actor_role)
    return to_body(after_row)
