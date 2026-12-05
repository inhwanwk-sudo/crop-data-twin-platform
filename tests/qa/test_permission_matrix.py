"""Permission matrix skeleton (WO-019; NFR-20, ADR-0031, ADR-0041. No FR/TC is claimed here).

Part 1 (no database): the DDL 18 seed equals the approved documents - Permission map v1.12 (71 codes, domain/action)
and role matrix v1.11 Table 1 (role x code) - read straight from the .docx files.
Part 2 (database): for every registered route that declares permission codes, each of the 7 roles is sent to the route
in its own farm. A role that the seed grants (and that the READ_ONLY data scope does not exclude for a write action) must
pass the permission layer (anything but 401/403); every other role must get 403 PERMISSION_DENIED with the standard body.
The route list is taken from the application, so new routes of later waves are covered without editing this file.

Known seed supplement (WO-116): DDL 23 / ADR-0167 adds FIELD_WORKER x CODE_MASTER_VIEW on top of the DDL 18 seed (190 rows);
``route_lint.SEED_SUPPLEMENT`` pins exactly that one row and a test compares the database with seed + supplement.

Known server-stricter-than-document exception (STATE memo 10, PD-26): CONSULTANT is READ_ONLY, so every write code the
seed grants it (ACCOUNT_CREATE) is refused by the server. The expected model below derives this from the seed's
role_data_scope instead of hard-coding the code.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
import route_lint as L
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "docs" / "design"
PERMISSION_MAP = DESIGN / "영농경영플랫폼_Permission매핑표_v1.12.docx"
ROLE_MATRIX = DESIGN / "영농경영플랫폼_역할권한매트릭스_v1.11.docx"

ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
SHORT = ["FO", "FM", "FW", "SM", "AM", "CO", "SA"]


@pytest.fixture(scope="module")
def seed():
    return L.read_seed()


def _doc_permission_map() -> dict[str, tuple[str, str]]:
    import docx

    d = docx.Document(str(PERMISSION_MAP))
    t = d.tables[-1]
    assert [c.text.strip() for c in t.rows[0].cells][:3] == ["Permission코드", "도메인코드", "동작"]
    return {r.cells[0].text.strip(): (r.cells[1].text.strip(), r.cells[2].text.strip()) for r in t.rows[1:]}


def _doc_role_matrix() -> tuple[dict[str, str], set[tuple[str, str]]]:
    import docx

    d = docx.Document(str(ROLE_MATRIX))
    t = d.tables[1]
    header = [c.text.strip() for c in t.rows[0].cells]
    assert header[2:9] == SHORT, header
    actions: dict[str, str] = {}
    pairs: set[tuple[str, str]] = set()
    for r in t.rows[1:]:
        cells = [c.text.strip() for c in r.cells]
        if len(cells) < 9 or not cells[0]:
            continue
        actions[cells[0]] = cells[1]
        for role, mark in zip(ROLES, cells[2:9], strict=True):
            if mark:
                pairs.add((role, cells[0]))
    return actions, pairs


# domain_code differs between the Permission map v1.12 (coarse domain) and DDL 18 (the code's own prefix) for exactly
# these codes (reported in RESULT-WO-019 as a document/seed inconsistency; nothing reads permission.domain_code today).
# Pinned so that any NEW difference fails; the permission CODE set and every ACTION must match exactly.
KNOWN_DOMAIN_CODE_DIFFS = {
    "ACCOUNT_PASSWORD_RESET": ("ACCOUNT", "ACCOUNT_PASSWORD"),
    "AUTH_ROLE_GRANT": ("AUTH", "AUTH_ROLE_GRANT"),
    "CLOSE_PERIOD_REOPEN_REQUEST": ("CLOSE_PERIOD", "CLOSE_PERIOD_REOPEN"),
    "FIELD_LEASE_MANAGE": ("FIELD", "FIELD_LEASE"),
    "NAV_MENU_MANAGE": ("MENU", "NAV_MENU"),
    "OTP_PROVIDER_MANAGE": ("ACCOUNT", "OTP_PROVIDER"),
}


def test_seed_permissions_equal_permission_map_v1_12(seed):
    doc = _doc_permission_map()
    assert len(doc) == 71
    assert set(doc) == set(seed["permissions"]), (set(doc) ^ set(seed["permissions"]))
    assert {c: (doc[c][1], seed["permissions"][c][1]) for c in doc if doc[c][1] != seed["permissions"][c][1]} == {}
    domain_diffs = {c: (doc[c][0], seed["permissions"][c][0]) for c in doc if doc[c][0] != seed["permissions"][c][0]}
    assert domain_diffs == KNOWN_DOMAIN_CODE_DIFFS


def test_seed_role_permission_equals_role_matrix_v1_11(seed):
    actions, pairs = _doc_role_matrix()
    assert len(actions) == 71
    assert pairs == seed["role_permission"], {
        "only_doc": sorted(pairs - seed["role_permission"]),
        "only_seed": sorted(seed["role_permission"] - pairs),
    }
    assert {c: a for c, a in actions.items() if seed["permissions"][c][1] != a} == {}


def test_seed_data_scopes_follow_adr_0041(seed):
    expected = {
        ("FARM_OWNER", "ALL_FARM"), ("FARM_MANAGER", "ALL_FARM"), ("FIELD_WORKER", "ASSIGNED_FIELDS"),
        ("SALES_MANAGER", "SALES_DATA"), ("ACCOUNT_MANAGER", "FINANCIAL_DATA"), ("CONSULTANT", "READ_ONLY"),
        ("SYS_ADMIN", "ALL_FARM"),
    }
    assert seed["role_data_scope"] == expected


# Routes whose real requirement is "active member of the farm" while they still DECLARE one code for the route linter
# (rule R3). ``GET /approvals/pending`` (ADR-0063 item 4, ADR-0180 section 3, QA-D-066 resolved by WO-413): a member without
# any approval right gets 200 and an empty list, never 403; the items are filtered by each source's own approval Permission
# and Data Scope. Pinned here so that a NEW membership-only route fails the build (WO-416).
MEMBERSHIP_ONLY: frozenset[tuple[str, str]] = frozenset({("GET", "/api/v1/approvals/pending")})


def expected_allowed(seed, codes: frozenset[str], route=None) -> set[str]:
    """Roles the server must let through: seed grants every code AND READ_ONLY roles only for VIEW actions."""
    if route is not None and (route.method, route.path) in MEMBERSHIP_ONLY:
        return set(ROLES)
    read_only = {r for r, s in seed["role_data_scope"] if s == "READ_ONLY"}
    allowed = set(ROLES)
    for code in codes:
        action = seed["permissions"][code][1]
        granted = {r for r, c in seed["role_permission"] | L.SEED_SUPPLEMENT if c == code}
        if action != "VIEW":
            granted -= read_only
        allowed &= granted
    return allowed


def test_consultant_write_grants_are_the_server_stricter_exception(seed):
    """Documents the exact seed grants the server refuses (PD-26): only CONSULTANT x ACCOUNT_CREATE today."""
    read_only = {r for r, s in seed["role_data_scope"] if s == "READ_ONLY"}
    stricter = {(r, c) for r, c in seed["role_permission"] if r in read_only and seed["permissions"][c][1] != "VIEW"}
    assert stricter == {("CONSULTANT", "ACCOUNT_CREATE")}


# ---- database part -------------------------------------------------------------------------------------------------

# Path parameters that name a row of a table. Every route is called with the REAL rows of one farm (``World``), so an
# object-bound route is judged exactly as production would judge it: by the farm that OWNS the object (WO-116 harness;
# the old harness replaced every ``{id}`` by a random UUID, which cannot work for farm- or field-bound routes).
# Unknown parameter names fail the test: a later wave must add its resolver to ``World.ids``; they are never replaced
# by a random UUID.
FARM_PARAMS = frozenset({"farm_business_id"})
# parameters naming rows OWNED by a farm (an outsider must never reach them through another farm)
FARM_OWNED_PARAMS = frozenset(
    {"farm_business_id", "field_id", "plot_id", "lease_contract_id", "field_assignment_id", "invitation_id",
     "verification_id", "user_farm_role_id", "app_user_id", "user_app_id",
     # W2 (WO-216): rows that hang on a crop cycle / work log of one farm
     "crop_cycle_id", "work_plan_id", "work_log_id", "material_usage_id", "labor_usage_id", "equipment_usage_id",
     "labor_rate_id", "material_safety_stock_id", "photo_id",
     # W3 (WO-316): money / harvest / close rows that hang on a crop cycle or a farm
     "cost_log_id", "allocation_group_id", "harvest_log_id", "sales_log_id", "settlement_log_id", "payment_log_id",
     "close_period_id",
     # W4 (WO-416): Extended rows that hang on a crop cycle of one farm
     "observation_id", "pest_log_id", "response_id", "disaster_log_id", "quality_test_id", "history_id",
     "storage_lot_id", "inventory_txn_id", "risk_id"}
)
# routes that are farm-agnostic by design: the account is created, not selected (spec 14 POST /farm-businesses)
FARM_AGNOSTIC = frozenset({("POST", "/api/v1/farm-businesses")})


def _login(client, user: dict) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.status_code
    return {"Authorization": "Bearer " + r.json()["access_token"]}


# body of the routes whose service reads the body BEFORE it judges the farm (a 400 would hide the 403 of an outsider)
ROUTE_BODIES: dict[tuple[str, str], dict] = {
    ("POST", "/api/v1/farm-businesses/{farm_business_id}/close-monthly"): {"period_year_month": "2031-08"},
}


class World:
    """One farm with a member per role, real rows for every object the W1 routes name, and an outsider farm."""

    def __init__(self, app, client, conn, schema):
        from factories.db_rows import RowFactory
        from factories.memberships import (
            add_membership,
            assign_field,
            create_field_with_cycle,
        )
        from factories.users import create_user

        self.app, self.client, self.conn = app, client, conn
        rf = self.rf = RowFactory(conn, schema)
        self.farm = rf.insert("farm_business")["farm_business_id"]
        self.users: dict[str, dict] = {}
        self.headers: dict[str, dict[str, str]] = {}
        for role in ROLES:
            u = create_user(conn, role=role)
            add_membership(conn, u, self.farm, role)
            self.users[role] = u
            self.headers[role] = _login(client, u)
        self.other_farm = rf.insert("farm_business")["farm_business_id"]
        self.outsider_user = create_user(conn, role="FARM_OWNER")
        add_membership(conn, self.outsider_user, self.other_farm, "FARM_OWNER")
        self.outsider = _login(client, self.outsider_user)
        # a member to be the target of user routes, with a role row of its own
        self.target = create_user(conn, role="FIELD_WORKER")
        self.target_role_id = add_membership(conn, self.target, self.farm, "FIELD_WORKER")
        # objects of the farm; the field worker is assigned to this field's crop cycle (ASSIGNED_FIELDS reaches it)
        self.field, self.cycle = create_field_with_cycle(rf, self.farm)
        assign_field(conn, self.users["FIELD_WORKER"], self.cycle["crop_cycle_id"])
        crop = rf.insert("crop_master")
        self.ids: dict[str, object] = {
            "farm_business_id": self.farm,
            "field_id": self.field["field_id"],
            "plot_id": rf.insert("field_plot", field_id=self.field["field_id"])["plot_id"],
            "lease_contract_id": rf.insert("field_lease_contract", field_id=self.field["field_id"])["lease_contract_id"],
            "invitation_id": rf.insert("farm_business_invitation", farm_business_id=self.farm)["invitation_id"],
            "verification_id": rf.insert("farm_business_verification", farm_business_id=self.farm)["verification_id"],
            "app_user_id": self.target["app_user_id"],
            "user_app_id": self.target["app_user_id"],
            "user_farm_role_id": self.target_role_id,
            # platform-wide master data (no farm owns them)
            "category_id": rf.insert("code_category")["category_id"],
            "provider_id": rf.insert("otp_provider_config")["provider_id"],
            "item_id": rf.insert("nav_menu")["nav_menu_id"],
            "crop_id": crop["crop_id"],
            "detail_id": rf.insert("code_detail")["detail_id"],
            "work_code_id": rf.insert("work_code")["work_code_id"],
            "variety_id": rf.insert("crop_variety", crop_id=crop["crop_id"])["variety_id"],
        }
        self.ids["field_assignment_id"] = rf.insert(
            "field_assignment", crop_cycle_id=self.cycle["crop_cycle_id"], user_id=self.target["app_user_id"]
        )["field_assignment_id"]
        self._add_w2_ids(rf, crop)
        self._add_w3_ids(rf)
        self._add_w4_ids(rf)

    def _add_w3_ids(self, rf) -> None:
        """W3 resolvers (WO-316; RESULT-WO-301~312 section 6). Every row is a PROBE that no route can change:

        * the sale and its settlement are CANCELLED (confirm / settlement / cancel / PATCH answer 409 or 400, never mutate),
        * cost rows are plain DIRECT / ALLOCATED rows, the payment hangs on the cancelled settlement,
        * the close period belongs to the farm of the matrix. The matrix judges 403 versus not-403 only.
        """
        import datetime as dt
        import uuid

        cycle_id = self.cycle["crop_cycle_id"]
        harvest = rf.insert("harvest_log", crop_cycle_id=cycle_id, harvest_date=dt.date(2027, 5, 10),
                            raw_harvest_qty=1200, marketable_qty=1000, moisture_percent=20)
        sale = rf.insert("sales_log", crop_cycle_id=cycle_id, sold_qty=100, unit_price_amount=2500,
                         sales_amount=250000, sold_at=dt.date(2027, 11, 2), approval_status="CANCELLED")
        st = rf.insert("settlement_log", sales_log_id=sale["sales_log_id"], settlement_amount=1000,
                       approval_status="CANCELLED")
        pay = rf.insert("payment_log", settlement_log_id=st["settlement_log_id"], paid_amount=1000,
                        paid_at=dt.date(2027, 11, 5))
        cost = rf.insert("cost_log", crop_cycle_id=cycle_id, cost_category="ETC", cost_origin="DIRECT", amount=1000,
                         recognition_basis="MANAGEMENT", incurred_date=dt.date(2027, 5, 10))
        gid = uuid.uuid4()
        rf.insert("cost_log", crop_cycle_id=cycle_id, cost_category="ETC", cost_origin="ALLOCATED", amount=500,
                  allocation_basis="AREA", allocation_group_id=gid, recognition_basis="MANAGEMENT",
                  incurred_date=dt.date(2027, 5, 10))
        self.ids.update(
            {
                "harvest_log_id": harvest["harvest_log_id"],
                "sales_log_id": sale["sales_log_id"],
                "settlement_log_id": st["settlement_log_id"],
                "payment_log_id": pay["payment_log_id"],
                "cost_log_id": cost["cost_log_id"],
                "allocation_group_id": gid,
                "close_period_id": rf.insert(
                    "close_period", farm_business_id=self.farm, close_type="MONTHLY_CLOSE",
                    period_year_month="2031-07", is_active=True,
                )["close_period_id"],
            }
        )

    def _add_w4_ids(self, rf) -> None:
        """W4 resolvers (WO-416; RESULT-WO-401~411 section 6 recipes). Rows are REAL objects of ``self.farm``:

        * records a FIELD_WORKER may correct (growth, pest, disaster, storage lot) are written BY that worker, because the
          services let a worker correct only his own record (API spec Extended section 0) - the permission layer, not the
          author rule, is what this matrix judges;
        * a PENDING approval (grade change, disposal) is requested by the SALES_MANAGER, who is never an approver, so every
          approver role is "someone else" (requester != approver, ADR-0056); approving changes state, later callers get
          409 which is still "through the permission layer";
        * the AI response was asked for by the worker, a different person reviews it.
        """
        import datetime as dt

        from psycopg2.extras import Json

        cid = self.cycle["crop_cycle_id"]
        fw = self.users["FIELD_WORKER"]["app_user_id"]
        fo = self.users["FARM_OWNER"]["app_user_id"]
        sm = self.users["SALES_MANAGER"]["app_user_id"]

        def code(group: str, detail_code: str):
            cur = self.conn.cursor()
            cur.execute(
                """SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                    WHERE c.category_group = %s AND d.detail_code = %s""", (group, detail_code))
            row = cur.fetchone()
            cur.close()
            assert row, (group, detail_code)
            return row[0]

        day = dt.date(2027, 5, 10)
        obs = rf.insert("growth_observation", crop_cycle_id=cid, growth_stage_detail_id=code("GROWTH_STAGE", "RICE-STAGE-ROOTING"),
                        observed_date=day, plant_height_cm=20, created_by=fw)
        pest = rf.insert("pest_disease_log", crop_cycle_id=cid, pest_detail_id=code("PEST_TYPE", "BLAST"),
                         occurred_date=day, severity_level="MEDIUM", created_by=fw)
        dis = rf.insert("disaster_log", crop_cycle_id=cid, field_id=self.field["field_id"],
                        disaster_detail_id=code("DISASTER_TYPE", "TYPHOON"), start_date=day, damaged_area_m2=100,
                        created_by=fw)
        qt = rf.insert("quality_test", harvest_log_id=self.ids["harvest_log_id"], crop_cycle_id=cid, test_date=day,
                       moisture_percent=15)
        hist = rf.insert("quality_test_history", quality_test_id=qt["quality_test_id"], grade_type="OFFICIAL",
                         new_grade_detail_id=code("QUALITY_GRADE_SYSTEM", "PREMIUM"), new_grade_code="PREMIUM",
                         approval_status="PENDING", changed_by=sm)
        lot = rf.insert("storage_lot", crop_cycle_id=cid, initial_qty=100, unit="kg", stored_at=day, created_by=fw)
        rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="INBOUND", txn_qty=100, txn_date=day)
        txn = rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="DISPOSAL", txn_qty=1,
                        txn_date=day, reason="x", approval_status="PENDING", created_by=sm)
        # the worker may add evidence only to a disposal he requested himself (API spec Extended section 0): his own row
        self.fw_txn = rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="DISPOSAL", txn_qty=1,
                                txn_date=day, reason="x", approval_status="PENDING", created_by=fw)["inventory_txn_id"]
        ai = rf.insert("ai_response_log", feature_code="PEST_ADVICE", crop_cycle_id=cid, user_id=fw,
                       review_status="DRAFT", confidence_level="B",
                       response_text='{"summary":"s","probable_causes":[],"checks":[]}',
                       referenced_entities=Json({"pest_log_id": str(pest["pest_log_id"])}))
        src = rf.insert("data_source_registry", review_status="APPROVED")
        risk = rf.insert("market_risk_log", farm_business_id=self.farm, crop_cycle_id=cid, observed_date=day,
                         market_price=2100, price_source="manual", price_source_id=src["source_id"], created_by=fo)
        self.ids.update(
            {
                "observation_id": obs["observation_id"],
                "pest_log_id": pest["pest_log_id"],
                "disaster_log_id": dis["disaster_log_id"],
                "quality_test_id": qt["quality_test_id"],
                "history_id": hist["history_id"],
                "storage_lot_id": lot["storage_lot_id"],
                "inventory_txn_id": txn["inventory_txn_id"],
                "response_id": ai["response_id"],
                "source_id": src["source_id"],
                "risk_id": risk["risk_id"],
            }
        )
        # the AI route of the matrix must never leave the process: a stub client, no network (ADR-0158)
        from app.integrations.llm import StubLlmClient

        self.app.state.llm_client = StubLlmClient()

    def body(self, route) -> dict:
        return dict(ROUTE_BODIES.get((route.method, route.path), {}))

    def request(self, route, role: str | None, headers: dict, farm=None):
        """One call of the matrix: a fresh Idempotency-Key on every request (money / approval routes demand it)."""
        import uuid

        h = dict(headers)
        h["Idempotency-Key"] = str(uuid.uuid4())
        return self.client.request(route.method, self.url(route, farm=farm, role=role), headers=h, json=self.body(route))

    def _add_w2_ids(self, rf, crop) -> None:
        """W2 resolvers (WO-216; RESULT-WO-201~211 tables). Every row is the REAL object of ``self.farm``:

        * the FIELD_WORKER is assigned to the cycle (done above) and is the plan assignee and the author of the log, so a
          route that lets FIELD_WORKER through only for its own rows (history of an own plan, correction of an own log)
          is judged on the row it is meant to serve;
        * resolve-conflict is administrators-only inside the service; the permission layer still lets FIELD_WORKER reach
          it (WORK_LOG_UPDATE), and an empty body is a 400 before the service runs - the FW 403 is tested explicitly in
          ``test_w2_gate.py``, not by this generic matrix.
        """
        import datetime as dt
        import uuid

        fw = self.users["FIELD_WORKER"]["app_user_id"]
        cycle_id = self.cycle["crop_cycle_id"]
        self.own_photo: dict[str, tuple] = {}
        for role in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"):
            uid = self.users[role]["app_user_id"]
            own_log = rf.insert("work_log", crop_cycle_id=cycle_id, user_id=uid, log_date=dt.date(2026, 1, 2))
            own = rf.insert("work_log_photo", work_log_id=own_log["work_log_id"], user_id=uid, created_by=uid)
            self.own_photo[role] = (own_log["work_log_id"], own["photo_id"])
        log = rf.insert("work_log", crop_cycle_id=cycle_id, user_id=fw, log_date=dt.date(2026, 1, 1))["work_log_id"]
        self.ids.update(
            {
                "crop_cycle_id": cycle_id,
                "work_plan_id": rf.insert("work_plan", crop_cycle_id=cycle_id, assignee_id=fw)["work_plan_id"],
                "work_log_id": log,
                "material_usage_id": rf.insert(
                    "input_usage", work_log_id=log, material_type="SEED", quantity=1, unit="kg"
                )["input_usage_id"],
                "labor_usage_id": rf.insert(
                    "labor_usage", work_log_id=log, labor_type="SELF", paid_yn=False, work_days=1
                )["labor_usage_id"],
                "equipment_usage_id": rf.insert(
                    "equipment_usage", work_log_id=log, equipment_name="트랙터", ownership_type="OWNED", usage_hours=1
                )["equipment_usage_id"],
                "labor_rate_id": rf.insert(
                    "labor_rate_standard", farm_business_id=self.farm, labor_type="SELF", standard_daily_rate=1,
                    effective_start_date=dt.date(2027, 1, 1),
                )["labor_rate_id"],
                "material_safety_stock_id": rf.insert(
                    "material_safety_stock", farm_business_id=self.farm, material_name="x", unit="kg", min_qty=1,
                    effective_start_date=dt.date(2026, 1, 1),
                )["material_safety_stock_id"],
                # the photo ROW (cancel route); serving the file needs a real stored file: test_w2_gate uploads one
                "photo_id": rf.insert("work_log_photo", work_log_id=log, user_id=fw)["photo_id"],
                # /me/* rows belong to the field worker (those routes declare no Permission and are not in the matrix;
                # the resolvers keep the harness total over every {param} the application names)
                "notification_id": rf.insert(
                    "notification_log", recipient_user_id=fw, trigger_domain="DOM-04", channel="PUSH",
                    delivery_status="PENDING", message="업무 알림",
                )["notification_id"],
                "subscription_id": rf.insert(
                    "push_subscription", user_id=fw, endpoint=f"https://push.example.test/{uuid.uuid4().hex}",
                    p256dh_key="BKey", auth_key="AKey", is_active=True,
                )["subscription_id"],
            }
        )

    def url(self, route, farm=None, role: str | None = None) -> str:
        names = re.findall(r"\{([^}]+)\}", route.path)
        unknown = [n for n in names if n not in self.ids]
        assert not unknown, f"{route.method} {route.path}: add a resolver for {unknown} to World.ids (WO-116 harness)"
        ids = dict(self.ids)
        if role in self.own_photo and "photo_id" in names:
            # photo cancel is author-bound for EVERY role (API spec 5: "본인 작성분"): each role is sent to a log and a
            # photo it wrote itself, so the permission layer - not the author rule - is what this matrix judges
            ids["work_log_id"], ids["photo_id"] = self.own_photo[role]
        if role == "FIELD_WORKER" and "inventory_txn_id" in names and route.path.endswith("/evidence-photos"):
            ids["inventory_txn_id"] = self.fw_txn  # evidence of a disposal is author-bound for the worker (W4, WO-408)
        url = route.path
        for n in names:
            url = url.replace("{" + n + "}", str(ids[n]))
        return url + f"?farm_business_id={farm or self.farm}"


@pytest.fixture(scope="module")
def world(db_settings, db_engine, admin_conn, qa_schema):
    from app.main import create_app

    app = create_app(settings=db_settings, engine=db_engine)
    client = TestClient(app, raise_server_exceptions=False)
    return World(app, client, admin_conn, qa_schema)


def _guarded_routes(app):
    return [r for r in L.iter_routes(app) if r.codes]


def test_database_grants_are_the_ddl18_seed_plus_the_ddl23_supplement(seed, admin_conn):
    cur = admin_conn.cursor()
    cur.execute(
        "SELECT rp.role_code, p.permission_code FROM role_permission rp JOIN permission p USING (permission_id)"
    )
    pairs = set(cur.fetchall())
    cur.execute("SELECT role_code, data_scope_code FROM role_data_scope")
    scopes = set(cur.fetchall())
    cur.close()
    assert pairs - seed["role_permission"] == set(L.SEED_SUPPLEMENT), "database has grants beyond DDL 18 + DDL 23"
    assert seed["role_permission"] <= pairs
    assert len(pairs) == 190
    assert scopes == seed["role_data_scope"]


def test_every_guarded_route_allows_exactly_the_seeded_roles(world, seed):
    routes = _guarded_routes(world.app)
    assert len(routes) >= 60, "expected the W0 + W1 guarded routes"
    failures: list[str] = []
    covered = 0
    for route in routes:
        allowed = expected_allowed(seed, route.codes, route)
        assert allowed, f"{route.method} {route.path}: no role may call it - check the seed"
        for role in ROLES:
            resp = world.request(route, role, world.headers[role])
            where = f"{role} {route.method} {route.path}"
            body = resp.json() if "json" in resp.headers.get("content-type", "") else {}
            denied = resp.status_code == 403 and body.get("error_code") == "PERMISSION_DENIED"
            if role in allowed:
                if resp.status_code == 401 or denied:
                    failures.append(f"{where}: expected to pass the permission layer, got {resp.status_code} {body.get('error_code')}")
                elif resp.status_code >= 500:
                    failures.append(f"{where}: server error {resp.status_code} {body.get('error_code')}")
            elif not denied:
                failures.append(f"{where}: expected 403 PERMISSION_DENIED, got {resp.status_code} {body.get('error_code')}")
            elif not {"message", "field_errors", "correlation_id"} <= set(body):
                failures.append(f"{where}: 403 body is not the standard error body: {sorted(body)}")
            covered += 1
    assert not failures, "\n".join(failures)
    assert covered == len(routes) * len(ROLES)


# W3 routes the matrix must cover (WO-316 task 2). Allowed roles come from RESULT-WO-301~312 section 6 / Permission map v1.12,
# written down here independently of the seed so that a seed or a route drift fails loudly.
W3_PREFIXES = ("/api/v1/cost-logs", "/api/v1/harvest-logs", "/api/v1/sales-", "/api/v1/settlements", "/api/v1/payments",
               "/api/v1/crop-cycles/{crop_cycle_id}/profit-summary", "/api/v1/dashboard/", "/api/v1/close-periods",
               "/api/v1/approvals/pending", "/api/v1/crop-cycles/{crop_cycle_id}/close-season")
W3_EXPECTED = {
    ("POST", "/api/v1/farm-businesses/{farm_business_id}/close-monthly"): {"FARM_OWNER"},
    ("POST", "/api/v1/crop-cycles/{crop_cycle_id}/close-season"): {"FARM_OWNER"},
    ("POST", "/api/v1/close-periods/{close_period_id}/reopen-requests"): {"FARM_OWNER", "FARM_MANAGER"},
    ("POST", "/api/v1/close-periods/{close_period_id}/reopen"): {"FARM_OWNER", "SYS_ADMIN"},
    ("GET", "/api/v1/cost-logs"): {"FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER"},
    ("POST", "/api/v1/cost-logs"): {"FARM_OWNER", "FARM_MANAGER"},
    ("POST", "/api/v1/sales-logs/{sales_log_id}/settlement"): {"FARM_OWNER", "SALES_MANAGER", "ACCOUNT_MANAGER"},
    ("POST", "/api/v1/sales-logs/{sales_log_id}/confirm"): {"FARM_OWNER", "SALES_MANAGER"},
    ("GET", "/api/v1/crop-cycles/{crop_cycle_id}/profit-summary"): {"FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER",
                                                                   "ACCOUNT_MANAGER"},
    ("GET", "/api/v1/dashboard/metrics"): {"FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER"},
}


def test_w3_routes_are_inside_the_matrix_and_their_allowed_roles_match_the_written_expectation(world, seed):
    routes = {(r.method, r.path): r for r in _guarded_routes(world.app)}
    w3 = {k: r for k, r in routes.items() if k[1].startswith(W3_PREFIXES)}
    assert len(w3) >= 35, sorted(w3)
    for key, expected in W3_EXPECTED.items():
        assert key in routes, f"W3 route missing from the guarded route list: {key}"
        assert expected_allowed(seed, routes[key].codes) == expected, (key, expected_allowed(seed, routes[key].codes))


def test_farm_outsider_is_refused_on_every_guarded_route(world):
    """Account scope first: a FARM_OWNER of ANOTHER farm gets 403 on every guarded route in this farm's context."""
    for route in _guarded_routes(world.app):
        if (route.method, route.npath) in FARM_AGNOSTIC:
            continue
        resp = world.request(route, None, world.outsider)
        assert resp.status_code == 403, (route.method, route.path, resp.status_code)


def test_cross_farm_object_ids_are_never_reachable_through_the_callers_own_farm(world):
    """IDOR (ADR-0031/ADR-0041, NFR-20): the outsider names HIS OWN farm in the query but the object of the path belongs
    to the other farm. The route must judge the object's farm: never a 2xx and never a server error."""
    probed = 0
    leaks: list[str] = []
    for route in _guarded_routes(world.app):
        names = set(re.findall(r"\{([^}]+)\}", route.path))
        if not (names & (FARM_OWNED_PARAMS - FARM_PARAMS)):
            continue
        resp = world.request(route, None, world.outsider, farm=world.other_farm)
        probed += 1
        if resp.status_code < 300 or resp.status_code >= 500:
            leaks.append(f"{route.method} {route.path}: {resp.status_code} {resp.text[:120]}")
    assert probed >= 15, probed
    assert not leaks, "\n".join(leaks)


def test_field_worker_is_limited_to_assigned_fields_even_with_another_farms_owner_role(world, admin_conn):
    """QA-D-005 regression on REAL routes: ASSIGNED_FIELDS narrows rows; an ALL_FARM role in ANOTHER farm never lifts it."""
    from factories.memberships import add_membership, create_field_with_cycle
    from factories.users import create_user

    other_field, _cycle = create_field_with_cycle(world.rf, world.farm)  # not assigned to the field worker
    fw = world.headers["FIELD_WORKER"]
    assert world.client.get(f"/api/v1/fields/{world.field['field_id']}/plots", headers=fw).status_code == 200
    resp = world.client.get(f"/api/v1/fields/{other_field['field_id']}/plots", headers=fw)
    assert resp.status_code == 403 and resp.json()["error_code"] == "PERMISSION_DENIED"
    # the same user is the OWNER of a different farm: still no access to the unassigned field of this farm
    dual = create_user(admin_conn, role="FIELD_WORKER")
    add_membership(admin_conn, dual, world.farm, "FIELD_WORKER")
    add_membership(admin_conn, dual, world.other_farm, "FARM_OWNER")
    h = _login(world.client, dual)
    r1 = world.client.get(f"/api/v1/fields/{other_field['field_id']}/plots", headers=h)
    r2 = world.client.get(
        f"/api/v1/fields/{other_field['field_id']}/plots?farm_business_id={world.other_farm}", headers=h
    )
    assert r1.status_code == 403, r1.text[:200]
    assert r2.status_code == 403, r2.text[:200]


def test_inline_guarded_routes_deny_everyone_else(world):
    """The two W1 routes the linter cannot see a code on (QA-D-021): password reset (ACCOUNT_PASSWORD_RESET, FARM_OWNER of
    the member's farm, or the platform SYS_ADMIN for a farm representative) and GET /users (platform SYS_ADMIN only)."""
    client = world.client
    for role in ROLES:  # GET /users: only the account whose primary_role_code is SYS_ADMIN
        r = client.get("/api/v1/users", params={"q": "zzz"}, headers=world.headers[role])
        if role == "SYS_ADMIN":
            assert r.status_code == 200, r.text[:200]
        else:
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.status_code)
    victim = world.target["app_user_id"]  # roles without ACCOUNT_PASSWORD_RESET are refused for a member of their farm
    for role in ("FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"):
        r = client.post(f"/api/v1/users/{victim}/password-reset", headers=world.headers[role])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.status_code)
    r = client.post(f"/api/v1/users/{victim}/password-reset", headers=world.outsider)
    assert r.status_code == 403, r.status_code
    r = client.post(f"/api/v1/users/{victim}/password-reset", headers=world.headers["FARM_OWNER"])
    assert r.status_code == 200 and r.headers.get("cache-control") == "no-store", (r.status_code, r.headers)
