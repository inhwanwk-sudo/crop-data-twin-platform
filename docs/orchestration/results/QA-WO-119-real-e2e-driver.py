"""WO-119 real-backend E2E driver (kept outside the repository). One session per call:
   python w119_real.py account|global|master|invitation|farm
Creates a throwaway dev schema (test_<hex>), seeds throwaway users (random passwords, process env only), starts uvicorn
with a test SMS sender on 8000, runs the Playwright *.real.ts specs, stops uvicorn and DROPs the schema. Never prints secrets."""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(r"D:\WKS\crop-data-twin-platform")
SCRATCH = pathlib.Path(__file__).parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests" / "backend"))
os.chdir(ROOT / "backend")

from app.db.conn import admin_connect, drop_schema, load_env  # noqa: E402

load_env()
from app.db.devschema import create_dev_schema  # noqa: E402
from factories.db_rows import RowFactory  # noqa: E402
from factories.memberships import add_membership  # noqa: E402
from factories.users import create_user  # noqa: E402

KIND = sys.argv[1]
APP = '''
from app.main import create_app
from app.integrations.sms import StubSmsSender


def make():
    app = create_app()
    app.state.sms_sender = StubSmsSender()

    @app.get("/__test/otp/{phone}")
    def last(phone: str):
        return {"code": app.state.sms_sender.last_code(phone)}

    return app
'''
PORTS = {"account": 5191, "global": 5192, "master": 5193, "invitation": 5194, "farm": 5195, "menu": 5196}
DIRS = {"account": "account/real", "global": "account/real", "master": "master/real", "invitation": "invitation/real", "farm": "farm_business/real", "menu": "menu/real"}
MATCH = {"account": "account_real.real.ts", "global": "global_real.real.ts", "master": "*.real.ts", "invitation": "*.real.ts", "farm": "*.real.ts", "menu": "*.real.ts"}


def config() -> pathlib.Path:
    port = PORTS[KIND]
    p = SCRATCH / f"pw.w119.{KIND}.config.ts"
    p.write_text(f"""import {{ defineConfig, devices }} from 'D:/WKS/crop-data-twin-platform/frontend/node_modules/@playwright/test'
export default defineConfig({{
  testDir: 'D:/WKS/crop-data-twin-platform/tests/frontend/e2e/{DIRS[KIND]}',
  testMatch: '**/{MATCH[KIND]}',
  outputDir: 'D:/WKS/crop-data-twin-platform/test-results-w119-{KIND}',
  forbidOnly: true, workers: 1,
  reporter: [['list'], ['junit', {{ outputFile: 'D:/WKS/crop-data-twin-platform/reports/w119/real-{KIND}.xml' }}]],
  use: {{ baseURL: 'http://127.0.0.1:{port}', locale: 'ko-KR' }},
  webServer: {{ command: 'npx vite --port {port} --strictPort --host 127.0.0.1', url: 'http://127.0.0.1:{port}/login', reuseExistingServer: false, timeout: 60000, cwd: 'D:/WKS/crop-data-twin-platform/frontend' }},
  projects: [{{ name: 'desktop-chromium', use: {{ ...devices['Desktop Chrome'], viewport: {{ width: 1280, height: 800 }} }} }}],
}})
""", encoding="utf-8")
    return p


def pw() -> str:
    return "Pw-" + secrets.token_hex(8) + "-1aA"


def seed(conn, schema) -> dict:
    rf = RowFactory(conn, schema)
    cur = conn.cursor()
    creds: dict[str, dict] = {}
    extra: dict = {}

    def mk(key, role, **kw):
        p = pw()
        row = create_user(conn, password=p, role=role, **kw)
        creds[key] = {"user_id": row["user_id"], "password": p}
        digits = row["phone_number"]
        cur.execute("UPDATE app_user SET phone_verified_at = now() WHERE app_user_id = %s", (row["app_user_id"],))
        creds[key]["phone"] = f"{digits[:3]}-{digits[3:7]}-{digits[7:]}"
        return row

    if KIND == "account":
        owner = mk("OWNER", "FARM_OWNER")
        farm_a = rf.insert("farm_business", representative_user_id=owner["user_id"])
        add_membership(conn, owner, farm_a["farm_business_id"], "FARM_OWNER")
        worker = mk("WORKER", "FIELD_WORKER")
        add_membership(conn, worker, farm_a["farm_business_id"], "FIELD_WORKER")
        sa = mk("SYSADMIN", "SYS_ADMIN")
        rep2 = mk("REP2", "FARM_OWNER")
        farm_b = rf.insert("farm_business", representative_user_id=rep2["user_id"])
        add_membership(conn, rep2, farm_b["farm_business_id"], "FARM_OWNER")
        add_membership(conn, sa, farm_b["farm_business_id"], "SYS_ADMIN")
        mk("TAKEN", "FARM_OWNER")
        mk("LOCKED", "FARM_OWNER", failed_login_count=5, locked_until=dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1))
        temp = mk("TEMP", "FARM_OWNER")
        add_membership(conn, temp, farm_a["farm_business_id"], "FARM_MANAGER")
        cur.execute("UPDATE app_user SET must_change_password = TRUE WHERE app_user_id = %s", (temp["app_user_id"],))
    elif KIND in ("global", "farm"):
        admin = mk("ADMIN", "SYS_ADMIN")
        admin_m = mk("ADMIN_M", "SYS_ADMIN")
        owner = mk("OWNER", "FARM_OWNER")
        am = mk("AM", "ACCOUNT_MANAGER")
        member = mk("MEMBER", "FIELD_WORKER")
        noaff = mk("NOAFF", "FARM_OWNER")
        creds["ACCOUNT_MANAGER"] = creds["AM"]
        creds["SYS_ADMIN"] = creds["ADMIN_M"]
        a = rf.insert("farm_business", business_name="실연동 1농장", business_type="INDIVIDUAL_FARMER", representative_user_id=owner["user_id"])["farm_business_id"]
        j = rf.insert("farm_business", business_name="실연동 공동영농", business_type="JOINT_FARMING_ORG", representative_user_id=owner["user_id"])["farm_business_id"]
        farms = [a, j]
        if KIND == "farm":
            farms.append(rf.insert("farm_business", business_name="실연동 준비농장", business_type="FARM_STARTUP_PREP", representative_user_id=owner["user_id"])["farm_business_id"])
        for f in farms:
            add_membership(conn, owner, f, "FARM_OWNER")
        add_membership(conn, am, a, "ACCOUNT_MANAGER")
        add_membership(conn, am, j, "ACCOUNT_MANAGER")
        add_membership(conn, member, a, "FIELD_WORKER")
        add_membership(conn, admin_m, a, "SYS_ADMIN")
        extra["member_app_user_id"] = str(member["app_user_id"])
    elif KIND in ("master", "menu"):
        farm = rf.insert("farm_business")
        for who in ("FARM_OWNER", "SYS_ADMIN", "FARM_MANAGER", "FIELD_WORKER"):
            u = mk(who, who)
            add_membership(conn, u, farm["farm_business_id"], who)
    elif KIND == "invitation":
        farm = rf.insert("farm_business", business_name="무안 영농조합 시험농장")
        for key, role, fr in (("OWNER", "FARM_OWNER", "FARM_OWNER"), ("AM", "ACCOUNT_MANAGER", "ACCOUNT_MANAGER"), ("INVITEE", "FIELD_WORKER", None),
                              ("INVITEE2", "CONSULTANT", None), ("NEWBIE", "FARM_MANAGER", None), ("STRANGER", "FIELD_WORKER", None),
                              ("SYSADMIN", "SYS_ADMIN", "SYS_ADMIN")):
            u = mk(key, role)
            if fr:
                add_membership(conn, u, farm["farm_business_id"], fr)
    cur.close()
    return {"users": creds, **extra}


def main() -> int:
    (SCRATCH / "driver_app.py").write_text(APP, encoding="utf-8")
    cfg = config()
    schema = create_dev_schema()
    print("dev schema created:", schema)
    server = None
    rc = 1
    try:
        conn = admin_connect(schema)
        conn.autocommit = True
        payload = seed(conn, schema)
        conn.close()
        env = dict(os.environ)
        env.update({"DEV_SCHEMA": schema, "JWT_SECRET_KEY": secrets.token_urlsafe(48), "PYTHONPATH": str(ROOT / "backend")})
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "driver_app:make", "--factory", "--app-dir", str(SCRATCH), "--host", "127.0.0.1", "--port", "8000"],
                                  cwd=str(ROOT / "backend"), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                urllib.request.urlopen("http://127.0.0.1:8000/api/v1/auth/otp-provider-notice", timeout=2)
            except urllib.error.HTTPError:
                break
            except Exception:
                time.sleep(1)
                continue
            break
        else:
            print("uvicorn did not start")
            return 2
        penv = dict(os.environ)
        penv["E2E_USERS_JSON"] = json.dumps(payload)
        penv.pop("VITE_API_MOCK", None)
        rc = subprocess.call(["npx.cmd", "playwright", "test", "-c", str(cfg), "--reporter=list"], cwd=str(ROOT / "frontend"), env=penv)
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except Exception:
                server.kill()
        drop_schema(schema)
        print("dev schema dropped:", schema)
    return rc


sys.exit(main())
