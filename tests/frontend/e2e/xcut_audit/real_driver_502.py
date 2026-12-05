"""Real-backend driver of the WO-502 audit spec (a copy of the WO-503 smoke driver pattern; this one lives in xcut_audit). Not a test (pytest and Playwright do not collect it).
lock -> throwaway schema ``test_<hex>`` (farm_db public is never touched) -> seed -> uvicorn on 127.0.0.1:8000 -> Playwright spec -> DROP -> unlock.
Usage: ``python tests/frontend/e2e/xcut_audit/real_driver_502.py <spec file in this folder> <junit file name under reports/>`` (needs the .env variable NAMES of backend/app/db:
DATABASE_URL, TEST_DB_ADMIN_URL, JWT secret is generated per run). Passwords and the JWT key live only in the process environment, never in a file.
The only file it writes outside the repo is a temporary folder (generated Playwright config, API factory, OTP stub output)."""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[4]
SCRATCH = pathlib.Path(tempfile.mkdtemp(prefix="w502drv_"))
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "tests" / "backend"))
os.chdir(ROOT / "backend")
from app.db.conn import admin_connect, drop_schema, load_env

load_env()
from app.db.devschema import create_dev_schema
from factories.db_rows import RowFactory
from factories.memberships import add_membership
from factories.users import create_user

SPEC, JUNIT = sys.argv[1], sys.argv[2]
LOCK = ROOT / "reports" / "real-backend-8000.lock"
PORT = 5207
APP = '''
import json, os
from app.integrations.sms import StubSmsSender
class FileSms(StubSmsSender):
    def send_otp(self, phone_number, code, ttl_seconds):
        super().send_otp(phone_number, code, ttl_seconds)
        p = os.environ["E2E_OTP_FILE"]
        try:
            d = json.load(open(p))
        except Exception:
            d = {}
        d[phone_number] = code
        json.dump(d, open(p, "w"))
def _everywhere(module, name, replacement):
    import sys
    original = getattr(module, name)
    for mod in list(sys.modules.values()):
        if mod is not None and getattr(mod, "__name__", "").startswith("app.") and getattr(mod, name, None) is original:
            setattr(mod, name, replacement)
def make():
    from app.main import create_app
    mutate = os.environ.get("W5_MUTATE", "")
    if mutate == "distinct":  # proof that the spec detects a switched-off rule (WO-503 item 4); never set in a normal run
        from app.core import permissions
        _everywhere(permissions, "require_distinct_actors", lambda a, b: None)
    elif mutate == "close":
        from app.core import close_guard
        _everywhere(close_guard, "assert_open", lambda *a, **k: None)
    elif mutate == "replay":
        from app.core import idempotency as idem
        import uuid
        orig = idem.IdempotencyStore.begin
        idem.IdempotencyStore.begin = lambda self, u, k, m, p, h, n: orig(self, u, k + uuid.uuid4().hex, m, p, h, n)
    app = create_app()
    app.state.sms_sender = FileSms()
    return app
'''

def config():
    p = SCRATCH / "pw.w502.config.ts"
    p.write_text(f"""import {{ defineConfig, devices }} from '{(ROOT / "frontend" / "node_modules" / "@playwright" / "test").as_posix()}'
export default defineConfig({{
  testDir: '{(ROOT / "tests" / "frontend" / "e2e" / "xcut_audit").as_posix()}',
  testMatch: '**/{SPEC}',
  outputDir: '{(ROOT / "test-results" / "WO-502").as_posix()}',
  timeout: 180000, forbidOnly: true, workers: 1,
  reporter: [['list'], ['junit', {{ outputFile: '{(ROOT / "reports" / JUNIT).as_posix()}' }}]],
  use: {{ baseURL: 'http://127.0.0.1:{PORT}', locale: 'ko-KR' }},
  webServer: {{ command: 'npx vite --port {PORT} --strictPort --host 127.0.0.1', url: 'http://127.0.0.1:{PORT}/login', reuseExistingServer: false, timeout: 60000, cwd: '{(ROOT / "frontend").as_posix()}' }},
  projects: [{{ name: 'desktop-chromium', use: {{ ...devices['Desktop Chrome'], viewport: {{ width: 1280, height: 800 }} }} }}],
}})
""", encoding="utf-8")
    return p
pw = lambda: "Pw-" + secrets.token_hex(8) + "-1aA"

def seed(conn, schema):
    """One farm (operational account) with OWNER, ACCOUNT and a revocable MEMBER; every record the audit needs is made through the API by the spec."""
    rf = RowFactory(conn, schema); cur = conn.cursor(); creds = {}; rows = {}
    def mk(key, role):
        p = pw(); row = create_user(conn, password=p, role=role)
        creds[key] = {"user_id": row["user_id"], "password": p}; rows[key] = row
        cur.execute("UPDATE app_user SET phone_verified_at = now() WHERE app_user_id = %s", (row["app_user_id"],))
        return row
    owner = mk("OWNER", "FARM_OWNER"); mk("ACCOUNT", "ACCOUNT_MANAGER"); member = mk("MEMBER", "SALES_MANAGER")
    farm = rf.insert("farm_business", representative_user_id=owner["user_id"])
    fid = farm["farm_business_id"]
    add_membership(conn, owner, fid, "FARM_OWNER"); add_membership(conn, rows["ACCOUNT"], fid, "ACCOUNT_MANAGER"); add_membership(conn, member, fid, "SALES_MANAGER")
    def code(group, detail):
        cur.execute("SELECT d.detail_id FROM code_detail d JOIN code_category k USING (category_id) WHERE k.category_group=%s AND d.detail_code=%s", (group, detail))
        return str(cur.fetchone()[0])
    cur.execute("SELECT crop_id FROM crop_master WHERE crop_code='RICE' LIMIT 1"); crop = str(cur.fetchone()[0])
    var = rf.insert("crop_variety", crop_id=crop, variety_code="A5" + secrets.token_hex(3).upper())
    wc = rf.insert("work_code")
    out = {"users": creds, "ids": {"farm": str(fid), "crop": crop, "variety": str(var["variety_id"]), "work_code": str(wc["work_code_id"]),
        "cost_code": code("COST_CATEGORY", "OTHER_COST"), "member_name": member["username"]}}
    cur.close()
    return out

def main():
    if LOCK.exists():
        print("LOCK HELD:", LOCK.read_text()); return 3
    LOCK.write_text(f"WO-502 {dt.datetime.now().isoformat(timespec='seconds')}")
    (SCRATCH / "driver_app.py").write_text(APP, encoding="utf-8"); cfg = config()
    schema = None; server = None; rc = 1
    try:
        schema = create_dev_schema(); print("dev schema created:", schema)
        conn = admin_connect(schema); conn.autocommit = True
        payload = seed(conn, schema); conn.close()
        otp_file = SCRATCH / "otp_codes.json"
        if otp_file.exists(): otp_file.unlink()
        env = dict(os.environ); env.update({"DEV_SCHEMA": schema, "JWT_SECRET_KEY": secrets.token_urlsafe(48), "PYTHONPATH": str(ROOT / "backend"), "E2E_OTP_FILE": str(otp_file)})
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "driver_app:make", "--factory", "--app-dir", str(SCRATCH), "--host", "127.0.0.1", "--port", "8000"], cwd=str(ROOT / "backend"), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try: urllib.request.urlopen("http://127.0.0.1:8000/api/v1/auth/otp-provider-notice", timeout=2)
            except urllib.error.HTTPError: break
            except OSError:
                time.sleep(1)
                continue
            break
        else:
            print("uvicorn did not start"); return 2
        penv = dict(os.environ); penv["E2E_USERS_JSON"] = json.dumps(payload); penv["E2E_OTP_FILE"] = str(otp_file); penv.pop("VITE_API_MOCK", None)
        rc = subprocess.call(["npx.cmd", "playwright", "test", "-c", str(cfg)], cwd=str(ROOT / "frontend"), env=penv)
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
        if schema: drop_schema(schema); print("dev schema dropped:", schema)
        LOCK.unlink(missing_ok=True)
    return rc
sys.exit(main())
