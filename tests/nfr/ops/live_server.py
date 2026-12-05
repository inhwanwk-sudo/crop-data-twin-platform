"""A real uvicorn process on port 8105 against a throwaway schema (WO-505; W5_ORDER port table).

Used for the restart check (NFR-13 LOCAL) and for the probes that need a real socket (body streaming, response headers).
Secrets: the signing key is the per-run random key of the fixture; the database URL comes from ``.env`` through
``Settings.from_env`` inside the child process. The child's output goes to a log file in the pytest temp folder, not to the console.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

PORT = 8105
BACKEND = Path(__file__).resolve().parents[3] / "backend"


class LiveServer:
    def __init__(self, schema: str, jwt_key: str, upload_root: Path, log_path: Path) -> None:
        from app.db.conn import load_env

        load_env()
        self.env = dict(os.environ)
        self.env.update({"DEV_SCHEMA": schema, "JWT_SECRET_KEY": jwt_key, "UPLOAD_ROOT": str(upload_root), "PYTHONUTF8": "1"})
        self.log_path = log_path
        self.proc: subprocess.Popen | None = None
        self.base = f"http://127.0.0.1:{PORT}"

    def start(self, timeout: float = 60.0) -> float:
        """Start and return the seconds until /health answers."""
        started = time.perf_counter()
        log = open(self.log_path, "ab")  # noqa: SIM115 - closed by the child's lifetime; file in the pytest temp folder
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:create_app", "--factory", "--host", "127.0.0.1", "--port", str(PORT),
             "--log-level", "warning"],
            cwd=str(BACKEND), env=self.env, stdout=log, stderr=log,
        )
        while time.perf_counter() - started < timeout:
            if self.proc.poll() is not None:
                raise RuntimeError(f"server exited with {self.proc.returncode}; see {self.log_path.name}")
            if self.healthy():
                return time.perf_counter() - started
            time.sleep(0.1)
        raise TimeoutError("server did not become healthy")

    def healthy(self) -> bool:
        try:
            with urllib.request.urlopen(self.base + "/api/v1/health", timeout=1.5) as r:  # noqa: S310 - fixed local URL
                return r.status == 200 and b'"ok"' in r.read()
        except Exception:  # noqa: BLE001
            return False

    def kill(self) -> None:
        """Hard kill (no graceful shutdown): the crash case."""
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=20)

    def stop(self) -> None:
        self.kill()


def peak_working_set_bytes(pid: int) -> int:
    """Peak working set of a process on Windows (psutil is not installed). 0 when it cannot be read."""
    if os.name != "nt":
        return 0
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t)]

    k32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
    k32.OpenProcess.restype = wintypes.HANDLE
    handle = k32.OpenProcess(0x1000 | 0x0400, False, pid)  # QUERY_LIMITED_INFORMATION | QUERY_INFORMATION
    if not handle:
        return 0
    try:
        c = Counters()
        c.cb = ctypes.sizeof(c)
        if psapi.GetProcessMemoryInfo(handle, ctypes.byref(c), c.cb):
            return int(c.PeakWorkingSetSize)
        return 0
    finally:
        k32.CloseHandle(handle)
