# -*- coding: utf-8 -*-
"""PD-17 (WO-416): re-target SCREEN skeleton cases of the W4 FE FRs to the real screens of the screen specs
(Extended v1.15 for the Extended screens; Core v1.33 for SCR-SALE-01/02, SCR-MASTER-04, SCR-NOTIF-01).

Basis (read from the documents with python-docx, nothing is invented): Extended v1.15 section 1 summary table column
"관련 FR" (GROW-01/03 -> SCR-GROW-M-01, GROW-01 -> SCR-GROW-01, GROW-02 -> SCR-GROW-02, PEST-01/02/03 -> SCR-PEST-M-01,
PEST-01 -> SCR-PEST-01, PEST-02/03 -> SCR-PEST-02, DISASTER-01 -> SCR-DISASTER-M-01 + SCR-DISASTER-01, DISASTER-02 ->
SCR-DISASTER-01, QUAL-01/02/03 -> SCR-QUAL-01, QUAL-04 -> SCR-QUAL-02, STORE-01/03 -> SCR-STORE-01, STORE-02 -> SCR-STORE-02,
STORE-04 -> SCR-STORE-M-01 + SCR-STORE-03, RISK-01/02/04 -> SCR-RISK-01, RISK-04 -> SCR-RISK-M-01) plus the FR ids named inside
each screen's own section (RISK-03 appears in SCR-RISK-01; RISK-04 in SCR-NOTIF-01 of Core; FR-SALE-03 in SCR-SALE-01 and
SCR-SALE-02, not SCR-SALE-03 which names FR-SALE-05; FR-DATASRC-01 in SCR-MASTER-04).

Not changed: ROLE rows (their title names no screen) and SCREEN rows of FRs that no screen section names (GROW-04, PEST-04,
DISASTER-04/05, QUAL-05/06, DATASRC-02) - HELD and listed. OFFLINE skeletons of FRs without a mobile INPUT screen are HELD
and listed (the W4 input modules are online-only, ADR-0065). The case count does not change; only Title / Spec_Ref / Status
of the SCREEN rows. Originals are kept in Spec_Ref; run with --dry first."""
import csv, io, re, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
S = ('C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/')
rows = list(csv.reader(io.StringIO(open(P, 'rb').read().decode('utf-8-sig'), newline='')))
IDX = {h: i for i, h in enumerate(rows[0])}
STAMP = '2026-12-03'

A = {
    'FR-GROW-01': ['SCR-GROW-M-01', 'SCR-GROW-01'], 'FR-GROW-02': ['SCR-GROW-02'], 'FR-GROW-03': ['SCR-GROW-M-01'],
    'FR-PEST-01': ['SCR-PEST-M-01', 'SCR-PEST-01'], 'FR-PEST-02': ['SCR-PEST-M-01', 'SCR-PEST-02'],
    'FR-PEST-03': ['SCR-PEST-M-01', 'SCR-PEST-02'],
    'FR-DISASTER-01': ['SCR-DISASTER-M-01', 'SCR-DISASTER-01'], 'FR-DISASTER-02': ['SCR-DISASTER-01'],
    'FR-QUAL-01': ['SCR-QUAL-01'], 'FR-QUAL-02': ['SCR-QUAL-01'], 'FR-QUAL-03': ['SCR-QUAL-01'], 'FR-QUAL-04': ['SCR-QUAL-02'],
    'FR-STORE-01': ['SCR-STORE-01'], 'FR-STORE-02': ['SCR-STORE-02'], 'FR-STORE-03': ['SCR-STORE-01'],
    'FR-STORE-04': ['SCR-STORE-M-01', 'SCR-STORE-03'],
    'FR-RISK-01': ['SCR-RISK-01'], 'FR-RISK-02': ['SCR-RISK-01'], 'FR-RISK-04': ['SCR-RISK-01', 'SCR-RISK-M-01', 'SCR-NOTIF-01'],
    'FR-SALE-03': ['SCR-SALE-01', 'SCR-SALE-02'], 'FR-SALE-08': ['SCR-SALE-01'],
    'FR-DATASRC-01': ['SCR-MASTER-04'],
}
HELD_SCREEN = {'FR-GROW-04', 'FR-PEST-04', 'FR-DISASTER-04', 'FR-DISASTER-05', 'FR-QUAL-05', 'FR-QUAL-06', 'FR-DATASRC-02'}
# FRs with a mobile INPUT screen: SCR-GROW-M-01, SCR-PEST-M-01, SCR-DISASTER-M-01, SCR-STORE-M-01 (input) - the offline row keeps
# its meaning "unstable network: keep the typed input, retry" (online-only modules, ADR-0065)
OFFLINE_OK = {'FR-GROW-01', 'FR-GROW-03', 'FR-PEST-01', 'FR-PEST-02', 'FR-PEST-03', 'FR-DISASTER-01', 'FR-STORE-04'}
log, held, off_held = [], [], []
for r in rows[1:]:
    fr, typ, layer, scope = r[IDX['Req_ID']], r[IDX['Type']], r[IDX['Layer']], r[IDX['Scope']]
    if layer != 'FE' or scope != 'Extended':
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
    reason = ('원문 대상 화면 ' + ', '.join(cur) + ' 중 이 FR 과 관련 없는 화면 제외; 화면설계명세서 Extended v1.15·Core v1.33 §1 화면 목록 "관련 FR" 열과 각 화면 절의 FR 표기 기준으로 재지정')
    r[IDX['Spec_Ref']] = '화면설계명세서 ' + ', '.join(new) + ' · 원문 Spec_Ref: ' + before['Spec_Ref'] + f' · [재지정 {STAMP}, PD-17/WO-416: {reason}]'
    r[IDX['Status']] = 'Redefined(PD-17; 대상 화면 재지정)'
    log.append((r[0], fr, cur, new, before, {f: r[IDX[f]] for f in before}))

if '--dry' in sys.argv:
    for l in log:
        print(l[0], l[2], '->', l[3])
    print(len(log), 'held screen:', len(held), 'held offline:', len(off_held))
    for h in held:
        print('HELD', h)
    sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
with open(S + 'retarget416_log.md', 'w', encoding='utf-8') as f:
    f.write('| TC | FR | 변경 전 대상 화면 | 변경 후 대상 화면 |\n|---|---|---|---|\n')
    for tc, fr, cur, new, b, a in log:
        f.write('| %s | %s | %s | %s |\n' % (tc, fr, ', '.join(cur), ', '.join(new)))
    f.write('\n원문(변경 전 Title / Spec_Ref / Status):\n\n')
    for tc, fr, cur, new, b, a in log:
        f.write('- %s: Title=`%s` / Spec_Ref=`%s` / Status=`%s`\n' % (tc, b['Title'], b['Spec_Ref'], b['Status']))
    f.write('\n보류(화면 설계서가 해당 FR 을 직접 표기하지 않음):\n')
    for tc, fr, cur in held:
        f.write('- %s (%s, 현재 %s)\n' % (tc, fr, ', '.join(cur)))
    f.write('\n보류(OFFLINE 골격: 모바일 입력 화면이 없는 FR):\n')
    for tc, fr in off_held:
        f.write('- %s (%s)\n' % (tc, fr))
print(len(log))
