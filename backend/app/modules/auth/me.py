"""Current user and per-farm permission list for GET /auth/me (ADR-0162, FR-AUTH-13, ADR-0031/0041).

Computed from the DB on every call (the token holds no role). One entry per (farm, active role): the same
intersection ``core.permissions`` applies at request time - active membership, unrevoked role, active farm, the
role's permission codes, then the role's data scope (READ_ONLY keeps VIEW actions only). Entries of different roles
or farms are never merged into one permission set (no union).
"""
from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.permissions import READ_ACTION, SYS_ADMIN_GLOBAL_PERMISSIONS, SYS_ADMIN_ROLE

_USER_SQL = text(
    "SELECT app_user_id, user_id, username, must_change_password, primary_role_code FROM app_user "
    "WHERE app_user_id = :u AND is_active"
)

_MEMBERSHIP_SQL = text(
    """
    SELECT ur.farm_business_id, fb.business_name, fb.business_type, ur.role_code,
           COALESCE((SELECT min(s.data_scope_code) FROM role_data_scope s WHERE s.role_code = ur.role_code), '')
               AS data_scope,
           COALESCE(ARRAY(
               SELECT p.permission_code
                 FROM role_permission rp JOIN permission p ON p.permission_id = rp.permission_id
                WHERE rp.role_code = ur.role_code
                  AND NOT (EXISTS (SELECT 1 FROM role_data_scope s
                                    WHERE s.role_code = ur.role_code AND s.data_scope_code = 'READ_ONLY')
                           AND p.action_code <> :view)
                ORDER BY p.permission_code), ARRAY[]::text[]) AS permissions
      FROM user_farm_role ur
      JOIN user_farm_business ub ON ub.user_id = ur.user_id AND ub.farm_business_id = ur.farm_business_id
                                AND ub.status = 'ACTIVE'
      JOIN farm_business fb ON fb.farm_business_id = ur.farm_business_id AND fb.is_active
     WHERE ur.user_id = :u AND ur.revoked_at IS NULL
     ORDER BY fb.business_name, ur.farm_business_id, ur.role_code
    """
)

_GLOBAL_SQL = text(
    """
    SELECT COALESCE(ARRAY(
        SELECT p.permission_code FROM role_permission rp JOIN permission p ON p.permission_id = rp.permission_id
         WHERE rp.role_code = :role AND p.permission_code = ANY(CAST(:codes AS text[]))
         ORDER BY p.permission_code), ARRAY[]::text[])
    """
)


def _global_permissions(conn: Connection, u: dict[str, object], app_user_id: uuid.UUID) -> list[str]:
    """ADR-0171 #1: only an active ``primary_role_code = SYS_ADMIN``: the ADR-0163 global set that the seed really
    grants SYS_ADMIN, computed here per request. Everyone else gets an empty list."""
    if u["primary_role_code"] != SYS_ADMIN_ROLE:
        return []
    row = conn.execute(_GLOBAL_SQL, {"role": SYS_ADMIN_ROLE, "codes": sorted(SYS_ADMIN_GLOBAL_PERMISSIONS)}).scalar()
    return list(row or [])


def load_me(conn: Connection, app_user_id: uuid.UUID) -> dict[str, object] | None:
    """The ``/auth/me`` body, or None when the user is no longer active."""
    u = conn.execute(_USER_SQL, {"u": str(app_user_id)}).mappings().first()
    if u is None:
        return None
    rows = conn.execute(_MEMBERSHIP_SQL, {"u": str(app_user_id), "view": READ_ACTION}).mappings().all()
    return {
        # status: app_user has no status column; an authenticated caller is always an active account
        "user": {
            "app_user_id": str(u["app_user_id"]), "user_id": u["user_id"], "display_name": u["username"],
            "status": "ACTIVE", "must_change_password": bool(u["must_change_password"]),
            # ADR-0170 #3: display aid for screen entry only; permissions come from ``memberships`` (never from this)
            "primary_role_code": u["primary_role_code"],
        },
        "memberships": [
            {
                "farm_business_id": str(r["farm_business_id"]), "farm_name": r["business_name"],
                "business_type": r["business_type"],  # ADR-0179 #2
                "role_code": r["role_code"], "data_scope": r["data_scope"], "permissions": list(r["permissions"]),
            }
            for r in rows
        ],
        "global_permissions": _global_permissions(conn, dict(u), app_user_id),
    }
