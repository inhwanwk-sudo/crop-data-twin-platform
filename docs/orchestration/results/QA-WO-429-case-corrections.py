# -*- coding: utf-8 -*-
"""WO-429 case corrections (test_cases.csv). Only the rows named here are touched; no gen_test_cases --force; CRLF + BOM kept.
Run with --dry first. The 20 Extended OFFLINE rows (FE) are generated skeletons whose Expected text ("복구 후 전송") describes the work-log
outbox (ADR-0018 / ADR-0085 / ADR-0095), which ADR-0065 decision 2 does NOT extend to growth, pest, disaster, storage/disposal or market-risk input:
those are online only (save disabled with the notice "연결 후 저장하세요", typed input stays on screen, no outbox, no sync route). The new text states
what ADR-0065 says and keeps every check of the old one that still has a meaning (input kept, no duplicate); "recovered -> sent by the app" becomes
"recovered -> the user retries -> exactly one record" (the BE half - POST /work-logs/sync refuses every Extended type and creates no row - is
proven by tests/qa/test_w4_gate.py). NOT a weakening of a requirement: the original wording asks for a feature the accepted decision excludes.
The original text of each row is written to the scratchpad and copied into results/QA-WO-429.md (appendix); the original Spec_Ref is a prefix of the new one."""
import csv, io, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
OUT = 'C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/qa429_originals.md'
raw = open(P, 'rb').read()
rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
hdr = rows[0]
IDX = {h: i for i, h in enumerate(hdr)}
assert all(len(r) == 13 for r in rows)
STAMP = '2026-12-04'
log = []
BASIS = ('ADR-0065 결정 2(생육·병해충·재해·폐기 요청은 온라인 전용: 연결이 없으면 저장 비활성+"연결 후 저장하세요", 입력 내용은 화면에 유지, 오프라인 큐·동기화 경로 없음)·'
         'API명세 Extended §0(오프라인 없음)·tests/qa/test_w4_gate.py(POST /work-logs/sync 가 Extended 유형을 거부하고 행을 만들지 않음); 원문 "복구 후 전송"은 ADR-0018·0085 의 '
         '작업일지 outbox 문구(NFR-WORK-02)로, ADR-0065 가 Extended 입력에 확장하지 않았다. 구현 WO(RESULT-WO-421~427 ⑤)가 같은 해석으로 단언함')
NEW_PRE = '모바일 뷰포트(또는 해당 쓰기 화면), 네트워크 차단·복구(오프라인 큐 없음: 온라인 전용)'
NEW_STEPS = '입력 중 네트워크 차단 → 저장 시도(비활성·안내 확인) → 복구 → 같은 화면에서 다시 저장; 응답 유실(망 오류) 후 다시 시도'
NEW_EXP = ('연결이 없으면 저장이 비활성이고 "연결 후 저장하세요" 안내가 보이며 입력값(사진 포함)은 유실되지 않는다; 오프라인 큐·동기화 요청이 없다; '
           '복구 후 사용자가 다시 저장하면 1건만 등록된다(응답이 유실돼도 중복 없음). 쓰기 화면이 없는 FR 은 해당 FR 의 실제 쓰기 화면에서 같은 성질을 증명한다')
IDS = ['GROW-01-13', 'GROW-02-06', 'GROW-03-06', 'GROW-04-06', 'PEST-01-12', 'PEST-02-07', 'PEST-03-08', 'PEST-04-08', 'DISASTER-01-16', 'DISASTER-02-06',
       'DISASTER-04-08', 'DISASTER-05-08', 'STORE-01-10', 'STORE-02-12', 'STORE-03-06', 'STORE-04-17', 'DATASRC-02-05', 'RISK-01-13', 'RISK-02-10', 'RISK-04-09']
by = {r[0]: r for r in rows[1:]}
for tc in IDS:
    k = [x for x in by if x.startswith(f'TC-FR-{tc}(')]
    assert len(k) == 1, tc
    r = by[k[0]]
    assert r[IDX['Type']] == 'OFFLINE' and r[IDX['Scope']] == 'Extended', tc
    orig = {f: r[IDX[f]] for f in ('Title', 'Preconditions', 'Steps', 'Expected', 'Spec_Ref', 'Status')}
    r[IDX['Preconditions']], r[IDX['Steps']], r[IDX['Expected']] = NEW_PRE, NEW_STEPS, NEW_EXP
    r[IDX['Spec_Ref']] = orig['Spec_Ref'] + f' · [정정 {STAMP}, WO-429; {BASIS}]'
    r[IDX['Status']] = 'Corrected(WO-429; Extended 입력은 온라인 전용(ADR-0065): 저장 차단·안내·입력 보존·재시도 시 1건)'
    log.append((k[0], orig, {f: r[IDX[f]] for f in orig}))

if '--dry' in sys.argv:
    for k, *_ in log:
        print(k)
    print(len(log))
    sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
with open(OUT, 'w', encoding='utf-8') as f:
    for tc, o, n in log:
        f.write('### %s — 정정\n' % tc)
        for k in ('Title', 'Preconditions', 'Steps', 'Expected', 'Spec_Ref', 'Status'):
            f.write('- 변경 전 %s: %s\n' % (k, o[k]))
        f.write('\n')
print(len(log))
