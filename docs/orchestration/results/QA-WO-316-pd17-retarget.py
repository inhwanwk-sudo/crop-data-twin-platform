# -*- coding: utf-8 -*-
"""PD-17 (WO-316): re-target SCREEN skeleton cases of the W3 FE FRs to the real screens of the screen spec Core v1.33.

Basis (read from the document, nothing is invented): screen spec Core v1.33 section 1 summary table column "관련 FR"
(docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.33.docx table 9) plus the FR ids named inside each screen's own section
(extracted with python-docx: FR-COST-01/08/09 -> SCR-COST-01, FR-COST-03 -> SCR-COST-02, FR-COST-04 also shown on
SCR-PROFIT-01 (subsidy breakdown), FR-HARV-01 -> SCR-HARV-01 + SCR-HARV-M-01, FR-HARV-02/05 -> SCR-HARV-01, FR-HARV-04 ->
SCR-HARV-M-01, FR-SALE-01/06/08 -> SCR-SALE-01, FR-SALE-04/07 -> SCR-SALE-02, FR-SALE-05 -> SCR-SALE-03, FR-SETTLE-01/04 ->
SCR-SETTLE-01, FR-SETTLE-02/03/06 -> SCR-SETTLE-02, FR-PROFIT-03/05 -> SCR-HOME-PC-01, FR-PROFIT-01/02/04/06/07/08 ->
SCR-PROFIT-01).

Not changed: ROLE rows (their title names no screen); FRs the spec does not name on any screen are HELD and reported
(FR-COST-02, FR-SETTLE-05, FR-PROFIT-09, FR-AUTH-19 screen row, FR-EQUIP-03 which already has a valid pair);
OFFLINE rows of FRs without a mobile INPUT screen are HELD (FR-HARV-02, FR-HARV-05: PC list/correction screens; harvest is
online only, API spec 0.5.5). The case count does not change; only Title / Spec_Ref / Status of the SCREEN rows.
"""
import csv, io, re, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
S = ('C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/')
rows = list(csv.reader(io.StringIO(open(P, 'rb').read().decode('utf-8-sig'), newline='')))
hdr = rows[0]
IDX = {h: i for i, h in enumerate(hdr)}

A = {
    'FR-COST-01': ['SCR-COST-01'], 'FR-COST-03': ['SCR-COST-02'], 'FR-COST-04': ['SCR-COST-02', 'SCR-PROFIT-01'],
    'FR-COST-05': ['SCR-COST-02'], 'FR-COST-06': ['SCR-COST-02'], 'FR-COST-07': ['SCR-COST-02'], 'FR-COST-08': ['SCR-COST-01'],
    'FR-HARV-01': ['SCR-HARV-M-01', 'SCR-HARV-01'], 'FR-HARV-02': ['SCR-HARV-01'], 'FR-HARV-03': ['SCR-HARV-M-01'],
    'FR-HARV-04': ['SCR-HARV-M-01'], 'FR-HARV-05': ['SCR-HARV-01'],
    'FR-SALE-01': ['SCR-SALE-01'], 'FR-SALE-02': ['SCR-SALE-01'], 'FR-SALE-04': ['SCR-SALE-02'], 'FR-SALE-05': ['SCR-SALE-03'],
    'FR-SALE-06': ['SCR-SALE-01'], 'FR-SALE-07': ['SCR-SALE-02'], 'FR-SALE-08': ['SCR-SALE-01'],
    'FR-SETTLE-01': ['SCR-SETTLE-01'], 'FR-SETTLE-02': ['SCR-SETTLE-02'], 'FR-SETTLE-03': ['SCR-SETTLE-02'],
    'FR-SETTLE-04': ['SCR-SETTLE-01'], 'FR-SETTLE-06': ['SCR-SETTLE-02'],
    'FR-PROFIT-03': ['SCR-HOME-PC-01'], 'FR-PROFIT-05': ['SCR-HOME-PC-01'],
}
HELD_SCREEN = {'FR-COST-02', 'FR-COST-09', 'FR-SETTLE-05', 'FR-PROFIT-09', 'FR-AUTH-19', 'FR-EQUIP-03', 'FR-SALE-03'}
W3_FR = (
    {f'FR-COST-{i:02d}' for i in range(1, 10)} | {f'FR-HARV-{i:02d}' for i in range(1, 6)}
    | {f'FR-SALE-{i:02d}' for i in range(1, 9)} | {f'FR-SETTLE-{i:02d}' for i in range(1, 7)}
    | {f'FR-PROFIT-{i:02d}' for i in range(1, 10)} | {'FR-AUTH-19'}
)
OFFLINE_OK = {'FR-HARV-01', 'FR-HARV-03', 'FR-HARV-04'}  # FRs with a mobile INPUT screen (SCR-HARV-M-01)
log, held, off_held = [], [], []
for r in rows[1:]:
    fr, typ, layer = r[IDX['Req_ID']], r[IDX['Type']], r[IDX['Layer']]
    if layer != 'FE' or fr not in W3_FR:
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
        held.append((r[0], fr, cur))
        continue
    new = A[fr]
    if cur == new or set(cur) == set(new):
        continue
    before = {f: r[IDX[f]] for f in ('Title', 'Spec_Ref', 'Status')}
    r[IDX['Title']] = '화면 흐름 — ' + ', '.join(new)
    reason = ('원문 대상 화면 ' + ', '.join(cur) + ' 중 이 FR 과 관련 없는 화면 제외·누락 화면 보완; 화면설계명세서 Core v1.33 §1 화면 목록 "관련 FR" 열과 각 화면 절의 FR 표기 기준으로 재지정')
    r[IDX['Spec_Ref']] = '화면설계명세서 ' + ', '.join(new) + ' · [재지정 2026-11-29, PD-17/WO-316: ' + reason + ']'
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
with open(S + 'retarget316_log.md', 'w', encoding='utf-8') as f:
    f.write('| TC | FR | 변경 전 대상 화면 | 변경 후 대상 화면 |\n|---|---|---|---|\n')
    for tc, fr, cur, new, b, a in log:
        f.write('| %s | %s | %s | %s |\n' % (tc, fr, ', '.join(cur), ', '.join(new)))
    f.write('\n원문(변경 전 Title / Spec_Ref / Status) 전문:\n\n')
    for tc, fr, cur, new, b, a in log:
        f.write('- %s: Title=`%s` / Spec_Ref=`%s` / Status=`%s`\n' % (tc, b['Title'], b['Spec_Ref'], b['Status']))
    f.write('\n보류(화면 설계서에 해당 FR 의 화면이 없거나 이미 유효):\n')
    for tc, fr, cur in held:
        f.write('- %s (%s, 현재 %s)\n' % (tc, fr, ', '.join(cur)))
    f.write('\n보류(OFFLINE 골격: 모바일 입력 화면이 없는 FR):\n')
    for tc, fr in off_held:
        f.write('- %s (%s)\n' % (tc, fr))
print(len(log))
