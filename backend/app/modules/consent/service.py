"""Consent and data-use policy logic (WO-108; FR-CONSENT-01..04, ADR-0074/0154, BMD-0019/0021).

Never commits (the router does). ``consent_log`` is append-only: this module only INSERTs into it. The current state
of a consent type is its LAST row granted_at set -> GRANTED, revoked_at set ->
REVOKED, no row -> NONE. Only ``scope_type = 'FARM'`` rows count (ADR-0154: FIELD/DEVICE scopes are not used yet).
The actor and reason of a revoke row are kept in ``audit_log`` (``consent_log`` has no revoked_by/reason column).
"""
from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit
from app.core.errors import INVALID_STATE_TRANSITION, AppError
from app.modules.consent.schemas import CONSENT_TYPES

DEFAULT_SCOPE = "FARM_ONLY"
_LAST = "COALESCE(c.granted_at, c.revoked_at) DESC, c.consent_id DESC"


# ---- policy (FR-CONSENT-01) ---------------------------------------------------------------------------------

def _policy_row(conn: Connection, farm_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any] | None:
    row = conn.execute(
        text(
            """SELECT p.policy_id, p.data_use_scope, p.updated_at, u.user_id AS updated_by
               FROM farm_data_policy p LEFT JOIN app_user u ON u.app_user_id = p.updated_by
               WHERE p.farm_business_id = :f ORDER BY p.updated_at DESC, p.policy_id LIMIT 1"""
            + (" FOR UPDATE OF p" if lock else "")
        ),
        {"f": farm_id},
    ).mappings().first()
    return dict(row) if row else None


def _policy_body(row: dict[str, Any] | None) -> dict[str, Any]:
    if row is None:  # no row: the default is answered, nothing is created by a read
        return {"data_use_scope": DEFAULT_SCOPE, "updated_at": None, "updated_by": None}
    return {"data_use_scope": row["data_use_scope"], "updated_at": row["updated_at"], "updated_by": row["updated_by"]}


def get_policy(conn: Connection, farm_id: uuid.UUID) -> dict[str, Any]:
    return _policy_body(_policy_row(conn, farm_id))


def _lock_farm(conn: Connection, farm_id: uuid.UUID) -> None:
    """Serialise the changes of one farm (the state check and the write must not interleave)."""
    conn.execute(text("SELECT 1 FROM farm_business WHERE farm_business_id = :f FOR UPDATE"), {"f": farm_id})


def change_policy(conn: Connection, farm_id: uuid.UUID, actor: uuid.UUID, role: str, scope: str, reason: str
                  ) -> dict[str, Any]:
    """One row per farm: the first change inserts it, later changes update it."""
    _lock_farm(conn, farm_id)
    row = _policy_row(conn, farm_id, lock=True)
    before = {"data_use_scope": row["data_use_scope"] if row else DEFAULT_SCOPE}
    if row is None:
        policy_id = conn.execute(
            text("""INSERT INTO farm_data_policy (farm_business_id, data_use_scope, updated_by)
                    VALUES (:f, :s, :u) RETURNING policy_id"""),
            {"f": farm_id, "s": scope, "u": actor},
        ).scalar_one()
    else:
        policy_id = row["policy_id"]
        conn.execute(
            text("""UPDATE farm_data_policy SET data_use_scope = :s, updated_by = :u, updated_at = now()
                    WHERE policy_id = :p"""),
            {"s": scope, "u": actor, "p": policy_id},
        )
    after = _policy_row(conn, farm_id)
    audit.record(conn, "farm_data_policy", policy_id, "UPDATE", before, {"data_use_scope": scope}, reason, actor, role)
    return _policy_body(after)


# ---- consents (FR-CONSENT-02/03/04) -------------------------------------------------------------------------

def _item(row: dict[str, Any]) -> dict[str, Any]:
    granted = row["granted_at"] is not None
    return {
        "consent_id": row["consent_id"],
        "consent_type": row["consent_type"],
        "action": "GRANT" if granted else "REVOKE",
        "granted_at": row["granted_at"],
        "revoked_at": row["revoked_at"],
        "processed_at": row["granted_at"] if granted else row["revoked_at"],
        "processed_by": row["processed_by"],
        "reason": row["reason"],
        "terms_version": row["terms_version"],
        "data_category": row["data_category"],
        "scope_type": row["scope_type"],
        "scope_ref_id": row["scope_ref_id"],
    }


_ITEM_SQL = """
SELECT c.consent_id, c.consent_type, c.granted_at, c.revoked_at, c.terms_version, c.data_category, c.scope_type,
       c.scope_ref_id, u.user_id AS processed_by, a.reason
FROM consent_log c
LEFT JOIN audit_log a ON a.entity_type = 'consent_log' AND a.entity_id = c.consent_id
LEFT JOIN app_user u ON u.app_user_id = a.performed_by
"""


def _items(conn: Connection, farm_id: uuid.UUID, consent_id: uuid.UUID | None = None) -> list[dict[str, Any]]:
    sql = _ITEM_SQL + " WHERE c.farm_business_id = :f"
    params: dict[str, Any] = {"f": farm_id}
    if consent_id is not None:
        sql += " AND c.consent_id = :c"
        params["c"] = consent_id
    rows = conn.execute(text(sql + " ORDER BY COALESCE(c.granted_at, c.revoked_at), c.consent_id"), params).mappings()
    return [_item(dict(r)) for r in rows]


def _last_rows(conn: Connection, farm_id: uuid.UUID) -> dict[str, dict[str, Any]]:
    """Last FARM-scope row per consent type."""
    rows = conn.execute(
        text(
            f"""SELECT DISTINCT ON (c.consent_type) c.consent_id, c.consent_type, c.granted_at, c.revoked_at
                FROM consent_log c WHERE c.farm_business_id = :f AND c.scope_type = 'FARM'
                ORDER BY c.consent_type, {_LAST}"""
        ),
        {"f": farm_id},
    ).mappings()
    return {r["consent_type"]: dict(r) for r in rows}


def _status(last: dict[str, Any] | None) -> str:
    if last is None:
        return "NONE"
    return "GRANTED" if last["granted_at"] is not None else "REVOKED"


def list_consents(conn: Connection, farm_id: uuid.UUID) -> dict[str, Any]:
    last = _last_rows(conn, farm_id)
    return {
        "items": _items(conn, farm_id),
        "current": [
            {"consent_type": t, "status": _status(last.get(t)),
             "consent_id": last[t]["consent_id"] if t in last else None}
            for t in CONSENT_TYPES
        ],
    }


def _state_conflict(consent_type: str, status: str, want: str) -> AppError:
    return AppError(INVALID_STATE_TRANSITION, f"{consent_type} is {status}; cannot {want}")


def grant(conn: Connection, farm_id: uuid.UUID, actor: uuid.UUID, role: str, consent_type: str, reason: str | None
          ) -> dict[str, Any]:
    _lock_farm(conn, farm_id)
    status = _status(_last_rows(conn, farm_id).get(consent_type))
    if status == "GRANTED":
        raise _state_conflict(consent_type, status, "grant")
    new_id = conn.execute(
        text("""INSERT INTO consent_log (farm_business_id, consent_type, granted_at, granted_by)
                VALUES (:f, :t, now(), :u) RETURNING consent_id"""),
        {"f": farm_id, "t": consent_type, "u": actor},
    ).scalar_one()
    audit.record(conn, "consent_log", new_id, "GRANT", {"status": status},
                 {"status": "GRANTED", "consent_type": consent_type, "consent_id": new_id}, reason, actor, role)
    return _items(conn, farm_id, new_id)[0]


def revoke(conn: Connection, farm_id: uuid.UUID, actor: uuid.UUID, role: str, consent_type: str, reason: str | None
           ) -> dict[str, Any]:
    _lock_farm(conn, farm_id)
    last = _last_rows(conn, farm_id).get(consent_type)
    status = _status(last)
    if status != "GRANTED" or last is None:
        raise _state_conflict(consent_type, status, "revoke")
    new_id = conn.execute(
        text("""INSERT INTO consent_log (farm_business_id, consent_type, revoked_at)
                VALUES (:f, :t, now()) RETURNING consent_id"""),
        {"f": farm_id, "t": consent_type},
    ).scalar_one()
    audit.record(conn, "consent_log", new_id, "REVOKE",
                 {"status": "GRANTED", "consent_type": consent_type, "consent_id": last["consent_id"]},
                 {"status": "REVOKED", "consent_type": consent_type, "consent_id": new_id}, reason, actor, role)
    return _items(conn, farm_id, new_id)[0]


# ---- eligibility (FR-CONSENT-04; the training pipeline itself is POST-MVP) -------------------------------------------

def ai_training_eligible_farms(conn: Connection, farm_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
    """Farms whose last AI_TRAINING record is a grant. Never-consented and revoked farms are excluded from a training
    dataset (FR-CONSENT-04). Decided from the consent records only."""
    ids = list(farm_ids)
    if not ids:
        return set()
    rows = conn.execute(
        text(
            f"""SELECT DISTINCT ON (c.farm_business_id) c.farm_business_id, c.granted_at
                FROM consent_log c
                WHERE c.farm_business_id = ANY(CAST(:ids AS uuid[])) AND c.consent_type = 'AI_TRAINING'
                  AND c.scope_type = 'FARM'
                ORDER BY c.farm_business_id, {_LAST}"""
        ),
        {"ids": [str(i) for i in ids]},
    ).mappings()
    return {uuid.UUID(str(r["farm_business_id"])) for r in rows if r["granted_at"] is not None}


def is_ai_training_allowed(conn: Connection, farm_id: uuid.UUID) -> bool:
    return farm_id in ai_training_eligible_farms(conn, [farm_id])
