"""NFR performance / load runner (WO-504): temp schema -> seed -> uvicorn:8104 -> k6 (3 repetitions per PERF case, one 30-minute LOAD)
-> JUnit (``reports/junit-nfr-perf.xml``). Run on a quiet machine only (W5_ORDER stage S2).

    python tests/nfr/perf/run_k6.py --all [--workers 2] [--first]
    python tests/nfr/perf/run_k6.py --quick                # short smoke of the whole chain (NOT a gate result)
    python tests/nfr/perf/run_k6.py --state <file>         # reuse a seeded schema recorded by a former --keep run

Secrets: random per run, kept in a temp file outside the repository (deleted at the end); nothing is printed. The login
limit (ADR-0081) is respected: logins are spaced at 4 s. k6 is called by absolute path (portable install, PD-03).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(HERE))

import perfenv as pe  # noqa: E402
import seed as sd  # noqa: E402

K6 = os.environ.get("K6_EXE", r"D:\WKS\tools\k6\k6-v2.4.0-windows-amd64\k6.exe")
REPORTS = ROOT / "reports"
OUT = REPORTS / "perf"
CASES = {  # script, TC id, class, limit ms
    "read": ("perf_read.js", "TC-NFR-04-01-PERF", "read", 2000),
    "write": ("perf_write.js", "TC-NFR-05-01-PERF", "write", 3000),
    "code": ("perf_code.js", "TC-NFR-06-01-PERF", "code", 1000),
    "dashboard": ("perf_dashboard.js", "TC-NFR-07-01-PERF", "dashboard", 3000),
    "profit": ("perf_profit.js", "TC-NFR-08-01-PERF", "profit", 5000),
}
LOAD_TC = "TC-NFR-03-01-LOAD"
LIMITS = {"read": 2000, "write": 3000, "code": 1000, "dashboard": 3000, "profit": 5000}
FOREIGN = ("uvicorn", "pytest", "playwright", "k6.exe")


def log(msg: str) -> None:
    print(f"[{dt.datetime.now():%H:%M:%S}] {msg}", flush=True)


def foreign_processes(own: set[int]) -> list[str]:
    bad = []
    for ln in pe.process_snapshot():
        pid, _, name = ln.partition(" ")
        if int(pid) in own:
            continue
        if name.lower().startswith("python") or any(k in name.lower() for k in FOREIGN):
            bad.append(ln)
    return bad


def metric(summary: dict, name: str) -> dict:
    return summary.get("metrics", {}).get(name, {})


def p95(summary: dict, name: str) -> float | None:
    m = metric(summary, name)
    v = m.get("p(95)")
    if v is None:
        v = m.get("values", {}).get("p(95)")
    return None if v is None else float(v)


def val(summary: dict, name: str, key: str) -> float | None:
    m = metric(summary, name)
    v = m.get(key)
    if v is None:
        v = m.get("values", {}).get(key)
    return None if v is None else float(v)


def run_k6(script: str, config: dict[str, Any], tag: str, log_path: Path) -> tuple[int, dict]:
    """One k6 process. The config (with tokens) is a temp file outside the repository, deleted right after."""
    OUT.mkdir(parents=True, exist_ok=True)
    summary_path = OUT / f"summary-{tag}.json"
    fd, cfg_path = tempfile.mkstemp(prefix="k6cfg_", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(config, f)
    try:
        env = dict(os.environ, CONFIG=cfg_path)
        cmd = [K6, "run", "--quiet", "--no-color", "--summary-export", str(summary_path), "--summary-trend-stats",
               "avg,min,med,max,p(90),p(95),p(99),count", str(HERE / "k6" / script)]
        with open(log_path, "ab") as lf:
            rc = subprocess.run(cmd, env=env, stdout=lf, stderr=lf, check=False).returncode
    finally:
        os.unlink(cfg_path)
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    return rc, summary


def preflight(sessions: list[dict], man: dict) -> tuple[dict[str, list[dict]], dict[str, list[str]], list[str]]:
    """Which role really gets 200 on which endpoint / write op (one call per role; writes create a few rows)."""
    cat = json.loads((HERE / "endpoints.json").read_text(encoding="utf-8"))
    rep: dict[str, dict] = {}
    for s in sessions:
        rep.setdefault(s["role"], s)
    farm, cyc, heavy, crop = man["farm_big"], man["cycles_big"][150], man["heavy_cycles"][0], man["crop_ids"][0]

    def fill(p: str) -> str:
        return p.replace("{farm}", farm).replace("{cycle}", cyc).replace("{heavy}", heavy).replace("{crop}", crop)

    eps: dict[str, list[dict]] = {}
    notes: list[str] = []
    for grp in ("read", "code", "dashboard"):
        eps[grp] = []
        for e in cat[grp]:
            roles = []
            for role, s in rep.items():
                code, _, _ = pe.http("GET", fill(e["path"]), token=s["access"], timeout=60)
                if code == 200:
                    roles.append(role)
                elif code not in (403,):
                    notes.append(f"{e['id']} {role} HTTP {code}")
            eps[grp].append({"id": e["id"], "path": e["path"], "roles": roles})
            if not roles:
                notes.append(f"{e['id']} {e['path']} answered 200 to no role")
    return eps, {}, notes


def preflight_writes(sessions: list[dict], man: dict, today: str) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    import urllib.request
    import uuid

    farm = man["farm_big"]
    cycles = sorted(man["cycles_big"])
    write_cycles_default = cycles[100:]
    wc, cd = man["work_code_ids"][0], man["cost_detail_by_class"]
    ops: dict[str, list[str]] = {k: [] for k in ("W01", "W02", "W03", "W04", "W05", "W06", "W07")}
    per_user: dict[str, list[str]] = {"_default": write_cycles_default}
    for s in sessions:
        if s["role"] == "FIELD_WORKER":
            mine = [c for c in man["fw_assigned"][s["user_id"]] if c in set(write_cycles_default)]
            per_user[s["user_id"]] = mine

    def call(s: dict, method: str, path: str, body: dict | None, idem: bool) -> tuple[int, Any]:
        h = {"Content-Type": "application/json", "Authorization": "Bearer " + s["access"]}
        if idem:
            h["Idempotency-Key"] = str(uuid.uuid4())
        r = urllib.request.Request(pe.BASE + path, data=None if body is None else json.dumps(body).encode(), method=method,
                                   headers=h)
        try:
            with urllib.request.urlopen(r, timeout=60) as x:  # noqa: S310 - fixed local URL
                return x.status, json.loads(x.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, None

    seen: set[str] = set()
    for s in sessions:
        if s["role"] in seen:
            continue
        seen.add(s["role"])
        cyc = per_user.get(s["user_id"], write_cycles_default)
        if not cyc:
            continue
        cyc = cyc[0]
        q = f"?farm_business_id={farm}"
        c, b = call(s, "POST", "/work-logs" + q, {"crop_cycle_id": cyc, "work_code_id": wc, "log_date": today, "details": "pf"}, False)
        if c == 201:
            ops["W01"].append(s["role"])
            c2, _ = call(s, "PATCH", f"/work-logs/{b['work_log_id']}" + q, {"details": "pf2", "reason": "pf"}, False)
            if c2 == 200:
                ops["W02"].append(s["role"])
        c, b = call(s, "POST", "/cost-logs" + q, {"crop_cycle_id": cyc, "cost_category": "MATERIAL", "cost_detail_code_id": cd["MATERIAL"],
                                                   "amount": "1000.00", "incurred_date": today}, True)
        if c == 201:
            ops["W03"].append(s["role"])
            c2, _ = call(s, "PATCH", f"/cost-logs/{b['cost_log_id']}" + q,
                         {"amount": "1001.00", "reason": "pf", "expected_updated_at": b.get("updated_at")}, True)
            if c2 == 200:
                ops["W04"].append(s["role"])
        c, b = call(s, "POST", "/sales-logs" + q, {"crop_cycle_id": cyc, "sold_qty": "0.1", "unit_price_amount": "2000", "buyer_name": "pf",
                                                    "sales_channel": "DIRECT", "sold_at": today}, True)
        if c == 201:
            ops["W05"].append(s["role"])
            c2, _ = call(s, "PATCH", f"/sales-logs/{b['sales_log_id']}" + q,
                         {"sold_qty": "0.2", "reason": "pf", "expected_updated_at": b.get("updated_at")}, True)
            if c2 == 200:
                ops["W06"].append(s["role"])
        c, _ = call(s, "POST", "/harvest-logs" + q, {"crop_cycle_id": cyc, "harvest_date": today, "raw_harvest_qty": "1", "moisture_percent": "14"}, True)
        if c == 201:
            ops["W07"].append(s["role"])
    return ops, per_user


def cost_detail_map(schema: str) -> dict[str, str]:
    """class code -> one valid detail id (LAND_RENT_COST is excluded: only valid on leased fields)."""
    from app.db.conn import admin_connect

    conn = admin_connect(schema)
    cur = conn.cursor()
    cur.execute("""SELECT p.detail_code, min(d.detail_id::text) FROM code_detail d JOIN code_category c ON c.category_id=d.category_id
                   JOIN code_detail p ON p.detail_id=d.parent_detail_id WHERE c.category_code='COST_CATEGORY'
                   AND p.detail_code IN ('MATERIAL','LABOR','POST_HARVEST','LOGISTICS','ETC') AND d.detail_code <> 'LAND_RENT_COST'
                   GROUP BY 1""")
    out = dict(cur.fetchall())
    conn.close()
    return out


def hardware() -> dict[str, str]:
    ps = ("$c=Get-CimInstance Win32_Processor;$m=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB;"
          "$o=(Get-CimInstance Win32_OperatingSystem).Caption;"
          "'{0}|{1} cores/{2} threads|{3:N1} GB|{4}' -f $c.Name,$c.NumberOfCores,$c.NumberOfLogicalProcessors,$m,$o")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, check=False)
    cpu, cores, mem, osn = (r.stdout.strip().split("|") + ["?"] * 4)[:4]
    kv = subprocess.run([K6, "version"], capture_output=True, text=True, check=False).stdout.strip()
    from app.db.conn import admin_connect

    return {"cpu": cpu, "cores": cores, "memory": mem, "os": osn, "k6": kv, "python": platform.python_version()}


def pg_settings(schema: str) -> dict[str, str]:
    from app.db.conn import admin_connect

    conn = admin_connect(schema)
    cur = conn.cursor()
    out = {}
    cur.execute("SHOW server_version")
    out["server_version"] = cur.fetchone()[0]
    for k in ("shared_buffers", "work_mem", "effective_cache_size", "max_connections", "random_page_cost", "jit"):
        cur.execute(f"SHOW {k}")  # noqa: S608 - fixed names
        out[k] = cur.fetchone()[0]
    conn.close()
    return out


def junit(path: Path, results: list[dict[str, Any]]) -> None:
    suite = ET.Element("testsuite", name="nfr.perf", tests=str(len(results)),
                       failures=str(sum(1 for r in results if r["status"] == "fail")),
                       errors=str(sum(1 for r in results if r["status"] == "error")), skipped="0")
    for r in results:
        tc = ET.SubElement(suite, "testcase", classname="tests.nfr.perf.k6", name=r["id"], time=f"{r['seconds']:.1f}")
        if r["status"] == "fail":
            ET.SubElement(tc, "failure", message=r["message"][:400]).text = r["detail"]
        elif r["status"] == "error":
            ET.SubElement(tc, "error", message=r["message"][:400]).text = r["detail"]
        ET.SubElement(tc, "system-out").text = r["detail"]
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(suite).write(path, encoding="utf-8", xml_declaration=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--quick", action="store_true", help="short durations; result is NOT a gate result")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--first", action="store_true", help="also write reports/junit-first-WO-504.xml")
    ap.add_argument("--only", default="", help="comma list of read,write,code,dashboard,profit,load")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--state", default="", help="reuse the schema recorded in this temp state file")
    ap.add_argument("--keep", default="", help="write a state file and keep the schema (development only)")
    ap.add_argument("--junit", default=str(REPORTS / "junit-nfr-perf.xml"))
    ap.add_argument("--no-baseline", action="store_true")
    ap.add_argument("--skip-workers-compare", action="store_true")
    ap.add_argument("--load-stage-s", type=int, default=0)
    a = ap.parse_args()
    if not (a.all or a.quick or a.only):
        ap.error("give --all, --quick or --only")
    selected = [x for x in (a.only.split(",") if a.only else list(CASES) + ["load"]) if x]
    warm = 10 if a.quick else 60
    steady = 20 if a.quick else 180
    stage_s = a.load_stage_s or (20 if a.quick else 600)
    reps = 1 if a.quick else a.reps
    REPORTS.mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("summary-*.json"):
        if not a.state:
            old.unlink()
    k6log = OUT / "k6.log"
    k6log.write_bytes(b"")

    own = {os.getpid()}
    env_record: dict[str, Any] = {"start": dt.datetime.now().isoformat(timespec="seconds")}
    env_record["processes_start"] = pe.process_snapshot()
    foreign = foreign_processes(own)
    if foreign:
        log("INVALID: other load processes running: " + "; ".join(foreign))
        env_record["invalid"] = foreign
        (OUT / "env.json").write_text(json.dumps(env_record, ensure_ascii=False, indent=1), encoding="utf-8")
        return 3
    env_record["hardware"] = hardware()

    from app.db import migrate
    from app.db.conn import admin_connect, drop_schema
    from app.db.devschema import grant_app_user

    state_file = Path(a.state) if a.state else None
    schema: str
    man: dict[str, Any]
    password: str
    if state_file and state_file.exists():
        st = json.loads(state_file.read_text(encoding="utf-8"))
        schema, man, password = st["schema"], st["man"], st["password"]
        env_record["seed"] = {"reused": True}
        log(f"reusing schema {schema}")
    else:
        schema = migrate.new_schema_name()
        migrate.create_schema(schema)
        migrate.apply_all(schema)
        log(f"schema {schema} built (DDL 001+004..029)")
        t0 = time.perf_counter()
        man = sd.seed(schema)
        password = man.pop("password")
        seed_s = time.perf_counter() - t0
        log(f"seeded in {seed_s:.0f}s {man.get('timing')}")
        c = admin_connect(schema)
        c.autocommit = True
        grant_app_user(c, schema)
        c.close()
        t0 = time.perf_counter()
        recalc_s = sd.recalc_profit(schema, sorted(man["cycles_big"]) + man["other_cycles"])
        log(f"profit_summary recalculated for {len(man['cycles_big']) + len(man['other_cycles'])} cycles in {recalc_s:.0f}s")
        c = admin_connect(schema)
        c.autocommit = True
        c.cursor().execute("ANALYZE")
        c.close()
        env_record["seed"] = {"seconds": round(seed_s), "recalc_seconds": round(recalc_s), "timing": man.get("timing"),
                              "size": sd.db_size(schema)}
        if a.keep:
            Path(a.keep).write_text(json.dumps({"schema": schema, "man": man, "password": password}), encoding="utf-8")
    man["cost_detail_by_class"] = cost_detail_map(schema)
    env_record["pg"] = pg_settings(schema)
    env_record["workers"] = a.workers

    upload = Path(tempfile.mkdtemp(prefix="perf_upload_"))
    server = pe.Server(schema, secrets.token_urlsafe(48), upload, a.workers, OUT / "server.log")
    results: list[dict[str, Any]] = []
    detail: dict[str, Any] = {}
    try:
        boot = server.start()
        log(f"server up in {boot:.1f}s, workers={a.workers}")
        own.add(server.proc.pid)  # type: ignore[union-attr]
        users = [{"user_id": u["user_id"], "role": u["role"]} for u in man["load_users"]]
        log("logging in 20 users (4 s spacing, 15 per minute)")
        sessions = pe.login_all(users, password)
        today = (dt.datetime.now(dt.UTC) - dt.timedelta(days=1)).date().isoformat()
        eps, _, notes = preflight(sessions, man)
        ops, per_user = preflight_writes(sessions, man, today)
        detail["preflight_notes"] = notes
        detail["write_ops"] = ops
        detail["read_access"] = {g: {e["id"]: e["roles"] for e in v} for g, v in eps.items()}
        log(f"preflight done; notes={notes}")
        base_cfg = {
            "base": pe.BASE, "farm": man["farm_big"], "cycles_big": sorted(man["cycles_big"]), "heavy_cycles": man["heavy_cycles"],
            "crop_ids": man["crop_ids"], "work_code_ids": man["work_code_ids"], "cost_detail": man["cost_detail_by_class"],
            "today": today, "warmup_s": warm, "perf_duration_s": warm + steady, "refresh_after_s": 720, "load_stage_s": stage_s,
            "ep": eps, "write_ops": ops, "write_cycles": per_user,
        }

        def fresh_config(vus: int = 20, **over: Any) -> dict[str, Any]:
            nonlocal sessions
            sessions = pe.refresh_all(sessions)
            cfg = dict(base_cfg, vus=vus, **over)
            cfg["users"] = [{"user_id": s["user_id"], "role": s["role"], "access": s["access"], "refresh": s["refresh"]} for s in sessions]
            return cfg

        # ---- diagnostic baseline (1 user, not a gate) ------------------------------------------------------------
        baseline: dict[str, Any] = {}
        if not a.no_baseline and not a.quick:
            for name in [n for n in selected if n in CASES]:
                script, tc_id, cls, lim = CASES[name]
                rc, sm = run_k6(script, fresh_config(vus=1, warmup_s=5, perf_duration_s=35), f"baseline-{name}", k6log)
                baseline[name] = p95(sm, f"http_req_duration{{class:{cls},phase:steady}}")
                log(f"baseline {name}: p95={baseline[name]}")
            detail["baseline_p95_ms_1vu"] = baseline

        # ---- gate: PERF 3 repetitions ----------------------------------------------------------------------------
        for name in [n for n in selected if n in CASES]:
            script, tc_id, cls, lim = CASES[name]
            t0 = time.time()
            reps_out = []
            for r in range(1, reps + 1):
                tag = f"{name}-rep{r}"
                if r > 1:
                    time.sleep(20)
                rc, sm = run_k6(script, fresh_config(), tag, k6log)
                key = f"http_req_duration{{class:{cls},phase:steady}}"
                row = {
                    "rep": r, "rc": rc, "p95_ms": p95(sm, key), "avg_ms": val(sm, key, "avg"), "max_ms": val(sm, key, "max"),
                    "count": val(sm, f"http_req_duration{{class:{cls},phase:steady}}", "count") or val(sm, "http_reqs", "count"),
                    "fail_rate": val(sm, f"http_req_failed{{class:{cls},phase:steady}}", "value"),
                    "unexpected": val(sm, "unexpected_status", "value"), "iters": val(sm, "iterations", "count"),
                }
                row["rps"] = val(sm, "http_reqs", "rate")
                row["endpoints"] = {i: p95(sm, f"http_req_duration{{ep:{i},phase:steady}}") for i in
                                    (sorted({k.split("ep:")[1].split(",")[0] for k in sm.get("metrics", {}) if "{ep:" in k}))}
                if name == "profit":
                    row["heavy_p95_ms"] = p95(sm, "http_req_duration{class:profit,kind:heavy,phase:steady}")
                    row["normal_p95_ms"] = p95(sm, "http_req_duration{class:profit,kind:normal,phase:steady}")
                reps_out.append(row)
                log(f"{tc_id} rep{r}: p95={row['p95_ms']} ms (limit {lim}) fail={row['fail_rate']} unexpected={row['unexpected']} rps={row['rps']}")
            worst = max((x["p95_ms"] for x in reps_out if x["p95_ms"] is not None), default=None)
            bad = [x for x in reps_out if x["p95_ms"] is None or x["p95_ms"] > lim or (x["fail_rate"] or 0) >= 0.01]
            invalid = [x for x in reps_out if (x["unexpected"] or 0) - (x["fail_rate"] or 0) > 0.01]  # a harness problem, never a pass
            status = "pass" if worst is not None and not bad else ("error" if worst is None else "fail")
            if invalid:
                status = "error"
            results.append({"id": tc_id, "status": status, "seconds": time.time() - t0,
                            "message": f"worst p95 {worst} ms, limit {lim} ms, reps {[round(x['p95_ms']) if x['p95_ms'] else None for x in reps_out]}"
                                       + (" (INVALID: unexpected statuses above 1%)" if invalid else ""),
                            "detail": json.dumps(reps_out, ensure_ascii=False, indent=1)})
            detail[tc_id] = reps_out

        # ---- LOAD ---------------------------------------------------------------------------------------------
        if "load" in selected:
            t0 = time.time()
            log(f"LOAD start: 3 stages x {stage_s}s")
            rc, sm = run_k6("load_mixed.js", fresh_config(), "load", k6log)
            load: dict[str, Any] = {"rc": rc, "classes": {}, "stages": {}}
            for cls, lim in LIMITS.items():
                load["classes"][cls] = {"p95_ms": p95(sm, f"http_req_duration{{class:{cls},phase:steady}}"), "limit_ms": lim,
                                        "fail_rate": val(sm, f"http_req_failed{{class:{cls},phase:steady}}", "value"),
                                        "count": val(sm, f"http_req_duration{{class:{cls},phase:steady}}", "count")}
                for stg in ("s10", "s15", "s20"):
                    load["stages"].setdefault(stg, {})[cls] = p95(sm, f"http_req_duration{{class:{cls},phase:steady,stage:{stg}}}")
            load["refresh_p95_ms"] = p95(sm, "http_req_duration{class:refresh}")
            load["refresh_failures"] = val(sm, "refresh_failures", "count")
            load["http_req_failed_rate"] = val(sm, "http_req_failed", "value")
            load["unexpected_rate"] = val(sm, "unexpected_status", "value")
            load["dropped_iterations"] = val(sm, "dropped_iterations", "count")
            load["http_reqs"] = val(sm, "http_reqs", "count")
            load["rps"] = val(sm, "http_reqs", "rate")
            load["vus_max"] = val(sm, "vus_max", "value")
            load["endpoints"] = {i: p95(sm, f"http_req_duration{{ep:{i},phase:steady}}") for i in
                                 sorted({k.split("ep:")[1].split(",")[0] for k in sm.get("metrics", {}) if "{ep:" in k})}
            problems = []
            if (load["http_req_failed_rate"] or 0) >= 0.01:
                problems.append(f"error rate {load['http_req_failed_rate']:.4f} >= 1%")
            if (load["dropped_iterations"] or 0) > 0:
                problems.append(f"dropped iterations {load['dropped_iterations']:.0f} (target arrival rate not sustained)")
            for cls, v in load["classes"].items():
                if v["p95_ms"] is not None and v["p95_ms"] > v["limit_ms"]:
                    problems.append(f"{cls} p95 {v['p95_ms']:.0f} ms > {v['limit_ms']} ms")
            if (load["unexpected_rate"] or 0) - (load["http_req_failed_rate"] or 0) > 0.01:
                problems.append(f"INVALID run: unexpected status rate {load['unexpected_rate']:.3f} (harness)")
            if load["refresh_failures"]:
                problems.append(f"refresh failures {load['refresh_failures']:.0f}")
            if load["http_reqs"] is None:
                results.append({"id": LOAD_TC, "status": "error", "seconds": time.time() - t0, "message": f"k6 rc={rc}, no summary",
                                "detail": json.dumps(load, ensure_ascii=False, indent=1)})
            else:
                results.append({"id": LOAD_TC, "status": "fail" if problems else "pass", "seconds": time.time() - t0,
                                "message": "; ".join(problems) or "all criteria met",
                                "detail": json.dumps(load, ensure_ascii=False, indent=1)})
            detail[LOAD_TC] = load
            log(f"LOAD done: {results[-1]['status']} {results[-1]['message']}")
    finally:
        server.stop()
        env_record["processes_end"] = pe.process_snapshot()
        env_record["end"] = dt.datetime.now().isoformat(timespec="seconds")
        env_record["results"] = detail
        (OUT / "env.json").write_text(json.dumps(env_record, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        if not a.keep and not (state_file and state_file.exists()):
            drop_schema(schema)
            log(f"schema {schema} dropped")
    if results:
        junit(Path(a.junit), results)
        if a.first:
            junit(REPORTS / "junit-first-WO-504.xml", results)
    for r in results:
        log(f"{r['id']}: {r['status'].upper()} - {r['message']}")
    return 0 if all(r["status"] == "pass" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
