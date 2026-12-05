"""User factory for auth tests (WO-003).

Creates ``app_user`` rows (login identifier = ``user_id`` TEXT, ADR-0090; primary key ``app_user_id``) with a real
Argon2id hash so the login path is exercised end to end. Used only against a temporary ``test_<hex>`` schema.
Plaintext passwords exist only inside tests; none is a real credential.
"""
from __future__ import annotations

import itertools
import uuid
from datetime import datetime

import psycopg2.extras

_seq = itertools.count(1)

DEFAULT_PASSWORD = "Test-Passw0rd-1"


def new_login_id() -> str:
    """A fresh valid ``user_id`` (^[a-z0-9]{4,20}$), unique per call."""
    return "u" + uuid.uuid4().hex[:12]


def create_user(
    conn,
    *,
    user_id: str | None = None,
    password: str = DEFAULT_PASSWORD,
    role: str = "FARM_OWNER",
    is_active: bool = True,
    failed_login_count: int = 0,
    locked_until: datetime | None = None,
) -> dict:
    """Insert one user and return the row (dict). The caller commits."""
    from app.modules.auth.security import hash_password

    n = next(_seq)
    login = user_id or new_login_id()
    phone = f"010{uuid.uuid4().int % 10**8:08d}"
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute(
        """INSERT INTO app_user (user_id, username, phone_number, password_hash, primary_role_code, is_active,
                                 failed_login_count, locked_until)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
        (login, f"테스트사용자{n}", phone, hash_password(password), role, is_active, failed_login_count, locked_until),
    )
    row = dict(cur.fetchone())
    cur.close()
    row["plain_password"] = password
    return row
