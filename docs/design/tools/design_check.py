# -*- coding: utf-8 -*-
"""설계 일관성 점검기 (읽기 전용). 실행: python docs/design/tools/design_check.py
출력: docs/design/tools/out/ (CSV 매트릭스, check_report.md). 와이어프레임 폴더는 환경변수 WF_DIRS(구분자 ;)로 지정, 기본은 비어 있음."""
import os, re, csv, docx
from collections import defaultdict

R = r"D:\WKS\crop-data-twin-platform"
DES = os.path.join(R, "docs", "design")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)
WF_DIRS = [d for d in os.environ.get("WF_DIRS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "wireframes", "project") + ";" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "wireframes", "e1")).split(";") if d]
CUR_CORE_API = "1.26"
CUR_EXT_API = "1.10"


def rd(p):
    return open(p, encoding="utf-8").read()


def docx_text(p):
    d = docx.Document(p)
    parts = [pp.text for pp in d.paragraphs]
    for t in d.tables:
        for r in t.rows:
            for c in r.cells:
                parts.append(c.text)
    return "\n".join(parts)


CUR = {
    "core_api": os.path.join(DES, "영농경영플랫폼_API명세_MVP-Core_v1.26.md"),
    "ext_api": os.path.join(DES, "영농경영플랫폼_API명세_MVP-Extended_v1.10.md"),
    "core_spec": os.path.join(DES, "영농경영플랫폼_화면설계명세서_MVP-Core_v1.33.docx"),
    "ext_spec": os.path.join(DES, "영농경영플랫폼_화면설계명세서_MVP-Extended_v1.15.docx"),
    "perm": os.path.join(DES, "영농경영플랫폼_Permission매핑표_v1.12.docx"),
    "prd": os.path.join(R, "docs", "prd", "영농경영플랫폼_요구사항정의서_v1.23.docx"),
    "adr": os.path.join(R, "docs", "DECISIONS.md"),
    "claude": os.path.join(R, "CLAUDE.md"),
}
DDL_DIR = os.path.join(R, "database", "ddl")

# ---- 1. ADR ----
adr_txt = rd(CUR["adr"])
ADR_DEF = dict(re.findall(r"^## (ADR-\d{4})\. (.+)$", adr_txt, re.M))
ADR_STATUS = {}
for m in re.finditer(r"^## (ADR-\d{4})\.[^\n]*\n\n- \*\*상태\*\*: ([^\n]+)", adr_txt, re.M):
    ADR_STATUS[m.group(1)] = m.group(2).strip()
ADR_INDEX = set(re.findall(r"^\| (ADR-\d{4}) \|", adr_txt, re.M))

# ---- 2. PRD FR ----
FR_IDS = sorted(set(re.findall(r"FR-[A-Z]+-\d+", docx_text(CUR["prd"]))))

# ---- 3. API ----
API_ROWS = []


def parse_api(path, label):
    for line in rd(path).split("\n"):
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells or not re.match(r"^(GET|POST|PATCH|PUT|DELETE)", cells[0]):
            continue
        paths = re.findall(r"`(/[^`]+)`", cells[1] if len(cells) > 1 else "")
        fr = cells[2] if len(cells) > 2 else ""
        perm = cells[3] if len(cells) > 3 else ""
        body = cells[4] if len(cells) > 4 else ""
        note = " | ".join(cells[5:]) if len(cells) > 5 else ""
        tables = sorted(set(re.findall(r"`([a-z_]+)`", body)))
        for p in paths:
            API_ROWS.append(dict(src=label, method=cells[0], path=p, fr=fr, perm=perm,
                                 tables=";".join(tables), adr=";".join(sorted(set(re.findall(r"ADR-\d{4}", note + fr + body)))),
                                 body=body[:160], note=note[:160]))


parse_api(CUR["core_api"], "core")
parse_api(CUR["ext_api"], "ext")


def norm(p):
    return re.sub(r"\{[^}]*\}", "{}", p).split("?")[0].rstrip("/")


API_SET = {norm(r["path"]) for r in API_ROWS}
API_ANY = set()
for f in (CUR["core_api"], CUR["ext_api"]):
    for p in re.findall(r"`(/[a-z][^`\s]*)`", rd(f)):
        API_ANY.add(norm(p))

# ---- 4. DDL ----
DDL_FILES = sorted(f for f in os.listdir(DDL_DIR) if f.endswith(".sql"))
ddl_text = "\n".join(rd(os.path.join(DDL_DIR, f)) for f in DDL_FILES)
DDL_TABLES = set(re.findall(r"CREATE TABLE (?:IF NOT EXISTS )?(\w+)", ddl_text))

# ---- 5. Permission ----
perm_text = docx_text(CUR["perm"])
PERM_CODES = set(re.findall(r"\b[A-Z][A-Z0-9]+(?:_[A-Z0-9]+)+\b", perm_text))
api_text = rd(CUR["core_api"]) + rd(CUR["ext_api"])
API_PERMS = set(re.findall(r"\b([A-Z][A-Z0-9]+_[A-Z0-9]+)\b", api_text))

# ---- 6. 화면설계 ----
SPEC_BLOCKS = {}
SPEC_FULL = {}
for key in ("core_spec", "ext_spec"):
    d = docx.Document(CUR[key])
    cur = None
    for p in d.paragraphs:
        m = re.match(r"^(SCR-[A-Z0-9-]+) — ", p.text)
        if m:
            cur = m.group(1)
            SPEC_BLOCKS[cur] = key
            continue
        if p.style.name.startswith("Heading"):
            cur = None
    SPEC_FULL[key] = docx_text(CUR[key])
SCREEN_IDS = set(SPEC_BLOCKS)

WF_FILES = {}
for folder in WF_DIRS:
    folder = os.path.normpath(folder)
    if os.path.isdir(folder):
        for f in os.listdir(folder):
            if f.endswith(".dc.html") and f.startswith("SCR-"):
                WF_FILES[f[:-8]] = os.path.join(folder, f)
# C12 only applies to templates whose renderVals() actually consumes a `context` prop
# (_TemplatePC/_TemplatePC_v2/_TemplateMobile/_TemplateMobile_v2). _TemplatePC_v3,
# _TemplateTabbedSplit_v1, _TemplateMasterDetail_v1, _TemplateTree_v1 never read
# p.context (confirmed 2026-11-02) — they use breadcrumb-label instead, so a missing
# context attribute there is correct, not a defect.
CONTEXT_TEMPLATES = {"_TemplatePC", "_TemplatePC_v2", "_TemplateMobile", "_TemplateMobile_v2"}


def wf_template(p):
    m = re.search(r'dc-import name="([^"]+)"', rd(p))
    return m.group(1) if m else ""


WF_NOCTX = sorted(k for k, p in WF_FILES.items()
                   if wf_template(p) in CONTEXT_TEMPLATES and 'context="{{context}}"' not in rd(p))

# ---- 점검 ----
checks = []


def add(cid, title, bad, note=""):
    checks.append(dict(id=cid, title=title, bad=list(bad), note=note))


add("C1", "ADR 정의↔색인 일치", sorted(set(ADR_DEF) ^ ADR_INDEX))

cited = set()
for f in (CUR["core_api"], CUR["ext_api"], CUR["claude"]):
    cited |= set(re.findall(r"ADR-\d{4}", rd(f)))
for k in ("core_spec", "ext_spec"):
    cited |= set(re.findall(r"ADR-\d{4}", SPEC_FULL[k]))
cited |= set(re.findall(r"ADR-\d{4}", ddl_text))
add("C2", "설계·DDL·CLAUDE 인용 ADR 이 정의되어 있음", sorted(cited - set(ADR_DEF)))

add("C3", "Accepted 가 아닌 ADR (Superseded 제외)",
    sorted(k for k, v in ADR_STATUS.items() if not v.startswith("Accepted") and "Superseded" not in v))

def expand_fr(text):
    # FR-X-01/02, FR-X-03~07, FR-X-01·02 표기를 펼친다
    out = set(re.findall(r"FR-[A-Z]+-\d+", text))
    for m in re.finditer(r"FR-([A-Z]+)-(\d+)((?:\s*[/~·,]\s*\d+)+)", text):
        dom = m.group(1)
        nums = [int(m.group(2))] + [int(x) for x in re.findall(r"\d+", m.group(3))]
        if "~" in m.group(3):
            nums = list(range(min(nums), max(nums) + 1))
        out |= {f"FR-{dom}-{n:02d}" for n in nums}
    return out


fr_cited = set()
for f in (CUR["core_api"], CUR["ext_api"]):
    fr_cited |= expand_fr(rd(f))
for k in ("core_spec", "ext_spec"):
    fr_cited |= expand_fr(SPEC_FULL[k])
add("C4", "설계가 인용한 FR 이 PRD v1.23 에 있음", sorted(fr_cited - set(FR_IDS)))
add("C5", "PRD FR 중 설계가 참조하지 않는 것 (추적 공백, 정보)", sorted(set(FR_IDS) - fr_cited),
    note="슬래시·범위 표기는 펼쳐서 계산(API·화면설계 기준). 매핑표는 제외")

scr_api = set()
for k in ("core_spec", "ext_spec"):
    for m in re.finditer(r"(?:GET|POST|PATCH|PUT|DELETE) `?(/[a-z][a-z0-9/{}_\-]*)", SPEC_FULL[k]):
        scr_api.add(norm(m.group(1)))
add("C6", "화면 명세가 참조하는 엔드포인트가 API 명세에 있음",
    sorted(p for p in scr_api if p not in API_SET and p not in API_ANY and len(p) > 3),
    note="'…/photos' 같은 약식 표기는 걸리지 않을 수 있음")
add("C7", "API 엔드포인트 중 어떤 화면 명세에도 없는 것 (정보)",
    sorted({norm(r["path"]) for r in API_ROWS} - scr_api),
    note="행정·내부 API 포함. 화면과 연결이 필요한지 Phase 4에서 판정")

api_tables = set()
for r in API_ROWS:
    api_tables |= {t for t in r["tables"].split(";") if t}
add("C8", "API 가 참조하는 테이블이 DDL 에 있음", sorted(t for t in api_tables if t not in DDL_TABLES and "_" in t and not t.startswith(("growth_stage",)) and re.search(r"(log|txn|lot|stock|rate|usage|cost|period|source|registry|approval|history|subscription|invitation|verification|role|standard|plan|cycle|code|detail|field|variety|crop|work|sales|settlement|payment|photo|allocation|observation|disaster|quality|test|market|risk|response|notification|audit|business|user|safety|feedback|lease)$", t)))

FR_SKIP = re.compile(r"^(ADR|FR|DDL|API|CLOSED|CONCURRENT|IDEMPOTENCY|INVALID|NOT|PERMISSION|VALIDATION|SYNC|UNIT|PAYMENT|OVERPAYMENT|MONTHLY|SEASON|OFFICIAL|LOCAL|PENDING|RESTRICTED|NO_BASELINE|IN_PROGRESS|FIELD_VALIDATION|GROWTH|COST|FUEL|REPAIR|INSURANCE|DEPRECIATION|EQUIPMENT_RENTAL|PEST_TYPE|PEST_ADVICE|QUALITY_GRADE|DISASTER_TYPE|CROP_CATEGORY|WORK_AREA|USAGE_DEDUCTION|MARKET_RISK_ALERT|EXTERNAL_ID|FARM_|SYS_|ASSIGNED|OWN_|CROP_CYCLE_SCOPE|ALL_FARM|STORAGE_LOT|REVIEW_|MATERIAL_(?!MANAGE)|LABOR_(?!MANAGE|CREATE|VIEW)|PEST_DISEASE_(?!APPROVE|CREATE|VIEW))")
NON_PERM_VALUES = {"ETC_DISEASE", "ETC_PEST", "NO_SALES", "AI_TRAINING", "ANONYMOUS_STATISTICS", "EQUIPMENT_TYPE", "RICE_SPECIFIC", "COMMON", "AUTH_INVALID", "ACCOUNT_LOCKED", "RATE_LIMITED", "REFRESH_REUSED", "VAPID_PUBLIC_KEY", "AUCTION_MARKET", "WHOLESALE_MARKET", "STORAGE_DISPOSAL", "KEEP_LOCAL", "KEEP_SERVER"}  # v1.10 점검: 판매채널 코드(ADR-0100)·폐기 거래유형(txn_type)은 권한 코드가 아님  # 동의 유형·코드 값(권한 아님)  # KEEP_LOCAL/KEEP_SERVER: ADR-0148 동기화 충돌 해결 API의 resolution 열거값(권한 아님)
add("C9", "API 권한 코드가 Permission 매핑표 v1.11 에 있음",
    sorted(c for c in API_PERMS if c not in PERM_CODES and not FR_SKIP.match(c) and c not in NON_PERM_VALUES),
    note="상태·역할·감사 토큰을 걸러낸 결과. 걸러낸 목록은 점검기 외부에서 재확인 필요")

add("C10", "명세 화면 중 와이어프레임 없음", sorted(SCREEN_IDS - set(WF_FILES)))
def _base(x):
    # 모바일 변형(-M, -M-02 등)은 명세의 "(PC+모바일)" 화면에 속하는지 확인한다
    return re.sub(r"-M(-\d+)?$", "", x)
add("C11", "와이어프레임 중 명세 미등재 (모바일 변형은 기본 화면 ID로 대조)",
    sorted(x for x in set(WF_FILES) - SCREEN_IDS if _base(x) not in SCREEN_IDS and x not in SCREEN_IDS),
    note="")
add("C12", "와이어프레임 dc-import 에 context 속성 없음", WF_NOCTX)

stale_pat = re.compile(r"현재 미적용|DDL 5 승인 후 유효|DDL 5는 제안|제안 상태|승인 후 SQL|SQL은 승인 후|\[ \] DDL 4|TODO: FIELD_VALIDATION_REQUIRED")
stale = []
for f in (CUR["core_api"], CUR["ext_api"], CUR["adr"]):
    for i, line in enumerate(rd(f).split("\n"), 1):
        if stale_pat.search(line):
            stale.append(f"{os.path.basename(f)}:{i}: {line.strip()[:70]}")
for k in ("core_spec", "ext_spec"):
    for i, line in enumerate(SPEC_FULL[k].split("\n"), 1):
        if stale_pat.search(line):
            stale.append(f"{k}:{i}: {line.strip()[:70]}")
add("C13", "낡은 상태 문구·미해결 표식 (TODO·미적용·제안)", stale)

ver_bad = []
for i, line in enumerate(SPEC_FULL["core_spec"].split("\n"), 1):
    for v in re.findall(r"Core API 명세 v[0-9.]+", line):
        if v != f"Core API 명세 v{CUR_CORE_API}":
            ver_bad.append(f"core_spec:{i}: {v}")
for i, line in enumerate(SPEC_FULL["ext_spec"].split("\n"), 1):
    for v in re.findall(r"API 명세 v[0-9.]+", line):
        if v != f"API 명세 v{CUR_EXT_API}":
            ver_bad.append(f"ext_spec:{i}: {v}")
add("C14", "화면설계 헤더의 API 버전이 현행과 다름", ver_bad)

api_md = rd(CUR["core_api"])
sec16 = api_md.split("## 16.")[-1].split("\n## ")[0] if "## 16." in api_md else ""
add("C15", "API §16 에 DDL 4·5·6 기록", [] if sec16 and all(d in sec16 for d in ("DDL 4", "DDL 5", "DDL 6")) else
    [d for d in ("DDL 4", "DDL 5", "DDL 6") if d not in sec16] or ["§16 없음"])

# ---- 출력 ----
with open(os.path.join(OUT, "matrix_endpoints.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["src", "method", "path", "fr", "perm", "tables", "adr", "body", "note"])
    w.writeheader()
    for r in API_ROWS:
        w.writerow({k: r.get(k, "") for k in w.fieldnames})
with open(os.path.join(OUT, "matrix_fr.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["FR", "설계_인용"])
    for fr in FR_IDS:
        w.writerow([fr, "Y" if fr in fr_cited else "N"])
with open(os.path.join(OUT, "matrix_screens.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["screen", "spec_doc", "wireframe", "context_attr"])
    for s in sorted(SCREEN_IDS | set(WF_FILES)):
        w.writerow([s, SPEC_BLOCKS.get(s, "-"), "Y" if s in WF_FILES else "N",
                    ("N" if s in WF_NOCTX else "Y") if s in WF_FILES else "-"])

lines = ["# Phase 0 기준선 점검 보고서 (자동 생성)", "",
         f"- ADR 정의 {len(ADR_DEF)}개, 상태 종류: " + ", ".join(sorted(set(v.split(' ')[0] for v in ADR_STATUS.values()))),
         f"- PRD FR {len(FR_IDS)}개, 설계가 인용한 FR {len(set(FR_IDS) & fr_cited)}개",
         f"- API 엔드포인트 행 {len(API_ROWS)}개 (Core+Extended), DDL 테이블 {len(DDL_TABLES)}개",
         f"- 화면 명세 {len(SCREEN_IDS)}개, 와이어프레임 파일 {len(WF_FILES)}개", "",
         "| 점검 | 내용 | 결과 |", "|---|---|---|"]
for c in checks:
    lines.append(f"| {c['id']} | {c['title']} | {'통과' if not c['bad'] else str(len(c['bad'])) + '건'} |")
lines.append("")
for c in checks:
    if c["bad"]:
        lines.append(f"## {c['id']} {c['title']} ({len(c['bad'])}건)")
        if c["note"]:
            lines.append(f"> {c['note']}")
        for b in c["bad"][:120]:
            lines.append(f"- {b}")
        lines.append("")
with open(os.path.join(OUT, "check_report.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("\n".join(lines[:22]))
