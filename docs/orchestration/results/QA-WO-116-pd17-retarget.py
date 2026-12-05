# -*- coding: utf-8 -*-
"""PD-17: re-target SCREEN skeleton cases of W1 FE FRs to the real screens of the screen spec Core v1.33."""
import csv, io, re, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
S = 'C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/'
rows = list(csv.reader(io.StringIO(open(P, 'rb').read().decode('utf-8-sig'), newline='')))
hdr = rows[0]
IDX = {h: i for i, h in enumerate(hdr)}

# FR -> screens. Basis = screen spec Core v1.33 section 1 summary table column "관련 FR" (+ the screen's own action text
# for FR-AUTH-24 = withdraw action of SCR-ACCOUNT-03, CONSENT = consent section of SCR-ACCOUNT-01 per ADR-0154/matrix).
A = {}
for fr in ('06', '07', '08', '09', '10', '14', '15', '17', '23'):
    A['FR-AUTH-' + fr] = ['SCR-ACCOUNT-01']
A.update({
    'FR-AUTH-01': ['SCR-AUTHROLE-01'], 'FR-AUTH-18': ['SCR-AUTHROLE-01'],
    'FR-AUTH-11': ['SCR-ACCOUNT-03', 'SCR-ACCOUNT-04'], 'FR-AUTH-24': ['SCR-ACCOUNT-03'],
    'FR-AUTH-26': ['SCR-ACCOUNT-05'], 'FR-AUTH-27': ['SCR-ACCOUNT-05', 'SCR-MASTER-05'],
    'FR-AUTH-29': ['SCR-ACCOUNT-06'],
    'FR-AUTH-20': ['SCR-CLOSE-01'], 'FR-AUTH-21': ['SCR-CLOSE-01'], 'FR-AUTH-22': ['SCR-CLOSE-02'],
    'FR-AUTH-25': ['SCR-FIELD-01', 'SCR-FIELD-02', 'SCR-PLAN-01', 'SCR-PLAN-02', 'SCR-WORK-01', 'SCR-COST-01', 'SCR-HARV-01', 'SCR-SALE-02'],
    'FR-MASTER-01': ['SCR-MASTER-01', 'SCR-MASTER-03'], 'FR-MASTER-02': ['SCR-MASTER-02'],
    'FR-MASTER-03': ['SCR-MASTER-04'], 'FR-MASTER-04': ['SCR-MASTER-01'], 'FR-MASTER-05': ['SCR-MASTER-01'],
    'FR-MASTER-06': ['SCR-MASTER-01'], 'FR-MASTER-07': ['SCR-MASTER-01'], 'FR-MASTER-08': ['SCR-MASTER-01'],
    'FR-MASTER-09': ['SCR-MASTER-02'], 'FR-MASTER-10': ['SCR-MASTER-01'],
    'FR-FIELD-01': ['SCR-FIELD-01'], 'FR-FIELD-02': ['SCR-FIELD-01'], 'FR-FIELD-03': ['SCR-FIELD-01'],
    'FR-FIELD-04': ['SCR-FIELD-02'], 'FR-FIELD-05': ['SCR-FIELD-01'],
    'FR-CONSENT-01': ['SCR-ACCOUNT-01'], 'FR-CONSENT-02': ['SCR-ACCOUNT-01'],
    'FR-CONSENT-03': ['SCR-ACCOUNT-01'], 'FR-CONSENT-04': ['SCR-ACCOUNT-01'],
})
# W1 FE FRs whose screen the spec does not name -> held (reported, unchanged)
HELD_W1 = {'FR-AUTH-02', 'FR-AUTH-13', 'FR-AUTH-16', 'FR-AUTH-28'}
log, held = [], []
for r in rows[1:]:
    fr, typ, layer = r[IDX['Req_ID']], r[IDX['Type']], r[IDX['Layer']]
    if layer != 'FE' or typ != 'SCREEN':
        continue
    m = re.fullmatch(r'화면 흐름 — (SCR-[A-Z0-9, -]+)', r[IDX['Title']])
    if not m:
        continue
    cur = [s.strip() for s in m.group(1).split(',')]
    if fr in HELD_W1:
        held.append((r[0], cur))
        continue
    if fr not in A:
        if fr.split('-')[1] in ('AUTH',):
            held.append((r[0], cur))
        continue
    new = A[fr]
    if cur == new:
        continue
    before = {f: r[IDX[f]] for f in ('Title', 'Spec_Ref', 'Status')}
    r[IDX['Title']] = '화면 흐름 — ' + ', '.join(new)
    reason = ('원문 대상 화면 ' + ', '.join(cur) + (' 중 SCR-ACCOUNT-02는 폐지·흡수(ADR-0117)' if 'SCR-ACCOUNT-02' in cur else '')
              + '; 화면설계명세서 Core v1.33 §1 화면 목록 "관련 FR" 기준으로 재지정')
    r[IDX['Spec_Ref']] = '화면설계명세서 ' + ', '.join(new) + ' · [재지정 2026-11-19, PD-17: ' + reason + ']'
    r[IDX['Status']] = 'Redefined(PD-17; 대상 화면 재지정)'
    log.append((r[0], fr, cur, new, before, {f: r[IDX[f]] for f in before}))

if '--dry' in sys.argv:
    for l in log:
        print(l[0], l[2], '->', l[3])
    print(len(log), 'held:', len(held))
    for h in held:
        print('HELD', h)
    sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
with open(S + 'retarget_log.md', 'w', encoding='utf-8') as f:
    f.write('| TC | FR | 변경 전 대상 화면 | 변경 후 대상 화면 |\n|---|---|---|---|\n')
    for tc, fr, cur, new, b, a in log:
        f.write('| %s | %s | %s | %s |\n' % (tc, fr, ', '.join(cur), ', '.join(new)))
    f.write('\n원문(변경 전 Title / Spec_Ref / Status) 전문:\n\n')
    for tc, fr, cur, new, b, a in log:
        f.write('- %s: Title=`%s` / Spec_Ref=`%s` / Status=`%s`\n' % (tc, b['Title'], b['Spec_Ref'], b['Status']))
    f.write('\n보류(화면 설계서에 해당 FR의 화면이 없거나 후속 웨이브 FR):\n')
    for tc, cur in held:
        f.write('- %s (현재 %s)\n' % (tc, ', '.join(cur)))
print(len(log), 'held', len(held))
