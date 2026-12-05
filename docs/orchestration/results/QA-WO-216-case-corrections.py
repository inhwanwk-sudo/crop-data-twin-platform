# -*- coding: utf-8 -*-
"""WO-216 case corrections. Only the rows named here are touched (no gen_test_cases --force). CRLF + BOM kept.
Run with --dry first. Writes the originals to QA-WO-216-originals.md (scratchpad) for the appendix of results/QA-WO-216.md.

Rules (ADR-0155 section 2, PD-07): a case is corrected only when it contradicts the API spec / ADR / seed (or a decision
the main session auto-approved in STATE memos 42~56). No expectation is relaxed: each correction states what is checked
instead, and where part of a case cannot be proven in W2 the case says which later work order must prove it.
"""
import csv, io, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
OUT = ('C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/'
       'qa216_originals.md')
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


def orig_of(tc, f):
    return by[key_of(tc)][IDX[f]]


def setf(tc, basis, kind, status, **kw):
    k = key_of(tc)
    r = by[k]
    orig = {f: r[IDX[f]] for f in ('Title', 'Preconditions', 'Steps', 'Expected', 'Spec_Ref', 'Status')}
    for f, v in kw.items():
        r[IDX[f]] = v
    r[IDX['Spec_Ref']] = orig['Spec_Ref'] + f' · [{kind} {STAMP}, WO-216; {basis}]'
    r[IDX['Status']] = status
    log.append((k, kind, basis, orig, {f: r[IDX[f]] for f in orig}))


PARTIAL = ('필드 생략은 오류가 아니다(PATCH 는 부분 수정, ADR-0166 선례): 2xx, 생략한 필드 값 불변(변경할 값이 하나도 없는 본문은 400 '
           'nothing_to_change)')

# ======================================================== FR-CYCLE (RESULT-WO-201 section 5 A)
BASIS_C = 'RESULT-WO-201 §5 A, API명세 Core §3 POST /crop-cycles("순번 중복·기간·면적 중복은 409, 구획 면적 초과 422"), ADR-0010·ADR-0174'
setf('CYCLE-05-06', BASIS_C, '정정', 'Corrected(WO-216; 기간·면적 중복 상태 코드 400/409 → 409 CONFLICT, 반개구간 기준 명시)',
     Expected='409 CONFLICT(field_errors 에 period_overlap·area_exceeds_capacity 사유 포함). 기간은 반개구간 [시작, 종료): 하루라도 겹치면 거부, '
              '종료일 = 다음 작형 시작일이면 201. 같은 범위(구획 지정 시 그 구획, 없으면 필지 전체)에서 취소·실패 작형은 점유하지 않는다. '
              '겹치지 않으면 201. 날짜를 모르면(시작·종료 미입력) 판정하지 않는다(FR-CYCLE-01: 날짜 없이 등록 가능)')
setf('CYCLE-05-07', BASIS_C, '정정', 'Corrected(WO-216; 409/422 를 원인별로 확정: 합 초과 409, 자기 면적이 구획·필지 초과 422)',
     Expected='A의 두 번째(겹치는 두 작형의 면적 합 8,000㎡ > 6,000㎡)는 409 CONFLICT, 작형 하나의 재배면적이 자기 구획(필지) 면적을 넘으면 '
              '422 UNPROCESSABLE(field_errors cultivation_area_m2·exceeds_capacity), 구획 B(같은 기간)는 201, 면적 합이 구획 면적과 같으면 201')
setf('CYCLE-07-02', 'RESULT-WO-201 §5 A-2, ADR-0166 선례(PATCH 누락 필드는 오류 아님), API명세 Core PATCH /crop-cycles/{id}', '정정',
     'Corrected(WO-216; PATCH 는 부분 수정: ① 필드 생략 2xx, 명시적 null 은 목표 해제)',
     Steps='정상 본문 {target_harvest_qty: 100.0, target_revenue_amount: 100000} 에서 ① [부분 수정] 필드를 하나씩 생략(target_harvest_qty, '
           'target_revenue_amount) ② 형식·범위 위반 값 대입(target_harvest_qty=-1 또는 0; target_revenue_amount=-1; 문자열·불리언·범위 초과·'
           '미정의 필드) ③ 각 필드를 명시적 null 로 대입 ④ 작형 상태가 PLANNED 가 아닐 때 호출',
     Expected='① ' + PARTIAL + ' ② 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음 ③ null 은 목표 미설정으로 해제(2xx; '
              'target 컬럼은 NULL 허용) ④ PLANNED 이후는 409 INVALID_STATE_TRANSITION(계획 확정 = 진행 시작)')
setf('CYCLE-07-09', 'RESULT-WO-201 §5 A-3: GET /crop-cycles/{id}/profit-summary 는 W3(FR-PROFIT-08, WO-308) 소관이라 W2 에 없음', '재정의',
     'Redefined(WO-216; W2 부분(목표 NULL·수정 제한)은 BE 가 검증, profit-summary "목표 미설정" 부분은 W3 WO-308/316 이 같은 TC-ID 로 검증해야 완료)',
     Steps='① [W2] 목표 입력 없이 작형 등록 → target 컬럼 NULL, 목표를 지우면(null) 다시 NULL, 계획(PLANNED) 이후 수정 409 ② [W3, WO-308/316] 목표 없는 작형의 '
           'profit-summary 조회',
     Expected='① 목표 미입력·해제 시 NULL(0 으로 채우지 않는다) ② target_gap 대신 \'목표 미설정\' 표시(FR-PROFIT-08). ②는 W3 에서 같은 TC-ID 로 증명 '
              '전까지 FR-CYCLE-07 의 Done 은 보류한다')
setf('CYCLE-08-07', 'RESULT-WO-201 §5 A-4: 수확·판매·정산·손익 API 는 W3 이후 WO', '재정의',
     'Redefined(WO-216; W2 부분(작형·작업계획·작업일지·투입 비용의 같은 문자열 연결)은 BE 검증, 수확·판매·손익 부분은 W3 WO-316 이 같은 TC-ID 로 검증해야 완료)',
     Steps='POST /crop-cycles 후 ① [W2] 작업계획·작업일지·투입(자재·인력·장비) 비용 행(cost_log)·종속 6개 테이블 FK 에서 같은 crop_cycle_id 문자열 사용 '
           '② [W3, WO-316] 수확·판매·정산·손익 API 에서 같은 문자열 사용',
     Expected='별도 UUID 없이 같은 문자열로 전 API 가 연결됨. W2 는 ①을, W3 는 ②를 증명하며 ② 전까지 FR-CYCLE-08 의 Done 은 보류한다')
for tc in ('CYCLE-03-01', 'CYCLE-06-01'):
    setf(tc, 'RESULT-WO-201 §5 A-8, ADR-0168(FIELD_WORKER 는 배정된 작형만), 하네스는 이미 assign_field', '정정',
         'Corrected(WO-216; FIELD_WORKER 허용 조건에 "해당 작형 배정" 사전조건 명시)',
         Preconditions=orig_of(tc, 'Preconditions') + ' — FIELD_WORKER 는 해당 작형(필지)에 field_assignment 가 있어야 허용(ADR-0168), 배정이 없거나 '
                                                       '회수되면 403/목록 제외',
         Expected=orig_of(tc, 'Expected') + ' FW 는 배정된 작형만 조회되고 target_revenue_amount 는 응답에 없다. 알 수 없는 id 는 타 계정 id 와 같은 403.')

# ======================================================== FR-PLAN (RESULT-WO-202/203/211)
BASIS_P = 'RESULT-WO-202 §5 A-1, API명세 Core §0.0.15 C("담당자는 현재 배정 행의 FIELD_WORKER·FARM_MANAGER, 그 밖은 422")'
setf('PLAN-02-12', BASIS_P, '정정', 'Corrected(WO-216; 후보 아님 400 → 422 UNPROCESSABLE)',
     Expected='422 UNPROCESSABLE(field_errors assignee_id|new_assignee_id code=not_a_candidate): 배정되지 않은 사용자·ACCOUNT_MANAGER·타 농가·'
              '타 작형 배정자. 배정된 FIELD_WORKER·FARM_MANAGER 는 200')
setf('PLAN-02-03', 'RESULT-WO-202 §5 A-3, ADR-0166 선례, API명세 Core PATCH /work-plans/{id}(reason 없음)', '정정',
     'Corrected(WO-216; PATCH 는 부분 수정, 단계 ①)',
     Steps='정상 본문 {planned_date: \'2027-05-10\', target_quantity: 100.0, expected_cost_amount: 100000} 에서 ① [부분 수정] 필드를 하나씩 생략 '
           '② 형식·범위 위반 값 대입(planned_date=\'2027-13-40\'; target_quantity=-1 또는 0; expected_cost_amount=-1) ③ planned_date·target_quantity 를 '
           '명시적 null 로 대입 ④ 변경할 값이 없는 본문',
     Expected='① ' + PARTIAL + ' ② 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음 ③ 400 null_not_allowed ④ 400 nothing_to_change')
setf('PLAN-01-02', 'RESULT-WO-202 §5 A-4·A-6, ADR-0050(작형 ID 는 UUID 가 아닌 문자열)', '정정',
     'Corrected(WO-216; crop_cycle_id 는 ADR-0050 문자열, target_quantity 필수 확정)',
     Steps='정상 본문 {crop_cycle_id: \'2027-A01-RICE-V0001-TRANSPLANT_GENERAL-0001\', work_code_id: \'<uuid>\', planned_date: \'2027-05-10\', '
           'target_quantity: 100.0} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, work_code_id, planned_date, target_quantity) ② 형식·범위 위반 값 대입'
           '(crop_cycle_id=\'not-a-cycle-id\'; work_code_id=\'not-a-uuid\'; planned_date=\'2027-13-40\'; target_quantity=-1 또는 0)',
     Expected='400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음. 존재하지 않는 작형·타 계정 작형은 400 이 아니라 같은 403')
setf('PLAN-04-07', 'RESULT-WO-203 §5 B-1, RESULT-WO-209 §5 B-11(STATE 후속 메모 44·55 자동 승인: 기한이 지난 PLANNED 는 지연에 포함)', '정정',
     'Corrected(WO-216; 지연·분모 정의 확정, 예제의 미완료 3건은 예정일 미경과로 명시)',
     Steps='계획 10건: 완료 7(적기 5·지연 2 = 완료일이 예정일 이후), 미완료 3(예정일 미경과) — 분모는 취소 제외 전체 계획. 추가: 예정일이 지난 PLANNED 1건, '
           '취소 1건, 계획 0건',
     Expected='완료율 70%, 지연율 20%, 적기준수율 50%(소수 첫째 자리 half up). 지연 = 늦은 완료 + 예정일이 지난 미완료(PLANNED·DELAYED, 당일은 지연 아님). '
              '예정일이 지난 PLANNED 가 있으면 지연율이 그만큼 올라가고, 취소 계획은 분모에서 제외, 계획 0건이면 null(N/A)')
setf('PLAN-06-05', 'RESULT-WO-211 §5-1, API명세 Core §15 GET /me/notifications("본인 것만, 별도 Permission 없음"), TC-FR-PLAN-06-01 과의 모순', '재정의',
     'Redefined(WO-216; 권한 없는 역할 403 → 본인 것만 조회·타인 알림은 404·무토큰 401)',
     Title='GET /me/notifications — 본인 알림만 보이고 타인 알림·미존재 id 는 404, 무토큰은 401',
     Preconditions='7역할 각각이 자기 알림을 가진 상태, 다른 농가 소속 사용자 1명',
     Steps='① 각 역할이 GET /me/notifications 호출 ② 다른 사용자의 notification_id·존재하지 않는 id 로 PATCH /me/notifications/{id}/read ③ 토큰 없이 호출',
     Expected='① 별도 Permission 없이 모든 역할 2xx 이고 목록에는 본인(recipient_user_id)의 알림만 있다(타인·타 농가 알림 0건) ② 타인 id 와 미존재 id 는 같은 '
              '404 이며 대상 알림은 읽음으로 바뀌지 않는다(존재 여부 비노출) ③ 401 표준 오류 본문. 데이터 변경 없음')

# ======================================================== FR-WORK (RESULT-WO-203/204/209/210)
POST_LOG_STEPS = ('정상 본문 {crop_cycle_id: \'<작형 ID 문자열>\', work_code_id: \'<uuid>\', log_date: \'2027-05-10\'} 에서 ① 필수 필드를 하나씩 제거'
                  '(crop_cycle_id, work_code_id, log_date) ② 형식·범위 위반 값 대입(crop_cycle_id=\'not-a-cycle-id\'; work_code_id=\'not-a-uuid\'; '
                  'log_date=\'2027-13-40\'; is_exception_work=\'테스트\' (불리언 아님); actual_qty=-1; 미정의·서버 소유 필드 user_id·sync_status) '
                  '③ is_exception_work 제거')
POST_LOG_EXP = ('①② 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음 ③ is_exception_work 는 선택(생략하면 false)이므로 '
                '2xx(TC-FR-WORK-01-07 의 최소 본문과 같다)')
for tc in ('WORK-01-02', 'WORK-02-02', 'PLAN-03-02'):
    setf(tc, 'RESULT-WO-203 §5 A-2(is_exception_work 는 선택, 기본 false: TC-FR-WORK-01-07 최소 본문), ADR-0050(작형 ID 문자열)', '정정',
         'Corrected(WO-216; 필수는 작형·작업유형·작업일 3개, is_exception_work 는 선택 boolean)',
         Steps=POST_LOG_STEPS, Expected=POST_LOG_EXP)
for tc in ('WORK-03-02', 'WORK-04-02'):
    setf(tc, 'RESULT-WO-204 §5 A-4, API명세 Core POST /work-logs/sync("work_log[]")', '정정',
         'Corrected(WO-216; 본문 이름 items(별칭 work_log), 봉투 위반은 요청 400, 항목 위반은 항목 오류 400)',
         Steps='정상 본문 {items: [{client_temp_id, crop_cycle_id, work_code_id, log_date}]} (별칭 work_log) 에서 ① items 제거 ② items=\'\'(빈 문자열)·빈 배열·'
               '객체 아닌 항목·101건·알 수 없는 최상위 키·items 와 work_log 동시 지정 ③ 항목에서 client_temp_id 등 필수 제거·형식 위반',
         Expected='①② 400 VALIDATION_FAILED(요청 전체), ③ 요청은 200 이고 해당 항목만 status=ERROR(error.status_code=400, field_errors) — 다른 항목은 처리된다(ADR-0085 '
                  '"4xx 는 클라이언트가 SYNC_FAILED 로 보관"). 데이터 변경 없음')
setf('WORK-03-01', 'RESULT-WO-204 §5 A-4', '정정', 'Corrected(WO-216; 본문 예를 유효 항목 배열로)',
     Steps='POST /work-logs/sync 를 유효한 값으로 호출 — 본문 예: {items: [{client_temp_id: \'<uuid>\', crop_cycle_id: \'<작형 ID>\', work_code_id: \'<uuid>\', '
           'log_date: \'2027-05-10\'}]} (별칭 work_log)')
setf('WORK-02-07', 'RESULT-WO-203 §5 A-1, API명세 Core §5(하위 기록은 GET /work-logs/{id}/materials|labor|equipment|photos 로 각각 조회)', '정정',
     'Corrected(WO-216; 하위 기록 조회 방식 정정: 단건 GET 에 함께 싣지 않고 각 하위 조회 엔드포인트)',
     Steps='POST /work-logs {actual_qty, actual_unit, details(메모)} + POST /work-logs/{id}/materials, /labor, /equipment, /photos 후 GET /work-logs/{id} 와 '
           'GET /work-logs/{id}/materials, /labor, /equipment, /photos',
     Expected='하위 기록이 같은 work_log 에 연결되어 각 하위 조회 엔드포인트에서 조회되고(자재·인력·장비는 MATERIAL·LABOR·EQUIPMENT_VIEW 보유 역할, 사진은 '
              'WORK_LOG_VIEW), GET /work-logs/{id} 는 work_log 열과 plan_comparison(작업량·메모 포함)을 돌려준다. 오프라인 경로는 POST /work-logs/sync 항목의 '
              'materials[]·labor[]·equipment[] 로 같은 하위 기록이 한 트랜잭션에 저장된다(ADR-0175)')
setf('WORK-03-08', 'RESULT-WO-204 §5 A-2·§WO-204c, ADR-0175', '정정', 'Corrected(WO-216; 하위 기록 본문 위치·원자성 명시)',
     Steps='POST /work-logs/sync {items:[{client_temp_id,..., materials:[{client_temp_id,..}], labor:[..], equipment:[..]}]}',
     Expected='항목별 결과(SYNCED/DUPLICATE/CONFLICT/ERROR)와 summary 반환. 하위 자재·인력·장비 기록은 항목의 materials[]·labor[]·equipment[](각 행 client_temp_id, '
              '종류당 최대 50)로 일지와 한 트랜잭션에 저장되고 하나라도 실패하면 항목 전체가 롤백된다(일지·투입·비용·재고 행 0). 하위 기록 재전송은 '
              '(work_log_id, client_temp_id) 키로 멱등(DUPLICATE), 값이 다르면 CONFLICT')
setf('WORK-04-08', 'RESULT-WO-204 §5 A-1, DDL 001/013 CHECK(sync_status 4값, sync_conflict_data 는 SYNC_FAILED 에서만), API명세, ADR-0148', '정정',
     'Corrected(WO-216; 저장 상태 CONFLICT → SYNC_FAILED, 항목 결과 status 만 CONFLICT)',
     Steps='같은 키(사용자·작형·작업일·작업유형·client_temp_id)로 이미 저장된 작업일지(서버에서 수정되었을 수 있음)에 내용이 다른 오프라인 본을 sync',
     Expected='항목 결과 status=\'CONFLICT\', DB work_log.sync_status=\'SYNC_FAILED\' 이고 sync_conflict_data={필드:{local, server}}(다른 필드만)에 오프라인 값 보관, '
              '서버 값 자동 덮어쓰기 없음·새 행 없음, audit_log 1건(같은 충돌 재전송은 쓰기·감사 0건). 마감 월·시즌의 기존 기록에 다른 내용을 보내면 CLOSED_PERIOD 로 거부')
setf('WORK-04-09', 'RESULT-WO-204 §5 A-3·RESULT-WO-209 §5 A-2/A-3, API명세 Core §5 resolve-conflict·ADR-0148(KEEP_LOCAL|KEEP_SERVER, 관리자 전용), 소관 WO-209', '정정',
     'Corrected(WO-216; resolution 값 SERVER|CLIENT → KEEP_SERVER|KEEP_LOCAL, 관리자는 FO·FM)',
     Steps='FARM_MANAGER·FARM_OWNER: POST /work-logs/{id}/resolve-conflict {resolution:\'KEEP_LOCAL\'|\'KEEP_SERVER\'} (사전: sync_status=\'SYNC_FAILED\' + sync_conflict_data)',
     Expected='선택한 값으로 확정(KEEP_LOCAL: 충돌 필드의 로컬 값 반영, KEEP_SERVER: 서버 값 유지), sync_status=\'SYNCED\'·sync_conflict_data=NULL, 충돌 필드마다 '
              'work_log_history 1행(폐기된 쪽 값 보존)과 audit_log 기록. FIELD_WORKER·SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT 는 403, 충돌 없음·이미 해결·취소된 일지는 409')
setf('WORK-06-09', 'RESULT-WO-209 §5 A-2/A-3, API명세 Core §5·ADR-0148(관리자 전용, SCR-WORK-01)', '정정',
     'Corrected(WO-216; 허용 역할 FO·FM, FIELD_WORKER 는 WORK_LOG_UPDATE 를 가져도 관리자 전용이라 403, 본문 예 유효값)',
     Preconditions='WORK_LOG_UPDATE 권한 보유 역할 중 관리자(FO, FM), 일지에 sync_status=\'SYNC_FAILED\' 와 sync_conflict_data 가 있음',
     Steps='POST /work-logs/{id}/resolve-conflict 를 유효한 값으로 호출 — 본문 예: {resolution: \'KEEP_LOCAL\', reason: \'현장 확인\'}; FW·SM·AM·CO·SA 도 같은 호출',
     Expected=orig_of('WORK-06-09', 'Expected') + ' 허용: FO·FM 만 2xx. FIELD_WORKER 는 권한 계층은 통과하지만 관리자 전용 규칙으로 403, 그 밖의 비허용 역할은 403.')
setf('WORK-06-10', 'RESULT-WO-209 §5 A-2, API명세 Core §5·ADR-0148', '정정',
     'Corrected(WO-216; resolution 허용값 KEEP_LOCAL|KEEP_SERVER, 그 밖 값은 400)',
     Steps='정상 본문 {resolution: \'KEEP_LOCAL\', reason: \'현장 확인\'} 에서 ① 필수 필드 resolution 제거 ② 형식·범위 위반 값 대입(resolution=\'\' (빈 문자열); '
           '\'SERVER\'; \'CLIENT\'; \'keep_local\')',
     Expected='400 VALIDATION_FAILED, field_errors[resolution] 포함, 데이터 변경 없음(충돌 데이터 유지)')
setf('WORK-06-11', 'ADR-0148 결정 2("reason 선택")·API명세 Core §5 resolve-conflict "reason?" 이 우선(ADR > 골격 케이스). 구현은 사유 필수라 결함 QA-D-044', '정정',
     'Corrected(WO-216; reason 은 선택 — 구현(필수)은 ADR-0148 과 달라 QA-D-044 로 backend 수정 요청)',
     Title='POST /work-logs/{id}/resolve-conflict — 사유는 선택이고 audit_log 에 전후값이 남는다',
     Steps='reason 없이 / 있이 호출 후 audit_log·work_log_history 조회',
     Expected='reason 없어도 2xx(이력 사유에는 자동 문구 "동기화 충돌 해결: 로컬/서버 값 유지"), audit_log(행위자·역할·before/after) 1건 기록. reason 이 있으면 '
              'audit_log.reason 과 이력 사유에 포함. reason 이 문자열이 아니거나 빈 문자열이면 400, 데이터 변경 없음')
setf('WORK-06-02', 'RESULT-WO-209 §5 A-1, ADR-0166 선례, API명세 Core PATCH /work-logs/{id}(change_reason 필수, details·category·extra_data)', '정정',
     'Corrected(WO-216; PATCH 부분 수정: 사유 제거 400, 필드 생략 2xx)',
     Steps='정상 본문 {details: \'테스트 사유\', category: \'테스트\', reason: \'정정 사유\'} 에서 ① 필수 reason(별칭 change_reason) 제거 ② [부분 수정] details·category 를 '
           '하나씩 생략 ③ 형식·범위 위반 값 대입(details=\'\'; category=\'\'; 명시적 null; 미정의 필드 actual_qty·actual_unit·log_date·user_id; 현재 값과 같은 값만)',
     Expected='① 400(reason required) ② 필드 생략은 오류가 아니다: 2xx, 생략한 필드 불변(수정할 값이 하나도 없으면 400 nothing_to_change) ③ 400 VALIDATION_FAILED, '
              'field_errors 에 위반 필드·코드 포함(현재 값과 같으면 400 no_change), 데이터 변경 없음. 변경된 필드마다 work_log_history 1행 + audit_log 1건')
setf('WORK-07-02', 'RESULT-WO-209 §5 A-1, ADR-0166 선례, API명세 Core PATCH /work-logs/{id}', '정정',
     'Corrected(WO-216; PATCH 부분 수정: 사유 제거 400, 필드 생략 2xx — FIELD_WORKER 본인 일지)',
     Steps='FIELD_WORKER 본인 작성 일지에서 정상 본문 {details: \'테스트 사유\', category: \'테스트\', reason: \'정정 사유\'} 에 대해 ① reason 제거 ② details·category 하나씩 생략 '
           '③ details=\'\'; category=\'\'; 명시적 null; 미정의 필드',
     Expected='① 400 ② 2xx, 생략 필드 불변 ③ 400 VALIDATION_FAILED, field_errors 포함, 데이터 변경 없음. 타인 작성 일지는 403')
setf('WORK-06-05', 'RESULT-WO-209 §5 A-6·RESULT-WO-205 §5 B-1(재고 복구 방식 미결, STATE 후속 메모 47·55 자동 승인: USAGE_DEDUCTION 행 수량을 0 으로 갱신)', '정정',
     'Corrected(WO-216; 재고 복구는 순효과(합계 복구)로 판정, 방식은 구현 가정으로 기록 — ADR 확정 필요)',
     Expected='2xx 응답. reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` / DDL 3(§16) 반영 완료. 한 트랜잭션: 소속 사용기록(자재·인력·장비)과 '
              '그 `cost_log`(DIRECT) 취소(금액 0 + cancelled_at 표시) + 자재 재고 복구(해당 품목 재고 합계 Σtxn_qty 가 투입 이전 값으로 돌아온다; 복구 방식은 차감 행 '
              'USAGE_DEDUCTION 수량 0 갱신 + audit_log 전후값 — API명세의 "ADJUSTMENT(+)" 와 다른 구현 가정이라 방식 확정 ADR 이 필요). 중간 실패 시 전부 롤백. '
              'FIELD_WORKER는 본인 작성분만 **[v1.7]** ADR-0064 역전: 계획이 이 기록으로 COMPLETED였고 같은 계획에 취소되지 않은 실적이 없으면 PLANNED로 복귀, 이력·감사 기록.')
setf('WORK-10-04', 'RESULT-WO-210 §5-2, API명세 Core POST /work-logs/{id}/photos(file·channel 표기, description 비필수), ADR-0150', '정정',
     'Corrected(WO-216; description 은 선택: 제거 시 201, 공백은 400)',
     Steps='정상 본문(multipart) {file: <jpeg>, description: \'논둑\', channel: \'MOBILE\'} 에서 ① 필수 필드 하나씩 제거(file, channel) 및 description 제거 '
           '② 형식·범위 위반 값 대입(file=\'\' (빈 파일); description=\'\' (공백); channel=\'\' 또는 \'satellite\'; description 501자)',
     Expected='① file·channel 제거는 400 VALIDATION_FAILED, description 제거는 2xx(선택) ② 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음')
setf('WORK-10-15', 'RESULT-WO-210 §5-1, API명세 Core §5(10MB 초과 413, 형식 오류 415), core/files(WO-007)', '정정',
     'Corrected(WO-216; gif 400 → 415, 11MB 400 → 413, 한도 코드 명시, PC 채널 3장)',
     Steps='work_log 에 사진 5장 업로드 후 6번째 / .gif / 11MB 파일 / 확장자만 jpg 인 PDF·텍스트 / PC 채널로 4번째',
     Expected='5장까지 201, 6번째 409(field_errors code PHOTO_LIMIT), gif 415, 11MB 413, 위장 파일 415(형식은 바이트로 판정), PC 채널은 3장까지이고 4번째는 409'
              '(PC_PHOTO_LIMIT). 취소한 사진은 한도에서 빠진다. 저장 시 GPS EXIF 제거, 응답에 저장 경로 없음')

# ======================================================== FR-MATERIAL (RESULT-WO-205/206)
setf('MATERIAL-05-06', 'RESULT-WO-205 §5 A-1, API명세 Core §6·ADR-0077 검증 방법(4종 외는 422)', '정정',
     'Corrected(WO-216; 4종 외 값 400 → 422 UNPROCESSABLE)',
     Steps='material_type \'MACHINE\' 등 4종 외 값으로 투입; material_type 비어 있음·문자열 아님',
     Expected='비어 있지 않은 4종 외 문자열은 422 UNPROCESSABLE(field_errors[material_type]), 비어 있거나 문자열이 아니면 400, 4종(SEED·FERTILIZER·PESTICIDE·OTHER)은 201')
POST_MAT = ('정상 본문 {material_type: \'FERTILIZER\', material_name: \'요소비료\', quantity: 100.0, unit: \'kg\', unit_price_type: \'ACTUAL\'} 에서 '
            '① 필수 필드를 하나씩 제거(material_type, material_name, quantity, unit, unit_price_type) ② 형식·범위 위반 값 대입(material_type=\'\' (빈 문자열); '
            'material_type=\'MACHINE\' (4종 외, 422); quantity=-1 또는 0 (POST 는 0 도 400, TC-FR-MATERIAL-01-07); unit=\'\' (빈 문자열); unit_price_type=\'\' (빈 문자열))')
for tc in ('MATERIAL-01-02', 'MATERIAL-02-02', 'MATERIAL-05-02'):
    setf(tc, 'RESULT-WO-205 §5 A-3·A-4·A-5, API명세 Core §6(material_name 입력), TC-FR-MATERIAL-01-07(quantity ≤ 0 은 400)', '정정',
         'Corrected(WO-216; 필수 5개(material_name 포함), quantity ≤ 0 은 400, 4종 외는 422)',
         Steps=POST_MAT,
         Expected='제거·형식 위반은 400 VALIDATION_FAILED(4종 외 material_type 만 422 UNPROCESSABLE), field_errors 에 위반 필드·코드 포함, 데이터 변경 없음')
setf('MATERIAL-07-02', 'RESULT-WO-205 §5 A-2·A-3, ADR-0166 선례, API명세 Core PATCH /material-usages/{id}(수량 0 = 취소 정정, TC-FR-MATERIAL-07-09)', '정정',
     'Corrected(WO-216; PATCH 부분 수정: reason 제거 400, 필드 생략 2xx, quantity=0 은 취소 정정이라 200)',
     Steps='정상 본문 {quantity: 100.0, unit: \'kg\', unit_price_type: \'ACTUAL\', reason: \'정정 사유\'} 에서 ① reason 제거 ② [부분 수정] quantity·unit·unit_price_type 을 하나씩 생략 '
           '③ 형식·범위 위반 값 대입(quantity=-1; unit=\'\'; unit_price_type=\'\'; 명시적 null; 품목·유형 변경 시도) ④ quantity=0',
     Expected='① 400 ② ' + PARTIAL + ' ③ 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음 ④ 200 취소 정정(비용 0+취소 표시·재고 0, 재정정 409)')
setf('MATERIAL-04-02', 'RESULT-WO-206 §5 A-2, API명세 Core §6·§0.0.x E(unit 필수, material_type 4종)', '정정',
     'Corrected(WO-216; 본문 예를 유효값으로: material_type 4종, unit 필수)',
     Steps='POST /materials/stock 를 유효한 값으로 호출 — 본문 예: {farm_business_id: \'<uuid>\', material_type: \'FERTILIZER\', material_name: \'요소비료\', txn_type: \'PURCHASE\', '
           'txn_qty: 100.0, unit: \'kg\', unit_price_amount: 100000, txn_date: \'2027-05-10\'}; txn_type USAGE_DEDUCTION·DISPOSAL 은 서버 전용이라 422')
setf('MATERIAL-04-03', 'RESULT-WO-206 §5 A-2, API명세 Core §6·§0.0.x E', '정정',
     'Corrected(WO-216; 필수 6개(txn_qty·unit 포함) 제거, 4종 외 422)',
     Steps='정상 본문 {farm_business_id: \'<uuid>\', material_type: \'FERTILIZER\', material_name: \'요소비료\', txn_type: \'PURCHASE\', txn_qty: 100.0, unit: \'kg\'} 에서 '
           '① 필수 필드를 하나씩 제거(farm_business_id(쿼리 또는 본문), material_type, material_name, txn_type, txn_qty, unit) ② 형식·범위 위반 값 대입'
           '(farm_business_id=\'not-a-uuid\'; material_type=\'\'·4종 외(422); material_name=\'\'; txn_type=\'\'·USAGE_DEDUCTION(422); txn_qty=0·부호 규칙 위반; unit=\'\')',
     Expected='400 VALIDATION_FAILED(4종 외 material_type·서버 전용 txn_type 은 422 UNPROCESSABLE), field_errors 에 위반 필드·코드 포함, 데이터 변경 없음')
setf('MATERIAL-08-11', 'RESULT-WO-206 §5 A-3, ADR-0077 §4(키는 서버가 생성), API명세 Core §6', '정정',
     'Corrected(WO-216; 본문은 material_name 입력, material_name_key 는 서버 생성이며 본문 키는 400)',
     Steps='POST /materials/safety-stocks {material_type, material_name, unit:\'kg\', min_qty:50} (본문에 material_name_key 를 보내면 400)',
     Expected='201(응답에 서버가 만든 material_name_key: NFKC·소문자·공백 제거), 같은 키·단위 중복은 409')
setf('MATERIAL-08-06', 'RESULT-WO-206 §5 A-3', '정정', 'Corrected(WO-216; 필수 min_qty 포함, effective_start_date 선택(기본 오늘), 본문 키 400)',
     Steps='정상 본문 {material_type: \'FERTILIZER\', material_name: \'요소비료\', unit: \'kg\', min_qty: 50} 에서 ① 필수 필드를 하나씩 제거(material_type, material_name, unit, min_qty) '
           '② 형식·범위 위반 값 대입(material_type=\'\'·4종 외(422); material_name=\'\'; unit=\'\'; min_qty=-1; material_name_key 직접 지정) ③ effective_start_date 제거',
     Expected='①② 400 VALIDATION_FAILED(4종 외 material_type 은 422), field_errors 에 위반 필드·코드 포함, 데이터 변경 없음 ③ 2xx(기본 오늘)')
setf('MATERIAL-08-03', 'RESULT-WO-206 §5 A-4, DDL CHECK(min_qty >= 0)', '정정', 'Corrected(WO-216; min_qty=0 은 유효, -1 만 400)',
     Steps='정상 본문 {min_qty: 100.0, reason: \'정정 사유\'} 에서 ① 필수 필드를 하나씩 제거(min_qty, reason) ② 형식·범위 위반 값 대입(min_qty=-1; reason=\'\' (빈 문자열)) ③ min_qty=0',
     Expected='①② 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음 ③ min_qty=0 은 유효한 기준(2xx)')

# ======================================================== FR-EQUIP / FR-LABOR (RESULT-WO-208/207)
EQ_STEPS = ('정상 본문 {equipment_code_id: \'<EQUIPMENT_TYPE 상세 id>\', ownership_type: \'OWNED\', usage_hours: 3.0, usage_area_m2: 100.0} 에서 ① 필수 필드 제거 '
            '(equipment_code_id → 422 UNPROCESSABLE, ownership_type → 400) ② usage_hours·usage_area_m2 는 둘 중 하나면 충분(TC-FR-EQUIP-01-07): 하나만 제거는 오류가 아니고 '
            '둘 다 없거나 0 이면 400 ③ 형식·범위 위반 값 대입(equipment_code_id=\'not-a-uuid\' (400); 미존재·다른 분류·대분류 코드 (422); ownership_type=\'\' 또는 \'테스트\' (400); '
            'usage_hours=-1; usage_area_m2=-1)')
EQ_EXP = ('400 VALIDATION_FAILED(코드 누락·null·미존재·다른 분류는 422 UNPROCESSABLE, TC-FR-EQUIP-01-08), field_errors 에 위반 필드·코드 포함, 데이터 변경 없음. '
          '둘 중 하나만 있는 본문은 2xx')
for tc in ('EQUIP-01-02', 'EQUIP-05-02', 'EQUIP-06-02'):
    setf(tc, 'RESULT-WO-208 §5 A-1·A-2·A-3, API명세 Core §8·ADR-0076(코드 없음·분류 아님은 422), TC-FR-EQUIP-01-07/01-08', '정정',
         'Corrected(WO-216; 코드 누락 422, 시간·면적 둘 중 하나면 충분, 본문 예 유효값)', Steps=EQ_STEPS, Expected=EQ_EXP)
setf('EQUIP-07-02', 'RESULT-WO-208 §5 A-2, ADR-0166 선례, API명세 Core PATCH /equipment-usages/{id}(0 정정 = 취소)', '정정',
     'Corrected(WO-216; PATCH 부분 수정: 필드 생략 2xx, 0 정정은 취소)',
     Steps='정상 본문 {ownership_type: \'OWNED\', usage_hours: 3.0, usage_area_m2: 100.0, rate_basis: \'HOUR\', reason: \'정정 사유\'} 에서 ① reason 제거 ② [부분 수정] 필드를 하나씩 생략 '
           '③ 형식·범위 위반 값 대입(ownership_type=\'\'; usage_hours=-1; usage_area_m2=-1; rate_basis=\'\'; 명시적 null 로 둘 다 지우기; 장비 코드 변경 시도) '
           '④ usage_hours·usage_area_m2 둘 다 0',
     Expected='① 400 ② ' + PARTIAL + '(rate_basis 생략도 2xx) ③ 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음 ④ 취소 정정(2xx, 비용 0+취소 표시, '
              '재정정 409). 한쪽만 0 이고 다른 쪽이 양수면 기준 수량 검사로 판정')
LAB_STEPS = ('정상 본문 {labor_type: \'HIRED\', paid_yn: true, work_hours: 8.0, work_days: 1.0} 에서 ① 필수 필드 제거(labor_type, paid_yn) ② work_hours·work_days 는 둘 중 '
             '하나면 충분(TC-FR-LABOR-01-07): 하나만 제거는 오류가 아니고 둘 다 없으면 400 ③ 형식·범위 위반 값 대입(labor_type=\'\'·열거 밖; paid_yn=\'\'·불리언 아님; '
             'work_hours=-1 또는 0; work_days=-1 또는 0)')
setf('LABOR-01-02', 'RESULT-WO-207 §5 A-1·A-2, TC-FR-LABOR-01-07("시간·일수 둘 중 하나", {labor_type, paid_yn, work_hours:8} 201)', '정정',
     'Corrected(WO-216; 필수는 labor_type·paid_yn, 시간·일수는 둘 중 하나, 본문 예 유효값)', Steps=LAB_STEPS,
     Expected='400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음. POST 는 시간·일수 0 도 400, 둘 중 하나만 있는 본문은 2xx')
setf('LABOR-05-02', 'RESULT-WO-207 §5 A-1·A-2, ADR-0166 선례, API명세 Core PATCH /labor-usages/{id}(work_hours/work_days=0 으로 정정 = 취소)', '정정',
     'Corrected(WO-216; PATCH 부분 수정: 필드 생략 2xx, 일수 0 정정은 취소 200)',
     Steps='정상 본문 {labor_type: \'HIRED\', paid_yn: true, work_hours: 8.0, work_days: 1.0, reason: \'정정 사유\'} 에서 ① reason 제거 ② [부분 수정] 필드를 하나씩 생략 '
           '③ 형식·범위 위반 값 대입(labor_type=\'\'; paid_yn=\'\'; work_hours=-1; work_days=-1; 명시적 null) ④ work_days=0 (또는 work_hours 만 0)',
     Expected='① 400 ② ' + PARTIAL + ' ③ 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음 ④ 취소 정정(2xx, 금액 0+cost_log 취소, 재정정 409)')
setf('LABOR-07-01', 'PD-08 자동 승인(STATE §4-1: FR-LABOR-07 대상 = POST /work-logs/{id}/labor, PATCH /labor-usages/{id}), RESULT-WO-207 §5 A-3', '정정',
     'Corrected(WO-216; REVIEW_REQUIRED 해소: 대상 엔드포인트 2개 확정)',
     Title='횡단 규칙 — POST /work-logs/{id}/labor, PATCH /labor-usages/{id}: 단가기준 DAY/JOB·시간→일수 환산 서버 계산',
     Expected='위반은 명세의 오류코드로 거부(CONTRACTED 의 DAY·SELF·FAMILY 의 JOB 은 400), 정상은 통과. 대상: POST /work-logs/{id}/labor, PATCH /labor-usages/{id}: 단가기준 '
              'DAY/JOB·시간→일수 환산 서버 계산(환산 일수는 반올림 없이 저장, 금액만 소수 둘째 자리 half up)')

# ======================================================== STATE memo 40 qa follow-ups (frontend W1 follow-up)
setf('MENU-01-15', 'STATE 후속 메모 40(frontend WO-111c 보고: 그룹은 권한으로 비는 경우 숨겨짐), QA-D-034', '정정',
     'Corrected(WO-216; 그룹 수도 규칙 기반: 권한으로 모두 비는 그룹은 숨김)',
     Expected=orig_of('MENU-01-15', 'Expected').replace('그룹 7개는 모든 역할 공통(시드 그룹 7·하위 26).',
                                                        '그룹 수 = 시드 그룹 7개 − (하위 항목이 권한으로 모두 숨겨져 빈 그룹; FARM_OWNER·SYS_ADMIN 7, FARM_MANAGER·FIELD_WORKER 6).'))
setf('AUTH-28-05', 'STATE 후속 메모 40·QA-D-031(대표자 임시 비밀번호 발급 UI, WO-111c), TC-FR-AUTH-28-04 정정본 ②', '재정의',
     'Redefined(WO-216; 대상 화면·허용 역할 명시: FARM_OWNER 는 SCR-ACCOUNT-01 구성원·역할 탭, SYS_ADMIN 은 SCR-ACCOUNT-06 에서 대표자만)',
     Title='화면 권한 — SCR-ACCOUNT-01(구성원 임시 비밀번호 발급), SCR-ACCOUNT-06',
     Preconditions='허용 역할: FARM_OWNER(ACCOUNT_PASSWORD_RESET, 자기 농가 구성원) · SYS_ADMIN(농가 대표자만) / 비허용 역할 FM, FW, SM, AM, CO 각각 로그인',
     Steps='같은 화면 진입 후 임시 비밀번호 발급 Action 확인: FARM_OWNER 는 구성원 행(다른 농가에도 소속된 구성원·SYS_ADMIN 은 비활성+사유), SYS_ADMIN 은 SCR-ACCOUNT-06',
     Expected='비허용 역할: 메뉴·버튼 비노출 또는 비활성+사유(CLAUDE 행 단위 CRUD 규칙), 직접 URL 진입도 차단. 허용 역할의 발급 결과는 1회 표시되고 재조회·URL·콘솔·저장소에 남지 않는다. '
              '민감정보(판매단가·손익)는 FIELD_WORKER 에 미노출')

if '--dry' in sys.argv:
    for k, kind, basis, o, n in log:
        print(k, kind, '|', n['Status'][:70])
    print(len(log))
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
