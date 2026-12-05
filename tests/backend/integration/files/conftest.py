"""Fixtures for the WO-007 file/worker integration tests.

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never read or written.
Uploaded files live in a pytest tmp directory (never under the repository). Images are generated in code.
"""
from __future__ import annotations

import os
import secrets
from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def jwt_key() -> str:
    return secrets.token_urlsafe(48)


@pytest.fixture(scope="session")
def files_schema(schema_factory) -> str:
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
def settings(files_schema, jwt_key):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(database_url=os.environ["DATABASE_URL"], dev_schema=files_schema, jwt_secret_key=jwt_key)


@pytest.fixture(scope="session")
def engine(settings):
    from app.core.db import build_engine

    eng = build_engine(settings)
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def admin_engine(files_schema):
    """Engine on TEST_DB_ADMIN_URL bound to the temporary schema (worker tests need DDL-free DML + advisory locks)."""
    from app.db.conn import guard_schema, load_env
    from sqlalchemy import create_engine

    load_env()
    eng = create_engine(
        os.environ["TEST_DB_ADMIN_URL"],
        connect_args={"options": f"-c search_path={guard_schema(files_schema)},public"},
    )
    yield eng
    eng.dispose()


@pytest.fixture()
def storage(tmp_path):
    from app.integrations.storage import LocalStorage

    return LocalStorage(tmp_path / "uploads")


@pytest.fixture(autouse=True)
def _clean_checkers():
    from app.core import files

    files.clear_file_owner_checks()
    yield
    files.clear_file_owner_checks()


@pytest.fixture()
def app(settings, engine, storage):
    from app.main import create_app

    application = create_app(settings=settings, engine=engine)
    application.state.file_storage = storage
    return application


@pytest.fixture()
def client(app) -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture()
def admin(files_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(files_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def rf(admin, files_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, files_schema)


@pytest.fixture()
def make_user(admin):
    from factories.users import create_user

    def _make(**kw):
        return create_user(admin, **kw)

    return _make


@pytest.fixture()
def farm(rf):
    from factories.memberships import create_farm

    return create_farm(rf)["farm_business_id"]


@pytest.fixture()
def farm_b(rf):
    from factories.memberships import create_farm

    return create_farm(rf)["farm_business_id"]


@pytest.fixture()
def member(admin, make_user):
    from factories.memberships import add_membership

    def _m(role: str, farm_id: UUID, **kw):
        u = make_user(role=role)
        u["user_farm_role_id"] = add_membership(admin, u, farm_id, role, **kw)
        return u

    return _m


from files_helpers import jpeg_bytes


@pytest.fixture()
def photo(rf, storage):
    """photo(table, farm_id, cancelled=False, write_file=True) -> (row, bytes). Parent rows belong to *farm_id*."""

    def _p(table: str, farm_id: UUID, *, cancelled: bool = False, write_file: bool = True, file_url: str | None = None):
        data = jpeg_bytes()
        key = file_url or f"2026/11/{secrets.token_hex(8)}.jpg"
        if write_file and file_url is None:
            storage.write(key, data)
        extra: dict = {"file_url": key}
        if cancelled:
            extra.update(cancelled_at=datetime(2026, 11, 19, tzinfo=UTC), cancel_reason="wrong photo")
        field = rf.insert("field", farm_business_id=farm_id)
        cycle = rf.insert("crop_cycle", farm_business_id=farm_id, field_id=field["field_id"])
        if table == "work_log_photo":
            wl = rf.insert("work_log", crop_cycle_id=cycle["crop_cycle_id"])
            row = rf.insert("work_log_photo", work_log_id=wl["work_log_id"], **extra)
        elif table == "observation_photo":
            go = rf.insert("growth_observation", crop_cycle_id=cycle["crop_cycle_id"])
            row = rf.insert("observation_photo", growth_observation_id=go["observation_id"], **extra)
        elif table == "evidence_photo":
            dl = rf.insert("disaster_log", crop_cycle_id=cycle["crop_cycle_id"])
            row = rf.insert("evidence_photo", disaster_log_id=dl["disaster_log_id"], **extra)
        else:  # pragma: no cover
            raise AssertionError(table)
        return row, data

    return _p


@pytest.fixture()
def register_farm_checkers():
    """Temporary owner checks standing in for the domain WOs: member of the parent record's farm with *_VIEW."""
    from app.core import files
    from app.core.permissions import authorize
    from sqlalchemy import text

    def farm_of(conn, sql: str, pid) -> UUID:
        return UUID(str(conn.execute(text(sql), {"i": pid}).scalar_one()))

    def wl(conn, user_id, row) -> bool:
        farm = farm_of(
            conn,
            "SELECT cc.farm_business_id FROM work_log w JOIN crop_cycle cc ON cc.crop_cycle_id = w.crop_cycle_id "
            "WHERE w.work_log_id = :i",
            row["work_log_id"],
        )
        authorize(conn, user_id, "WORK_LOG_VIEW", farm)
        return True

    def obs(conn, user_id, row) -> bool:
        farm = farm_of(
            conn,
            "SELECT cc.farm_business_id FROM growth_observation g JOIN crop_cycle cc ON cc.crop_cycle_id = g.crop_cycle_id "
            "WHERE g.observation_id = :i",
            row["growth_observation_id"],
        )
        authorize(conn, user_id, "GROWTH_VIEW", farm)
        return True

    def ev(conn, user_id, row) -> bool:
        farm = farm_of(
            conn,
            "SELECT cc.farm_business_id FROM disaster_log d JOIN crop_cycle cc ON cc.crop_cycle_id = d.crop_cycle_id "
            "WHERE d.disaster_log_id = :i",
            row["disaster_log_id"],
        )
        authorize(conn, user_id, "DISASTER_VIEW", farm)
        return True

    files.register_file_owner_check("work_log_photo", wl)
    files.register_file_owner_check("observation_photo", obs)
    files.register_file_owner_check("evidence_photo", ev)
