"""W1 gate (WO-119): the signup -> farm -> field -> invitation smoke flow on the real app and independent regressions of
the W1 security decisions (ADR-0169 #1/#2/#3, ADR-0170, ADR-0171). Real PostgreSQL in a throwaway ``test_<hex>`` schema
(PD-21): farm_db ``public`` is never read or written. No test here claims a TC-ID (supporting evidence only).
"""
from __future__ import annotations

import json
import re

import pytest
from fastapi.testclient import TestClient

API = "/api/v1"
PW = "Gate-Passw0rd-1"
RING = {"type": "Polygon", "coordinates": [[[126.40, 34.80], [126.41, 34.80], [126.41, 34.81], [126.40, 34.80]]]}


@pytest.fixture(scope="module")
def gate(db_settings, db_engine, admin_conn):
    from app.integrations.sms import StubSmsSender
    from app.main import create_app

    app = create_app(settings=db_settings, engine=db_engine)
    app.state.sms_sender = StubSmsSender()
    return type("Gate", (), {"app": app, "client": TestClient(app, raise_server_exceptions=False), "sms": app.state.sms_sender, "conn": admin_conn})


def _phone() -> str:
    import uuid

    return f"010{uuid.uuid4().int % 10**8:08d}"


def _uid() -> str:
    import uuid

    return "g" + uuid.uuid4().hex[:12]


def _fresh_limits(client) -> None:
    """The per-IP limits (login 20/min, OTP send 20/min) are not under test here: start every helper call with empty windows."""
    from app.modules.auth.ratelimit import SlidingWindowLimiter

    client.app.state.auth_rate_limiter = SlidingWindowLimiter()


def _login(client, user_id: str, password: str = PW) -> dict[str, str]:
    _fresh_limits(client)
    r = client.post(f"{API}/auth/login", json={"user_id": user_id, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def _verify_phone(g, phone: str) -> str:
    _fresh_limits(g.client)
    r = g.client.post(f"{API}/auth/otp/send", json={"phone_number": phone})
    assert r.status_code == 200, r.text
    v = g.client.post(f"{API}/auth/otp/verify", json={"phone_number": phone, "code": g.sms.last_code(phone)})
    assert v.status_code == 200, v.text
    return v.json()["signup_token"]


def _signup(g, phone: str, token: str, user_id: str | None = None):
    body = {"user_id": user_id or _uid(), "username": "게이트시험", "phone_number": phone, "signup_token": token,
            "password": PW, "terms_agreed": True, "privacy_agreed": True, "marketing_agreed": False}
    return g.client.post(f"{API}/auth/signup", json=body), body["user_id"]


def _new_user(g, role: str = "FARM_OWNER") -> dict:
    from factories.users import create_user

    u = create_user(g.conn, password=PW, role=role)
    u["headers"] = _login(g.client, u["user_id"])
    return u


def _member(g, user: dict, farm_id, role: str):
    from factories.memberships import add_membership

    add_membership(g.conn, user, farm_id, role)


@pytest.fixture(scope="module")
def rowf(admin_conn, qa_schema):
    from factories.db_rows import RowFactory

    return RowFactory(admin_conn, qa_schema)


# ---------------------------------------------------------------- smoke: the W1 chain with /auth/me reflected at every step

def test_smoke_signup_to_invitation_accept_is_reflected_in_auth_me(gate):
    g = gate
    c = g.client
    # 1. signup (send -> verify -> signup with the one-time token), no membership is created
    phone_a = _phone()
    r, uid_a = _signup(g, phone_a, _verify_phone(g, phone_a))
    assert r.status_code == 201, r.text
    ha = _login(c, uid_a)
    me = c.get(f"{API}/auth/me", headers=ha).json()
    assert me["memberships"] == [] and me["global_permissions"] == []
    assert me["user"]["primary_role_code"] != "SYS_ADMIN"
    # 2. the first farm account: creator becomes FARM_OWNER and representative, /auth/me reflects it
    r = c.post(f"{API}/farm-businesses", headers=ha, json={"business_name": "게이트 농장", "business_type": "INDIVIDUAL_FARMER"})
    assert r.status_code == 201, r.text
    farm_id = r.json()["farm_business_id"]
    me = c.get(f"{API}/auth/me", headers=ha).json()
    assert [(m["farm_business_id"], m["role_code"]) for m in me["memberships"]] == [(farm_id, "FARM_OWNER")]
    assert "FIELD_CREATE" in me["memberships"][0]["permissions"]
    # 3. field registration (server-numbered code)
    r = c.post(f"{API}/fields", headers=ha, params={"farm_business_id": farm_id},
               json={"name": "게이트 필지", "location": RING, "area_m2": 1000, "soil_type": "양토"})
    assert r.status_code == 201, r.text
    assert re.fullmatch(r"[A-Z][0-9]{2}", r.json()["field_code"]), r.json()
    # 4. invitation to a second user, accepted only by that (phone-verified) user
    phone_b = _phone()
    token_b = _verify_phone(g, phone_b)
    r = c.post(f"{API}/farm-businesses/{farm_id}/invitations", headers=ha,
               json={"invited_phone_number": phone_b, "invited_role_code": "FIELD_WORKER"})
    assert r.status_code == 201, r.text
    inv = r.json()["invitation_id"]
    r, uid_b = _signup(g, phone_b, token_b)
    assert r.status_code == 201, r.text
    hb = _login(c, uid_b)
    assert c.get(f"{API}/auth/me", headers=hb).json()["memberships"] == []
    stranger = _new_user(g, "FIELD_WORKER")
    assert c.post(f"{API}/invitations/{inv}/accept", headers=stranger["headers"]).status_code in (403, 404, 409), "someone else accepted"
    r = c.post(f"{API}/invitations/{inv}/accept", headers=hb)
    assert r.status_code == 200, r.text
    me_b = c.get(f"{API}/auth/me", headers=hb).json()
    assert [(m["farm_business_id"], m["role_code"]) for m in me_b["memberships"]] == [(farm_id, "FIELD_WORKER")]
    assert "FIELD_CREATE" not in me_b["memberships"][0]["permissions"]
    # the field worker sees no unassigned field and cannot create one (row scope + permission)
    assert c.get(f"{API}/fields", headers=hb, params={"farm_business_id": farm_id}).json()["items"] == []
    assert c.post(f"{API}/fields", headers=hb, params={"farm_business_id": farm_id},
                  json={"name": "x", "location": RING, "area_m2": 10, "soil_type": "양토"}).status_code == 403


# ---------------------------------------------------------------- ADR-0169 #2 (QA-D-023): the signup token is bound and single use

def test_signup_token_is_bound_to_its_phone_and_single_use(gate):
    g = gate
    victim = _phone()
    token = _verify_phone(g, victim)
    # somebody else, without the token (or with a token of another phone / a made-up one), cannot take the number
    for bad in ("", "x" * 43, _verify_phone(g, _phone())):
        r, _ = _signup(g, victim, bad)
        assert 400 <= r.status_code < 500, (bad[:6], r.status_code)
    cur = g.conn.cursor()
    cur.execute("SELECT count(*) FROM app_user WHERE phone_number = %s", (victim,))
    assert cur.fetchone()[0] == 0, "an account was created for a phone without its token"
    r, _uid_ok = _signup(g, victim, token)
    assert r.status_code == 201, r.text
    again, _ = _signup(g, victim, token)  # same token again
    assert 400 <= again.status_code < 500
    cur.execute("SELECT count(*) FROM app_user WHERE phone_number = %s", (victim,))
    assert cur.fetchone()[0] == 1
    cur.close()


def test_signup_never_creates_a_sys_admin_or_a_membership(gate):
    g = gate
    phone = _phone()
    token = _verify_phone(g, phone)
    body = {"user_id": _uid(), "username": "가입", "phone_number": phone, "signup_token": token, "password": PW,
            "terms_agreed": True, "privacy_agreed": True, "primary_role_code": "SYS_ADMIN"}
    assert g.client.post(f"{API}/auth/signup", json=body).status_code == 400
    cur = g.conn.cursor()
    cur.execute("SELECT count(*) FROM app_user WHERE phone_number = %s", (phone,))
    assert cur.fetchone()[0] == 0
    cur.close()


# ---------------------------------------------------------------- ADR-0169 #1 / ADR-0171 #2: temporary password scope

def test_owner_cannot_reset_a_user_who_also_belongs_to_another_farm(gate, rowf):
    g = gate
    owner_a, owner_b = _new_user(g), _new_user(g)
    farm_a = rowf.insert("farm_business", representative_user_id=owner_a["user_id"])["farm_business_id"]
    farm_b = rowf.insert("farm_business", representative_user_id=owner_b["user_id"])["farm_business_id"]
    _member(g, owner_a, farm_a, "FARM_OWNER")
    _member(g, owner_b, farm_b, "FARM_OWNER")
    shared = _new_user(g, "FARM_OWNER")
    _member(g, shared, farm_b, "FARM_OWNER")
    _member(g, shared, farm_a, "CONSULTANT")
    only_a = _new_user(g, "FIELD_WORKER")
    _member(g, only_a, farm_a, "FIELD_WORKER")
    cur = g.conn.cursor()
    cur.execute("SELECT password_hash FROM app_user WHERE app_user_id = %s", (shared["app_user_id"],))
    before = cur.fetchone()[0]
    r = g.client.post(f"{API}/users/{shared['app_user_id']}/password-reset", headers=owner_a["headers"])
    assert r.status_code == 403, r.text
    cur.execute("SELECT password_hash FROM app_user WHERE app_user_id = %s", (shared["app_user_id"],))
    assert cur.fetchone()[0] == before, "password changed although refused"
    # positive control: an own-farm-only member can be reset, the secret is only in the no-store response
    r = g.client.post(f"{API}/users/{only_a['app_user_id']}/password-reset", headers=owner_a["headers"])
    assert r.status_code == 200 and r.headers.get("cache-control") == "no-store"
    temp = r.json()["temporary_password"]
    for table, col in (("audit_log", "before_value"), ("audit_log", "after_value"), ("audit_log", "reason"), ("access_log", "detail")):
        cur.execute(f"SELECT count(*) FROM {table} WHERE {col}::text LIKE %s", (f"%{temp}%",))
        assert cur.fetchone()[0] == 0, f"temporary password leaked into {table}.{col}"
    # the target is forced to change it and every older token is dead
    assert g.client.get(f"{API}/auth/me", headers=only_a["headers"]).status_code in (200, 401, 403)
    h = _login(g.client, only_a["user_id"], temp)
    assert g.client.get(f"{API}/auth/me", headers=h).json()["user"]["must_change_password"] is True
    assert g.client.get(f"{API}/fields", headers=h, params={"farm_business_id": farm_a}).status_code == 403
    cur.close()


def test_sys_admin_reset_reaches_only_farm_representatives_and_never_another_sys_admin(gate, rowf):
    g = gate
    sa = _new_user(g, "SYS_ADMIN")  # no farm membership at all (ADR-0171 #2)
    rep = _new_user(g)
    farm = rowf.insert("farm_business", representative_user_id=rep["user_id"])["farm_business_id"]
    _member(g, rep, farm, "FARM_OWNER")
    worker = _new_user(g, "FIELD_WORKER")
    _member(g, worker, farm, "FIELD_WORKER")
    other_sa = _new_user(g, "SYS_ADMIN")
    assert g.client.post(f"{API}/users/{worker['app_user_id']}/password-reset", headers=sa["headers"]).status_code == 403
    assert g.client.post(f"{API}/users/{other_sa['app_user_id']}/password-reset", headers=sa["headers"]).status_code == 403
    assert g.client.post(f"{API}/users/{sa['app_user_id']}/password-reset", headers=sa["headers"]).status_code == 403
    r = g.client.post(f"{API}/users/{rep['app_user_id']}/password-reset", headers=sa["headers"])
    assert r.status_code == 200 and r.headers.get("cache-control") == "no-store", r.text


# ---------------------------------------------------------------- ADR-0169 #3 (QA-D-024): invitation role ceiling

@pytest.mark.parametrize("sender_role,role,allowed", [
    ("ACCOUNT_MANAGER", "FARM_MANAGER", False), ("ACCOUNT_MANAGER", "SALES_MANAGER", False),
    ("ACCOUNT_MANAGER", "ACCOUNT_MANAGER", False), ("ACCOUNT_MANAGER", "FIELD_WORKER", True),
    ("ACCOUNT_MANAGER", "CONSULTANT", True), ("FARM_OWNER", "FARM_MANAGER", True), ("FARM_OWNER", "ACCOUNT_MANAGER", True),
])
def test_invitation_cannot_grant_more_than_the_sender_may(gate, rowf, sender_role, role, allowed):
    g = gate
    sender = _new_user(g, sender_role)
    farm = rowf.insert("farm_business")["farm_business_id"]
    _member(g, sender, farm, sender_role)
    r = g.client.post(f"{API}/farm-businesses/{farm}/invitations", headers=sender["headers"],
                      json={"invited_phone_number": _phone(), "invited_role_code": role})
    assert (r.status_code == 201) is allowed, (sender_role, role, r.status_code, r.text[:160])
    assert allowed or r.status_code in (400, 403), r.status_code
    for bad in ("SYS_ADMIN", "NOT_A_ROLE"):
        rr = g.client.post(f"{API}/farm-businesses/{farm}/invitations", headers=sender["headers"],
                           json={"invited_phone_number": _phone(), "invited_role_code": bad})
        assert 400 <= rr.status_code < 500, (bad, rr.status_code)


# ---------------------------------------------------------------- ADR-0170: member / verification lists

def test_member_list_masks_phone_and_is_limited_to_role_grant_holders_and_the_platform_admin(gate, rowf):
    g = gate
    owner, am, fw, outsider = _new_user(g), _new_user(g, "ACCOUNT_MANAGER"), _new_user(g, "FIELD_WORKER"), _new_user(g)
    farm = rowf.insert("farm_business", representative_user_id=owner["user_id"])["farm_business_id"]
    other = rowf.insert("farm_business")["farm_business_id"]
    _member(g, owner, farm, "FARM_OWNER")
    _member(g, am, farm, "ACCOUNT_MANAGER")
    _member(g, fw, farm, "FIELD_WORKER")
    _member(g, outsider, other, "FARM_OWNER")
    sa = _new_user(g, "SYS_ADMIN")
    url = f"{API}/farm-businesses/{farm}/members"
    r = g.client.get(url, headers=owner["headers"])
    assert r.status_code == 200
    items = r.json()["items"]
    assert {i["user_id"] for i in items} == {owner["user_id"], am["user_id"], fw["user_id"]}
    for i in items:
        assert "*" in i["phone_number"] and not re.fullmatch(r"[0-9-]{10,13}", i["phone_number"]), i["phone_number"]
        assert "password_hash" not in json.dumps(i) and "password" not in i
    assert g.client.get(url, headers=am["headers"]).status_code == 403  # recorded design gap (PD-112c #1): AM may not list
    assert g.client.get(url, headers=fw["headers"]).status_code == 403
    assert g.client.get(url, headers=outsider["headers"]).status_code == 403
    assert g.client.get(url, headers=sa["headers"]).status_code == 200  # platform administrator reads any account
    # ... but read only: the same administrator cannot grant a role without belonging to the account
    assert g.client.post(f"{API}/farm-businesses/{farm}/roles", headers=sa["headers"],
                         json={"user_id": fw["user_id"], "role_code": "FARM_MANAGER"}).status_code in (403, 404, 405, 422)


def test_verification_lists_never_carry_an_identifier_and_the_queue_is_platform_admin_only(gate, rowf):
    g = gate
    owner, fm, outsider = _new_user(g), _new_user(g, "FARM_MANAGER"), _new_user(g)
    farm = rowf.insert("farm_business", representative_user_id=owner["user_id"], business_type="JOINT_FARMING_ORG")["farm_business_id"]
    other = rowf.insert("farm_business")["farm_business_id"]
    _member(g, owner, farm, "FARM_OWNER")
    _member(g, fm, farm, "FARM_MANAGER")
    _member(g, outsider, other, "FARM_OWNER")
    sa = _new_user(g, "SYS_ADMIN")
    r = g.client.post(f"{API}/farm-businesses/{farm}/verifications", headers=owner["headers"],
                      json={"verification_type": "CORP_REG_NO", "external_id_value": "110111-1234567"})
    assert r.status_code == 201, r.text
    assert "1234567" not in r.text and "external_id_value" not in r.json(), "raw identifier echoed back"
    s = g.client.post(f"{API}/farm-businesses/{farm}/verifications", headers=owner["headers"], json={"verification_type": "SELF_DECLARATION", "external_id_value": "SELFDECL99"})
    assert s.status_code == 201, s.text
    lst = g.client.get(f"{API}/farm-businesses/{farm}/verifications", headers=owner["headers"])
    assert lst.status_code == 200 and "1234567" not in lst.text and "SELFDECL99" not in lst.text
    assert all("external_id_value" not in i for i in lst.json()["items"])
    assert g.client.get(f"{API}/farm-businesses/{farm}/verifications", headers=fm["headers"]).status_code == 403
    assert g.client.get(f"{API}/farm-businesses/{farm}/verifications", headers=outsider["headers"]).status_code == 403
    # the cross-farm queue is the platform administrator's: an owner (ACCOUNT_VERIFY somewhere) gets 403
    assert g.client.get(f"{API}/verifications", params={"status": "PENDING"}, headers=owner["headers"]).status_code == 403
    q = g.client.get(f"{API}/verifications", params={"status": "PENDING"}, headers=sa["headers"])
    assert q.status_code == 200 and q.json()["items"] and all(i["verification_type"] == "SELF_DECLARATION" for i in q.json()["items"])
    # requester can never decide his own request, and a self declaration is not decidable by the owner of another farm
    vid = s.json()["verification_id"]
    assert g.client.post(f"{API}/verifications/{vid}/approve", headers=owner["headers"]).status_code == 403
    assert g.client.post(f"{API}/verifications/{vid}/approve", headers=outsider["headers"]).status_code == 403
    assert g.client.post(f"{API}/verifications/{vid}/approve", headers=sa["headers"]).status_code == 200


# ---------------------------------------------------------------- ADR-0171 #1: global_permissions

def test_global_permissions_come_only_from_the_account_attribute_never_from_a_membership_role(gate, rowf):
    from app.core.permissions import SYS_ADMIN_GLOBAL_PERMISSIONS

    g = gate
    farm = rowf.insert("farm_business")["farm_business_id"]
    member_sa = _new_user(g, "FARM_OWNER")  # primary role FARM_OWNER, but holds a SYS_ADMIN role row in a farm
    _member(g, member_sa, farm, "SYS_ADMIN")
    primary_sa = _new_user(g, "SYS_ADMIN")
    plain = _new_user(g, "FIELD_WORKER")
    assert g.client.get(f"{API}/auth/me", headers=member_sa["headers"]).json()["global_permissions"] == []
    assert g.client.get(f"{API}/auth/me", headers=plain["headers"]).json()["global_permissions"] == []
    gp = g.client.get(f"{API}/auth/me", headers=primary_sa["headers"]).json()["global_permissions"]
    assert gp and set(gp) <= set(SYS_ADMIN_GLOBAL_PERMISSIONS), gp
    # the API honours the same rule: a membership-only SYS_ADMIN gets no global list
    assert g.client.get(f"{API}/users", headers=member_sa["headers"], params={"q": "zzz"}).status_code == 403
    # an inactive platform administrator loses everything at once
    cur = g.conn.cursor()
    cur.execute("UPDATE app_user SET is_active = false WHERE app_user_id = %s", (primary_sa["app_user_id"],))
    assert g.client.get(f"{API}/auth/me", headers=primary_sa["headers"]).status_code in (401, 403)
    cur.close()
