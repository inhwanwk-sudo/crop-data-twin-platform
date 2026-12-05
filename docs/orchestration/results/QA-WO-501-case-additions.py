# -*- coding: utf-8 -*-
"""WO-501 case additions (test_cases.csv). Only ``add``; nothing is removed or weakened; CRLF + BOM kept; no gen_test_cases --force.
Run with --dry first. The table of what to add comes from the test data modules themselves
(tests/backend/integration/xcut_audit/targets.py and targets_extra.py: ``Target.tags``), so the cases and the tests that bind to
them cannot drift. Title form ``METHOD path \u2014 [보강:TAG] ...`` is what ``harness.extras()`` parses.
Ids: TC-FR-AUTH-25-95.. (catalogue endpoints x extra aspects, endpoints outside the catalogue x 4 checks, spec-vs-FR gaps, ADR-0045
trail, ADR-0051 authorship) and TC-FR-AUTH-05-05..06."""
import csv, io, sys

sys.path.insert(0, 'd:/WKS/crop-data-twin-platform/tests/backend/integration/xcut_audit')
import targets, targets_extra  # noqa: E402  (pure data, no database)

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
rows = list(csv.reader(io.StringIO(open(P, 'rb').read().decode('utf-8-sig'), newline='')))
hdr = rows[0]; IDX = {h: i for i, h in enumerate(hdr)}
by = {r[0]: r for r in rows[1:]}
titles = {r[IDX['Title']] for r in rows[1:]}
STAMP = '2026-12-04'
PRE = '표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가'
added = []
EXT = {'/disaster-logs', '/growth-observations', '/market-risks', '/pest-logs', '/quality-tests', '/storage-lots'}


def next_id():
    import re
    top = max(int(m.group(1)) for k in by if (m := re.match(r'TC-FR-AUTH-25-(\d+)\(IT\)$', k)))
    return f'TC-FR-AUTH-25-{top + 1}(IT)'


def add(tc_id, req, typ, title, pre, steps, exp, ref, scope='Core'):
    """Idempotent: a title that is already in the file is skipped; a new AUTH-25 case gets the next free number."""
    if title in titles:
        return
    tc_id = tc_id or next_id()
    assert tc_id not in by, tc_id
    r = [''] * len(hdr)
    for k, v in (('TC_ID', tc_id), ('Req_ID', req), ('Scope', scope), ('Level', 'IT'), ('Layer', 'BE'), ('Type', typ), ('Title', title),
                 ('Preconditions', pre), ('Steps', steps), ('Expected', exp),
                 ('Spec_Ref', f'{ref} · [추가 {STAMP}, WO-501]'), ('Gate', 'Y'), ('Status', 'Defined')):
        r[IDX[k]] = v
    rows.append(r); by[tc_id] = r; titles.add(title); added.append(tc_id)


TAGS = {
    'VALID': ('VALID', '사유(필수)·형식 위반은 400 VALIDATION_FAILED, 데이터·감사 변화 없음',
              '권한 보유 역할로 로그인', 'reason 을 제거 / 빈 문자열 / 공백 / 숫자 / null 로, 정정 대상 필드에는 형식 위반 값으로 호출',
              '400 VALIDATION_FAILED, field_errors 에 reason(또는 위반 필드) 포함, 데이터·audit_log 변경 없음'),
    'AUDIT': ('AUDIT', '사유 필수이고 audit_log 에 행위자·역할·사유·전후값이 남는다', '권한 보유 역할',
              'reason 없이 / 있이 호출 후 audit_log 조회',
              'reason 없으면 400 이고 audit 0건, 있으면 audit_log(행위자·actor_role·reason·before/after 가 서로 다름) 1건 이상'),
    'STATE': ('STATE', '이미 처리된(취소·종료) 대상은 409 INVALID_STATE_TRANSITION, 이중 처리 0', '대상이 이미 취소·종료됨',
              '같은 동작을 새 Idempotency-Key 로 두 번 더 요청',
              '409 INVALID_STATE_TRANSITION, 행 상태·audit_log 건수 불변'),
    'CLOSED': ('CLOSED', '마감된 월·작형의 기록은 409 CLOSED_PERIOD(재오픈 절차 안내), 데이터·감사 불변', '대상 연월 또는 작형이 마감됨',
               '마감 기간에 속한 기록에 정정·취소 요청', '409 CLOSED_PERIOD + 재오픈 절차 안내(FR-WORK-09), 데이터·audit_log 변경 없음'),
    'PERM': ('PERM', '권한 없는 역할 403, 타 농가 403/404, 무토큰 401, 데이터 불변', '허용 역할은 Permission매핑표 v1.12 시드 기준',
             '거부 역할 전부·타 농가 대표·무토큰으로 호출', '403 PERMISSION_DENIED / 403 또는 404 / 401, 데이터·audit_log 변경 없음'),
    'FW_OWN': ('PERM', '현장작업자는 본인 작성분만 정정·취소할 수 있다 — 타인 기록은 403, 데이터·감사 불변', '타인(대표자)이 작성한 기록, 현장작업자는 해당 작형에 배정됨',
               '현장작업자가 그 기록을 정정·취소', '403 PERMISSION_DENIED, 데이터·audit_log 변경 없음'),
    'PATCH_CANCELLED': ('STATE', '취소된 기록의 정정은 409 INVALID_STATE_TRANSITION, 데이터·감사 불변', '대상 기록이 취소됨',
                        '취소된 기록에 유효한 정정 본문(reason 포함)으로 PATCH', '409 INVALID_STATE_TRANSITION, 데이터·audit_log 변경 없음'),
}
def nxt():
    return None


def scope_of(tpl):
    return 'Extended' if '/' + tpl.split('/')[1] in EXT else 'Core'


for t in targets.TARGETS + targets_extra.EXTRA:
    for tag in t.tags:
        typ, what, pre, steps, exp = TAGS[tag]
        add(nxt(), 'FR-AUTH-25', typ, f'{t.method} {t.tpl} \u2014 [보강:{tag}] {what}', pre if tag != 'PERM' else pre, steps, exp,
            'API명세 Core v1.26 §0 정정·취소 공통 규칙 · ADR-0019·0054·0057·0178 §1 · FR-AUTH-25', scope_of(t.tpl))

for method, tpl, _mk, _body, _tab, _pk in targets_extra.NO_REASON_CORRECTIONS:
    add(nxt(), 'FR-AUTH-25', 'VALID', f'{method} {tpl} \u2014 [보강:NOREASON] 사유 없는 정정은 400 이다(API명세 행에 reason 이 없는 정정)',
        '권한 보유 역할', 'reason 없이 정정 본문만 호출', '400 VALIDATION_FAILED(field_errors 에 reason), 데이터 변경 없음 — FR-AUTH-25 "업무 기록의 모든 정정·취소에 사유 입력 필수"',
        'PRD v1.23 FR-AUTH-25 · API명세 Core v1.26 §0 정정 공통 규칙(요청 본문 reason 필수) — 단 엔드포인트 표 행에는 reason 이 없어 명세 내부 충돌(QA-D-090)')
add(nxt(), 'FR-AUTH-25', 'AUDIT', 'PATCH /work-logs/{id} \u2014 [보강:TRAIL] 작업일지 정정은 work_log_history 에 필드별 전후값·정정자·시각·사유를 남긴다',
    '마감 전 작업일지', 'details·category 를 정정(change_reason 포함) 후 work_log_history 조회',
    '변경한 필드마다 1행: changed_field·before_value·after_value·change_reason·changed_by·changed_at 모두 있음, 사유 없는 정정은 400 이고 이력 0행',
    'ADR-0045 · API명세 Core v1.26 PATCH /work-logs/{id}')
add(nxt(), 'FR-AUTH-25', 'XCUT', 'POST /work-plans/{id}/reassign \u2014 [보강:AUTHORSHIP] 작업계획 재배정은 이미 기록된 작업일지의 작성자를 바꾸지 않는다',
    '작업일지가 있는 계획과 없는 계획', '재배정 요청(작업일지 있는 계획 / 없는 계획)',
    '일지가 있는 계획은 409, 없는 계획만 assignee_id 변경, 어느 경우에도 work_log.created_by·user_id 불변, work_plan_history 1행',
    'ADR-0051 · API명세 Core v1.26 POST /work-plans/{id}/reassign')
add(nxt(), 'FR-AUTH-25', 'AUDIT', 'PATCH /disaster-logs/{id} — [보강:ADR0056] 손실추정액의 첫 입력은 사유 없이 가능하고(전후값은 기록), 이미 있는 금액의 변경은 사유 필수이다',
    '손실추정액이 없는 재해 기록, FARM_OWNER·FARM_MANAGER', '① estimated_loss_amount 만 사유 없이 PATCH ② 같은 필드를 다른 금액으로 사유 없이 PATCH ③ 사유와 함께 PATCH',
    '① 200 + audit_log 1건(before 없음→after 금액, 사유 NULL 허용) ② 400 VALIDATION_FAILED(reason) ③ 200 + audit_log(전후 금액·사유)',
    'ADR-0056 보강(2026-09-29 Task 4-B) · API명세 Extended v1.10 §3 · FR-AUTH-25-03 의 "사유 없으면 400" 의 명세 내 예외', 'Extended')
add('TC-FR-AUTH-05-05(IT)', 'FR-AUTH-05', 'XCUT', '앱의 전체 라우트 인벤토리 — DELETE 는 본인 기기 푸시 구독 해제 1건뿐이고 행을 지우지 않는다',
    PRE, 'app.routes 의 모든 DELETE 라우트 추출, 그 라우트 호출 후 행 확인',
    'DELETE 는 /me/push-subscriptions/{id} 하나, 호출 후 행은 남고 is_active=false, 남의 구독 id 는 404', 'ADR-0019·0086 · API명세 Core §15 · FR-AUTH-05', 'Core')
add('TC-FR-AUTH-05-06(IT)', 'FR-AUTH-05', 'ACCEPT', '업무기록 경로 전체에 DELETE 를 보내면 405 또는 404 이고 행 수가 변하지 않는다',
    PRE, '라우트 인벤토리의 모든 업무기록 경로(목록·단건·취소 경로)에 DELETE 호출, 호출 전후 행 수 비교',
    '모두 405 또는 404(푸시 구독 해제 제외), 대상 테이블 행 수 불변', 'ADR-0019 · FR-AUTH-05', 'Core')
print('added', len(added), added[0] if added else '', added[-1] if added else '', 'total', len(rows) - 1)
if '--dry' in sys.argv:
    sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
