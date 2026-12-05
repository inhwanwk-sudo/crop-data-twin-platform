# -*- coding: utf-8 -*-
"""WO-416 case additions (test_cases.csv). Only ``add``; nothing is removed or weakened, CRLF + BOM kept, ``gen_test_cases --force``
not used. Run with --dry first.

The implementers proposed ids without the ``TC-`` prefix (RESULT-WO-410 NEW-DATASRC-*, RESULT-WO-411 NEW-RISK-*, RESULT-WO-412
NEW-RISK-FARM-* / NEW-DB-29-01); ``trace_check`` counts only ``TC-FR-...`` ids, so each row carries a real id and names the
proposed id in Spec_Ref. No test file of tests/backend carries a NEW-* name (checked with grep): the tests of these proposals
were either written under existing case ids or deleted after a one-off check, so qa wrote the tests itself
(tests/qa/test_w4_cases.py, test names carry the TC-ID).
Ids: TC-FR-RISK-01-17..23, TC-FR-RISK-04-12..13, TC-FR-DATASRC-01-11..13, TC-DB-12.
"""
import csv, io, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
rows = list(csv.reader(io.StringIO(open(P, 'rb').read().decode('utf-8-sig'), newline='')))
hdr = rows[0]
IDX = {h: i for i, h in enumerate(hdr)}
by = {r[0]: r for r in rows[1:]}
STAMP = '2026-12-03'
added = []
PRE_IT = '표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가'


def add(tc_id, req, scope, level, layer, typ, title, pre, steps, exp, ref, proposed, src):
    assert tc_id not in by, tc_id
    r = [''] * len(hdr)
    for k, v in (('TC_ID', tc_id), ('Req_ID', req), ('Scope', scope), ('Level', level), ('Layer', layer), ('Type', typ), ('Title', title),
                 ('Preconditions', pre), ('Steps', steps), ('Expected', exp),
                 ('Spec_Ref', f'{ref} · [추가 {STAMP}, WO-416; {src}가 제안한 {proposed}. 제안 ID 에 TC- 접두사가 없어 trace_check 가 세지 못하므로 정식 TC-ID 를 부여, 테스트는 qa 가 tests/qa/test_w4_cases.py 에 작성]'),
                 ('Gate', 'Y'), ('Status', 'Defined')):
        r[IDX[k]] = v
    rows.append(r)
    by[tc_id] = r
    added.append(tc_id)


RK = 'API명세 Extended v1.10 §12 시장위험 · ADR-0178 §1·5 · ADR-0181'
add('TC-FR-RISK-01-17(IT)', 'FR-RISK-01', 'Extended', 'IT', 'BE', 'CLOSED', '시장위험 등록·정정·취소는 마감된 월·시즌에서 409 CLOSED_PERIOD(마감 우선 판정)',
    PRE_IT + '; 월 마감 또는 시즌 마감', '마감된 월(observed_date 기준)·마감된 작형에 POST /market-risks, 그 월의 기록 PATCH·cancel, 마감 전에 이미 취소된 기록을 마감된 월에서 다시 cancel',
    '모두 409 CLOSED_PERIOD 이고 메시지가 재오픈 절차를 안내(FR-WORK-09), 이미 취소된 기록의 재취소도 INVALID_STATE_TRANSITION 이 아니라 409 CLOSED_PERIOD(마감 검사가 상태 검사보다 먼저, ADR-0178 §1), 데이터 변경 없음; 다른 작형·다른 월은 정상', RK, 'NEW-RISK-CLOSE-01', 'RESULT-WO-411')
add('TC-FR-RISK-01-18(IT)', 'FR-RISK-01', 'Extended', 'IT', 'BE', 'PERM', '현장작업자는 시장위험 API 를 쓸 수 없고 응답에 금액 키가 없다',
    PRE_IT + '; FIELD_WORKER(MARKET_RISK_* 권한 없음)', 'FIELD_WORKER 가 GET /market-risks, GET /market-risks/{id}, GET /crop-cycles/{id}/unit-cost, POST·PATCH·cancel 을 금액 필드 포함해 호출',
    '모두 403 PERMISSION_DENIED, 본문에 금액 키 없음(ADR-0176), 데이터 저장 없음', RK + ' · ADR-0176 §2', 'NEW-RISK-FWMONEY-01', 'RESULT-WO-411')
add('TC-FR-RISK-01-19(IT)', 'FR-RISK-01', 'Extended', 'IT', 'BE', 'ACCEPT', '시장위험은 온라인 전용이다 — sync 경로가 없고 작업일지 sync 로도 만들어지지 않는다',
    PRE_IT, 'POST /market-risks/sync·/batch, POST /work-logs/sync 항목에 시장위험 본문을 실어 호출', 'sync·batch 는 4xx, 작업일지 sync 는 시장위험 행을 만들지 않음(market_risk_log 행 수 불변)',
    RK + ' · ADR-0065', 'NEW-RISK-SYNC-01', 'RESULT-WO-411')
add('TC-FR-RISK-01-20(IT)', 'FR-RISK-01', 'Extended', 'IT', 'BE', 'PERM', '시장위험 접근 범위 — 타 계정 403, 없는 id 403(존재 비노출), 형식 오류 id 404, 무토큰 401',
    PRE_IT + '; 시장위험 기록 1건', '타 농가 대표가 두 농가 ID 로 GET /market-risks/{id}, 없는 uuid, 형식 오류 id, 무토큰으로 호출', '타 계정·없는 id 는 403 PERMISSION_DENIED(존재 여부를 알 수 없음), 형식 오류 id 404, 무토큰 401',
    RK + ' · ADR-0031', 'NEW-RISK-SCOPE-01', 'RESULT-WO-411')
add('TC-FR-RISK-01-21(IT)', 'FR-RISK-01', 'Extended', 'IT', 'BE', 'ACCEPT', '작형 없는 시장위험 기록은 지정한 계정에 저장되고, 두 계정 소속 작성자는 계정을 지정해야 한다',
    PRE_IT + '; 계정 1개 소속 사용자, 계정 2개 소속 작성자', '작형 없이 POST /market-risks(계정 1개 소속 / 2개 소속에서 farm_business_id 없이 / 각 계정 지정)',
    '단일 소속은 그 계정의 market_risk_log.farm_business_id 에 저장, 두 계정 소속이 계정을 지정하지 않으면 400(조용히 고르지 않음), 지정하면 그 계정에 저장', RK + ' · ADR-0181 결정 1(DDL 29)', 'NEW-RISK-FARM-01', 'RESULT-WO-412')
add('TC-FR-RISK-01-22(IT)', 'FR-RISK-01', 'Extended', 'IT', 'BE', 'PERM', '두 계정 소속 작성자의 기록은 그의 다른 계정의 목록·상세에 보이지 않는다',
    PRE_IT + '; 계정 A·C 소속 작성자가 A 로 기록', '같은 사용자가 farm_business_id=A / C 로 GET /market-risks, GET /market-risks/{id}', 'A 에서는 목록·상세에 보이고 C 에서는 목록에 없고 상세는 403(데이터 격리, ADR-0031)',
    RK + ' · ADR-0181 결정 1', 'NEW-RISK-FARM-02', 'RESULT-WO-412')
add('TC-FR-RISK-01-23(IT)', 'FR-RISK-01', 'Extended', 'IT', 'BE', 'VALID', '지정 계정과 작형의 계정이 다르면 400 cycle_farm_mismatch, 접근할 수 없는 작형은 403',
    PRE_IT + '; 계정 A·C 소속 작성자, 계정 A 의 작형, 소속 아닌 계정 B 의 작형', 'farm_business_id=C 로 A 의 작형을 넣어 POST / farm_business_id=A 로 B 의 작형을 넣어 POST', '앞은 400(cycle_farm_mismatch), 뒤는 403, 데이터 저장 없음',
    RK + ' · ADR-0181 결정 1', 'NEW-RISK-FARM-03', 'RESULT-WO-412')
add('TC-FR-RISK-04-12(IT)', 'FR-RISK-04', 'Extended', 'IT', 'BE', 'ACCEPT', 'risk_level 을 HIGH 로 올릴 때만 알림 1회 — 같은 값 재요청·하락은 알림 없음, 취소해도 이미 발송된 알림은 유지',
    PRE_IT + '; LOW 로 등록된 기록', 'PATCH risk_level=HIGH → 같은 값으로 PATCH → MEDIUM 으로 PATCH → 취소, 매번 notification_log 조회', '첫 HIGH 에서만 수신자별 1건, 같은 값은 400/409/422, 하락·취소로 알림이 늘거나 사라지지 않음',
    RK + ' · FR-RISK-04', 'NEW-RISK-ALERT-01', 'RESULT-WO-411')
add('TC-FR-RISK-04-13(IT)', 'FR-RISK-04', 'Extended', 'IT', 'BE', 'ACCEPT', '알림 수신자는 기록 계정의 구성원 중 알림 역할(SM·FM·FO)뿐이다',
    PRE_IT + '; 두 계정 소속 작성자·다른 계정 대표·FW·CO·AM', '계정 A 로 HIGH 기록 후 notification_log 수신자 조회', '수신자 = 계정 A 의 FO·FM·SM(작성자 포함, 1인 1건), FW·CO·AM·다른 계정 구성원에게는 없음',
    RK + ' · ADR-0181 · HG-19', 'NEW-RISK-FARM-04', 'RESULT-WO-412')
add('TC-DB-12(IT)', 'DB-GLOBAL', 'Core', 'IT', 'DB', 'SCHEMA', 'DDL 29 — 열·시드 추가와 백필 가드',
    '임시 PostgreSQL(PostGIS), DDL 1~28 적용 후 market_risk_log 에 작형 있는 행·작성자 소속 1곳 행·소속 2곳이라 모호한 행 삽입',
    'DDL 29 적용(모호 행 존재) → 모호 행 삭제 후 재적용 → 열·시드 조회', '모호 행이 있으면 적용이 중단되고 새 열이 남지 않음, 재적용 시 두 행이 올바른 계정으로 채워지고 farm_business_id 는 NOT NULL, payment_log.updated_at/updated_by·sales_log.sales_channel_name·cost_log.equipment_code_id·evidence_photo.description 존재, LAND_RENT_COST 시드 1행',
    'database/ddl/029 · ADR-0181 · ADR-0178 §5', 'NEW-DB-29-01', 'RESULT-WO-412')
DS = 'API명세 Extended v1.10 §7 외부데이터 출처 · ADR-0002 · FR-DATASRC-01'
add('TC-FR-DATASRC-01-11(IT)', 'FR-DATASRC-01', 'Extended', 'IT', 'BE', 'STALE', 'PATCH /data-sources/{id} — 낡은 expected_updated_at 은 409 이고 아무것도 바꾸지 않는다',
    PRE_IT + '; 출처 1건', '현재 updated_at 으로 PATCH(성공) 후 같은 낡은 값으로 다시 PATCH', '두 번째는 409 CONCURRENT_UPDATE, 값 변경 없음', DS, 'NEW-DATASRC-LOCK-01', 'RESULT-WO-410')
add('TC-FR-DATASRC-01-12(IT)', 'FR-DATASRC-01', 'Extended', 'IT', 'BE', 'ACCEPT', '없는 id·형식 오류 id 는 GET·PATCH 모두 404',
    PRE_IT, 'GET·PATCH /data-sources/{없는 uuid}, GET·PATCH /data-sources/not-a-uuid', '모두 404 NOT_FOUND', DS, 'NEW-DATASRC-ID-01', 'RESULT-WO-410')
add('TC-FR-DATASRC-01-13(IT)', 'FR-DATASRC-01', 'Extended', 'IT', 'BE', 'ACCEPT', '사용 금지(PROHIBITED) 출처만 새 기록에 선택할 수 없고 없는 출처는 404',
    PRE_IT + '; 4가지 검토 상태의 출처', 'assert_selectable 을 APPROVED·PENDING_REVIEW·RESTRICTED_USE·PROHIBITED·없는 id 로, POST /market-risks 에 PROHIBITED 출처', 'PROHIBITED 는 400(field=price_source_id, prohibited_source), 나머지 3상태는 통과, 없는 id 는 404, API 도 400 이고 저장 없음',
    DS + ' · ADR-0002', 'NEW-DATASRC-SEL-01', 'RESULT-WO-410')

print('added', len(added), 'total', len(rows) - 1)
if '--dry' in sys.argv:
    sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
