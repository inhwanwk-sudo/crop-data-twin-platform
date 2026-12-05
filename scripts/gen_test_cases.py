#!/usr/bin/env python3
"""
gen_test_cases.py — docs/traceability/test_cases.csv 의 최초 시드(초안)를 만든다. (ADR-0155)

입력: docs/traceability/matrix.csv (FR 목록·API·화면·DB), API 명세 Core v1.25 / Extended v1.9 (엔드포인트 행),
      docs/design/tools/out/matrix_v110.json (역할×Permission 배정), 이 파일의 SPECIAL(고위험 규칙 케이스, 손으로 작성).
출력: docs/traceability/test_cases.csv

test_cases.csv 가 케이스 정의의 원본(SSOT)이다. 시드 이후에는 CSV 를 직접(PR 리뷰로) 고친다.
그래서 이 스크립트는 CSV 가 이미 있으면 --force 없이는 아무것도 쓰지 않는다.

사용법: python scripts/gen_test_cases.py [--force]
"""
import csv
import json
import os
import re
import sys
import collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tc_fields as TF
import tc_accept_a, tc_accept_b, tc_accept_c, tc_accept_d

ACC = {}
for _m in (tc_accept_a, tc_accept_b, tc_accept_c, tc_accept_d):
    ACC.update(_m.ACC)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MATRIX = os.path.join(ROOT, "docs", "traceability", "matrix.csv")
OUT = os.path.join(ROOT, "docs", "traceability", "test_cases.csv")
ROLES_JSON = os.path.join(ROOT, "docs", "design", "tools", "out", "matrix_v110.json")
API_FILES = [
    ("Core", os.path.join(ROOT, "docs", "design", "영농경영플랫폼_API명세_MVP-Core_v1.25.md")),
    ("Extended", os.path.join(ROOT, "docs", "design", "영농경영플랫폼_API명세_MVP-Extended_v1.9.md")),
]
FIELDS = ["TC_ID", "Req_ID", "Scope", "Level", "Layer", "Type", "Title", "Preconditions", "Steps", "Expected",
          "Spec_Ref", "Gate", "Status"]

# ADR-0058 / API 명세 §0.5.3 — Idempotency-Key + updated_at 낙관적 잠금 대상(금전·승인 API)
MONEY = {
    ("POST", "/sales-logs"), ("POST", "/sales-logs/{id}/confirm"), ("POST", "/sales-logs/{id}/cancel"),
    ("PATCH", "/sales-logs/{id}"), ("POST", "/sales-logs/{id}/settlement"), ("POST", "/settlements/{id}/payments"),
    ("POST", "/settlements/{id}/cancel"), ("PATCH", "/payments/{id}"),
    ("POST", "/farm-businesses/{id}/close-monthly"), ("POST", "/crop-cycles/{id}/close-season"),
    ("POST", "/close-periods/{id}/reopen-requests"), ("POST", "/close-periods/{id}/reopen"),
    ("POST", "/cost-logs/allocations"), ("PUT", "/cost-logs/allocations/{allocation_group_id}"),
}
CALC_WORDS = re.compile(r"산출|계산|환산|배분|채번|집계|판정|가중평균|손익분기|편차")
ROLE_FULL = {"FO": "FARM_OWNER", "FM": "FARM_MANAGER", "FW": "FIELD_WORKER", "SM": "SALES_MANAGER",
             "AM": "ACCOUNT_MANAGER", "CO": "CONSULTANT", "SA": "SYS_ADMIN"}
ALL_ROLES = ["FO", "FM", "FW", "SM", "AM", "CO", "SA"]

# 고위험 규칙은 tc_accept_a~d.py 의 FR별 수용기준 케이스(ACC)로 옮겼다(FR 매핑 오류가 있던 초기 SPECIAL 폐기).
SPECIAL = {}

# 전역(DB) 케이스 — 특정 FR 이 아니라 스키마 전체에 대한 검증
DB_CASES = [
    ("DB-01", "스키마 빌드", "빈 PostgreSQL(PostGIS)에 DDL 001, 004~018 을 순서대로 적용", "오류 없이 완료, 업무 테이블 76개(spatial_ref_sys 제외) 존재"),
    ("DB-02", "FK·CHECK 무결성", "CHECK 가 있는 상태 컬럼(sales_log.approval_status, crop_cycle.status 등)에 허용 외 값 INSERT", "각각 CHECK 위반 거부"),
    ("DB-03", "취소 사유 제약", "cancelled_at 이 있고 cancel_reason 이 NULL 인 행을 13개 취소 대상 테이블에 INSERT/UPDATE", "chk_*_cancel_reason 위반 거부"),
    ("DB-04", "crop_cycle_id 구성·불변", "crop_cycle_id 를 {연도}-{필지}-{작물}-{품종}-{재배방식}-{순번4} 형식으로 생성 후 핵심 속성 변경 시도", "형식 위반 거부, 핵심 속성 변경은 새 crop_cycle_id 발급 경로만 허용"),
    ("DB-05", "동의 기록 불변·훅 기본값", "consent_log 에 부여/철회 행 추가, 기존 행 UPDATE 시도, DDL 016 컬럼 기본값 확인", "새 행 추가만 허용(앱 규칙), scope_type 기본 FARM, FARM 이면 scope_ref_id NULL 강제"),
    ("DB-06", "물리 삭제 금지 경로", "업무 기록 테이블에 대한 앱 계정(farm_app_user)의 DELETE 권한", "DELETE 권한 없음 또는 앱 코드에 DELETE 경로 없음(ADR-0019)"),
    ("DB-07", "감사로그 보관", "audit_log 3년 경과분 처리 정책", "삭제 실행은 잠정 보류(ADR-0089) — 자동 삭제 잡이 없음을 확인"),
    ("DB-09", "ADR-0156 신규 제약", "field.drainage_type 허용 외 값, field_plot 구획 코드 중복(활성 행)·면적 0·사유 없는 취소, otp_provider_config 활성 2행, 취소된 구획 코드 재사용", "각각 CHECK/UNIQUE 위반 거부, 취소된 구획 코드 재사용은 허용"),
    ("DB-10", "기준정보·권한 시드(DDL 18)", "DDL 18 적용 후 건수·무결성 조회", "code_category 12, code_detail 106, crop_master 5, work_code 28(작업영역·작물 연결, 생육단계는 24건 연결·수확후/정산기 4건 NULL), permission 71, role_permission 189, role_data_scope 7. 모든 상세코드의 부모는 같은 분류 안, 비용 상세 14개는 정확히 하나의 대분류에 소속, PEST_TYPE 상세코드 중복 없음(ETC_DISEASE·ETC_PEST)"),
    ("DB-11", "idempotency_key 제약(DDL 19)", "같은 (사용자·키·메서드·경로)로 두 번 INSERT, 허용 외 메서드(DELETE), 응답 상태 범위 밖 값, 기본 만료 시각", "유일 제약·CHECK 위반 거부, 같은 키라도 경로가 다르면 허용, expires_at 기본값 = created_at + 48시간"),
    ("DB-08", "마이그레이션 재실행 안전성", "DDL 009~016 을 이미 적용된 DB 에 다시 적용", "오류로 중단되거나 변경 없음(데이터 파괴 없음)"),
]

NFR_CASES = [
    ("NFR-04", "PERF", "일반 조회 2초 이내", "동시 사용자 20명 부하에서 목록·상세 GET 의 95퍼센타일", "p95 ≤ 2초"),
    ("NFR-05", "PERF", "등록·수정 3초 이내", "동시 20명 부하에서 POST/PATCH 의 95퍼센타일", "p95 ≤ 3초"),
    ("NFR-06", "PERF", "코드·기준정보 조회 1초 이내", "GET /code-details 등 코드 조회", "p95 ≤ 1초"),
    ("NFR-07", "PERF", "대시보드 3초 이내", "GET /dashboard/metrics 연 단위 조회", "p95 ≤ 3초"),
    ("NFR-08", "PERF", "손익분석 5초 이내", "GET /crop-cycles/{id}/profit-summary 대량 데이터(작형 200개)", "p95 ≤ 5초"),
    ("NFR-03", "LOAD", "동시 사용자 20명·10~20 TPS", "20 가상사용자 혼합 시나리오 30분", "오류율 < 1%, 응답시간 NFR-04~08 충족"),
    ("NFR-09", "SEC", "파일 업로드 10MB 제한", "10MB 이하 / 초과 파일 업로드", "허용 / 거부(400)"),
    ("NFR-13", "OPS", "가용성 99.0%", "헬스체크·재기동 절차 점검(운영 단계)", "월 가용성 99.0% 이상 모니터링 지표 확보"),
    ("NFR-14", "OPS", "복구시간(RTO) 8시간", "백업에서 복구 리허설", "8시간 이내 서비스 재개"),
    ("NFR-15", "OPS", "복구시점(RPO) 24시간 / 백업 일 1회", "백업 스케줄 확인 + 복구 데이터 시점 확인", "백업 주기 1일, 데이터 손실 ≤ 24시간"),
    ("NFR-16", "OPS", "일반 로그 3개월 보관", "로그 보관 설정 점검", "3개월 보관·초과분 정리"),
    ("NFR-17", "OPS", "감사로그 3년 보관(삭제 보류)", "audit_log 보관 정책 점검", "3년 보관, 삭제 잡 없음(ADR-0089)"),
    ("NFR-19", "SEC", "JWT 인증, 비밀번호 해시 저장", "로그인 응답·DB 확인, Access/Refresh 만료·폐기", "평문 저장 없음, 토큰 만료·폐기 동작"),
    ("NFR-20", "SEC", "Backend 권한 재검증(이중 검증)", "프런트 우회로 모든 API 를 권한 없는 역할로 직접 호출", "전 엔드포인트 403 (엔드포인트×역할 매트릭스 자동 생성 테스트)"),
    ("NFR-21", "SEC", "중요 행위 감사로그 필수", "판매확정·정산확정·월마감·권한변경 실행 후 audit_log 조회", "행위마다 audit_log 1건 이상(행위자·역할·사유·전후값)"),
    ("NFR-WORK-01", "UX", "현장 입력 평균 1분 이내", "모바일 작업일지 입력 시나리오 5회 측정(현장 사용자)", "평균 ≤ 60초"),
    ("NFR-WORK-02", "E2E", "오프라인 입력·임시저장", "네트워크 차단 상태 입력·저장, 복구 후 동기화", "입력 가능, 데이터 유실 없음"),
    ("NFR-DATASRC-01", "E2E", "외부데이터 출처·검토상태 상시 표시", "외부데이터를 쓰는 화면·응답 전수", "출처·검토상태 표시"),
    ("NFR-PEST-01", "E2E", "AI 신뢰도·면책 문구 상시 표시", "AI 조언 응답 화면·API 전수", "confidence_level·면책 문구 포함"),
]


def load_roles():
    m = json.load(open(ROLES_JSON, encoding="utf-8"))
    return m["assign"]


def parse_api():
    rows = {}
    for scope, path in API_FILES:
        for line in open(path, encoding="utf-8"):
            # 1) 엔드포인트 표 행: | GET / PATCH | `/path` ... | FR | 권한 | 본문 | 비고 |
            m = re.match(r"\|\s*((?:GET|POST|PATCH|PUT|DELETE)(?:\s*[/,]\s*(?:GET|POST|PATCH|PUT|DELETE))*)\s*\|\s*`([^`]+)`([^|]*)\|(.*)$", line)
            if m:
                cells = [c.strip() for c in m.group(4).replace(chr(92) + "|", "~~").split("|")]
                p = m.group(2).split("?")[0]
                for method in re.findall(r"GET|POST|PATCH|PUT|DELETE", m.group(1)):
                    nb = cells[2] if len(cells) > 2 else ""
                    if (method, p) in rows and not TF.parse_fields(nb):
                        rows[(method, p)]["note"] += " / [%s] %s" % (scope, nb)
                        continue
                    rows[(method, p)] = {"perm": cells[1] if len(cells) > 1 else "",
                                         "body": cells[2] if len(cells) > 2 else "",
                                         "note": cells[3] if len(cells) > 3 else "", "scope": scope}
                continue
            # 2) 변경 이력 표 행: | 신규 | `POST /path` | 설명 | 근거 |  (본문 표에 없는 엔드포인트의 보완)
            m = re.match(r"\|\s*(?:신규|정정)[^|]*\|\s*`((?:GET|POST|PATCH|PUT|DELETE)\s+(/[^`]*))`\s*\|([^|]*)\|", line)
            if m:
                key = (m.group(1).split()[0], m.group(2).split("?")[0])
                if key not in rows:
                    rows[key] = {"perm": "", "body": m.group(3).strip(), "note": "(변경 이력표 기준 — 엔드포인트 표에 행 없음)",
                                 "scope": scope}
    return rows


BODY_ALIAS = {("PATCH", "/disaster-logs/{id}"): ("POST", "/disaster-logs"),
              ("PATCH", "/growth-observations/{id}"): ("POST", "/growth-observations"),
              ("PATCH", "/pest-logs/{id}"): ("POST", "/pest-logs")}
BODY_OVERRIDE = {("POST", "/auth/login"): "user_id, password",
                 ("PATCH", "/farm-businesses/{id}"): "business_name?, business_type?, location?, labor_hours_per_day?, reason"}


def endpoints_of(api_cell):
    """매트릭스 API 열('GET / POST /x; PATCH /y')을 (method, path) 목록으로"""
    out = []
    for part in [x.strip() for x in api_cell.split(";") if x.strip()]:
        m = re.match(r"((?:GET|POST|PATCH|PUT|DELETE)(?:\s*/\s*(?:GET|POST|PATCH|PUT|DELETE))*)\s+(/\S*)", part)
        if m:
            for me in re.findall(r"GET|POST|PATCH|PUT|DELETE", m.group(1)):
                out.append((me, m.group(2).split("?")[0]))
    return out


def roles_for(perm_cell, assign):
    codes = re.findall(r"\b[A-Z][A-Z0-9]+(?:_[A-Z0-9]+)+\b", perm_cell)
    allowed = []
    for c in codes:
        for r in assign.get(c, []):
            if r not in allowed:
                allowed.append(r)
    return codes, allowed


def clip(s, n=160):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def main():
    force = "--force" in sys.argv
    if os.path.exists(OUT) and not force:
        print("[gen_test_cases] test_cases.csv 가 이미 있어 아무것도 쓰지 않았다(SSOT는 CSV). 덮어쓰려면 --force")
        return
    assign = load_roles()
    api = parse_api()
    mrows = list(csv.DictReader(open(MATRIX, encoding="utf-8-sig", newline="")))
    cases = []
    missing_special = [k for k in SPECIAL if k not in {r["FR_ID"] for r in mrows}]
    for r in mrows:
        fr, scope = r["FR_ID"], r["MVP_Scope"]
        if scope == "Out of MVP":
            continue
        seq = [0]

        def add(level, layer, typ, title, pre, steps, exp, ref):
            seq[0] += 1
            cases.append({"TC_ID": "TC-%s-%02d(%s)" % (fr, seq[0], level), "Req_ID": fr, "Scope": scope,
                          "Level": level, "Layer": layer, "Type": typ, "Title": clip(title, 150),
                          "Preconditions": clip(pre, 200), "Steps": clip(steps, 260), "Expected": clip(exp, 300),
                          "Spec_Ref": ref, "Gate": "Y", "Status": "Defined"})

        eps = [e for e in endpoints_of(r["API"]) if e in api]
        cross = r["Cross_Cutting"] == "Y"
        title = r["FR_Title"]
        anyperm = None
        for (me, p) in eps:
            row = api[(me, p)]
            codes, allowed = roles_for(row["perm"], assign)
            ref = "API명세 %s %s %s" % (row["scope"], me, p)
            who = ", ".join(allowed) if allowed else "(권한 매핑표 확인)"
            exp = row["body"] if row["body"] else "정상 응답"
            body_eff = BODY_OVERRIDE.get((me, p)) or row["body"]
            if (me, p) in BODY_ALIAS and BODY_ALIAS[(me, p)] in api:
                body_eff = api[BODY_ALIAS[(me, p)]]["body"].split("→")[0] + ", reason"
            flds = TF.parse_fields(body_eff)
            ex = TF.example_body(flds)
            add("IT", "BE", "HAPPY", "%s %s — 권한 보유 역할이 정상 요청" % (me, p),
                "%s 권한(%s) 보유 역할 %s, 필요한 선행 데이터 준비" % ("/".join(codes) or "권한", row["perm"][:40], who),
                "%s %s 를 유효한 값으로 호출%s" % (me, p, (" — 본문 예: " + ex) if ex else ""),
                "2xx 응답. " + exp + (" / " + row["note"] if row["note"] else ""), ref)
            anyperm = anyperm or (codes, allowed, me, p, row)
            if me in ("POST", "PATCH", "PUT") and (flds or "필수" in row["body"] or "reason" in row["body"]):
                vs = TF.valid_steps(flds)
                add("IT", "BE", "VALID", "%s %s — 필수·형식 위반은 400" % (me, p),
                    "권한 보유 역할로 로그인", vs or "필수 필드 누락 / 형식 오류 / 범위 밖 값으로 호출",
                    "400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음", ref)
            if me in ("POST", "PATCH", "PUT") and re.search(r"마감|CLOSED_PERIOD", row["note"] + row["body"]):
                add("IT", "BE", "CLOSED", "%s %s — 마감된 기간이면 409 CLOSED_PERIOD" % (me, p),
                    "대상 연월/작형이 마감됨", "마감 기간에 해당하는 값으로 호출",
                    "409 CLOSED_PERIOD + 재오픈 절차 안내, 데이터 변경 없음", ref)
            if (me, p) in MONEY:
                add("IT", "BE", "IDEMP", "%s %s — 같은 Idempotency-Key 재전송은 최초 응답을 반환" % (me, p),
                    "금전·승인 API, idempotency_key 테이블(ADR-0157)", "같은 Idempotency-Key·같은 본문으로 2회 / 같은 키·다른 본문 / 동시 중복(처리 중) / 4xx 응답 후 같은 키로 수정 재전송 / 키 없이 호출",
                    "두 번째 응답이 첫 응답과 같고 데이터는 1회만 반영, 다른 본문·처리 중 중복은 409 IDEMPOTENCY_CONFLICT, 4xx 응답은 저장되지 않아 수정 재전송이 가능, 키 없으면 400", ref)
                if me in ("PATCH", "PUT"):
                    add("IT", "BE", "STALE", "%s %s — 오래된 updated_at 이면 409 CONCURRENT_UPDATE" % (me, p),
                        "다른 사용자가 먼저 수정함", "조회 시점의 updated_at 으로 수정 요청",
                        "409 CONCURRENT_UPDATE, 데이터 변경 없음", ref)
            if re.search(r"/(cancel|approve|reject|confirm|reopen|convert|end|deactivate)$", p):
                add("IT", "BE", "STATE", "%s %s — 허용되지 않는 상태에서는 409 INVALID_STATE_TRANSITION" % (me, p),
                    "대상이 이미 처리된(확정·취소·종료) 상태", "같은 동작을 다시 요청",
                    "409 INVALID_STATE_TRANSITION, 상태·집계 불변", ref)
            if me in ("POST", "PATCH", "PUT") and re.search(r"audit_log|reason|사유", row["body"] + row["note"]):
                add("IT", "BE", "AUDIT", "%s %s — 사유 필수이고 audit_log 에 전후값이 남는다" % (me, p),
                    "권한 보유 역할", "reason 없이 / 있이 호출 후 audit_log 조회",
                    "reason 없으면 400, 있으면 audit_log(행위자·역할·사유·before/after) 1건 기록", ref)
        if anyperm:
            codes, allowed, me, p, row = anyperm
            denied = [x for x in ALL_ROLES if x not in allowed]
            add("IT", "BE", "PERM", "%s %s — 권한 없는 역할·범위 밖 계정은 403" % (me, p),
                "허용 역할 %s / 거부 역할 %s" % (", ".join(allowed) or "-", ", ".join(denied) or "-"),
                "거부 역할과 다른 농가 소속 사용자로 호출", "403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음",
                "Permission매핑표 v1.11 · NFR-20")
        if cross:
            add("IT", "BE", "XCUT", "횡단 규칙 — %s" % clip(r["Applies_To"], 90),
                "규칙이 적용되는 각 엔드포인트의 대표 요청", "적용 대상 엔드포인트마다 규칙 위반 요청과 정상 요청 실행",
                "위반은 명세의 오류코드로 거부, 정상은 통과. 대상: " + r["Applies_To"], "matrix Applies_To (ADR-0155)")
        if CALC_WORDS.search(title):
            add("UT", "BE", "CALC", "계산 규칙 단위 테스트 — 경계값·0·취소 제외",
                "순수 계산 함수(DB 없이)", "대표값·경계값(0, 최대, 소수점, 취소 건 포함/제외)으로 계산 함수 호출",
                "FR 문장대로 계산: " + clip(title, 150), "FR 본문")
        screens = [s.strip() for s in r["FE_Screen"].split(";") if s.strip()]
        if screens:
            primary = ", ".join(screens[:3])
            add("E2E", "FE", "SCREEN", "화면 흐름 — %s" % primary,
                "해당 권한 역할로 로그인, 선행 데이터 준비", "화면 진입 → 목록/상세 확인 → 주 Action 수행",
                "API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: " + clip(title, 110),
                "화면설계명세서 " + primary)
            add("E2E", "FE", "ROLE", "화면 권한 — 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성",
                "허용 역할 / 비허용 역할 각각 로그인", "같은 화면 진입 후 Action 확인",
                "비허용 역할: 메뉴 비노출 또는 버튼 비활성+사유(CLAUDE 행 단위 CRUD 규칙), 직접 URL 진입도 차단. 민감정보(판매단가·손익)는 FIELD_WORKER 에 미노출",
                "화면설계명세서 · ADR-0061")
            if any(re.search(r"-M-\d+$", s) for s in screens):
                add("E2E", "FE", "OFFLINE", "모바일 — 네트워크 불안정 시 입력 보존·재시도",
                    "모바일 뷰포트, 네트워크 차단/복구", "입력 중 네트워크 차단 → 저장 → 복구",
                    "입력값 유실 없음, 복구 후 전송, 중복 등록 없음", "ADR-0018 · NFR-WORK-02")
        for (layer, level, typ, t, pre, steps, exp, ref) in SPECIAL.get(fr, []):
            add(level, layer, typ, t, pre, steps, exp, ref)
        # 모든 FR: 수용기준(ACCEPT) 케이스 — FR 문장을 구체 시나리오로 분해한 것(tc_accept_a~d.py)
        details = ACC.get(fr)
        if details is None:
            raise SystemExit("ACC 상세가 없는 MVP FR: " + fr)
        for ent in details:
            kind_, t_, st_, ex_ = ent[0], ent[1], ent[2], ent[3]
            pre_ = ent[4] if len(ent) > 4 else "표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가"
            lv, ly = {"BE": ("IT", "BE"), "FE": ("E2E", "FE"), "UT": ("UT", "BE")}[kind_]
            add(lv, ly, "ACCEPT", t_, pre_, st_, ex_, "PRD v1.23 " + fr)
    cases_before = len(cases)
    for (cid, title, steps, exp) in DB_CASES:
        cases.append({"TC_ID": "TC-%s(IT)" % cid, "Req_ID": "DB-GLOBAL", "Scope": "Core", "Level": "IT", "Layer": "DB",
                      "Type": "SCHEMA", "Title": title, "Preconditions": "임시 PostgreSQL(PostGIS)", "Steps": steps,
                      "Expected": exp, "Spec_Ref": "database/ddl · ADR-0019/0057/0089", "Gate": "Y", "Status": "Defined"})
    for (nid, kind, title, steps, exp) in NFR_CASES:
        cases.append({"TC_ID": "TC-%s-01(%s)" % (nid, kind), "Req_ID": nid, "Scope": "Release", "Level": kind,
                      "Layer": "NFR", "Type": kind, "Title": title, "Preconditions": "스테이징 환경, 시드 데이터",
                      "Steps": steps, "Expected": exp, "Spec_Ref": "PRD v1.23 NFR", "Gate": "Release",
                      "Status": "Defined"})
    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(cases)
    by = collections.Counter(c["Level"] for c in cases)
    print("[gen_test_cases] %d cases → %s" % (len(cases), OUT))
    print("  Level:", dict(by), " Type:", dict(collections.Counter(c["Type"] for c in cases)))
    if missing_special:
        print("  [경고] SPECIAL 의 FR 이 매트릭스에 없음:", missing_special)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
    main()
