"""Real-backend driver of the axe sweep (WO-505, qa harness; not a test). lock -> throwaway schema test_<hex> (farm_db public untouched) -> World seed
(one farm, one member per role, rows for every W1-W4 object) -> uvicorn 127.0.0.1:8000 -> Playwright spec a11y_all_screens.real.ts on desktop and mobile
-> DROP -> unlock. Usage: python docs/orchestration/results/QA-WO-505-axe-real-driver.py <junit file name under reports/> [PW_PORT]
Passwords and the JWT key exist only in the process environment. Writes outside the repo: a temp folder (generated Playwright config)."""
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

ROOT = pathlib.Path(__file__).resolve().parents[3]
SCRATCH = pathlib.Path(tempfile.mkdtemp(prefix="w505axe_"))
for p in (ROOT / "backend", ROOT / "tests" / "backend", ROOT / "tests" / "qa"):
    sys.path.insert(0, str(p))
os.chdir(ROOT / "backend")
from app.db.conn import admin_connect, drop_schema, load_env  # noqa: E402

load_env()
from app.db.devschema import create_dev_schema  # noqa: E402

JUNIT = sys.argv[1]
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 5204
LOCK = ROOT / "reports" / "real-backend-8000.lock"


def config() -> pathlib.Path:
    p = SCRATCH / "pw.axe.config.ts"
    p.write_text(f"""import {{ defineConfig, devices }} from 'D:/WKS/crop-data-twin-platform/frontend/node_modules/@playwright/test'
export default defineConfig({{
  testDir: 'D:/WKS/crop-data-twin-platform/tests/frontend/e2e/nfr', testMatch: '**/a11y_all_screens.real.ts', timeout: 600000,
  outputDir: 'D:/WKS/crop-data-twin-platform/frontend/test-results/qa-WO-505-axe', forbidOnly: true, workers: 1,
  reporter: [['list'], ['junit', {{ outputFile: 'D:/WKS/crop-data-twin-platform/reports/{JUNIT}' }}]],
  use: {{ baseURL: 'http://127.0.0.1:{PORT}', locale: 'ko-KR' }},
  webServer: {{ command: 'npx vite --port {PORT} --strictPort --host 127.0.0.1', url: 'http://127.0.0.1:{PORT}/login', reuseExistingServer: false, timeout: 60000, cwd: 'D:/WKS/crop-data-twin-platform/frontend' }},
  projects: [
    {{ name: 'desktop-chromium', use: {{ ...devices['Desktop Chrome'], viewport: {{ width: 1280, height: 800 }} }} }},
    {{ name: 'mobile-chromium', use: {{ ...devices['Desktop Chrome'], viewport: {{ width: 390, height: 844 }}, hasTouch: true, isMobile: true }} }},
  ],
}})
""", encoding="utf-8")
    return p


def main() -> int:
    if LOCK.exists():
        print("8000 is locked by another WO:", LOCK.read_text(encoding="utf-8")[:80])
        return 3
    LOCK.write_text(f"WO-505 {dt.datetime.now().isoformat(timespec='seconds')}", encoding="utf-8")
    cfg = config()
    schema = create_dev_schema()
    server = None
    rc = 1
    try:
        from fastapi.testclient import TestClient
        import test_permission_matrix as PM
        from app.core.config import Settings
        from app.core.db import build_engine
        from app.main import create_app

        conn = admin_connect(schema)
        conn.autocommit = True
        key = secrets.token_urlsafe(48)
        settings = Settings(database_url=os.environ["DATABASE_URL"], dev_schema=schema, jwt_secret_key=key)
        engine = build_engine(settings)
        app = create_app(settings=settings, engine=engine)
        world = PM.World(app, TestClient(app, raise_server_exceptions=False), conn, schema)
        users = {r: {"user_id": u["user_id"], "password": u["plain_password"]} for r, u in world.users.items()}
        engine.dispose()
        conn.close()
        env = dict(os.environ)
        env.update({"DEV_SCHEMA": schema, "JWT_SECRET_KEY": key, "PYTHONPATH": str(ROOT / "backend")})
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:create_app", "--factory", "--host", "127.0.0.1", "--port", "8000"],
                                  cwd=str(ROOT / "backend"), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health", timeout=2)
                break
            except Exception:
                time.sleep(1)
        else:
            print("uvicorn did not start")
            return 2
        penv = dict(os.environ)
        penv["E2E_USERS_JSON"] = json.dumps({"users": users})
        penv.pop("VITE_API_MOCK", None)
        rc = subprocess.call(["npx.cmd", "playwright", "test", "-c", str(cfg)], cwd=str(ROOT / "frontend"), env=penv)
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except Exception:
                server.kill()
        drop_schema(schema)
        LOCK.unlink(missing_ok=True)
        print("dev schema dropped:", schema)
    return rc


sys.exit(main())
