"""Fixtures for the invitation integration tests (WO-106; FR-AUTH-11, FR-AUTH-24).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. Time is a fake
clock injected through ``app.state.auth_clock`` (the 6-day boundary of ADR-0072 is tested with it).
"""
from __future__ import annotations

import os
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

START = datetime(2026, 11, 19, 9, 0, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self, start: datetime = START) -> None:
        self._now = start

    def now(self) -> datetime:
        return self._now

    def advance(self, **kw: float) -> None:
        self._now += timedelta(**kw)


@pytest.fixture(scope="session")
def inv_schema(schema_factory) -> str:
    from app.db.conn import admin_connect
    from app.db.devschema import grant_app_user

    name = schema_factory()
    conn = admin_connect(name)
    try:
        grant_app_user(conn, name)
        conn.commit()
    finally:
        conn.close()
    return name


@pytest.fixture(scope="session")
def settings(inv_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=inv_schema, jwt_secret_key=secrets.token_urlsafe(48)
    )


@pytest.fixture(scope="session")
def engine(settings):
    from app.core.db import build_engine

    eng = build_engine(settings)
    yield eng
    eng.dispose()


@pytest.fixture()
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture()
def client(settings, engine, clock) -> TestClient:
    from app.main import create_app

    application = create_app(settings=settings, engine=engine)
    application.state.auth_clock = clock
    return TestClient(application, raise_server_exceptions=False)


@pytest.fixture()
def admin(inv_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(inv_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def rf(admin, inv_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, inv_schema)


@pytest.fixture()
def make_user(admin):
    from factories.users import create_user

    return lambda **kw: create_user(admin, **kw)


@pytest.fixture()
def rows(admin):
    import psycopg2.extras

    def _q(sql: str, params: tuple = ()) -> list[dict]:
        cur = admin.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        out = [dict(r) for r in cur.fetchall()] if cur.description else []
        cur.close()
        return out

    return _q


@pytest.fixture()
def make_farm(admin, rf):
    from factories.memberships import add_membership

    def _f(owner: dict, **over):
        farm = rf.insert("farm_business", representative_user_id=owner["user_id"], **over)
        add_membership(admin, owner, farm["farm_business_id"], "FARM_OWNER")
        return farm

    return _f


@pytest.fixture()
def member(admin, make_user):
    """member(role, farm_id): a user holding ``role`` in the farm (primary role = role)."""
    from factories.memberships import add_membership

    def _m(role: str, farm_id, **kw):
        u = make_user(role=role)
        u["user_farm_role_id"] = add_membership(admin, u, farm_id, role, **kw)
        return u

    return _m


@pytest.fixture()
def owner(make_user):
    return make_user(role="FARM_OWNER")


@pytest.fixture()
def farm(make_farm, owner):
    return make_farm(owner)


@pytest.fixture()
def owner_b(make_user):
    return make_user(role="FARM_OWNER")


@pytest.fixture()
def farm_b(make_farm, owner_b):
    return make_farm(owner_b)


@pytest.fixture()
def invitee(admin, make_user):
    """invitee(verified=True): a signed-up user without any farm; the phone number is (or is not) verified."""

    def _i(*, verified: bool = True) -> dict:
        u = make_user(role="FIELD_WORKER")
        cur = admin.cursor()
        cur.execute(
            "UPDATE app_user SET phone_verified_at = CASE WHEN %s THEN now() END WHERE app_user_id = %s",
            (verified, u["app_user_id"]),
        )
        cur.close()
        return u

    return _i


@pytest.fixture()
def send(client):
    """send(headers, farm_id, user_or_phone, role): POST an invitation, return the response."""

    def _s(h, farm_id, to, role: str = "FIELD_WORKER"):
        phone = to["phone_number"] if isinstance(to, dict) else to
        return client.post(
            f"/api/v1/farm-businesses/{farm_id}/invitations",
            json={"invited_phone_number": phone, "invited_role_code": role},
            headers=h,
        )

    return _s


@pytest.fixture()
def pending(send, owner, farm, invitee, client):
    """pending(): (invitation_id, invitee) for a fresh PENDING invitation sent by the owner."""
    from inv_tcmark import login

    def _p(role: str = "FIELD_WORKER"):
        who = invitee()
        r = send(login(client, owner), farm["farm_business_id"], who, role)
        assert r.status_code == 201, r.text
        return r.json()["invitation_id"], who

    return _p


def new_uuid() -> str:
    return str(uuid.uuid4())
