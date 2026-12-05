#!/usr/bin/env python3
"""
trace_render.py — docs/traceability/matrix.csv(SSOT)에서 docs/TRACEABILITY_MATRIX.md 의
표 기반 구간(§1 요약표, §2 Core, §3 Extended, §4.1 테이블→FR, §5.1 연결 누락 FR, §6 Out of MVP)을
다시 생성한다. 서두 설명과 §4.2~§4.3, §5.2~§5.4 의 서술(결정 기록·해석)은 사람이 쓴 글이므로
그대로 둔다. 필요하면 해당 서술의 숫자만 사람이 고친다.

사용법:
    python scripts/trace_render.py            # MD 갱신
    python scripts/trace_render.py --check    # 파일은 바꾸지 않고, 갱신이 필요한지(차이 여부)만 보고

trace_check.py --write 가 matrix.csv 를 갱신한 뒤 이 모듈의 render() 를 호출한다.
"""
import csv
import collections
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "docs", "traceability", "matrix.csv")
MD_PATH = os.path.join(ROOT, "docs", "TRACEABILITY_MATRIX.md")
COLS = ["FR_ID", "FR_Title", "Priority", "BE_Service", "API", "FE_Screen", "DB_Tables", "Test_IDs",
        "Decision_Ref", "Design_Status", "BE/FE/DB/Test", "Overall", "Notes"]
PIPE = chr(92) + "|"


def esc(v):
    return (v or "").replace("|", PIPE).replace("\n", " ")


def dom_no(r):
    return int(re.match(r"DOM-(\d+)", r["Domain"]).group(1))


def load():
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def row_line(r):
    notes = r["Notes"]
    if r.get("Cross_Cutting") == "Y":
        notes = "[횡단 규칙] " + r["Applies_To"] + (" / " + notes if notes else "")
    api = r["API"] or ("(횡단 규칙)" if r.get("Cross_Cutting") == "Y" else "")
    vals = [r["FR_ID"], r["FR_Title"], r["Priority"], r["BE_Service"], api, r["FE_Screen"], r["DB_Tables"],
            r["Test_IDs"], r["Decision_Ref"], r["Design_Status"],
            "/".join([r["BE_Status"], r["FE_Status"], r["DB_Status"], r["Test_Status"]]), r["Overall"], notes]
    return "| " + " | ".join(esc(v) for v in vals) + " |"


def domain_blocks(rows, scope):
    out = []
    doms = sorted({(dom_no(r), r["Domain"]) for r in rows if r["MVP_Scope"] == scope})
    for _no, name in doms:
        rs = [r for r in rows if r["MVP_Scope"] == scope and r["Domain"] == name]
        out += ["### %s (%d건)" % (name, len(rs)), "", "| " + " | ".join(COLS) + " |", "|" + "---|" * len(COLS)]
        out += [row_line(r) for r in rs] + [""]
    return out


def summary(rows):
    out = ["## 1. 요약표", "",
           "| Scope | Domain | FR 수 | Design_Status=Defined | Design=Partial | Design=GAP | Overall=Done |",
           "|---|---|---|---|---|---|---|"]
    doms = sorted({(dom_no(r), r["Domain"]) for r in rows})
    for _no, name in doms:
        rs = [r for r in rows if r["Domain"] == name]
        scopes = {r["MVP_Scope"] for r in rs} - {"Out of MVP"}
        label = "혼합" if len(scopes) > 1 else (next(iter(scopes)) if scopes else "Out of MVP")
        c = collections.Counter(r["Design_Status"] for r in rs)
        done = sum(1 for r in rs if r["Overall"] == "Done")
        out.append("| %s | %s | %d | %d | %d | %d | %d |" % (label, name, len(rs), c["Defined"], c["Partial"], c["GAP"], done))
    out += ["| **합계** | | **%d** | | | | |" % len(rows), ""]
    for sc in ["Core", "Extended"]:
        rs = [r for r in rows if r["MVP_Scope"] == sc]
        c = collections.Counter(r["Design_Status"] for r in rs)
        done = sum(1 for r in rs if r["Overall"] == "Done")
        pct = round(100 * c["Defined"] / len(rs))
        out.append("- **%s**: FR %d건, Design_Status=Defined %d건(%d%%), Partial %d건, GAP %d건, Overall=Done %d건"
                   % (sc, len(rs), c["Defined"], pct, c["Partial"], c["GAP"], done))
    n_out = sum(1 for r in rows if r["MVP_Scope"] == "Out of MVP")
    out.append("- **Out of MVP**: FR %d건 (§6 부록 참고, 본표에는 미포함)" % n_out)
    mvp_gap = sum(1 for r in rows if r["MVP_Scope"] != "Out of MVP" and r["Design_Status"] == "GAP")
    out += ["", "> MVP(Core+Extended) 범위 안에서 Design_Status=GAP은 **%d건**이다 — 나머지 GAP은 Out of MVP FR이다(§6 부록 참고)." % mvp_gap, ""]
    return out


def appendix(rows):
    rs = [r for r in rows if r["MVP_Scope"] == "Out of MVP"]
    out = ["## 6. 부록: Out of MVP FR 목록", "", "총 %d건. 본표(§2 Core, §3 Extended)에는 섞지 않고 여기에만 둔다." % len(rs), "",
           "| FR_ID | FR_Title | Domain | Design_Status | Notes |", "|---|---|---|---|---|"]
    out += ["| %s | %s | %s | %s | %s |" % (r["FR_ID"], esc(r["FR_Title"]), r["Domain"], r["Design_Status"], esc(r["Notes"])) for r in rs]
    return out + [""]


def table_index(rows):
    idx = collections.defaultdict(list)
    for r in rows:
        for t in [t.strip() for t in r["DB_Tables"].split(";") if t.strip()]:
            idx[t].append(r["FR_ID"])
    out = ["| 테이블 | 인용한 FR 수 | FR 목록 |", "|---|---|---|"]
    out += ["| %s | %d | %s |" % (t, len(v), ", ".join(v)) for t, v in sorted(idx.items())]
    return out


def screen_index(rows):
    idx = collections.defaultdict(int)
    for r in rows:
        for sc in [x.strip() for x in r["FE_Screen"].split(";") if x.strip()]:
            idx[sc] += 1
    out = ["| 화면 | 연결된 FR 수 |", "|---|---|"]
    out += ["| %s | %d |" % (sc, n) for sc, n in sorted(idx.items())]
    return out


def gap_table(rows):
    out = ["| FR_ID | FR_Title | 없는 항목 | 해결 제안 |", "|---|---|---|---|"]
    n = 0
    for r in rows:
        if r["MVP_Scope"] == "Out of MVP":
            continue
        cross = r.get("Cross_Cutting") == "Y"
        miss = []
        if not r["API"] and not cross:
            miss.append("API")
        if not r["FE_Screen"]:
            miss.append("화면")
        if not r["DB_Tables"] and r["DB_Status"] != "N/A":
            miss.append("테이블")
        if miss:
            n += 1
            out.append("| %s | %s | %s | %s |" % (r["FR_ID"], esc(r["FR_Title"]), ", ".join(miss), esc(r["Notes"])))
    return n, out


def replace_between(md, start_pat, end_pat, new_lines):
    """start_pat 줄부터 end_pat 줄 직전까지를 new_lines 로 교체"""
    lines = md.split("\n")
    s = next(i for i, ln in enumerate(lines) if re.match(start_pat, ln))
    e = next(i for i in range(s + 1, len(lines)) if re.match(end_pat, lines[i]))
    return "\n".join(lines[:s] + new_lines + lines[e:])


def replace_first_table(md, heading_pat, new_table):
    lines = md.split("\n")
    h = next(i for i, ln in enumerate(lines) if re.match(heading_pat, ln))
    s = next(i for i in range(h, len(lines)) if lines[i].startswith("|"))
    e = s
    while e < len(lines) and lines[e].startswith("|"):
        e += 1
    return "\n".join(lines[:s] + new_table + lines[e:])


CASES_CSV = os.path.join(ROOT, "docs", "traceability", "test_cases.csv")
CASES_MD = os.path.join(ROOT, "docs", "design", "영농경영플랫폼_테스트케이스정의서_v1.0.md")


def render_cases(check=False):
    """test_cases.csv(SSOT) → 열람용 테스트케이스정의서 MD (도메인별)"""
    with open(CASES_CSV, encoding="utf-8-sig", newline="") as f:
        cases = list(csv.DictReader(f))
    dom = {}
    for r in load():
        dom[r["FR_ID"]] = r["Domain"]
    by = collections.OrderedDict()
    for c in cases:
        key = dom.get(c["Req_ID"], "공통(스키마·비기능)")
        by.setdefault(key, []).append(c)
    def sort_key(k):
        m = re.match(r"DOM-(\d+)", k)
        return (0, int(m.group(1))) if m else (1, 0)
    out = ["# 영농경영플랫폼 테스트케이스정의서 v1.0", "",
           "- 원본(SSOT): `docs/traceability/test_cases.csv` — 이 문서는 그 CSV의 열람용 뷰이며 `scripts/trace_render.py`가 생성한다. 직접 고치지 않는다.",
           "- 근거: ADR-0155(테스트 우선·구현 완료 정의), `docs/design/영농경영플랫폼_테스트전략_v1.0.md`.",
           "- 총 %d건 (FR 케이스 %d, DB %d, NFR %d). FR 케이스는 매트릭스의 MVP FR 157건 전부에 대해 정의돼 있다." % (
               len(cases), sum(1 for c in cases if c["Req_ID"].startswith("FR-")),
               sum(1 for c in cases if c["Layer"] == "DB"), sum(1 for c in cases if c["Layer"] == "NFR")),
           "- 시드 케이스는 API·화면 명세에서 자동 생성한 골격이다. 값 단위 기대결과는 승인 검토와 구현 PR 리뷰에서 구체화한다(구체화는 CSV 수정으로, 케이스를 줄이거나 약하게 만드는 변경은 사유를 남긴다).", ""]
    for k in sorted(by, key=sort_key):
        out += ["## " + k, "", "| TC_ID | 구분 | 제목 | 사전조건 | 절차 | 기대결과 | 근거 |", "|---|---|---|---|---|---|---|"]
        for c in by[k]:
            out.append("| %s | %s | %s | %s | %s | %s | %s |" % tuple(esc(c[x]) for x in
                       ["TC_ID", "Type", "Title", "Preconditions", "Steps", "Expected", "Spec_Ref"]))
        out.append("")
    text = chr(10).join(out)
    if check:
        try:
            return open(CASES_MD, encoding="utf-8").read() != text
        except OSError:
            return True
    with open(CASES_MD, "w", encoding="utf-8") as f:
        f.write(text)
    return True


def render(check=False):
    rows = load()
    with open(MD_PATH, encoding="utf-8") as f:
        old = f.read()
    md = old
    md = replace_between(md, r"## 1\. ", r"## 2\. ", summary(rows))
    md = replace_between(md, r"## 2\. ", r"## 3\. ", ["## 2. Core 매트릭스 (도메인별)", ""] + domain_blocks(rows, "Core"))
    md = replace_between(md, r"## 3\. ", r"## 4\. ", ["## 3. Extended 매트릭스 (도메인별)", ""] + domain_blocks(rows, "Extended"))
    md = replace_first_table(md, r"### 4\.1 ", table_index(rows))
    md = replace_first_table(md, r"### 4\.2 ", screen_index(rows))
    n, gt = gap_table(rows)
    md = replace_first_table(md, r"### 5\.1 ", gt)
    n_mvp = sum(1 for r in rows if r["MVP_Scope"] != "Out of MVP")
    md = re.sub(r"총 \d+건 \(MVP 범위 [^)]*\)\.", "총 %d건 (MVP 범위 %d건 중)." % (n, n_mvp), md, count=1)
    md = md[:md.index("## 6. 부록")] + "\n".join(appendix(rows))
    if check:
        return md != old
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write(md)
    return True


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
    chk = "--check" in sys.argv
    changed = render(check=chk)
    if os.path.exists(CASES_CSV):
        changed = render_cases(check=chk) or changed
    if chk:
        print("[trace_render] " + ("MD가 matrix.csv와 다름(갱신 필요)" if changed else "MD가 matrix.csv와 일치"))
        sys.exit(1 if changed else 0)
    print("[trace_render] MD 갱신 완료")
