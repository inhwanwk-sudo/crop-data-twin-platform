# -*- coding: utf-8 -*-
"""PD-17 (WO-216): re-target SCREEN skeleton cases of the W2 FE FRs to the real screens of the screen spec Core v1.33.

Basis (every mapping is read from the document, nothing is invented): screen spec Core v1.33 section 1 summary table
column "관련 FR" (docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.33.docx table 9), the FR ids named inside each
screen's own section (tables under the screen heading) and the version log lines v1.13 (SCR-MASTER-01 EQUIPMENT_TYPE and
SCR-WORK-M-01 equipment code, ADR-0076), v1.15 (SCR-WORK-01 carries the correction APIs of FR-EQUIP-07 / FR-LABOR-05),
v1.16 (SCR-WORK-M-01 photo rules, FR-WORK-10) and v1.30 (SCR-WORK-01 PhotoReviewModal, ADR-0150).

Not changed: ROLE rows (their title names no screen), OFFLINE rows of FRs that have a mobile input screen. OFFLINE rows
of FRs whose screens are PC-only or read-only are HELD and reported (the spec does not say what "offline" means there).
The case count does not change; the expectation text is not touched (only Title / Spec_Ref / Status).
"""
import csv, io, re, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
S = ('C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/')
rows = list(csv.reader(io.StringIO(open(P, 'rb').read().decode('utf-8-sig'), newline='')))
hdr = rows[0]
IDX = {h: i for i, h in enumerate(hdr)}

A = {
    # FR-CYCLE (section 1: 01/02/03/04/05/07/08 -> SCR-CYCLE-02, 06 -> SCR-CYCLE-01; 04 also on SCR-FIELD-01)
    'FR-CYCLE-02': ['SCR-CYCLE-02'], 'FR-CYCLE-03': ['SCR-CYCLE-02'], 'FR-CYCLE-04': ['SCR-FIELD-01', 'SCR-CYCLE-02'],
    'FR-CYCLE-06': ['SCR-CYCLE-01'], 'FR-CYCLE-07': ['SCR-CYCLE-02'], 'FR-CYCLE-08': ['SCR-CYCLE-02'],
    # FR-PLAN (01/02/05 -> PLAN-02 (+PLAN-01 list), 03 -> WORK-M-01, 04 -> PLAN-01 + HOME-M-01, 06 -> NOTIF-01 + HOME-M-01 + PLAN-01)
    'FR-PLAN-03': ['SCR-WORK-M-01'], 'FR-PLAN-04': ['SCR-PLAN-01', 'SCR-HOME-M-01'],
    'FR-PLAN-06': ['SCR-NOTIF-01', 'SCR-HOME-M-01', 'SCR-PLAN-01'],
    # FR-WORK
    'FR-WORK-01': ['SCR-WORK-M-01'], 'FR-WORK-02': ['SCR-WORK-M-01'], 'FR-WORK-03': ['SCR-WORK-M-01', 'SCR-WORK-M-02'],
    'FR-WORK-04': ['SCR-WORK-M-02'], 'FR-WORK-05': ['SCR-WORK-01'], 'FR-WORK-06': ['SCR-WORK-01'],
    'FR-WORK-07': ['SCR-WORK-01', 'SCR-WORK-02'], 'FR-WORK-08': ['SCR-WORK-01', 'SCR-WORK-02'],
    'FR-WORK-10': ['SCR-WORK-M-01', 'SCR-WORK-01'],
    # FR-MATERIAL
    'FR-MATERIAL-02': ['SCR-WORK-M-01', 'SCR-MATERIAL-01'], 'FR-MATERIAL-03': ['SCR-COST-01'],
    # FR-LABOR
    'FR-LABOR-01': ['SCR-WORK-M-01'], 'FR-LABOR-02': ['SCR-COST-01'], 'FR-LABOR-03': ['SCR-COST-01', 'SCR-LABOR-01'],
    'FR-LABOR-05': ['SCR-WORK-01'],
    # FR-EQUIP
    'FR-EQUIP-01': ['SCR-WORK-M-01'], 'FR-EQUIP-06': ['SCR-MASTER-01', 'SCR-WORK-M-01'], 'FR-EQUIP-07': ['SCR-WORK-01'],
}
# W2 FRs whose screen the spec does not name (or whose existing screens already match): unchanged, reported
HELD_SCREEN = {'FR-MATERIAL-07', 'FR-LABOR-07', 'FR-EQUIP-05'}
W2_FR = (
    {f'FR-CYCLE-{i:02d}' for i in range(1, 9)} | {f'FR-PLAN-{i:02d}' for i in range(1, 7)}
    | {f'FR-WORK-{i:02d}' for i in (1, 2, 3, 4, 5, 6, 7, 8, 10)}
    | {f'FR-MATERIAL-{i:02d}' for i in (1, 2, 3, 4, 5, 7, 8)} | {f'FR-LABOR-{i:02d}' for i in range(1, 8)}
    | {f'FR-EQUIP-{i:02d}' for i in (1, 2, 5, 6, 7)}
)
# FRs that have a mobile INPUT screen: their OFFLINE skeleton stays
OFFLINE_OK = {'FR-PLAN-03', 'FR-WORK-01', 'FR-WORK-02', 'FR-WORK-03', 'FR-WORK-04', 'FR-WORK-10', 'FR-MATERIAL-01',
              'FR-LABOR-01', 'FR-EQUIP-01'}
log, held, off_held = [], [], []
for r in rows[1:]:
    fr, typ, layer = r[IDX['Req_ID']], r[IDX['Type']], r[IDX['Layer']]
    if layer != 'FE' or fr not in W2_FR:
        continue
    if typ == 'OFFLINE' and fr not in OFFLINE_OK:
        off_held.append((r[0], fr))
        continue
    if typ != 'SCREEN':
        continue
    m = re.fullmatch(r'화면 흐름 — (SCR-[A-Z0-9, -]+)', r[IDX['Title']])
    if not m:
        continue
    cur = [s.strip() for s in m.group(1).split(',')]
    if fr in HELD_SCREEN or fr not in A:
        if fr in HELD_SCREEN:
            held.append((r[0], fr, cur))
        continue
    new = A[fr]
    if cur == new:
        continue
    before = {f: r[IDX[f]] for f in ('Title', 'Spec_Ref', 'Status')}
    r[IDX['Title']] = '화면 흐름 — ' + ', '.join(new)
    reason = ('원문 대상 화면 ' + ', '.join(cur) + ' 중 이 FR 과 관련 없는 화면 제외·누락 화면 보완; 화면설계명세서 Core v1.33 §1 화면 목록 "관련 FR" 열과 각 화면 절의 FR 표기 기준으로 재지정')
    r[IDX['Spec_Ref']] = '화면설계명세서 ' + ', '.join(new) + ' · [재지정 2026-11-20, PD-17/WO-216: ' + reason + ']'
    r[IDX['Status']] = 'Redefined(PD-17; 대상 화면 재지정)'
    log.append((r[0], fr, cur, new, before, {f: r[IDX[f]] for f in before}))

if '--dry' in sys.argv:
    for l in log:
        print(l[0], l[2], '->', l[3])
    print(len(log), 'held screen:', len(held), 'held offline:', len(off_held))
    for h in held:
        print('HELD', h)
    for h in off_held:
        print('HELD-OFFLINE', h)
    sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
with open(S + 'retarget216_log.md', 'w', encoding='utf-8') as f:
    f.write('| TC | FR | 변경 전 대상 화면 | 변경 후 대상 화면 |\n|---|---|---|---|\n')
    for tc, fr, cur, new, b, a in log:
        f.write('| %s | %s | %s | %s |\n' % (tc, fr, ', '.join(cur), ', '.join(new)))
    f.write('\n원문(변경 전 Title / Spec_Ref / Status) 전문:\n\n')
    for tc, fr, cur, new, b, a in log:
        f.write('- %s: Title=`%s` / Spec_Ref=`%s` / Status=`%s`\n' % (tc, b['Title'], b['Spec_Ref'], b['Status']))
    f.write('\n보류(화면 설계서에 해당 FR 의 화면이 없음):\n')
    for tc, fr, cur in held:
        f.write('- %s (%s, 현재 %s)\n' % (tc, fr, ', '.join(cur)))
    f.write('\n보류(OFFLINE 골격: 모바일 입력 화면이 없는 FR):\n')
    for tc, fr in off_held:
        f.write('- %s (%s)\n' % (tc, fr))
print(len(log))
