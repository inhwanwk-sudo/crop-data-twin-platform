"""Measurement environment helpers (WO-504): server process on port 8104, 20 load-user sessions, process snapshots.

The login limit (20 per minute per IP, ADR-0081, QA-D-001) is NOT bypassed: the 20 load users log in one by one at 4 s
spacing (15 per minute). Tokens live in a temp file outside the repository and never in a log or report.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

PORT = 8104
ROOT = Path(__file__).resolve().parents[3]
BACKEND = ROOT / "backend"
BASE = f"http://127.0.0.1:{PORT}/api/v1"
LOGIN_SPACING_S = 4.0  # 15 logins per minute, below the limit of 20


def http(method: str, path: str, body: Any = None, token: str | None = None, timeout: float = 30.0) -> tuple[int, Any, float]:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed local URL
            raw = r.read()
            code = r.status
    except urllib.error.HTTPError as e:
        raw, code = e.read(), e.code
    dt = time.perf_counter() - t0
    try:
        return code, json.loads(raw or b"null"), dt
    except ValueError:
        return code, None, dt


class Server:
    def __init__(self, schema: str, jwt_key: str, upload_root: Path, workers: int, log_path: Path) -> None:
        from app.db.conn import load_env

        load_env()
        self.env = dict(os.environ)
        self.env.update({"DEV_SCHEMA": schema, "JWT_SECRET_KEY": jwt_key, "UPLOAD_ROOT": str(upload_root), "PYTHONUTF8": "1",
                         "LOG_LEVEL": "warning"})
        self.workers, self.log_path = workers, log_path
        self.proc: subprocess.Popen | None = None

    def start(self, timeout: float = 120.0) -> float:
        t0 = time.perf_counter()
        log = open(self.log_path, "ab")  # noqa: SIM115 - lives as long as the child
        cmd = [sys.executable, "-m", "uvicorn", "app.main:create_app", "--factory", "--host", "127.0.0.1", "--port", str(PORT),
               "--log-level", "warning", "--no-access-log"]
        if self.workers > 1:
            cmd += ["--workers", str(self.workers)]
        self.proc = subprocess.Popen(cmd, cwd=str(BACKEND), env=self.env, stdout=log, stderr=log)
        while time.perf_counter() - t0 < timeout:
            if self.proc.poll() is not None:
                raise RuntimeError(f"server exited with {self.proc.returncode}")
            try:
                if http("GET", "/health", timeout=2.0)[0] == 200:
                    time.sleep(1.5 if self.workers > 1 else 0)
                    return time.perf_counter() - t0
            except OSError:  # not listening yet (URLError is an OSError)
                pass
            time.sleep(0.3)
        raise TimeoutError("server did not become healthy")

    def stop(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], capture_output=True, check=False)
            self.proc.wait(timeout=30)
        # multiprocessing children of --workers N are started by spawn: make sure none of them survives
        ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'port 8104' -or "
              "$_.CommandLine -match 'spawn_main' -and $_.CommandLine -match 'parent_pid=%d' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % (self.proc.pid if self.proc else 0))
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, check=False)


def login_all(users: list[dict[str, str]], password: str) -> list[dict[str, str]]:
    """One login per user with spacing (never above 15 per minute). Returns user dicts with access/refresh tokens."""
    out = []
    for n, u in enumerate(users):
        if n:
            time.sleep(LOGIN_SPACING_S)
        code, body, _ = http("POST", "/auth/login", {"user_id": u["user_id"], "password": password})
        if code != 200:
            raise RuntimeError(f"login of {u['role']} failed with HTTP {code}")
        out.append({**u, "access": body["access_token"], "refresh": body["refresh_token"]})
    return out


def refresh_all(sessions: list[dict[str, str]]) -> list[dict[str, str]]:
    out = []
    for s in sessions:
        code, body, _ = http("POST", "/auth/refresh", {"refresh_token": s["refresh"]})
        if code != 200:
            raise RuntimeError(f"refresh of {s['role']} failed with HTTP {code}")
        out.append({**s, "access": body["access_token"], "refresh": body["refresh_token"]})
    return out


def process_snapshot() -> list[str]:
    """Names of running processes that could disturb a measurement (python, uvicorn, k6, pytest, node, playwright, chrome)."""
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python|uvicorn|k6|node|chrome|msedge|playwright|pytest' }"
          " | ForEach-Object { '{0} {1}' -f $_.ProcessId, $_.Name }")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, check=False)
    return [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
