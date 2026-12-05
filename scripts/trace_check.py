#!/usr/bin/env python3
"""
trace_check.py — docs/traceability/matrix.csv 의 BE/FE/DB/Test_Status, Overall을
코드·DDL·테스트 리포트를 스캔해 자동으로 재계산한다. 표기 규칙은
docs/traceability/CONVENTION.md 참고.

기본은 dry-run(콘솔에 결함 요약만 출력, 파일은 건드리지 않음).
--write 를 주면 matrix.csv를 갱신하고 docs/TRACEABILITY_MATRIX.md를 같은 데이터로
다시 생성한다.

Core FR 중 하나라도 결함(미연결 API/화면/테이블/테스트, 또는 Test 실패)이 있으면
exit code 1을 반환한다(CI 게이팅용). Extended/Out of MVP의 결함은 경고만 하고
exit code에 영향을 주지 않는다 — Core가 먼저 안정화되어야 한다는 BMD-0018의
Core-먼저 원칙을 그대로 반영한다.

사용법:
    python scripts/trace_check.py              # dry-run
    python scripts/trace_check.py --write       # matrix.csv + TRACEABILITY_MATRIX.md 갱신
"""
import argparse
import csv
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "docs", "traceability", "matrix.csv")
MD_PATH = os.path.join(ROOT, "docs", "TRACEABILITY_MATRIX.md")
BACKEND_DIR = os.path.join(ROOT, "backend")
FRONTEND_DIR = os.path.join(ROOT, "frontend")
DDL_GLOB = os.path.join(ROOT, "database", "ddl", "*.sql")
JUNIT_GLOB = os.path.join(ROOT, "**", "junit*.xml")

TRACE_RE = re.compile(r"@trace\s+((?:FR-[A-Z]+-\d+\s*,?\s*)+)")
FR_RE = re.compile(r"FR-[A-Z]+-\d+")
CREATE_TABLE_RE = re.compile(r"CREATE TABLE(?:\s+IF NOT EXISTS)?\s+(?:public\.)?([a-z_][a-z0-9_]*)", re.IGNORECASE)
TC_ID_RE = re.compile(r"(TC-(?:FR-[A-Z]+-\d+-\d+|DB-\d+|NFR-[A-Z0-9]+(?:-[A-Z0-9]+)*?-\d+))-?\(?(UT|IT|E2E|PERF|LOAD|SEC|OPS|UX)\)?")
CASES_PATH = os.path.join(ROOT, "docs", "traceability", "test_cases.csv")


def scan_trace_tags(base_dir):
    """Return {FR_ID: [files...]} for every @trace tag found under base_dir."""
    found = {}
    if not os.path.isdir(base_dir):
        return found
    for dirpath, _dirs, files in os.walk(base_dir):
        for fn in files:
            if not fn.endswith((".py", ".vue", ".ts", ".tsx", ".js")):
                continue
            path = os.path.join(dirpath, fn)
            try:
                with open(path, encoding="utf-8", errors="ignore") as f:
                    text = f.read()
            except OSError:
                continue
            for m in TRACE_RE.finditer(text):
                for fr in FR_RE.findall(m.group(1)):
                    found.setdefault(fr, []).append(os.path.relpath(path, ROOT))
    return found


def scan_ddl_tables():
    tables = set()
    for path in glob.glob(DDL_GLOB):
        with open(path, encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
        active = "\n".join(line for line in lines if not line.lstrip().startswith("--"))
        for m in CREATE_TABLE_RE.finditer(active):
            tables.add(m.group(1).lower())
    return tables


def scan_junit_results():
    """Return {TC_ID: 'pass'|'fail'}."""
    results = {}
    for path in glob.glob(JUNIT_GLOB, recursive=True):
        # Test-first red runs, archived self-reports and QA first-run evidence are history, not current results
        # (WO-209b / main session 2026-11-26): they must not mask or fail the latest run.
        low = path.replace("\\", "/").lower()
        base = os.path.basename(low)
        if "/archive" in low or "first" in base or "before-impl" in base or "/node_modules/" in low:
            continue
        try:
            tree = ET.parse(path)
        except ET.ParseError:
            continue
        for tc in tree.iter("testcase"):
            name = tc.get("name", "") + " " + " ".join(
                m.get("value", "") for m in tc.findall("properties/property")
            )
            m = TC_ID_RE.search(name)
            if not m:
                continue
            tc_id = f"{m.group(1)}-{m.group(2)}"
            failed = tc.find("failure") is not None or tc.find("error") is not None
            skipped = tc.find("skipped") is not None
            status = "fail" if failed else ("skip" if skipped else "pass")
            # QA-D-028 (WO-119): several tests/projects/files may carry the same TC-ID; the worst result wins
            # (fail > skip > pass) so a later passing entry can never hide an earlier failure.
            rank = {"pass": 0, "skip": 1, "fail": 2}
            if tc_id not in results or rank[status] > rank[results[tc_id]]:
                results[tc_id] = status
    return results


def load_catalog():
    """test_cases.csv(ADR-0155) → {Req_ID: [정규화된 TC-ID...]}, 전체 ID 집합"""
    by_req, all_ids = {}, set()
    if not os.path.exists(CASES_PATH):
        return by_req, all_ids
    with open(CASES_PATH, encoding="utf-8-sig", newline="") as f:
        for c in csv.DictReader(f):
            m = TC_ID_RE.fullmatch(c["TC_ID"].strip())
            if not m:
                continue
            tid = f"{m.group(1)}-{m.group(2)}"
            by_req.setdefault(c["Req_ID"], []).append(tid)
            all_ids.add(tid)
    return by_req, all_ids


def load_matrix():
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames
    return rows, fieldnames


def write_matrix(rows, fieldnames):
    with open(CSV_PATH, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def recompute(rows, be_tags, fe_tags, ddl_tables, junit_results, catalog=None):
    defects = []
    catalog = catalog or {}
    for r in rows:
        fr = r["FR_ID"]
        scope = r["MVP_Scope"]

        # BE_Status
        cross = (r.get("Cross_Cutting") or "").strip() == "Y"
        if r["API"] or cross:
            r["BE_Status"] = "Done" if fr in be_tags else "Not Started"
        else:
            r["BE_Status"] = "N/A"

        # FE_Status
        if r["FE_Screen"]:
            r["FE_Status"] = "Done" if fr in fe_tags else "Not Started"
        else:
            r["FE_Status"] = "N/A"

        # DB_Status
        wanted_tables = [t.strip() for t in (r["DB_Tables"] or "").split(";") if t.strip()]
        if not wanted_tables or r["DB_Tables"] == "N/A":
            r["DB_Status"] = "N/A"
        else:
            missing = [t for t in wanted_tables if t not in ddl_tables]
            r["DB_Status"] = "Blocked" if missing else "Done"
            if missing:
                defects.append((scope, fr, f"DB_Tables에 적힌 {missing} 이 어떤 DDL에도 없음"))

        # Test_Status
        # Test_IDs 는 test_cases.csv(ADR-0155)에서 파생한다. 카탈로그가 있으면 그 FR 의 정의된 케이스 전부가 기준이다.
        norm_ids = list(catalog.get(fr, []))
        if catalog:
            r["Test_IDs"] = "; ".join(t.rsplit("-", 1)[0] + "(" + t.rsplit("-", 1)[1] + ")" for t in norm_ids)
            if not norm_ids and scope != "Out of MVP":
                defects.append((scope, fr, "test_cases.csv 에 정의된 케이스가 없음(ADR-0155)"))
        else:
            tc_ids = re.findall(r"(TC-FR-[A-Z]+-\d+-\d+)-?\(?(UT|IT|E2E)\)?", r["Test_IDs"] or "")
            norm_ids = [f"{base}-{kind}" for base, kind in tc_ids]
        if not norm_ids:
            r["Test_Status"] = "N/A"
        else:
            statuses = [junit_results.get(t) for t in norm_ids]
            if all(st == "pass" for st in statuses):
                r["Test_Status"] = "Passing"
            elif any(st == "fail" for st in statuses):
                r["Test_Status"] = "Failing"
                defects.append((scope, fr, "연결된 테스트 중 일부 Failing"))
            else:
                r["Test_Status"] = "Not Written"
                skipped = [t for t, st in zip(norm_ids, statuses) if st == "skip"]
                if skipped:
                    defects.append((scope, fr, "skip 된 케이스는 통과로 인정하지 않음: " + ", ".join(skipped[:3])))

        # 연결 누락 결함 (API/화면/테스트 미연결) — Core는 CI 게이팅 대상
        if not r["API"] and not cross and scope != "Out of MVP":
            defects.append((scope, fr, "API 미연결(횡단 규칙도 아님)"))
        if not r["FE_Screen"] and scope != "Out of MVP":
            defects.append((scope, fr, "화면 미연결"))
        if cross and not (r.get("Applies_To") or "").strip():
            defects.append((scope, fr, "Cross_Cutting=Y인데 Applies_To가 비어 있음"))
        if cross and r["Test_Status"] == "N/A":
            defects.append((scope, fr, "횡단 규칙 FR은 검증 테스트가 필수(Test_IDs 없음)"))

        # Overall
        layer_status = [r["BE_Status"], r["FE_Status"], r["DB_Status"], r["Test_Status"]]
        non_na = [s for s in layer_status if s != "N/A"]
        if not non_na:
            r["Overall"] = "N/A"
        elif all(s == "Done" for s in non_na if s in ("Done",)) and r["Test_Status"] in ("Passing", "N/A") and all(
            s in ("Done", "Passing") for s in non_na
        ):
            r["Overall"] = "Done" if (r.get("Evidence") or "").strip() else "In Progress"
        elif any(s == "Blocked" for s in non_na) or r["Test_Status"] == "Failing":
            r["Overall"] = "Blocked"
        elif any(s in ("Done", "Passing") for s in (r["BE_Status"], r["FE_Status"], r["Test_Status"])):
            # DB_Status=Done은 "스키마 설계 존재"일 뿐 구현 진척이 아니므로 In Progress 판정에서 뺀다
            r["Overall"] = "In Progress"
        else:
            r["Overall"] = "Not Started"

        if scope != "Out of MVP":
            if r["BE_Status"] == "Not Started" and r["API"]:
                pass  # expected pre-implementation state, not a defect by itself
    return defects


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="matrix.csv / TRACEABILITY_MATRIX.md 를 실제로 갱신")
    args = ap.parse_args()

    rows, fieldnames = load_matrix()
    be_tags = scan_trace_tags(BACKEND_DIR)
    fe_tags = scan_trace_tags(FRONTEND_DIR)
    ddl_tables = scan_ddl_tables()
    junit_results = scan_junit_results()

    catalog, catalog_ids = load_catalog()
    defects = recompute(rows, be_tags, fe_tags, ddl_tables, junit_results, catalog)
    if catalog:
        for tid in sorted(set(junit_results) - catalog_ids):
            defects.append(("Core", "-", f"정의되지 않은 TC-ID 로 테스트가 실행됨: {tid} (test_cases.csv 에 먼저 정의)"))

    print(f"[trace_check] rows={len(rows)} be_tagged_FRs={len(be_tags)} fe_tagged_FRs={len(fe_tags)} "
          f"ddl_tables={len(ddl_tables)} junit_testcases={len(junit_results)} catalog_cases={len(catalog_ids)}")
    print(f"[trace_check] defects found: {len(defects)}")
    for scope, fr, msg in defects:
        print(f"  - [{scope}] {fr}: {msg}")

    core_defects = [d for d in defects if d[0] == "Core"]

    if args.write:
        write_matrix(rows, fieldnames)
        print(f"[trace_check] matrix.csv 갱신 완료: {CSV_PATH}")
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import trace_render
        trace_render.render()
        print("[trace_check] TRACEABILITY_MATRIX.md 재생성 완료 (표 구간만; §4.2~4.3·§5.2~5.4 서술은 사람이 관리)")
    else:
        print("[trace_check] dry-run — 파일을 갱신하려면 --write 를 추가하세요.")

    if core_defects:
        print(f"[trace_check] Core 결함 {len(core_defects)}건 — CI 게이팅 실패로 종료(exit 1)")
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
