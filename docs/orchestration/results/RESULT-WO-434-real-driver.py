"""WO-434 real-backend driver (outside the repo): throwaway schema, throwaway users (random passwords, env only), uvicorn on 8000, Playwright profit_loss.real.ts, DROP."""
from __future__ import annotations
import datetime as dt, json, os, pathlib, secrets, subprocess, sys, time, urllib.error, urllib.request
ROOT = pathlib.Path(r"D:\WKS\crop-data-twin-platform")
SCRATCH = pathlib.Path(__file__).parent
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "tests" / "backend"))
os.chdir(ROOT / "backend")
from app.db.conn import admin_connect, drop_schema, load_env
load_env()
from app.db.devschema import create_dev_schema
from factories.db_rows import RowFactory
from factories.memberships import add_membership
from factories.users import create_user

APP = '''
from app.main import create_app
def make():
    return create_app()
'''
PORT = 5191
def config():
    p = SCRATCH / "pw.w434.config.ts"
    p.write_text(f"""import {{ defineConfig, devices }} from 'D:/WKS/crop-data-twin-platform/frontend/node_modules/@playwright/test'
export default defineConfig({{
  testDir: 'D:/WKS/crop-data-twin-platform/tests/frontend/e2e/profit/real',
  testMatch: '**/profit_loss.real.ts',
  outputDir: 'D:/WKS/crop-data-twin-platform/test-results-w434',
  forbidOnly: true, workers: 1,
  reporter: [['list'], ['junit', {{ outputFile: 'D:/WKS/crop-data-twin-platform/reports/junit-fe-real-WO-434-profit-loss.xml' }}]],
  use: {{ baseURL: 'http://127.0.0.1:{PORT}', locale: 'ko-KR' }},
  webServer: {{ command: 'npx vite --port {PORT} --strictPort --host 127.0.0.1', url: 'http://127.0.0.1:{PORT}/login', reuseExistingServer: false, timeout: 60000, cwd: 'D:/WKS/crop-data-twin-platform/frontend' }},
  projects: [{{ name: 'desktop-chromium', use: {{ ...devices['Desktop Chrome'], viewport: {{ width: 1280, height: 800 }} }} }}],
}})
""", encoding="utf-8")
    return p
pw = lambda: "Pw-" + secrets.token_hex(8) + "-1aA"

def seed(conn, schema):
    rf = RowFactory(conn, schema); cur = conn.cursor(); creds = {}
    def mk(key, role):
        p = pw(); row = create_user(conn, password=p, role=role)
        creds[key] = {"user_id": row["user_id"], "password": p}
        cur.execute("UPDATE app_user SET phone_verified_at = now() WHERE app_user_id = %s", (row["app_user_id"],))
        return row
    owner = mk("OWNER", "FARM_OWNER")
    farm = rf.insert("farm_business", representative_user_id=owner["user_id"]); fid = farm["farm_business_id"]
    add_membership(conn, owner, fid, "FARM_OWNER")
    worker = mk("WORKER", "FIELD_WORKER"); add_membership(conn, worker, fid, "FIELD_WORKER")
    cur.execute("SELECT d.detail_id FROM code_detail d JOIN code_category k USING (category_id) WHERE k.category_group='DISASTER_TYPE' AND d.detail_code='TYPHOON'")
    typhoon = cur.fetchone()[0]
    def cycle():
        f = rf.insert("field", farm_business_id=fid)
        c = rf.insert("crop_cycle", farm_business_id=fid, field_id=f["field_id"], status="IN_PROGRESS")
        rf.insert("harvest_log", crop_cycle_id=c["crop_cycle_id"], harvest_date="2027-09-30", raw_harvest_qty=1000, marketable_qty=900, moisture_percent=15)
        rf.insert("cost_log", crop_cycle_id=c["crop_cycle_id"], cost_category="ETC", cost_origin="DIRECT", amount=1100000, recognition_basis="MANAGEMENT", incurred_date="2027-05-10")
        return c, f
    lossy, lf = cycle(); plain, _ = cycle()
    lot = rf.insert("storage_lot", crop_cycle_id=lossy["crop_cycle_id"], initial_qty=500, unit="kg", stored_at=dt.date(2027, 10, 10))
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="INBOUND", txn_qty=500, txn_date=dt.date(2027, 10, 10))
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="LOSS", txn_qty=50, txn_date=dt.date(2027, 10, 11))
    rf.insert("disaster_log", crop_cycle_id=lossy["crop_cycle_id"], field_id=lf["field_id"], disaster_detail_id=typhoon, start_date=dt.date(2027, 8, 10), damaged_area_m2=100, estimated_loss_amount=250000)
    cur.close()
    return {"users": creds, "ids": {"farm": str(fid), "cycle_lossy": lossy["crop_cycle_id"], "cycle_plain": plain["crop_cycle_id"]}}

def main():
    (SCRATCH / "driver_app.py").write_text(APP, encoding="utf-8"); cfg = config()
    schema = create_dev_schema(); print("dev schema created:", schema)
    server = None; rc = 1
    try:
        conn = admin_connect(schema); conn.autocommit = True
        payload = seed(conn, schema); conn.close()
        env = dict(os.environ); env.update({"DEV_SCHEMA": schema, "JWT_SECRET_KEY": secrets.token_urlsafe(48), "PYTHONPATH": str(ROOT / "backend")})
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "driver_app:make", "--factory", "--app-dir", str(SCRATCH), "--host", "127.0.0.1", "--port", "8000"], cwd=str(ROOT / "backend"), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try: urllib.request.urlopen("http://127.0.0.1:8000/api/v1/auth/otp-provider-notice", timeout=2)
            except urllib.error.HTTPError: break
            except Exception: time.sleep(1); continue
            break
        else:
            print("uvicorn did not start"); return 2
        penv = dict(os.environ); penv["E2E_USERS_JSON"] = json.dumps(payload); penv.pop("VITE_API_MOCK", None)
        rc = subprocess.call(["npx.cmd", "playwright", "test", "-c", str(cfg)], cwd=str(ROOT / "frontend"), env=penv)
    finally:
        if server is not None:
            server.terminate()
            try: server.wait(timeout=10)
            except Exception: server.kill()
        drop_schema(schema); print("dev schema dropped:", schema)
    return rc
sys.exit(main())
