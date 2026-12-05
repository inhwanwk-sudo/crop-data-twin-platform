"""Seed of the NFR performance measurement (WO-504). Fake data only, in a throwaway schema ``test_<hex>``.

Scale (NFR-01/02/10/12 premises; PPM-W5-issue assumption 11): 500 users, 200 farm businesses, 995 crop cycles on the 199
ordinary farms (5 each) and 200 crop cycles on ONE farm (TC-NFR-08). The big farm also has 10 "heavy" cycles with ~1,500
cost rows and ~150 sales each. Everything is inserted by bulk SQL (``generate_series`` / ``execute_values``); the derived
``profit_summary`` rows are produced by the application's own recalculation function (``recalculate_profit_summary``),
which is also the only writer of that table (``dashboard_metric`` has no writer in the application at all).

Secrets: one random password per run, hashed once with the application's Argon2id function; it is returned to the runner in
memory and written only to a temp file outside the repository that the runner deletes. Nothing here prints it.
"""
from __future__ import annotations

import datetime as dt
import secrets
import sys
from pathlib import Path
from typing import Any

import psycopg2.extras

ROOT = Path(__file__).resolve().parents[3]
for p in (ROOT / "backend",):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

N_USERS = 500
N_FARMS = 200
BIG_FARM_CYCLES = 200
SMALL_FARM_CYCLES = 5
HEAVY_CYCLES = 10
SEASON_YEAR = 2026

# load users on the big farm (farm index 0): user index -> role
LOAD_ROLES: list[tuple[int, str]] = (
    [(0, "FARM_OWNER"), (218, "FARM_OWNER")]
    + [(i, "FARM_MANAGER") for i in range(200, 205)]
    + [(i, "SALES_MANAGER") for i in range(205, 209)]
    + [(i, "ACCOUNT_MANAGER") for i in range(209, 213)]
    + [(i, "FIELD_WORKER") for i in range(213, 218)]
)


def uid(i: int) -> str:
    return f"pf{i:05d}"


def _ex(cur: Any, sql: str, params: Any = None) -> None:
    cur.execute(sql, params)


def seed(schema: str) -> dict[str, Any]:
    """Create the data in ``schema`` (already built with DDL, grants done by the caller afterwards). Returns the manifest."""
    from app.db.conn import admin_connect
    from app.modules.auth.security import hash_password

    import time

    t_start = time.perf_counter()
    timing: dict[str, float] = {}

    def lap(name: str) -> None:
        timing[name] = round(time.perf_counter() - t_start, 1)

    password = secrets.token_urlsafe(18)
    pw_hash = hash_password(password)
    conn = admin_connect(schema)
    cur = conn.cursor()
    ex = psycopg2.extras.execute_values

    # ---- users (500) -----------------------------------------------------------------------------------------
    role_of = {i: "FARM_OWNER" for i in range(N_FARMS)}
    role_of.update({i: r for i, r in LOAD_ROLES})
    for i in range(N_FARMS, N_USERS):
        role_of.setdefault(i, "FARM_MANAGER" if i % 2 else "FIELD_WORKER")
    now = dt.datetime.now(dt.UTC)
    ex(cur, """INSERT INTO app_user (user_id, username, phone_number, password_hash, primary_role_code, is_active,
                                      phone_verified_at) VALUES %s""",
       [(uid(i), f"성능사용자{i}", f"010{10000000 + i}", pw_hash, role_of[i], True, now) for i in range(N_USERS)])
    cur.execute("SELECT user_id, app_user_id FROM app_user")
    app_id = {u: a for u, a in cur.fetchall()}

    # ---- farms (200), memberships and roles --------------------------------------------------------------------
    farm_ids: list[str] = []
    for f in range(N_FARMS):
        cur.execute("""INSERT INTO farm_business (business_name, business_type, representative_user_id)
                       VALUES (%s, 'INDIVIDUAL_FARMER', %s) RETURNING farm_business_id""",
                    (f"성능농가{f:03d}", uid(f)))
        farm_ids.append(str(cur.fetchone()[0]))
    memberships: list[tuple[str, str, str]] = [(uid(f), farm_ids[f], "FARM_OWNER") for f in range(N_FARMS)]
    memberships += [(uid(i), farm_ids[0], r) for i, r in LOAD_ROLES if i != 0]
    for i in range(N_FARMS, N_USERS):
        if i in dict(LOAD_ROLES):
            continue
        memberships.append((uid(i), farm_ids[1 + (i % (N_FARMS - 1))], role_of[i]))
    ex(cur, "INSERT INTO user_farm_business (user_id, farm_business_id) VALUES %s ON CONFLICT DO NOTHING",
       [(app_id[u], f) for u, f, _ in memberships])
    ex(cur, "INSERT INTO user_farm_role (user_id, farm_business_id, role_code) VALUES %s",
       [(app_id[u], f, r) for u, f, r in memberships])

    # ---- master references from the DDL 18 seed ----------------------------------------------------------------
    cur.execute("SELECT crop_id, crop_code FROM crop_master ORDER BY crop_code")
    crops = cur.fetchall()
    varieties: dict[str, tuple[str, str]] = {}
    for crop_id, code in crops:
        cur.execute("INSERT INTO crop_variety (crop_id, variety_code, variety_name) VALUES (%s, %s, %s) RETURNING variety_id",
                    (crop_id, f"V{code[:3]}", f"성능품종{code}"))
        varieties[str(crop_id)] = (str(cur.fetchone()[0]), f"V{code[:3]}")
    cur.execute("SELECT work_code_id FROM work_code ORDER BY work_code_id")
    work_codes = [r[0] for r in cur.fetchall()]
    cur.execute("""SELECT d.detail_id, p.detail_code FROM code_detail d JOIN code_category c ON c.category_id=d.category_id
                   JOIN code_detail p ON p.detail_id=d.parent_detail_id
                   WHERE c.category_code='COST_CATEGORY' AND p.detail_code IN ('MATERIAL','LABOR','POST_HARVEST','LOGISTICS','ETC')
                   AND d.detail_code <> 'LAND_RENT_COST'  -- rent is only valid on leased fields
                   ORDER BY d.detail_code""")
    cost_details = cur.fetchall()  # (detail_id, class code)

    # ---- fields and crop cycles -------------------------------------------------------------------------------
    field_rows: list[tuple[Any, ...]] = []
    for f in range(N_FARMS):
        n_fields = 50 if f == 0 else 2
        for k in range(n_fields):
            field_rows.append((farm_ids[f], f"F{f:03d}{k:02d}", f"성능필지{f:03d}-{k:02d}", uid(f), "OWNED"))
    ex(cur, "INSERT INTO field (farm_business_id, field_code, name, owner_id, ownership_type) VALUES %s", field_rows)
    cur.execute("SELECT field_id, farm_business_id, field_code FROM field ORDER BY field_code")
    fields = cur.fetchall()
    by_farm: dict[str, list[tuple[str, str]]] = {}
    for fid, fb, code in fields:
        by_farm.setdefault(str(fb), []).append((str(fid), code))
    cycle_rows: list[tuple[Any, ...]] = []
    cycles_of_farm: dict[int, list[str]] = {}
    for f in range(N_FARMS):
        flist = by_farm[farm_ids[f]]
        total = BIG_FARM_CYCLES if f == 0 else SMALL_FARM_CYCLES
        for j in range(total):
            fid, fcode = flist[j % len(flist)]
            seq = j // len(flist) + 1
            crop_id, crop_code = crops[j % len(crops)]
            vid, vcode = varieties[str(crop_id)]
            cid = f"{SEASON_YEAR}-{fcode}-{crop_code}-{vcode}-TRANSPLANT_GENERAL-{seq:04d}"
            cycles_of_farm.setdefault(f, []).append(cid)
            cycle_rows.append((cid, farm_ids[f], fid, SEASON_YEAR, crop_id, vid, "TRANSPLANT_GENERAL", seq, 3000,
                               "HARVESTED", dt.date(SEASON_YEAR, 4, 1), 6000, 12000000))
    ex(cur, """INSERT INTO crop_cycle (crop_cycle_id, farm_business_id, field_id, season_year, crop_id, variety_id,
                 cultivation_type, cycle_seq, cultivation_area_m2, status, planned_start_date, target_harvest_qty,
                 target_revenue_amount) VALUES %s""", cycle_rows)

    # worker assignment (FIELD_WORKER sees assigned cycles only): 5 workers share the big farm's cycles
    fw = [i for i, r in LOAD_ROLES if r == "FIELD_WORKER"]
    ex(cur, "INSERT INTO field_assignment (crop_cycle_id, user_id) VALUES %s",
       [(cid, app_id[uid(fw[(n + k) % len(fw)])]) for n, cid in enumerate(cycles_of_farm[0]) for k in range(2)])

    # ---- volume rows by SQL ---------------------------------------------------------------------------------------
    cur.execute("CREATE TEMP TABLE _cyc AS SELECT crop_cycle_id AS cid, farm_business_id AS fb, "
                "row_number() OVER (PARTITION BY farm_business_id ORDER BY crop_cycle_id) AS rn, "
                "(farm_business_id = %s::uuid) AS big FROM crop_cycle", (farm_ids[0],))
    fw_ids = [str(app_id[uid(i)]) for i in fw]
    cur.execute("CREATE TEMP TABLE _fw (n int, uid uuid)")
    ex(cur, "INSERT INTO _fw VALUES %s", [(n, u) for n, u in enumerate(fw_ids)])
    cur.execute("CREATE TEMP TABLE _wc (n int, id uuid)")
    ex(cur, "INSERT INTO _wc VALUES %s", [(n, w) for n, w in enumerate(work_codes)])
    cur.execute("CREATE TEMP TABLE _cd (n int, id uuid, cls text)")
    ex(cur, "INSERT INTO _cd VALUES %s", [(n, a, b) for n, (a, b) in enumerate(cost_details)])
    wc_n, cd_n = len(work_codes), len(cost_details)

    lap("entities")
    # work plans: big farm 15 per cycle, others 6
    cur.execute(f"""INSERT INTO work_plan (crop_cycle_id, work_code_id, planned_date, status, assignee_id)
        SELECT c.cid, (SELECT id FROM _wc WHERE n = (g % {wc_n})), DATE '{SEASON_YEAR}-03-01' + (g * 13 % 270),
               CASE WHEN g % 5 = 0 THEN 'PLANNED' WHEN g % 5 = 1 THEN 'DELAYED' ELSE 'COMPLETED' END,
               (SELECT uid FROM _fw WHERE n = (g % {len(fw_ids)}))
          FROM _cyc c, LATERAL generate_series(1, CASE WHEN c.big THEN 15 ELSE 6 END) g""")
    lap("work_plan")
    # work logs: big 40 per cycle, others 10
    cur.execute(f"""INSERT INTO work_log (crop_cycle_id, work_code_id, user_id, log_date, details, category)
        SELECT c.cid, (SELECT id FROM _wc WHERE n = (g % {wc_n})), (SELECT uid FROM _fw WHERE n = (g % {len(fw_ids)})),
               DATE '{SEASON_YEAR}-03-01' + (g * 7 % 270), 'perf seed ' || g, 'FIELD_WORK'
          FROM _cyc c, LATERAL generate_series(1, CASE WHEN c.big THEN 40 ELSE 10 END) g""")
    lap("work_log")
    # labor usage: every 4th work log of the big farm
    cur.execute("""INSERT INTO labor_usage (work_log_id, labor_type, paid_yn, work_hours, work_days, unit_rate_amount,
                                            cash_cost_amount, management_cost_amount, pay_basis)
        SELECT w.work_log_id, CASE WHEN r % 2 = 0 THEN 'HIRED' ELSE 'FAMILY' END, (r % 2 = 0), 8, 1, 150000,
               CASE WHEN r % 2 = 0 THEN 150000 ELSE 0 END, 150000, 'DAY'
          FROM (SELECT work_log_id, row_number() OVER () AS r FROM work_log) w WHERE w.r % 4 = 0""")
    lap("labor_usage")
    # cost logs: big 30 per cycle, heavy cycles (rn <= HEAVY) 1500, others 8
    cur.execute(f"""INSERT INTO cost_log (crop_cycle_id, cost_category, cost_detail_code_id, cost_origin, amount, incurred_date,
                                          recognition_basis)
        SELECT c.cid, d.cls, d.id, 'DIRECT', 10000 + (g % 97) * 1000, DATE '{SEASON_YEAR}-03-01' + (g % 270),
               CASE WHEN g % 3 = 0 THEN 'MANAGEMENT' ELSE 'CASH' END
          FROM _cyc c,
               LATERAL generate_series(1, CASE WHEN c.big AND c.rn <= {HEAVY_CYCLES} THEN 1500 WHEN c.big THEN 30 ELSE 8 END) g
               JOIN _cd d ON d.n = (g % {cd_n})""")
    lap("cost_log")
    # harvest: big 3 per cycle, others 1
    cur.execute(f"""INSERT INTO harvest_log (crop_cycle_id, user_id, harvest_date, raw_harvest_qty, marketable_qty, non_marketable_qty)
        SELECT c.cid, (SELECT uid FROM _fw WHERE n = 0), DATE '{SEASON_YEAR}-10-01' + g, 1000, 900, 100
          FROM _cyc c, LATERAL generate_series(1, CASE WHEN c.big THEN 3 ELSE 1 END) g""")
    lap("harvest")
    # sales: big 4 per cycle (heavy 150, 10 kg each so the total stays below the harvest), others 2; half CONFIRMED
    owner0 = str(app_id[uid(0)])
    approver = str(app_id[uid(205)])
    cur.execute(f"""INSERT INTO sales_log (crop_cycle_id, sold_qty, unit_price_amount, sales_amount, buyer_name, sales_channel,
                                           sold_at, approval_status, approved_by, created_by)
        SELECT c.cid, CASE WHEN c.big AND c.rn <= {HEAVY_CYCLES} THEN 10 ELSE 100 END, 2000 + (g % 7) * 100,
               CASE WHEN c.big AND c.rn <= {HEAVY_CYCLES} THEN 10 ELSE 100 END * (2000 + (g % 7) * 100), 'perf buyer ' || (g % 9),
               (ARRAY['DIRECT','WHOLESALE_MARKET','AUCTION_MARKET','ONLINE'])[1 + g % 4],
               DATE '{SEASON_YEAR}-10-05' + (g % 60),
               CASE WHEN g % 2 = 0 THEN 'CONFIRMED' ELSE 'PENDING' END,
               CASE WHEN g % 2 = 0 THEN '{approver}'::uuid END, '{owner0}'::uuid
          FROM _cyc c, LATERAL generate_series(1, CASE WHEN c.big AND c.rn <= {HEAVY_CYCLES} THEN 150 WHEN c.big THEN 4 ELSE 2 END) g""")
    cur.execute(f"""INSERT INTO settlement_log (sales_log_id, commission_amount, transport_cost_amount, other_deduction_amount,
                                               settlement_amount, approval_status, approved_by, created_by)
        SELECT s.sales_log_id, s.sales_amount * 0.03, 5000, 0, s.sales_amount - s.sales_amount * 0.03 - 5000,
               'CONFIRMED', '{approver}'::uuid, '{owner0}'::uuid
          FROM sales_log s WHERE s.approval_status = 'CONFIRMED'""")
    cur.execute(f"""INSERT INTO payment_log (settlement_log_id, paid_amount, paid_at, payment_method, created_by)
        SELECT settlement_log_id, settlement_amount, DATE '{SEASON_YEAR}-11-15', 'TRANSFER', '{owner0}'::uuid
          FROM settlement_log WHERE random() < 0.7""")
    lap("sales_settlement_payment")
    # audit and access trails (NFR-10 monthly volume, order of magnitude only)
    cur.execute("""INSERT INTO audit_log (entity_type, entity_id, action_type, performed_by, reason, actor_role)
        SELECT 'work_log', work_log_id, 'CREATE', user_id, NULL, 'FIELD_WORKER' FROM work_log""")
    cur.execute("""INSERT INTO audit_log (entity_type, entity_id, action_type, performed_by, reason, actor_role)
        SELECT 'cost_log', cost_log_id, 'CREATE', %s::uuid, NULL, 'FARM_OWNER' FROM cost_log""", (owner0,))
    cur.execute("""INSERT INTO access_log (user_id, login_identifier, action_code, client_ip)
        SELECT u.app_user_id, u.user_id, 'LOGIN_SUCCESS', '127.0.0.1' FROM app_user u, generate_series(1, 20) g""")
    lap("audit_access")
    # unread notifications for the load users of the big farm
    cur.execute("""SELECT column_name FROM information_schema.columns WHERE table_name='notification_log'
                   AND table_schema=current_schema() AND is_nullable='NO' AND column_default IS NULL""")
    required = [r[0] for r in cur.fetchall()]
    if set(required) <= {"recipient_user_id", "trigger_domain", "notification_type", "type", "message", "occurred_at", "user_id", "level"}:
        cur.execute(f"""INSERT INTO notification_log (recipient_user_id, trigger_domain, notification_type, type, message, occurred_at)
            SELECT u.app_user_id, 'DOM-04', 'PLAN_OVERDUE', 'PLAN_OVERDUE', 'perf notice ' || g, now()
              FROM app_user u, generate_series(1, 60) g WHERE u.user_id IN ({",".join("'" + uid(i) + "'" for i, _ in LOAD_ROLES)})""")
    conn.commit()
    lap("commit")
    cur.close()
    conn.close()
    cds: dict[str, str] = {}
    for did, cls in cost_details:
        cds.setdefault(cls, str(did))
    sorted_big = sorted(cycles_of_farm[0])
    fw_assigned = {uid(fw[i]): [cid for n, cid in enumerate(cycles_of_farm[0]) if i in ((n) % len(fw), (n + 1) % len(fw))]
                   for i in range(len(fw))}
    return {"timing": timing, "cost_detail_by_class": cds, "fw_assigned": fw_assigned,
        "password": password, "farm_big": farm_ids[0], "farm_ids": farm_ids,
        "cycles_big": sorted_big, "heavy_cycles": sorted_big[:HEAVY_CYCLES],
        "other_cycles": [c for f in range(1, N_FARMS) for c in cycles_of_farm[f]],
        "load_users": [{"user_id": uid(i), "role": r} for i, r in LOAD_ROLES],
        "crop_ids": [str(c[0]) for c in crops], "work_code_ids": [str(w) for w in work_codes],
        "cost_detail_ids": [str(a) for a, _ in cost_details],
        "fields_big": [f for f, _ in by_farm[farm_ids[0]]],
    }


def recalc_profit(schema: str, cycle_ids: list[str]) -> float:
    """Fill ``profit_summary`` with the application's own function (one transaction per cycle, like a request)."""
    import time

    from app.core.config import Settings
    from app.core.db import build_engine
    from app.db.conn import load_env
    from app.modules.profit import recalculate_profit_summary

    import os
    load_env()
    eng = build_engine(Settings(database_url=os.environ["DATABASE_URL"], dev_schema=schema,
                                jwt_secret_key=secrets.token_urlsafe(48)))
    t0 = time.perf_counter()
    for cid in cycle_ids:
        with eng.begin() as conn:
            recalculate_profit_summary(conn, cid)
    eng.dispose()
    return time.perf_counter() - t0


def db_size(schema: str) -> dict[str, Any]:
    from app.db.conn import admin_connect

    conn = admin_connect(schema)
    cur = conn.cursor()
    cur.execute("""SELECT coalesce(sum(pg_total_relation_size(c.oid)), 0) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                   WHERE n.nspname=%s AND c.relkind IN ('r','m','t')""", (schema,))
    total = int(cur.fetchone()[0])
    cur.execute("""SELECT c.relname, pg_total_relation_size(c.oid), c.reltuples::bigint FROM pg_class c
                   JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=%s AND c.relkind='r'
                   ORDER BY 2 DESC LIMIT 8""", (schema,))
    top = [(r[0], int(r[1]), int(r[2])) for r in cur.fetchall()]
    counts = {}
    for t in ("app_user", "farm_business", "crop_cycle", "work_log", "cost_log", "sales_log", "settlement_log", "payment_log",
              "harvest_log", "audit_log", "profit_summary", "notification_log"):
        cur.execute(f"SELECT count(*) FROM {t}")  # noqa: S608 - fixed table names
        counts[t] = int(cur.fetchone()[0])
    conn.close()
    return {"total_bytes": total, "top_tables": top, "row_counts": counts}
