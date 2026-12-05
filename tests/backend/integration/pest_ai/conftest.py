"""Fixtures of the AI pest-advice integration tests (WO-403; FR-PEST-02, FR-PEST-03).

Real PostgreSQL in a throwaway schema ``test_<hex>`` (PD-21); farm_db ``public`` is never touched. The LLM is always a
``StubLlmClient`` placed on ``app.state.llm_client``; an autouse guard turns every socket connect into a failure, so a
test can never reach a network (the guard is proven in test_llm_unit).
"""
from __future__ import annotations

import os
import secrets
import socket

import pytest
from fastapi.testclient import TestClient
from pest_ai_tcmark import CLEAN_REPLY, LOGS, ROLES, login


class NetworkAttempt(AssertionError):
    pass


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Any outbound connect in a test is a failure (the DB driver is libpq and does not use Python sockets)."""
    attempts: list[object] = []
    real_connect = socket.socket.connect
    real_create = socket.create_connection

    def _loopback(address) -> bool:
        # Windows builds socketpair() (used by the event loop of the test client) from a loopback connect
        return isinstance(address, tuple) and address and address[0] in ("127.0.0.1", "::1", "localhost")

    def refuse(self, address, *a, **k):
        if _loopback(address):
            return real_connect(self, address, *a, **k)
        attempts.append(address)
        raise NetworkAttempt(f"network call attempted: {address!r}")

    def refuse_create(address, *a, **k):
        if _loopback(address):
            return real_create(address, *a, **k)
        attempts.append(address)
        raise NetworkAttempt(f"network call attempted: {address!r}")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse_create)
    yield attempts
    assert not attempts, f"network attempts: {attempts}"


@pytest.fixture(scope="session")
def ai_schema(schema_factory) -> str:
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
def settings(ai_schema):
    from app.core.config import Settings
    from app.db.conn import load_env

    load_env()
    return Settings(
        database_url=os.environ["DATABASE_URL"], dev_schema=ai_schema, jwt_secret_key=secrets.token_urlsafe(48)
    )


@pytest.fixture(scope="session")
def engine(settings):
    from app.core.db import build_engine

    eng = build_engine(settings)
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def storage(tmp_path_factory):
    from app.integrations.storage import LocalStorage

    return LocalStorage(tmp_path_factory.mktemp("uploads"))


@pytest.fixture(scope="session")
def app(settings, engine, storage):
    from app.main import create_app

    application = create_app(settings=settings, engine=engine)
    application.state.file_storage = storage
    return application


@pytest.fixture(scope="session")
def client(app) -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="session")
def admin(ai_schema):
    from app.db.conn import admin_connect

    conn = admin_connect(ai_schema)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rf(admin, ai_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin, ai_schema)


@pytest.fixture(scope="session")
def rows(admin):
    import psycopg2.extras

    def _q(sql: str, params: tuple = ()) -> list[dict]:
        cur = admin.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        out = [dict(r) for r in cur.fetchall()] if cur.description else []
        cur.close()
        return out

    return _q


@pytest.fixture(scope="session")
def world(client, admin, rf):
    from factories.memberships import add_membership
    from factories.users import create_user

    owner = create_user(admin, role="FARM_OWNER")
    farm = rf.insert("farm_business", representative_user_id=owner["user_id"])
    fid = farm["farm_business_id"]
    add_membership(admin, owner, fid, "FARM_OWNER")
    users = {"FARM_OWNER": owner}
    for r in ROLES:
        if r != "FARM_OWNER":
            u = create_user(admin, role=r)
            add_membership(admin, u, fid, r)
            users[r] = u
    fm2 = create_user(admin, role="FARM_MANAGER")  # a second reviewer
    add_membership(admin, fm2, fid, "FARM_MANAGER")
    fw2 = create_user(admin, role="FIELD_WORKER")  # a worker who is not assigned anywhere
    add_membership(admin, fw2, fid, "FIELD_WORKER")
    owner_b = create_user(admin, role="FARM_OWNER")
    farm_b = rf.insert("farm_business", representative_user_id=owner_b["user_id"])
    add_membership(admin, owner_b, farm_b["farm_business_id"], "FARM_OWNER")
    sa_global = create_user(admin, role="SYS_ADMIN")  # platform administrator without any farm
    return {
        "farm": farm, "fid": fid, "fid_b": farm_b["farm_business_id"], "users": users, "fm2": fm2, "sa": sa_global,
        "h": {r: login(client, u) for r, u in users.items()}, "h_fm2": login(client, fm2),
        "h_fw2": login(client, fw2), "h_b": login(client, owner_b), "h_sa": login(client, sa_global),
    }


@pytest.fixture(scope="session")
def mk_cycle(rf, world):
    def _c(farm: str = "A", status: str = "IN_PROGRESS") -> dict:
        fid = world["fid"] if farm == "A" else world["fid_b"]
        field = rf.insert("field", farm_business_id=fid)
        row = rf.insert("crop_cycle", farm_business_id=fid, field_id=field["field_id"], status=status)
        row["field"] = field
        return row

    return _c


@pytest.fixture(scope="session")
def assign(admin):
    from factories.memberships import assign_field

    return lambda cycle, user: assign_field(admin, user, cycle["crop_cycle_id"])


@pytest.fixture(scope="session")
def code(rows):
    def _c(detail_code: str) -> str:
        r = rows(
            """SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                WHERE c.category_group = 'PEST_TYPE' AND d.detail_code = %s""", (detail_code,))
        return str(r[0]["detail_id"])

    return _c


@pytest.fixture(autouse=True)
def _clean_state(rows, world):
    """No leftover close period, attempt trail or notification of an earlier test (limits count the trail)."""

    def wipe() -> None:
        rows("DELETE FROM close_period WHERE farm_business_id = %s", (world["fid"],))
        rows("DELETE FROM audit_log WHERE action_type LIKE 'AI\\_ADVICE\\_%%'")
        rows("DELETE FROM notification_log WHERE notification_type = 'AI_BUDGET_REACHED'")
        rows("UPDATE ai_response_log SET referenced_entities = referenced_entities - 'cost_usd'")

    wipe()
    yield
    wipe()


@pytest.fixture()
def llm(app):
    """The stub LLM every test uses: ``llm.requests`` are the bodies it received (a copy)."""
    from app.integrations.llm import StubLlmClient

    stub = StubLlmClient([CLEAN_REPLY])
    app.state.llm_client = stub
    yield stub
    app.state.llm_client = None


@pytest.fixture()
def no_llm_config(app, monkeypatch):
    """No client injected and no OPENROUTER_* variable: the application builds its own (stub mode)."""
    for name in ("OPENROUTER_API_KEY", "AI_ADVICE_MODEL", "AI_ADVICE_FALLBACK_MODEL", "AI_ADVICE_MONTHLY_BUDGET_USD"):
        monkeypatch.delenv(name, raising=False)
    app.state.llm_client = None
    yield
    app.state.llm_client = None


@pytest.fixture(scope="session")
def mk_log(client, world, code):
    """mk_log(cycle, role='FARM_OWNER', **over) -> the created pest log (JSON) via the pest API."""

    def _m(cycle: dict, role: str = "FARM_OWNER", **over) -> dict:
        body = {"crop_cycle_id": cycle["crop_cycle_id"], "pest_detail_id": code("BLAST"), "occurred_date": "2027-05-10",
                "severity_level": "MEDIUM", "damaged_area_m2": 500, "action_taken": "약제 살포 홍길동 010-1234-5678"}
        body.update(over)
        r = client.post(LOGS, json=body, headers=world["h"][role])
        assert r.status_code == 201, r.text
        return r.json()

    return _m


@pytest.fixture(scope="session")
def ask(client, world):
    """ask(log_id, role='FARM_OWNER', headers=None) -> response of POST /pest-logs/{id}/ai-advice."""

    def _a(log_id, role: str = "FARM_OWNER", headers: dict | None = None):
        return client.post(f"{LOGS}/{log_id}/ai-advice", headers=headers if headers is not None else world["h"][role])

    return _a


@pytest.fixture()
def advice(llm, mk_cycle, mk_log, ask):
    """advice(role='FARM_OWNER', reply=None, **log_over) -> (advice JSON, pest log JSON, cycle): one advice."""

    def _a(role: str = "FARM_OWNER", reply: str | None = None, **log_over):
        if reply is not None:
            llm.set_replies([reply])
        cycle = mk_cycle()
        log = mk_log(cycle, role="FARM_OWNER", **log_over)
        r = ask(log["pest_log_id"], role=role)
        assert r.status_code == 201, r.text
        return r.json(), log, cycle

    return _a


@pytest.fixture(scope="session")
def review(client, world):
    """review(response_id, body, role='FARM_MANAGER', headers=None) -> response of PATCH /ai-responses/{id}/review."""

    def _r(response_id, body: dict, role: str = "FARM_MANAGER", headers: dict | None = None):
        return client.patch(f"/api/v1/ai-responses/{response_id}/review", json=body,
                            headers=headers if headers is not None else world["h"][role])

    return _r


@pytest.fixture(scope="session")
def get_ai(client, world):
    def _g(response_id, role: str = "FARM_OWNER", headers: dict | None = None, path: str = ""):
        return client.get(f"/api/v1/ai-responses/{response_id}{path}",
                          headers=headers if headers is not None else world["h"][role])

    return _g
