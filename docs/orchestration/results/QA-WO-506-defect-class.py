# -*- coding: utf-8 -*-
"""WO-506 step 7 - classification of every DEFECTS.md entry (QA-D-001 .. QA-D-109).  Prints a markdown table (--md) and the counts; read-only.
Severity comes from the header of each entry in DEFECTS.md (so the table cannot drift from the file); class / basis / owner are this WO's judgement, each with a one-line basis.

Classes:  F = fixed / closed (verified)   A = open, acceptance candidate (Low / Info)   C = open, release-blocking candidate (High, data integrity, security Medium+)
          G = carried to Gate 5            D = design follow-up (ADR / spec revision needed)   Q = open, small fix WO requested
"""
import collections
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')
LINES = open('d:/WKS/crop-data-twin-platform/docs/orchestration/DEFECTS.md', encoding='utf-8').read().split('\n')
HDR = re.compile(r'^## (QA-D-(\d{3})) \(([^,)]*)')
SEV = {}
seen = collections.Counter()
for ln in LINES:
    m = HDR.match(ln)
    if m:
        i = m.group(2)
        seen[i] += 1
        SEV[i + ('b' if seen[i] > 1 else '')] = m.group(3).strip()
SEV.setdefault('105', 'Medium')
SEV.setdefault('106', 'Low')
SEV.setdefault('107', 'Low')
SEV.setdefault('108', 'Low')
SEV.setdefault('109', 'Info')

C = {
 '001': ('G', '로그인 제한이 소켓 IP 기준 — 프록시 뒤 한 버킷은 배포 구성 의존, 로컬은 XFF 회전 무력(통과)·구분 규칙은 strict xfail(이번 실행 xfail 유지)', 'backend + 아키텍처(ADR), 운영'),
 '002': ('D', '423 vs 401 차이 재현(strict xfail) — 제품 결정(ADR)', 'PPM'),
 '003': ('F', '기동 배선 WO-005, 메인 세션 갱신 2026-11-19', '—'),
 '004': ('F', 'WO-116 실제 필지 라우트로 재확인', '—'),
 '005': ('F', 'WO-116 FW+타 농가 대표 시험', '—'),
 '006': ('F', 'WO-004b(메인 세션 갱신 2026-11-19), WO-116 재검증', '—'),
 '007': ('A', 'SYS_ADMIN 소속 요구 — 전역 권한은 ADR-0171 로 해결, 잔여는 Info(재검증 안 함)', 'backend'),
 '008': ('F', 'WO-009b', '—'), '009': ('F', 'WO-009b', '—'),
 '010': ('F', 'WO-505 Fixed 확인(MPO 통과)', '—'), '011': ('F', 'WO-505 Fixed 확인(압축 폭탄 413)', '—'), '012': ('F', 'WO-505 Fixed 확인(EXIF·COM 제거)', '—'),
 '013': ('F', 'ADR-0171 global_permissions, WO-119 Closed', '—'), '014': ('F', 'WO-505 Fixed 확인(같은 키+다른 쿼리 409)', '—'),
 '015': ('A', '처리 중 중단 시 같은 키 48시간 409 — ADR-0157 설계, 수용 위험(RESULT-WO-230 가정 3)', 'backend'),
 '016': ('F', '테스트 ruff 3건 — 이번 ruff 에서 해당 파일 위반 0(CI 명령 범위 2건은 다른 파일, QA-D-106)', '—'),
 '017': ('F', 'DDL 21 observation_photo 취소 열 — 임시 스키마 001+004~029 빌드 통과(TC-DB-01). 운영 DDL 적용은 Gate 5(G-01)', '운영'),
 '018': ('F', '권한 탐침 판정 코드 없음(frontend/src grep), /auth/me 권한 사용', '—'),
 '019': ('D', 'Permission매핑표 domain_code 6건 vs 시드 — 문서 개정(D-23)', 'PPM'),
 '020': ('F', '@trace FR-AUTH-16 존재(core/permissions.py), 감사 스크립트 Done', '—'),
 '021': ('F', '하네스', '—'), '022': ('F', 'WO-119 독립 재검증 Closed', '—'), '023': ('F', 'WO-119 Closed', '—'), '024': ('F', 'WO-119·WO-505 확인', '—'),
 '025': ('F', 'WO-119·WO-505(30개 번호 429)', '—'),
 '026': ('A', '비밀번호 변경 후 access token 15분 유효 — 수용 위험(ADR-0169 #6), strict xfail 유지', 'backend'),
 '027': ('F', 'WO-119 Closed', '—'), '028': ('F', 'trace_check worst-wins (WO-119)', '—'),
 '029': ('A', '대표자 휴대폰 노출 방식 API 별 상이(Info, 재검증 안 함)', 'backend'),
 '030': ('A', '필지코드 A01~Z99 상한 — PD-30 권장안 수용', '—'),
 '031': ('F', 'WO-229 확인(대표자 발급 화면)', '—'),
 '032': ('F', '이번 재실행: w1 account 실백엔드 5/5(REP3 시드 보강 후; 최초 실행 실패는 하네스 — QA-WO-506 §5)', '—'),
 '033': ('F', 'QA-D-063 구조 개선으로 대체', '—'), '034': ('F', 'FR-MENU-01 Done 복구, 메뉴 실백엔드 8/8', '—'),
 '035': ('A', 'SYS_ADMIN 사이드바에 계정/권한 관리 없음(Low 사용성) — 이번 WO 재검증 안 함, 설계 결정', 'PPM'),
 '036': ('F', 'WO-216', '—'), '037': ('F', 'WO-216', '—'), '038': ('F', 'WO-216', '—'),
 '039': ('F', '코드에 클립보드 복사 없음(ADR-0172 #3, 주석 확인)', '—'),
 '040': ('D', 'API 명세 §14 /auth/me 행 드리프트(D-23)', 'PPM'),
 '041': ('F', 'WO-229', '—'), '042': ('F', 'WO-229', '—'), '043': ('F', 'WO-209b, TC-DB-06 통과', '—'), '044': ('F', 'WO-229', '—'), '045': ('F', 'mypy 0(이번 319 파일)', '—'),
 '046': ('F', 'trace_check 결함 0', '—'), '047': ('F', 'WO-229', '—'), '048': ('F', 'DDL 28 인덱스(스키마 검증); 운영 적용 Gate 5', '운영'),
 '049': ('A', '목록 limit — QA-D-102 로 이어짐(W3 목록은 limit·offset·total)', 'backend'),
 '050': ('F', 'WO-209b', '—'), '051': ('A', 'ADR-0176 §6 현행 유지', '—'), '052': ('F', 'WO-227 구현, 실기기 푸시는 Gate 5(G-11)', '사용자·현장'),
 '053': ('F', 'WO-232', '—'), '054': ('F', 'WO-232', '—'),
 '055': ('D', '작업일지 관리자 화면 전용 권한 코드 없음 — Permission 개정+시드(D-19)', 'PPM'),
 '056': ('F', 'close-status API(WO-310)', '—'), '057': ('F', 'WO-329', '—'), '058': ('F', 'WO-232', '—'), '059': ('F', 'WO-232 API 종결, 화면은 064', '—'),
 '060': ('D', '알림 명세 필드명·DELETE 표기(D-23)', 'PPM'), '061': ('F', 'WO-232', '—'),
 '062': ('D', '작형 명세 3건 불일치(D-23)', 'PPM'), '063': ('F', 'WO-232 구조 개선', '—'), '064': ('F', 'WO-329 labor 실백엔드', '—'),
 '065': ('F', 'WO-316', '—'), '066': ('F', 'WO-416·429', '—'), '067': ('F', 'WO-313', '—'), '068': ('F', 'trace_check 결함 0(이번)', '—'),
 '069': ('A', 'Partial — 잔여 ruff 는 일회성 스크립트(CI 제외 경로 결정, Gate 5)', '메인 세션'),
 '070': ('A', 'Info/수용 — Core SQL 이 Extended 테이블을 읽는 곳 2곳 고정(정적 테스트 통과)', '—'),
 '071': ('D', '순이익이 정산 공제를 빼지 않음(D-01)', 'PPM'),
 '072': ('F', '이번 단일 프로세스 7,513건 연결 소진·설정 오류 0', '—'),
 '073': ('F', 'profit.real.ts 수정 확인(이번 재실행 4/4)', '—'), '074': ('F', 'NEW-* 잔존 0(이번 catalog check)', '—'),
 '075': ('F', '중간 JUnit archive/pre-WO-506 로 이동', '—'), '076': ('F', 'GET /equipment/cost-summary 선언 1곳(cost 모듈)', '—'),
 '077': ('F', '횡단 FR AUTH-03·04·12·19 @trace 존재(감사 스크립트 Done)', '—'),
 '078': ('F', 'test_w4_static 통과', '—'), '079': ('F', 'WO-429', '—'), '080': ('F', 'WO-429', '—'), '081': ('F', 'WO-429', '—'), '082': ('F', 'WO-429(문서 정렬은 D-23)', '—'),
 '083': ('D', '확장 POST 중복 제출 서버 방어 — ADR-0059 §0.5.3 확장(D-06); FE 완화는 WO-437·502 확인', 'PPM'),
 '084': ('D', 'PENDING_REVIEW·RESTRICTED_USE 출처 선택 합격 기준 미정의(D-07)', 'PPM'),
 '085': ('F', 'WO-429', '—'), '086': ('F', 'WO-429 (이후 신규 2건은 QA-D-106)', '—'), '087': ('F', 'matrix BE Done', '—'), '088': ('F', 'WO-434, 실서버 profit_loss 3/3(이번)', '—'),
 '089': ('A', '수용(test-first 증거 일부 공백)', '—'),
 '090': ('F', 'WO-436 — 이번 최초 실행에서 해당 strict xfail 0·통과', '—'), '091': ('F', 'WO-436 동일', '—'), '092': ('F', 'WO-436 동일', '—'),
 '093': ('F', 'WO-436(High) — 이번 최초 실행 AUTH-25-208·214 통과', '—'), '094': ('F', 'WO-436 — 감사 스크립트 BE @trace Y', '—'),
 '095': ('D', '기준정보·메뉴 전역이라 타 농가 단계 제외 — 설계 확인(Info)', 'PPM'), '096': ('D', '입금 취소가 §0.5.3 표에 없음 — 명세 후속(Info)', 'PPM'),
 '097': ('G', 'CI smoke-real 잡 — 첫 원격 실행 통과 후 종결(WO-435, G-09)', '사용자'), '097b': ('F', '무작위 id "777" 포함 — WO-501 정정', '—'),
 '098': ('F', 'WO-436 — xfail 표식 제거, 이번 통과', '—'), '099': ('G', '프록시 본문 크기 제한(G-14), strict xfail 유지', '운영'),
 '100': ('F', 'WO-438·504 재측정', '—'), '101': ('F', 'WO-438·504 재측정', '—'),
 '102': ('D', '4개 목록 limit 미적용 — ADR-0183 §5 현행 유지(D-10)', 'PPM + backend'), '103': ('F', 'qa 하네스', '—'),
 '104': ('A', '측정 환경 한계(Info) — Gate 5/6 재측정(G-10)', 'qa'),
 '105': ('C', '의존성 취약점 55건/7 패키지(신규, 아래) — Gate 5 전 갱신·회귀 필요', 'backend'),
 '106': ('G', 'CI 린트·타입체크 단계 2종이 로컬에서 실패(신규) — 첫 원격 실행 전 수정', 'backend + frontend'),
 '107': ('Q', '낡은 실백엔드 스펙 2개 — settlement.real.ts·master_real.real.ts(신규)', 'frontend'),
 '108': ('Q', 'frontend/src 에 @trace FR-AUTH-05 없음 → FR-AUTH-05 FE Not Started(신규)', 'frontend'),
 '109': ('A', '실백엔드 E2E 드라이버가 저장소 밖(신규, Info)', '메인 세션'),
}
rows = []
for k in sorted(C, key=lambda x: (int(x[:3]), x)):
    cls, basis, owner = C[k]
    rows.append((k, SEV.get(k, '?'), cls, basis, owner))
counts = collections.Counter(r[2] for r in rows)
openc = collections.defaultdict(collections.Counter)
for k, sev, cls, _b, _o in rows:
    if cls != 'F':
        openc[cls][sev.split('→')[0].strip()] += 1
if '--md' in sys.argv:
    print('| ID | 심각도 | 분류 | 근거(한 줄) | 담당 |\n|---|---|---|---|---|')
    for k, sev, cls, basis, owner in rows:
        print(f"| QA-D-{k[:3]}{'(둘째 항목)' if k.endswith('b') else ''} | {sev} | {cls} | {basis} | {owner} |")
print('entries:', len(rows), dict(counts))
for c in 'ACGDQ':
    print(c, 'open by severity:', dict(openc[c]))
missing = [k for k in SEV if k not in C]
print('headers without classification:', missing)
tot_open = collections.Counter()
for c in openc:
    tot_open.update(openc[c])
print('all open by severity:', dict(tot_open))
