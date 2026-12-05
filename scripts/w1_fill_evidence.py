#!/usr/bin/env python3
"""
w1_fill_evidence.py <commit_hash> — W1 게이트(WO-119) 후속: 메인 세션이 W1 커밋을 만든 뒤 한 번에 실행한다.

하는 일(순서):
  1. <commit_hash> 가 실제 커밋인지 확인한다(읽기 전용 `git rev-parse`).
  2. `trace_check.py --write` 로 상태를 최신 JUnit·@trace 로 다시 계산한다.
  3. Done 후보 목록(기본: docs/orchestration/results/w1_done_candidates.json)의 각 FR 이 Done 조건
     (N/A 를 뺀 BE·FE·DB 가 Done, Test_Status 가 Passing)을 아직 만족하는지 확인하고, 만족하는 FR 의 Evidence 만
     채운다. 이미 Evidence 가 있는 FR 은 덮어쓰지 않는다. 조건이 깨진 FR 은 채우지 않고 사유를 출력한다.
  4. `trace_check.py --write` → `trace_render.py` → `trace_render.py --check` 를 다시 실행해 Overall 과 Markdown 뷰를 맞춘다.

규칙: 후보 목록에 없는 FR 은 건드리지 않는다. test_cases.csv·앱 코드는 읽지도 쓰지도 않는다. git 은 읽기 전용 명령만 쓴다.

사용법:
    python scripts/w1_fill_evidence.py <commit_hash>            # 실제 반영
    python scripts/w1_fill_evidence.py <commit_hash> --dry      # 무엇을 채울지만 출력
    python scripts/w1_fill_evidence.py <commit_hash> --candidates path/to/list.json
"""
import argparse
import csv
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MATRIX = os.path.join(ROOT, "docs", "traceability", "matrix.csv")
DEFAULT_CANDIDATES = os.path.join(ROOT, "docs", "orchestration", "results", "w1_done_candidates.json")
TODAY_NOTE = "W1 게이트 WO-119, 2026-11-20"


def run(*args, check=True):
    print("$", " ".join(args))
    r = subprocess.run(list(args), check=False, cwd=ROOT)
    if check and r.returncode not in (0,):
        # trace_check exits 1 when Core defects remain; that is a report, not a failure of this script
        if os.path.basename(args[1]) == "trace_check.py" and r.returncode == 1:
            return r.returncode
        sys.exit(f"command failed ({r.returncode}): {' '.join(args)}")
    return r.returncode


def load_matrix():
    with open(MATRIX, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader), reader.fieldnames


def save_matrix(rows, fieldnames):
    with open(MATRIX, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def layers_ok(row):
    non_na = [row[k] for k in ("BE_Status", "FE_Status", "DB_Status", "Test_Status") if row[k] != "N/A"]
    return bool(non_na) and all(s in ("Done", "Passing") for s in non_na) and row["Test_Status"] in ("Passing", "N/A")


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
    ap = argparse.ArgumentParser()
    ap.add_argument("commit_hash")
    ap.add_argument("--candidates", default=DEFAULT_CANDIDATES)
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", args.commit_hash):
        sys.exit("commit_hash must be 7-40 hex characters")
    r = subprocess.run(["git", "rev-parse", "--verify", "--quiet", args.commit_hash + "^{commit}"], cwd=ROOT,
                       capture_output=True, text=True, check=False)
    if r.returncode != 0:
        sys.exit(f"{args.commit_hash} is not a commit of this repository")
    short = r.stdout.strip()[:7]

    with open(args.candidates, encoding="utf-8") as f:
        cand = json.load(f)  # {"frs": [...], "junit": [...], "excluded": {FR: reason}}
    frs = cand["frs"]
    junit = ", ".join(cand.get("junit", []))

    py = sys.executable
    run(py, "scripts/trace_check.py", "--write", check=True)
    rows, fields = load_matrix()
    by = {r_["FR_ID"]: r_ for r_ in rows}
    filled, skipped = [], []
    for fr in frs:
        row = by.get(fr)
        if row is None:
            skipped.append((fr, "matrix.csv 에 없음"))
        elif (row["Evidence"] or "").strip():
            skipped.append((fr, "Evidence 가 이미 있음(덮어쓰지 않음): " + row["Evidence"][:60]))
        elif not layers_ok(row):
            skipped.append((fr, f"Done 조건 불충족 BE={row['BE_Status']} FE={row['FE_Status']} DB={row['DB_Status']} Test={row['Test_Status']}"))
        else:
            row["Evidence"] = f"commit {short} ({TODAY_NOTE}); JUnit: {junit}" if junit else f"commit {short} ({TODAY_NOTE})"
            filled.append(fr)
    print(f"[w1_fill_evidence] 후보 {len(frs)}건 중 Evidence 기록 {len(filled)}건, 건너뜀 {len(skipped)}건")
    for fr, why in skipped:
        print(f"  - 건너뜀 {fr}: {why}")
    if args.dry:
        print("[w1_fill_evidence] --dry: 파일을 쓰지 않았다. 기록 대상:", ", ".join(filled))
        return 0
    save_matrix(rows, fields)
    run(py, "scripts/trace_check.py", "--write", check=True)
    run(py, "scripts/trace_render.py")
    run(py, "scripts/trace_render.py", "--check")
    rows, _ = load_matrix()
    done = [r_["FR_ID"] for r_ in rows if r_["Overall"] == "Done"]
    print(f"[w1_fill_evidence] Overall=Done 인 FR {len(done)}건: " + ", ".join(done))
    return 0


if __name__ == "__main__":
    sys.exit(main())
