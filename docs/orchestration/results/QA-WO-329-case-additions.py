# -*- coding: utf-8 -*-
"""WO-329 case additions and re-targets (test_cases.csv). Only ``add`` and Title/Spec_Ref/Status of 4 SCREEN rows change; nothing is removed or weakened,
CRLF + BOM kept, ``gen_test_cases --force`` not used. Run with --dry first.

Additions (22 rows):
* NEW-SETTLE-LIST-01..11 (WO-314, GET /farm-businesses/{id}/settlements, ADR-0179) -> TC-FR-SETTLE-03-08..18(IT)
* NEW-ME-BT-01..03 (WO-314, /auth/me business_type, ADR-0179) -> TC-FR-AUTH-13-11..13(IT)
* NEW-SETTLE-LIST-FE-01..04 (WO-330) -> TC-FR-SETTLE-03-19..22(E2E)
* NEW-PREP-FE-01..04 (WO-330, FARM_STARTUP_PREP buttons disabled up front, FR-AUTH-06) -> TC-FR-AUTH-06-09..12(E2E)
The implementers proposed ids without the ``TC-`` prefix; ``trace_check`` only counts ``TC-FR-...`` ids, so each new row carries a real id and names the proposed
id in Spec_Ref. The tests keep the proposed id (outside qa's editable paths): renaming them to the TC id is a follow-up, until then the cases read 'Not Written'.

Re-targets (WO-327 built these as W3 cross-cutting flows): TC-FR-AUTH-03-02, 04-02, 12-02, 19-02 (E2E): SCR-ACCOUNT-01..03 -> real screens.
"""
import csv, io, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
rows = list(csv.reader(io.StringIO(open(P, 'rb').read().decode('utf-8-sig'), newline='')))
hdr = rows[0]
IDX = {h: i for i, h in enumerate(hdr)}
by = {r[0]: r for r in rows[1:]}
STAMP = '2026-11-30'
added, retargeted = [], []

PRE_IT = '표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가'
PRE_FE = '해당 권한 역할로 로그인(모의 API 또는 실백엔드 임시 스키마), 선행 데이터 준비'


def add(tc_id, req, level, layer, typ, title, pre, steps, exp, ref, proposed, src):
    assert tc_id not in by, tc_id
    r = [''] * len(hdr)
    for k, v in (('TC_ID', tc_id), ('Req_ID', req), ('Scope', 'Core'), ('Level', level), ('Layer', layer), ('Type', typ), ('Title', title),
                 ('Preconditions', pre), ('Steps', steps), ('Expected', exp),
                 ('Spec_Ref', f'{ref} · [추가 {STAMP}, WO-329; {src}가 제안한 {proposed}. 제안 ID 에 TC- 접두사가 없어 trace_check 가 세지 못하므로 정식 TC-ID 를 부여하고 구현 테스트의 이름 변경은 후속]'),
                 ('Gate', 'Y'), ('Status', 'Defined')):
        r[IDX[k]] = v
    rows.append(r)
    by[tc_id] = r
    added.append(tc_id)


SL = 'API명세 Core GET /farm-businesses/{id}/settlements(ADR-0179; 명세 v1.27 반영 대기) · PRD v1.23 FR-SETTLE-03'
S = 'GET /farm-businesses/{id}/settlements'
sl = [
    ('CALC', '금액·입금합계·미수금은 서버가 계산(취소 입금 제외)', '정산 1건 + 입금 일부 + 취소 입금 1건', f'{S} 호출(조회 허용 역할 각각)', '각 항목의 settlement_amount·paid_total·receivable_amount 가 정산금액 − 취소 제외 입금 합계와 같다'),
    ('CALC', '초과 입금은 음수 미수금이 아니라 over_amount 로 표시', '정산금액보다 입금이 큰 정산', S, 'receivable_amount 와 over_amount 가 명세대로(초과분은 over_amount), 합계 오류 없음'),
    ('ACCEPT', '취소 정산은 기본 제외, include_cancelled 또는 status=CANCELLED 로 포함', '정상·취소 정산 각 1건', f'{S}, {S}?include_cancelled=true, ?status=CANCELLED', '기본은 취소 제외, 옵션을 주면 취소 행 포함(ADR-0057 취소 건은 집계 제외)'),
    ('ACCEPT', '작형·상태 필터', '작형 2개·상태가 다른 정산', f'{S}?crop_cycle_id=…, ?status=…', '필터 조건에 맞는 행만, 다른 작형 행 없음'),
    ('VALID', '잘못된 쿼리(status 값·빈 status·limit 0/100000·offset -1·작형 ID 형식·include_cancelled 값)는 거절', '-', f'{S}?status=DONE, ?status=, ?limit=0, ?limit=100000, ?offset=-1, ?crop_cycle_id=not-a-cycle, ?include_cancelled=maybe', '400 또는 422 이며 error_code 는 INVALID_QUERY 또는 VALIDATION_FAILED, 서버 오류 없음'),
    ('ACCEPT', '페이징·total — 기본 limit 100, 최대 500, 최신 정산 우선', '정산 여러 건', f'{S}?limit=…&offset=…', '{items,total,limit,offset}, total 은 페이징 전 건수, 페이지 간 순서 안정(최신 정산 우선), limit 상한 500(ADR-0179)'),
    ('PERM', '조회 권한 없는 5역할은 403', '역할 7종', f'{S} 를 권한 없는 역할로 호출', '403 PERMISSION_DENIED, 본문에 금액 키 없음(SETTLEMENT_VIEW 보유 역할만 200)'),
    ('PERM', '타 계정·무소속·미지 계정·무토큰·준비 계정(FARM_STARTUP_PREP)', '타 농가 사용자·준비 농가', f'{S} 를 각 주체로 호출', '타 농가 대표·무소속·미지 농가 ID 는 403, 무토큰 401, 준비 계정 403(FR-AUTH-06), 농가 ID 형식 오류는 400/404/422'),
    ('PERM', '타 계정 행은 목록에 나타나지 않는다(IDOR)', '농가 A·B 정산', f'농가 A 사용자가 {S} 호출, B 의 정산 ID 로 접근', 'B 의 정산은 어떤 응답에도 없음'),
    ('AUDIT', '목록 조회는 읽기 전용 — 감사 행·정산 행 불변', 'audit_log 행 수 기록', f'{S} 호출(Idempotency-Key 없이)', 'audit_log 행 수가 변하지 않고 멱등 키 없이도 200'),
    ('PERM', '현장작업자 민감 필드 필터가 목록 항목의 모든 금액 키를 포함', '정산 목록 항목 1건', '목록 항목을 FIELD_WORKER 민감 필드 필터(strip_fields)에 통과', '필터 후 항목에 금액 키가 하나도 남지 않는다(FR-AUTH-04; 이후 금액 없는 목록 뷰가 생겨도 누출 없음)'),
]
for i, (typ, title, pre, steps, exp) in enumerate(sl, 1):
    add(f'TC-FR-SETTLE-03-{7 + i:02d}(IT)', 'FR-SETTLE-03', 'IT', 'BE', typ, f'{S} — {title}', f'{PRE_IT}; {pre}', steps, exp, SL, f'NEW-SETTLE-LIST-{i:02d}', 'WO-314')

ME = 'API명세 Core GET /auth/me(ADR-0179; 명세 v1.27 반영 대기) · PRD v1.23 FR-AUTH-13'
me = [
    ('계정 유형 5종 각각의 memberships[].business_type', '계정 유형 5종(FARM_STARTUP_PREP 포함)의 농가에 대표 소속', 'GET /auth/me', '각 소속 항목의 business_type 이 농가의 계정 유형과 같다'),
    ('두 농가·두 유형이어도 기존 필드는 불변', '서로 다른 유형의 농가 2곳에 소속', 'GET /auth/me', '농가별 business_type 이 맞고 기존 응답 필드·값은 그대로(추가 필드만 허용)'),
    ('소속이 없으면 memberships 는 빈 목록', '소속 없는 사용자', 'GET /auth/me', '200, memberships=[] (오류 없음)'),
]
for i, (title, pre, steps, exp) in enumerate(me, 1):
    add(f'TC-FR-AUTH-13-{10 + i:02d}(IT)', 'FR-AUTH-13', 'IT', 'BE', 'ACCEPT', f'GET /auth/me — {title}', f'{PRE_IT}; {pre}', steps, exp, ME, f'NEW-ME-BT-{i:02d}', 'WO-314')

FE = '화면설계명세서 Core v1.33 SCR-SETTLE-01·02 · ADR-0179'
fe = [
    ('SCREEN', 'SCR-SETTLE-01 목록은 서버 목록(브라우저 기억 없음)', '다른 사용자가 확정한 정산이 서버에 있음', 'SCR-SETTLE-01 진입 → 새 브라우저로 다시 진입 → 행 열기', '서버가 준 정산·금액이 보이고 행을 열면 GET /settlements/{id} 를 호출한다'),
    ('SCREEN', '상태·작형 필터는 서버 필터(쿼리), 취소 상태 선택 시 취소 정산 표시', '정상·취소 정산', '상태·작형 필터 변경', '요청 쿼리에 status·crop_cycle_id 가 실리고 취소 상태를 고르면 취소 정산이 보인다'),
    ('SCREEN', 'SCR-SETTLE-02 미수금 표는 서버 값, 서버 전체 건수 표시, 확정 직후 목록 갱신', '정산·입금이 있는 작형', 'SCR-SETTLE-02 진입 → 정산 확정 직후 확인', '정산금액·입금 합계·미수금이 서버 값이고 서버 전체 건수가 보이며 새 정산이 기억 없이 나타난다'),
    ('ROLE', '목록 읽기 실패 시 재시도 안내, 권한 없는 역할은 접근·요청 차단', '읽기 실패 응답 / FARM_MANAGER', '실패 응답을 주고 진입 / FARM_MANAGER 로 직접 URL', '다시 시도 안내가 보이고 FARM_MANAGER 는 차단되며 목록 요청이 0건이다'),
]
for i, (typ, title, pre, steps, exp) in enumerate(fe, 1):
    add(f'TC-FR-SETTLE-03-{18 + i:02d}(E2E)', 'FR-SETTLE-03', 'E2E', 'FE', typ, title, f'{PRE_FE}; {pre}', steps, exp, FE, f'NEW-SETTLE-LIST-FE-{i:02d}', 'WO-330')

PR = '화면설계명세서 Core v1.33 SCR-SETTLE-01·02, SCR-SALE-01·02, SCR-COST-02 · PRD v1.23 FR-AUTH-06 · ADR-0179'
pf = [
    ('정산 확정·취소 버튼은 준비 계정이면 사전 비활성+사유(농장 정보를 따로 읽지 않음)', 'FARM_STARTUP_PREP 농가 소속', 'SCR-SETTLE-01 진입', '정산 확정·취소가 비활성이며 사유가 보이고 농장 정보 조회 요청이 없다, 대기 판매는 유지된다'),
    ('입금 기록은 준비 계정이면 비활성+사유, 정식 계정은 활성', '준비 계정·정식 계정', 'SCR-SETTLE-02 진입', '준비 계정은 비활성+사유·서버 요청 없음, 정식 계정은 활성'),
    ('판매 등록·확정은 준비 계정이면 비활성+사유', '준비 계정의 FARM_MANAGER·SALES_MANAGER', 'SCR-SALE-01·02 진입', '권한과 무관하게 준비 계정이면 비활성+사유'),
    ('비용 등록 세 탭 저장·비용 수정/취소는 준비 계정이면 비활성+사유, 정식 계정은 활성', '준비 계정·정식 계정', 'SCR-COST-02 진입', '준비 계정은 저장·수정·취소가 비활성+사유, 정식 계정은 활성'),
]
for i, (title, pre, steps, exp) in enumerate(pf, 1):
    add(f'TC-FR-AUTH-06-{8 + i:02d}(E2E)', 'FR-AUTH-06', 'E2E', 'FE', 'SCREEN', title, f'{PRE_FE}; {pre}', steps, exp, PR, f'NEW-PREP-FE-{i:02d}', 'WO-330')

RT = {
    'TC-FR-AUTH-03-02(E2E)': ['SCR-SALE-01', 'SCR-SETTLE-01', 'SCR-CLOSE-01'],
    'TC-FR-AUTH-04-02(E2E)': ['SCR-HOME-PC-01', 'SCR-HOME-M-01'],
    'TC-FR-AUTH-12-02(E2E)': ['SCR-HOME-PC-01', 'SCR-COST-01', 'SCR-SETTLE-01'],
    'TC-FR-AUTH-19-02(E2E)': ['SCR-SETTLE-01', 'SCR-SALE-02', 'SCR-HOME-PC-01'],
}
for tid, new in RT.items():
    r = by[tid]
    cur = r[IDX['Title']].replace('화면 흐름 — ', '')
    orig_ref = r[IDX['Spec_Ref']]
    r[IDX['Title']] = '화면 흐름 — ' + ', '.join(new)
    reason = ('원문 대상 화면 ' + cur + ' 는 계정·초대 화면군이라 이 FR 의 승인·권한 흐름과 맞지 않음; WO-327 이 구현한 W3 횡단 흐름(홈 승인 카드·판매·정산·마감·비용 화면)으로 재지정, 케이스 의도(역할별 화면 노출·승인 분리)는 유지')
    r[IDX['Spec_Ref']] = '화면설계명세서 ' + ', '.join(new) + ' · 원문 Spec_Ref: ' + orig_ref + f' · [재지정 {STAMP}, WO-329: {reason}]'
    r[IDX['Status']] = 'Redefined(PD-17; 대상 화면 재지정)'
    retargeted.append(tid)

print('added', len(added), 'retargeted', len(retargeted), 'total', len(rows) - 1)
if '--dry' in sys.argv:
    sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
