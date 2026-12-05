# -*- coding: utf-8 -*-
"""WO-501 case corrections (test_cases.csv). Only the rows named here are touched; no gen_test_cases --force; CRLF + BOM kept.
Run with --dry first. The original text of every corrected row goes to the scratchpad file and is copied into
results/QA-WO-501.md (appendix A); each row's Spec_Ref keeps the original and appends the reason.
NOT weakenings: no row is removed, no check is dropped without the written source named in its reason.
Rows: TC-FR-AUTH-25-01 (placeholder typo in the role sentence + body example with immutable keys), -02/-05/-08/-11/-14/-17 (PATCH
VALID: PATCH is a partial update, the 'remove every required field' step cannot apply - the same correction WO-216/316/416
made for the other PATCH rows), -04/-07/-10 (PATCH body examples with immutable keys / invalid enumerations)."""
import csv, io, sys

sys.path.insert(0, 'd:/WKS/crop-data-twin-platform/tests/qa')
sys.path.insert(0, 'd:/WKS/crop-data-twin-platform/backend')
import route_lint as L

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
OUT = 'C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/qa501_originals.md'
rows = list(csv.reader(io.StringIO(open(P, 'rb').read().decode('utf-8-sig'), newline='')))
hdr = rows[0]; IDX = {h: i for i, h in enumerate(hdr)}
by = {r[0]: r for r in rows[1:]}
STAMP = '2026-12-04'
log = []
SEED = L.read_seed()
SHORT = {'FARM_OWNER': 'FO', 'FARM_MANAGER': 'FM', 'FIELD_WORKER': 'FW', 'SALES_MANAGER': 'SM', 'ACCOUNT_MANAGER': 'AM',
         'CONSULTANT': 'CO', 'SYS_ADMIN': 'SA'}


def roles_of(code):
    got = {r for r, c in SEED['role_permission'] | L.SEED_SUPPLEMENT if c == code}
    return [SHORT[r] for r in SHORT if r in got], [SHORT[r] for r in SHORT if r not in got]


def perm_pre(code):
    ok, no = roles_of(code)
    return f"허용 역할 {', '.join(ok)}({code}) / 거부 역할 {', '.join(no)}"


def setf(tc, basis, status, **kw):
    k = [k for k in by if k.startswith(f'TC-FR-AUTH-25-{tc}(')]
    assert len(k) == 1, tc
    r = by[k[0]]
    orig = {f: r[IDX[f]] for f in ('Title', 'Preconditions', 'Steps', 'Expected', 'Spec_Ref', 'Status')}
    assert orig['Status'] == 'Defined', (tc, orig['Status'])  # never re-correct a row that was already corrected
    for f, v in kw.items():
        r[IDX[f]] = v
    r[IDX['Spec_Ref']] = orig['Spec_Ref'] + f' · [Corrected {STAMP}, WO-501; {basis}]'
    r[IDX['Status']] = status
    log.append((k[0], basis, orig, {f: r[IDX[f]] for f in orig}))


PARTIAL = ('PATCH 는 부분 수정이다(생략은 변경 없음, API명세 §0 정정 공통 규칙, WO-216/316/416 선례). 정정 사유 외에 '
           '필수 필드를 하나씩 제거하는 단계는 적용할 수 없다.')
STEP_VALID = ('정상 본문(변경할 필드 1개 + reason)에서 ① reason 을 제거 / 빈 문자열 / 공백만 / 숫자 / null 로 보냄 '
              '② 정정 대상 필드에 형식 위반 값(날짜 형식 아님·숫자 아님·범위 밖 등)과 변경 불가 필드(crop_cycle_id 등)를 포함해 호출')

setf('01', '허용·거부 역할 문장의 자리표시자 오타("권한 권한()")를 Permission매핑표 v1.12 시드 값으로 정정, 본문 예에서 변경 불가 키(crop_cycle_id)와 증빙사진 제외(Expected 가 "crop_cycle_id 제외"라고 쓴 것과 모순)',
     'Corrected(WO-501; 역할 문장 오타·본문 예 정정)',
     Preconditions=perm_pre('DISASTER_CREATE') + ', 필요한 선행 데이터 준비(진행 중 재해)',
     Steps="PATCH /disaster-logs/{id} 를 유효한 값으로 호출 — 본문 예: {end_date: '2027-05-20', reason: '테스트 사유'}")
setf('04', '본문 예에서 변경 불가 키(crop_cycle_id)와 단계 변경(단계별 필수 측정값이 따라와야 함) 제외',
     'Corrected(WO-501; PATCH 본문 예 정정)',
     Steps="PATCH /growth-observations/{id} 를 유효한 값으로 호출 — 본문 예: {plant_height_cm: 80, reason: '테스트 사유'}")
setf('07', '본문 예의 risk_level·decision_action 이 열거값이 아님(LOW|MEDIUM|HIGH, SELL_NOW 등)',
     'Corrected(WO-501; 본문 예를 유효 값으로)',
     Steps="PATCH /market-risks/{id} 를 유효한 값으로 호출 — 본문 예: {note: '수정한 메모', reason: '테스트 사유'} (risk_level·decision_action·market_price 도 열거·범위 안의 값이면 가능)")
setf('10', '본문 예에서 변경 불가 키(crop_cycle_id)와 유효하지 않은 severity_level 제외',
     'Corrected(WO-501; PATCH 본문 예 정정)',
     Steps="PATCH /pest-logs/{id} 를 유효한 값으로 호출 — 본문 예: {action_taken: '수정한 조치', reason: '테스트 사유'}")
for tc, ep in (('02', '/disaster-logs/{id}'), ('05', '/growth-observations/{id}'), ('08', '/market-risks/{id}'),
               ('11', '/pest-logs/{id}'), ('14', '/quality-tests/{id}'), ('17', '/storage-lots/{id}')):
    setf(tc, PARTIAL, 'Corrected(WO-501; PATCH 는 부분 수정: reason 필수·형식 위반 400·변경 불가 키 400, 필드 생략은 변경 없음)',
         Steps=STEP_VALID)

print('corrected', len(log))
if '--dry' in sys.argv:
    sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
with open(OUT, 'w', encoding='utf-8') as fh:
    for tc, basis, o, n in log:
        fh.write(f'### {tc}\n- 사유: {basis}\n- 원문 Steps: {o["Steps"]}\n- 원문 Preconditions: {o["Preconditions"]}\n- 원문 Status: {o["Status"]}\n\n')
