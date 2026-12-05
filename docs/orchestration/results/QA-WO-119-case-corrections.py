# -*- coding: utf-8 -*-
"""WO-119 case corrections. Only the rows named here are touched (no gen_test_cases --force). CRLF + BOM kept.
Writes the originals to QA-WO-119-originals.md (scratchpad) so they can be appended to results/QA-WO-119.md."""
import csv, io, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
OUT = 'C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/qa119_originals.md'
raw = open(P, 'rb').read()
rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
hdr = rows[0]
IDX = {h: i for i, h in enumerate(hdr)}
assert all(len(r) == 13 for r in rows), 'column shift'
by = {r[0]: r for r in rows[1:]}
STAMP = '2026-11-20'
log = []


def key_of(tc):
    k = [k for k in by if k.startswith(f'TC-FR-{tc}(')]
    assert len(k) == 1, tc
    return k[0]


def setf(tc, basis, kind, status, **kw):
    k = key_of(tc)
    r = by[k]
    orig = {f: r[IDX[f]] for f in ('Title', 'Preconditions', 'Steps', 'Expected', 'Spec_Ref', 'Status')}
    for f, v in kw.items():
        r[IDX[f]] = v
    r[IDX['Spec_Ref']] = orig['Spec_Ref'] + f' · [{kind} {STAMP}, WO-119; {basis}]'
    r[IDX['Status']] = status
    log.append((k, kind, basis, orig, {f: r[IDX[f]] for f in orig}))


def orig_of(tc, f):
    return by[key_of(tc)][IDX[f]]


# ---- 1. FR-MENU-01-15 first variant (FR-MENU-01 is Done at 330b80b: the regression is recorded, the test is frontend's) ----
setf('MENU-01-15', '메뉴 행에 permission_code 가 없고 각 화면 라우트의 meta.permission 이 숨김을 결정(WO-010 §5-3·ADR-0144): SCR-MASTER-05 는 OTP_PROVIDER_MANAGE 를 가진 SYS_ADMIN 전용(화면설계명세서 SCR-MASTER-05 "그 외 역할은 메뉴가 보이지 않는다", TC-FR-AUTH-27-07·27-13), W1 화면(ACCOUNT_MANAGE·FIELD_VIEW·CODE_MASTER_VIEW·DATA_SOURCE_VIEW 등)도 같은 방식. 실백엔드(임시 스키마, DDL 18+23 시드) 관측: FARM_OWNER 25, SYS_ADMIN 24, FARM_MANAGER 22, FIELD_WORKER 22. RESULT-WO-111 §5-A2', '정정',
     'Corrected(WO-119; 하위메뉴 수를 "시드 26 − 권한 없는 화면 항목" 규칙으로 정정, FARM_OWNER 26→25)',
     Steps='① FARM_OWNER 로 로그인해 Sidebar 확인 → SCR-MENU-01 에서 하위메뉴 1개(보이는 항목) 사용중지 후 Sidebar 재확인 ② SYS_ADMIN·FARM_MANAGER·FIELD_WORKER 로 로그인해 Sidebar 확인(역할별 권한 목록은 GET /auth/me 응답 기준)',
     Expected='그룹 7개는 모든 역할 공통(시드 그룹 7·하위 26). 하위메뉴 수 = 시드 26개 − (해당 화면 라우트가 요구하는 권한을 역할이 보유하지 않은 항목). W1 종료 시점 기준(DDL 18+23 시드): FARM_OWNER 25(SCR-MASTER-05 OTP 발송 사업자는 OTP_PROVIDER_MANAGE 없는 역할에게 숨김), SYS_ADMIN 24(OTP 사업자 표시, ACCOUNT_MANAGE·FIELD_VIEW 미보유로 SCR-ACCOUNT·SCR-FIELD 항목 숨김), FARM_MANAGER 22, FIELD_WORKER 22. 사용중지한 항목은 Sidebar 에서 사라져 보이던 수가 정확히 1 줄어든다. GET /nav-menu-items 응답 자체는 26개 전체(권한 필터 없음, BE 케이스와 동일). 화면 WO 가 새 라우트 권한을 추가하면 역할별 수치는 바뀌므로 테스트는 "시드 − 미보유 권한 항목" 규칙으로 계산하고 W1 수치는 스냅샷 확인으로 둔다')

# ---- 2. AUTH-26-09: ADR-0169 #6 ----
setf('AUTH-26-09', 'ADR-0169 #6(사전 중복 확인 API 는 계정 열거 위험으로 만들지 않음, 가입 시점 409), API명세 POST /auth/signup 409 duplicate_user_id; 화면설계명세서 SCR-ACCOUNT-05 필드 규칙·A-22 는 사전 조회를 말하므로 같은 정정이 필요(설계 담당 요청)', '정정',
     'Corrected(WO-119/ADR-0169 #6; 포커스 아웃 중복 조회 → 가입 시점 409 즉시 안내)',
     Steps='SCR-ACCOUNT-05에서 ① 이용약관·개인정보 동의를 거부(체크 해제) ② 사용자 ID 입력란 포커스 아웃 ③ 이미 있는 사용자 ID 로 가입 제출',
     Expected='① 동의 거부 시 가입 버튼 비활성 ② 포커스 아웃은 형식(영문 소문자·숫자 4~20자)만 검사하고 중복 확인 API 를 호출하지 않는다(네트워크 요청 0건) ③ 서버 409(duplicate_user_id)를 받는 즉시 사용자 ID 입력란 아래에 중복 안내를 표시하고 입력값·OTP 인증 상태는 유지(재입력만 하면 됨). 검증 대상이 "포커스 아웃 시점 안내"에서 "제출 직후 안내"로 바뀌며, 사전 조회로 계정 존재를 알아낼 수 없다는 것을 함께 확인')

# ---- 3. AUTH-28-04: target screens ----
setf('AUTH-28-04', 'RESULT-WO-111 §4/§5-A3, ADR-0165(비밀번호 변경 화면, 화면 ID 없음), ADR-0171 #2, 화면설계명세서 SCR-ACCOUNT-01 API 매핑(POST /users/{id}/password-reset), SCR-ACCOUNT-06', '재정의',
     'Redefined(WO-119; 대상 화면 SCR-ACCOUNT-06 + 비밀번호 변경 화면 + SCR-ACCOUNT-01 구성원 발급)',
     Title='화면 흐름 — SCR-ACCOUNT-06, SCR-ACCOUNT-01(구성원 발급), 비밀번호 변경 화면(화면 ID 없음)',
     Steps='① SYS_ADMIN: SCR-ACCOUNT-06 에서 농가 대표자 계정에 임시 비밀번호 발급(1회 표시) 또는 잠금 해제 → 대상 계정으로 임시 비밀번호 로그인 → 비밀번호 변경 화면에서 강제 변경 → 재로그인 ② FARM_OWNER: SCR-ACCOUNT-01 구성원·역할 탭에서 자기 농가 구성원(다른 농가에 소속 없음)에게 임시 비밀번호 발급(1회 표시), 다른 농가에도 소속된 구성원·SYS_ADMIN 은 비활성+사유',
     Expected=orig_of('AUTH-28-04', 'Expected') + ' ①의 임시 비밀번호는 한 번만 표시되고 화면 닫기·재조회 후 남지 않으며 URL·콘솔·저장소에 없다. ②는 대표자(FARM_OWNER)가 구성원에게 발급하는 FR 본문 경로이다.')

# ---- 4-6. PD-17 held rows (WO-111 confirmed) ----
setf('AUTH-13-07', 'RESULT-WO-111 §4(대상 화면 확정): 로그인 직후 소속 없음 안내·임시 비밀번호 분기를 보이는 화면은 SCR-COMMON-01. SCR-ACCOUNT-02 는 폐지(ADR-0117)', '재지정',
     'Redefined(PD-17 보류 확정; 대상 화면 SCR-COMMON-01)',
     Title='화면 흐름 — SCR-COMMON-01',
     Expected=orig_of('AUTH-13-07', 'Expected') + ' 확인할 흐름: 로그인 성공 ≠ 농가 데이터 접근권한 — 소속 없음은 데이터 요청 없이 안내, 소속 있으면 홈·Sidebar, 임시 비밀번호 로그인은 변경 화면으로 고정.')
setf('AUTH-16-02', 'RESULT-WO-111 §4(대상 화면 확정): Permission 코드 {도메인}_{동작} 목록을 역할별로 보여주는 화면은 SCR-AUTHROLE-01', '재지정',
     'Redefined(PD-17 보류 확정; 대상 화면 SCR-AUTHROLE-01)',
     Title='화면 흐름 — SCR-AUTHROLE-01')
setf('AUTH-02-02', 'RESULT-WO-111 §4·RESULT-WO-112 §5-D1: 역할+농장 범위+데이터 범위의 조합은 SCR-AUTHROLE-01(조회)이 보이고, SCR-ACCOUNT-01 이 데이터 범위로 목록을 거른다. SCR-ACCOUNT-02 폐지(ADR-0117), SCR-ACCOUNT-03(초대)은 FR 과 무관', '재지정',
     'Redefined(PD-17 보류 확정; 대상 화면 SCR-AUTHROLE-01 + SCR-ACCOUNT-01)',
     Title='화면 흐름 — SCR-AUTHROLE-01, SCR-ACCOUNT-01',
     Expected=orig_of('AUTH-02-02', 'Expected') + ' SCR-AUTHROLE-01: 역할별 권한 코드·데이터 범위 조합 표시, SCR-ACCOUNT-01: 목록이 사용자의 소속 범위로 걸러지고 SYS_ADMIN 은 전체를 읽기 전용으로 본다.')

# ---- 7-8. AUTH-01-07/08 ----
setf('AUTH-01-07', 'RESULT-WO-112 §5-A3·RESULT-WO-112c: 역할 부여·회수 화면은 SCR-ACCOUNT-01 구성원·역할 탭, SCR-AUTHROLE-01 은 읽기 전용(16-02·18-03 이 검증)', '재지정',
     'Redefined(PD-17 보류 확정; 대상 화면 SCR-ACCOUNT-01 구성원·역할 탭, UI 흐름 재서술)',
     Title='화면 흐름 — SCR-ACCOUNT-01(구성원·역할 탭)',
     Steps='구성원·역할 탭 진입(목록 API 자동 조회) → 구성원 목록(역할 행마다 한 줄, 전화번호 마스킹)에서 활동 중 구성원 선택 → 역할 부여 → 같은 역할 중복 부여 → 목록의 user_farm_role_id 로 회수(사유 필수) → 대표자의 FARM_OWNER 회수 시도',
     Expected=orig_of('AUTH-01-07', 'Expected') + ' 부여·회수마다 목록 재조회로 반영, 중복 부여는 안내, 사유 없는 회수는 제출 불가, 대표자의 FARM_OWNER 회수는 거부 안내. [재서술] 이전 정의의 "대상 사용자 UUID 직접 입력"·"이 화면에서 처리한 역할만 회수"는 목록 API(ADR-0170)로 대체되어 구성원 선택·전체 역할 회수로 바뀜(검증 범위 확대).')
setf('AUTH-01-08', 'RESULT-WO-112: 역할 부여·회수는 SCR-ACCOUNT-01 구성원·역할 탭', '재지정',
     'Redefined(PD-17 보류 확정; 대상 화면 SCR-ACCOUNT-01 구성원·역할 탭)',
     Expected=orig_of('AUTH-01-08', 'Expected') + ' 구체화: AUTH_ROLE_GRANT 보유자(FARM_OWNER·SYS_ADMIN)만 구성원·역할 탭과 역할 부여 버튼이 보이고, 부여 가능 역할 목록은 SYS_ADMIN 7·FARM_OWNER 6, 나머지 5역할은 탭·버튼 비노출. ACCOUNT_MANAGER 는 안내 문구만 본다(구성원 목록 AUTH_ROLE_GRANT 필요, 설계 공백 PD-112c #1).')

# ---- 9-11. 14-03 / 14-04 / 17-11 ----
setf('AUTH-14-03', 'RESULT-WO-112c §5, ADR-0170 #2(마스킹 목록 API), TC-FR-AUTH-14-05(IT)·14-01(IT)(원문 조회 이력은 BE 가 검증)', '재서술',
     'Redefined(WO-119; "조회 이력 안내 문구" 대신 마스킹 목록 자동 조회로 검증)',
     Steps='SCR-ACCOUNT-01 자격 검증 탭 진입 → 검증 목록 API 자동 조회 → 마스킹 값·요청자·처리자 확인 → 검증 제출 후 목록 재조회',
     Expected=orig_of('AUTH-14-03', 'Expected') + ' 확인: 탭을 열면 목록 API(GET /farm-businesses/{id}/verifications)가 자동 호출되어 마스킹 값만 표시되고 식별번호 원문은 화면·응답에 없으며, 원문 조회 API(GET /users/{id}/external-id)는 화면에서 호출되지 않는다. [검증 범위 변경] "조회 이력 안내" 문구는 UI 에서 제거됨 — 마스킹 목록 조회는 조회 이력 대상이 아니므로 "관리자 조회 이력" 요건은 BE 케이스 TC-FR-AUTH-14-05(IT)·14-01(IT)(원문 조회 시 이력)에서만 검증한다.')
setf('AUTH-14-04', 'RESULT-WO-112c §5, ADR-0170 #2', '재서술',
     'Redefined(WO-119; "검증 내역 조회" 버튼 → 목록 자동 조회, 비보유 역할은 요청 0건)',
     Expected=orig_of('AUTH-14-04', 'Expected') + ' 구체화(SCR-ACCOUNT-01 자격 검증 탭): ACCOUNT_VERIFY 보유자(FARM_OWNER·ACCOUNT_MANAGER)만 검증 목록을 자동 조회하고, 비보유 역할(SYS_ADMIN 포함)은 목록 요청 자체를 하지 않고 안내만 본다. 나머지 역할의 직접 URL 진입은 /forbidden. [재서술] 이전 정의의 "검증 내역 조회 버튼·조회 이력 안내"는 목록 자동 조회로 대체.')
setf('AUTH-17-11', 'RESULT-WO-112c §5, ADR-0170 #2', '재서술',
     'Redefined(WO-119; 검증 목록 기반 승인·반려 비활성 규칙 + SYS_ADMIN 승인 대기 큐)',
     Expected=orig_of('AUTH-17-11', 'Expected') + ' 구체화(SCR-ACCOUNT-01): 검증 목록의 요청자 본인 행은 승인·반려 비활성+사유, 비법인 자기신고는 SYS_ADMIN 만 승인(그 외 역할은 비활성+사유 "시스템 관리자만"), SYS_ADMIN 의 승인 대기 큐(GET /verifications?status=PENDING)는 SYS_ADMIN 에게만 보이고 반려 사유 필수. 이전 정의의 "구성원 직접 입력으로 대기 건 찾기"는 목록으로 대체.')

if '--dry' in sys.argv:
    for k, kind, basis, o, n in log:
        print(k, kind, '|', n['Status'])
    sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
with open(OUT, 'w', encoding='utf-8') as f:
    for tc, kind, basis, o, n in log:
        f.write('### %s — %s (%s)\n' % (tc, kind, basis))
        for k in ('Title', 'Preconditions', 'Steps', 'Expected', 'Spec_Ref', 'Status'):
            f.write('- 변경 전 %s: %s\n' % (k, o[k]))
        f.write('\n')
print(len(log))
