# -*- coding: utf-8 -*-
"""WO-232 case corrections: only the rows named here are touched (no gen_test_cases --force); CRLF + BOM kept; run with --dry first.
Corrects 2 rows (07-10, 07-11: add the FIELD_WORKER correction mode SCR-WORK-M-01 as target) and ADDS 5 rows from the WO-230/231 reinforcement.
Originals of the corrected rows are written to the scratchpad file and copied into results/QA-WO-232.md."""
import csv, io, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
OUT = 'C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/qa232_originals.md'
raw = open(P, 'rb').read()
rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
hdr = rows[0]; IDX = {h: i for i, h in enumerate(hdr)}
assert all(len(r) == 13 for r in rows)
by = {r[0]: r for r in rows[1:]}
STAMP = '2026-11-27'
log = []

def key_of(tc):
    k = [k for k in by if k.startswith(f'TC-FR-{tc}(')]
    assert len(k) == 1, tc
    return k[0]

def setf(tc, basis, kind, status, **kw):
    r = by[key_of(tc)]
    orig = {f: r[IDX[f]] for f in ('Title', 'Preconditions', 'Steps', 'Expected', 'Spec_Ref', 'Status')}
    for f, v in kw.items():
        r[IDX[f]] = v
    r[IDX['Spec_Ref']] = orig['Spec_Ref'] + f' · [{kind} {STAMP}, WO-232; {basis}]'
    r[IDX['Status']] = status
    log.append((key_of(tc), kind, basis, orig, {f: r[IDX[f]] for f in orig}))

BASIS = 'ADR-0177 결정 4(현장작업자 본인 일지 수정 = SCR-WORK-M-01 정정 모드), RESULT-WO-231 §5 A-1(/m/work/mine, /m/work/:workLogId/edit), QA-D-058; 기존 관리자 화면 대상·기대 결과는 유지하고 대상 화면을 추가'
setf('WORK-07-10(E2E)'.replace('(E2E)', ''), BASIS, '재지정', 'Redefined(WO-232; QA-D-058: 대상 화면에 SCR-WORK-M-01 정정 모드 추가, 기존 기대 결과 유지)',
     Title='화면 흐름 — SCR-WORK-M-01(정정 모드: 내 작업일지 → 정정), SCR-WORK-01, SCR-WORK-02',
     Steps='화면 진입 → 목록/상세 확인 → 주 Action 수행. FIELD_WORKER: /m/work/mine 에서 본인 일지 선택 → 작업 내용·사유 입력 → 저장',
     Expected=by[key_of('WORK-07-10')][IDX['Expected']] + ' FIELD_WORKER 정정 모드: 사유 필수, 변경 없음은 저장 거부, 마감 월·시즌은 409 안내(재오픈 링크 없음), 동시 수정 409, 오프라인이면 저장 비활성, 금액 입력란·금액 요청 없음.')
setf('WORK-07-11', BASIS, '재지정', 'Redefined(WO-232; QA-D-058: 대상 화면에 SCR-WORK-M-01 정정 모드 추가, 기존 기대 결과 유지)',
     Title='화면 권한 — SCR-WORK-M-01 정정 모드·SCR-WORK-01: 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성',
     Expected=by[key_of('WORK-07-11')][IDX['Expected']] + ' 정정 모드: 타인 일지는 폼이 없고 직접 호출도 403, 정정 권한(WORK_LOG_UPDATE) 없는 역할은 직접 URL 차단.')

def add(tc_id, req, level, layer, typ, title, pre, steps, exp, ref):
    assert tc_id not in by
    r = [tc_id, req, 'Core', level, layer, typ, title, pre, steps, exp, ref + f' · [추가 {STAMP}, WO-232; WO-230·231 보강 케이스 행 추가, 기존 행 불변]', 'Y', 'Defined']
    rows.append(r); by[tc_id] = r
    log.append((tc_id, '추가', ref, {}, {}))

add('TC-FR-WORK-07-14(IT)', 'FR-WORK-07', 'IT', 'BE', 'ACCEPT', 'PATCH /work-logs/{id} — FIELD_WORKER 가 금액 키를 보내면 거부되고 일지·이력은 변하지 않는다',
    '표준 데이터셋 + FIELD_WORKER 본인 일지', 'FIELD_WORKER: PATCH /work-logs/{id} 에 unit_price_amount·total_amount·cost_amount 중 하나를 포함 / 같은 일지에 금액 없이 정상 정정',
    '금액 키 포함은 400(이 API 는 모르는 키를 거부) 또는 403 으로 거부, work_log 행·work_log_history 건수 불변, 응답에 값 미반향. 금액 없는 정정은 200 이고 응답에 금액 키 없음',
    'ADR-0177 결정 4 · ADR-0176 결정 2 · QA-D-058')
add('TC-FR-WORK-06-18(IT)', 'FR-WORK-06', 'IT', 'BE', 'ACCEPT', 'GET /work-logs?include_cancelled — 취소 포함 조회는 작업계획 수정 권한자만',
    '표준 데이터셋 + 취소된 일지 1건', 'FO·FM / FW·CO 로 include_cancelled=true, false, 생략, 잘못된 값 호출',
    '기본·false 는 취소 제외, FO·FM 의 true 는 취소 건 포함, FW·CO 의 true 는 403, 잘못된 값은 400',
    'ADR-0177 결정 3 · QA-D-057')
add('TC-FR-WORK-10-19(IT)', 'FR-WORK-10', 'IT', 'BE', 'IDEMP', 'POST /work-logs/{id}/photos — Idempotency-Key 재전송은 최초 응답을 돌려주고 사진을 늘리지 않는다',
    '표준 데이터셋 + FIELD_WORKER 본인 일지', '같은 키·같은 파일 두 번 / 같은 키·다른 파일 / 새 키 / 129자 키',
    '두 번째도 201 이고 같은 file_id, 행 증가 0. 다른 파일은 409. 새 키는 새 file_id. 129자 키는 400',
    'ADR-0177 결정 1 · ADR-0157 · QA-D-053')
add('TC-FR-WORK-10-20(E2E)', 'FR-WORK-10', 'E2E', 'FE', 'OFFLINE', '모바일 — 사진 업로드 응답이 유실돼도 같은 키로 재시도해 사진은 한 장 (실백엔드)',
    '실백엔드 임시 스키마, FIELD_WORKER', '/m/work/new 에서 사진 1장과 함께 저장 → 첫 업로드는 서버에 저장되지만 응답이 유실 → 동기화 상태에서 다시 보내기',
    '두 요청의 Idempotency-Key 가 같고(photo_id, 128자 이하), 재시도는 201 로 최초 응답을 재생, 서버의 사진은 정확히 1장이며 file_id 가 유실된 요청이 저장한 것과 같다',
    'ADR-0177 결정 1 · ADR-0018 · NFR-WORK-02 · QA-D-053')
add('TC-FR-LABOR-07-08(IT)', 'FR-LABOR-07', 'IT', 'BE', 'PERM', 'GET /farm-businesses/{id}/labor-settings·PATCH 하루 환산 시간 — LABOR_MANAGE 보유자만',
    '표준 데이터셋(역할 7종·농가 2개)', 'FO·FM / FW·CO·타 농가 사용자로 GET labor-settings, FM 으로 hours 단독 PATCH 와 다른 필드 PATCH, FM 으로 GET /farm-businesses/{id}',
    'FO·FM 200 이고 응답 키는 farm_business_id·labor_hours_per_day·updated_at 뿐, FM 의 hours 단독 PATCH 200, 다른 필드 PATCH 403, FW·CO·타 농가 403, FM 의 GET /farm-businesses/{id} 는 계속 403(TC-FR-AUTH-06-04)',
    'ADR-0177 결정 5 · QA-D-059')

if '--dry' in sys.argv:
    for k, kind, *_ in log: print(k, kind)
    print(len(log)); sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
with open(OUT, 'w', encoding='utf-8') as f:
    for tc, kind, basis, o, n in log:
        if not o: continue
        f.write('### %s — %s (%s)\n' % (tc, kind, basis))
        for k in ('Title', 'Preconditions', 'Steps', 'Expected', 'Spec_Ref', 'Status'):
            f.write('- 변경 전 %s: %s\n' % (k, o[k]))
        f.write('\n')
print(len(log))
