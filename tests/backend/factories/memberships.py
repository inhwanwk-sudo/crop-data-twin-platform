"""Farm / membership / role / field-assignment factories for permission tests (WO-004; DB fixtures only).

Only used against a temporary ``test_<hex>`` schema. ``conn`` is an autocommit admin connection.
"""
from __future__ import annotations

from uuid import UUID


def create_farm(rf, **over) -> dict:
    return rf.insert("farm_business", **over)


def add_membership(conn, user: dict, farm_id: UUID, role: str, *, status: str = "ACTIVE", revoked: bool = False) -> UUID:
    """Insert ``user_farm_business`` (if missing) and ``user_farm_role``; returns the user_farm_role id."""
    uid = user["app_user_id"]
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO user_farm_business (user_id, farm_business_id, status) VALUES (%s, %s, %s)
           ON CONFLICT (user_id, farm_business_id) DO NOTHING""",
        (uid, farm_id, status),
    )
    cur.execute(
        """INSERT INTO user_farm_role (user_id, farm_business_id, role_code, revoked_at)
           VALUES (%s, %s, %s, CASE WHEN %s THEN now() END) RETURNING user_farm_role_id""",
        (uid, farm_id, role, revoked),
    )
    rid = cur.fetchone()[0]
    cur.close()
    return rid


def revoke_role(conn, user_farm_role_id: UUID) -> None:
    cur = conn.cursor()
    cur.execute("UPDATE user_farm_role SET revoked_at = now() WHERE user_farm_role_id = %s", (user_farm_role_id,))
    cur.close()


def create_field_with_cycle(rf, farm_id: UUID) -> tuple[dict, dict]:
    """A field of the farm and one crop cycle on it (field_assignment hangs on the cycle, ADR-0108)."""
    field = rf.insert("field", farm_business_id=farm_id)
    cycle = rf.insert("crop_cycle", farm_business_id=farm_id, field_id=field["field_id"])
    return field, cycle


def assign_field(conn, user: dict, crop_cycle_id: str, *, revoked: bool = False) -> None:
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO field_assignment (crop_cycle_id, user_id, revoked_at, revoke_reason)
           VALUES (%s, %s, CASE WHEN %s THEN now() END, CASE WHEN %s THEN 'test' END)""",
        (crop_cycle_id, user["app_user_id"], revoked, revoked),
    )
    cur.close()
