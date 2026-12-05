# -*- coding: utf-8 -*-
"""WO-229 case corrections (W2 gate). Only the rows named here are touched (no gen_test_cases --force). CRLF + BOM kept.
Run with --dry first. Writes the originals to QA-WO-229-originals.md (scratchpad) for the appendix of results/QA-WO-229.md.

Rules (ADR-0155 section 2, PD-07/PD-17): a case is changed only when it contradicts the screen spec (Core v1.33), the API spec, an ADR, or a
decision the main session auto-approved (STATE memos 56~68). No expectation is relaxed: each row states what is checked instead and, where a
part cannot be proven in W2, which later work order must prove it with the same TC-ID (FR Done is held until then).
"""
import csv, io, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
OUT = ('C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/'
       'qa229_originals.md')
raw = open(P, 'rb').read()
rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
hdr = rows[0]
IDX = {h: i for i, h in enumerate(hdr)}
assert all(len(r) == 13 for r in rows), 'column shift'
by = {r[0]: r for r in rows[1:]}
STAMP = '2026-11-27'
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
    r[IDX['Spec_Ref']] = orig['Spec_Ref'] + f' · [{kind} {STAMP}, WO-229; {basis}]'
    r[IDX['Status']] = status
    log.append((k, kind, basis, orig, {f: r[IDX[f]] for f in orig}))


# ======================================================== PD-17 held SCREEN rows: the screen spec does not name them, the WO built and tested them here
GAP = ('화면설계명세서 Core v1.33 §1 "관련 FR" 열에 이 FR 이 없다(설계 공백, 설계 담당 후속) — 구현·증명 화면은 아래로 확정')
setf('MATERIAL-07-06', '자재 투입 정정(FR-MATERIAL-07)은 WO-225 가 SCR-MATERIAL-01 의 "투입 이력" 탭에서 구현·증명(RESULT-WO-225 §5 A-4); ' + GAP, '재지정',
     'Redefined(WO-229; PD-17 보류 해소: 대상 화면 SCR-MATERIAL-01 투입 이력 탭 확정, 기대 결과 불변)',
     Title='화면 흐름 — SCR-MATERIAL-01(투입 이력 탭의 자재 사용 정정)')
setf('LABOR-07-03', '일당(DAY)·도급(JOB) 구분·하루 환산 시간 설정은 WO-226 이 SCR-LABOR-01 에서 구현·증명(RESULT-WO-226); ' + GAP, '재지정',
     'Redefined(WO-229; PD-17 보류 해소: 대상 화면 SCR-LABOR-01 확정, 기대 결과 불변)',
     Title='화면 흐름 — SCR-LABOR-01(단가 기준 일당/도급·하루 환산 시간)')
setf('EQUIP-05-04', '장비 대분류·상세코드별 조회는 WO-228 이 SCR-EQUIP-01 에서 구현·증명(RESULT-WO-228 §5-3); ' + GAP, '재지정',
     'Redefined(WO-229; PD-17 보류 해소: 대상 화면 SCR-EQUIP-01 확정, 기대 결과 불변)',
     Title='화면 흐름 — SCR-EQUIP-01(대분류·상세코드별 장비 사용 조회)')

# ======================================================== PD-17 held OFFLINE rows. Spec: PC screens say "오프라인: PC 미지원/전용" (Core v1.33 section 10 of
# SCR-PLAN-01, SCR-WORK-01, SCR-WORK-02, SCR-EQUIP-01); ADR-0018/0085 queue only NEW work-log entries (sync). So "저장 → 복구 후 전송" cannot be the
# check on a PC correction/cancel/history screen; what the spec does promise is: nothing the user typed is lost, the dropout is announced, and after
# the network is back the action is applied exactly once.
BASIS_OFF = ('화면설계명세서 Core v1.33 SCR-WORK-01·SCR-WORK-02·SCR-PLAN-01 §10 "오프라인: PC 미지원(전용)", ADR-0018/0085(오프라인 큐는 신규 작업일지 입력만), '
             'RESULT-WO-224 §5 A-1·RESULT-WO-222 §5-2')
setf('WORK-06-15', BASIS_OFF, '재정의',
     'Redefined(WO-229; PD-17 OFFLINE 보류 해소: PC 정정은 오프라인 큐 없음 — 단절 시 입력 보존·안내·복구 후 1회 반영으로 검증)',
     Title='PC 화면 — 정정 저장 중 네트워크 단절 시 입력 보존·안내·복구 후 한 번만 반영 (SCR-WORK-01; 오프라인 큐는 두지 않음)',
     Steps='SCR-WORK-01 정정 폼에 값과 사유를 입력 → 네트워크 차단 후 저장 → 복구 → 다시 저장',
     Expected='단절 중 입력(정정 값·사유) 유실 없음, 연결 끊김 안내 표시, 임시저장 큐를 만들지 않음(서버 전송 0건). 복구 후 저장하면 PATCH 1건·정정 이력 1건(중복 없음)')
setf('WORK-07-12', BASIS_OFF, '재정의',
     'Redefined(WO-229; PD-17 OFFLINE 보류 해소: PC 취소는 오프라인 큐 없음 — 단절 시 사유 보존·복구 후 1회 취소로 검증)',
     Title='PC 화면 — 기록 취소 중 네트워크 단절 시 사유 보존·안내·복구 후 한 번만 취소 (SCR-WORK-01; 오프라인 큐는 두지 않음)',
     Steps='SCR-WORK-01 에서 일지 취소 사유 입력 → 네트워크 차단 후 확정 → 복구 → 다시 확정',
     Expected='단절 중 입력한 사유 유실 없음, 연결 끊김 안내, 서버 전송 0건. 복구 후 확정하면 취소 1건(연쇄 포함 1회, 중복 취소 없음)')
setf('WORK-08-05', BASIS_OFF, '재정의',
     'Redefined(WO-229; PD-17 OFFLINE 보류 해소: 이력 화면은 조회 전용 — 단절 시 빈 목록과 구별되는 안내·다시 시도·복구 후 표시로 검증)',
     Title='PC 화면 — 정정 이력 조회 중 네트워크 단절 시 안내·다시 시도·복구 후 표시 (SCR-WORK-02; 조회 전용, 오프라인 큐 없음)',
     Steps='SCR-WORK-02 이력 조회 중 네트워크 차단 → 다시 시도 → 복구 → 다시 시도',
     Expected='단절을 "이력 없음"으로 오해하지 않도록 오류 안내와 [다시 시도]를 표시(빈 목록 아님), 복구 후 이력(전·후 값·사유·처리자·시각) 표시, 입력 데이터 없음')
setf('PLAN-04-06', BASIS_OFF + ', SCR-HOME-M-01 §10 "네트워크 단절: 마지막으로 받은 계획 표시"', '재정의',
     'Redefined(WO-229; PD-17 OFFLINE 보류 해소: FR-PLAN-04 는 조회 기능 — 단절 시 마지막 계획·KPI 유지·갱신 실패 안내·복구 후 재조회로 검증)',
     Title='모바일 홈·PC 계획 — 네트워크 단절 시 마지막으로 받은 계획·KPI 유지, 복구 후 재조회 (SCR-HOME-M-01; SCR-PLAN-01 은 PC 미지원 안내)',
     Steps='SCR-HOME-M-01 에서 계획·KPI 를 받은 뒤 네트워크 차단 → 새로고침 시도 → 복구 → 다시 시도',
     Expected='단절 중에도 마지막으로 받은 계획·KPI 가 지워지지 않고 갱신 실패 안내가 보임(입력 데이터 없음, 서버 쓰기 0건). 복구 후 재시도하면 최신 값으로 갱신, 중복 표시 없음')
setf('WORK-05-05', '계획 연결 작업일지는 모바일 SCR-WORK-M-01 에서 입력(RESULT-WO-223 §4), FR-WORK-05 의 SCR-WORK-01 은 PC 미지원 조회; ' + GAP, '재지정',
     'Redefined(WO-229; PD-17 OFFLINE 보류 해소: 대상 화면 SCR-WORK-M-01 + SCR-HOME-M-01(받아 둔 계획으로 오프라인 입력), 기대 결과 불변)',
     Title='모바일 — 받아 둔 계획으로 오프라인 입력 시 입력 보존·복구 후 전송·계획 완료·중복 없음 (SCR-WORK-M-01, SCR-HOME-M-01)')

# ======================================================== FR-PLAN-06: SCR-NOTIF-M-02 is the push-settings screen of the FR (STATE memo 65·66; RESULT-WO-227 §5-1)
BASIS_N = 'STATE 후속 메모 65(PD-10 보류 해제: SCR-NOTIF-M-02 를 FR-PLAN-06 의 푸시 구독 UI 로 연결)·66, RESULT-WO-227 §5-1, 화면설계명세서 SCR-NOTIF-M-02(푸시 알림 설정)'
setf('PLAN-06-06', BASIS_N, '재지정', 'Redefined(WO-229; 대상 화면에 SCR-NOTIF-M-02 추가, 기대 결과 불변)',
     Title='화면 흐름 — SCR-NOTIF-01, SCR-HOME-M-01, SCR-PLAN-01, SCR-NOTIF-M-02')
setf('PLAN-06-07', BASIS_N, '재지정', 'Redefined(WO-229; 대상 화면에 SCR-NOTIF-M-02 추가, 기대 결과 불변 — 로그인한 모든 역할이 본인 기기만 설정)',
     Title='화면 권한 — SCR-NOTIF-01, SCR-NOTIF-M-02: 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성')
setf('PLAN-06-08', BASIS_N + ', 명세 SCR-NOTIF-M-02 §10 "오프라인: 토글 변경 저장 대기", SCR-NOTIF-01 "오프라인: 마지막으로 받은 목록 표시"', '재지정',
     'Redefined(WO-229; 대상 화면 SCR-NOTIF-01·SCR-NOTIF-M-02 명시, 기대 결과 불변)',
     Title='모바일 — SCR-NOTIF-01·SCR-NOTIF-M-02 네트워크 불안정 시 입력(읽음·토글) 보존·재시도')

# ======================================================== cost-screen halves that wait for W3 (SCR-COST-01 = WO-321): same TC-ID must be proven there
W3 = ('SCR-COST-01 화면은 W3 WO-321 소관(MASTER_PLAN §W3). W2 는 소유 화면(SCR-%s)에서 같은 TC-ID 로 증명했고, WO-321 이 같은 TC-ID 로 SCR-COST-01 쪽을 '
      '증명하기 전에는 FR-%s 의 Done 을 보류한다')
for tc, scr, fr in (('MATERIAL-03-04', 'MATERIAL-01', 'MATERIAL-03'), ('LABOR-02-04', 'LABOR-01', 'LABOR-02'), ('LABOR-03-04', 'LABOR-01', 'LABOR-03')):
    setf(tc, 'RESULT-WO-225 §5 A-3 / RESULT-WO-226 §5 A: ' + W3 % (scr, fr), '재정의',
         f'Redefined(WO-229; W2 몫 SCR-{scr} 증명, SCR-COST-01 몫은 W3 WO-321 이 같은 TC-ID 로 증명해야 FR-{fr} Done)',
         Steps=orig_of(tc, 'Steps') + f' ① [W2] SCR-{scr} 의 요약·기준 안내 ② [W3, WO-321] SCR-COST-01 의 같은 표시')
setf('EQUIP-02-04', 'RESULT-WO-228 §4: SCR-COST-01/02 가 없어 "비용 추가" 는 비활성+사유로만 증명; ' + W3 % ('EQUIP-01', 'EQUIP-02'), '재정의',
     'Redefined(WO-229; W2 몫 SCR-EQUIP-01 증명, SCR-COST-01 몫은 W3 WO-321 이 같은 TC-ID 로 증명해야 FR-EQUIP-02 Done)',
     Steps=orig_of('EQUIP-02-04', 'Steps') + ' ① [W2] SCR-EQUIP-01 의 현황·계산 기준·비용 추가 비활성+사유 ② [W3, WO-321] SCR-COST-01/02 의 비용 추가·수정')

# ======================================================== FR-WORK-06-11 wording: QA-D-044 was fixed by WO-209b (ADR-0176 item 4)
setf('WORK-06-11', 'QA-D-044 해소(WO-209b, ADR-0176 결정 4: 사유 선택, 사유 없으면 자동 문구, 빈 문자열은 400) — 구현과 케이스가 일치하므로 "backend 수정 요청" 문구를 삭제',
     '정정', 'Corrected(WO-229; reason 은 선택 — 구현이 ADR-0148·ADR-0176 과 일치, QA-D-044 Closed)')

if '--dry' in sys.argv:
    for k, kind, basis, o, n in log:
        print(k, kind, '|', n['Status'][:80])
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
