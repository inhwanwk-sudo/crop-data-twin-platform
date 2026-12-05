# -*- coding: utf-8 -*-
"""WO-416 Extended 29 FR backend audit (read-only; adapted from QA-WO-329-audit.py). Combines matrix.csv (state columns as recomputed by trace_check), test_cases.csv and the JUnit reports exactly
the way scripts/trace_check.py does (worst result wins), and prints per FR: layer statuses, case pass counts and the reason the FR is not Done.
Stale self-reports named in STALE are left out (they predate a fix and are superseded by a later run of the same tests; see QA-WO-329 section 6).
Usage: python QA-WO-329-audit.py [--json out.json]"""
import csv, glob, json, os, sys
import xml.etree.ElementTree as ET

ROOT = 'd:/WKS/crop-data-twin-platform'
sys.path.insert(0, ROOT + '/scripts')
import trace_check as t  # noqa: E402

STALE = set()  # no stale self-report named for W4


def junit():
    res, src = {}, {}
    rank = {'pass': 0, 'skip': 1, 'fail': 2}
    for path in glob.glob(t.JUNIT_GLOB, recursive=True):
        low = path.replace('\\', '/').lower()
        base = os.path.basename(low)
        if '/archive' in low or 'first' in base or 'before-impl' in base or '/node_modules/' in low or base in {s.lower() for s in STALE}:
            continue
        try:
            tree = ET.parse(path)
        except ET.ParseError:
            continue
        for tc in tree.iter('testcase'):
            name = tc.get('name', '') + ' ' + ' '.join(m.get('value', '') for m in tc.findall('properties/property'))
            m = t.TC_ID_RE.search(name)
            if not m:
                continue
            tid = f'{m.group(1)}-{m.group(2)}'
            st = 'fail' if (tc.find('failure') is not None or tc.find('error') is not None) else ('skip' if tc.find('skipped') is not None else 'pass')
            if tid not in res or rank[st] > rank[res[tid]]:
                res[tid] = st
                src[tid] = base
    return res, src


def main():
    res, src = junit()
    cat = {}
    for c in csv.DictReader(open(ROOT + '/docs/traceability/test_cases.csv', encoding='utf-8-sig', newline='')):
        m = t.TC_ID_RE.fullmatch(c['TC_ID'].strip())
        if m:
            cat.setdefault(c['Req_ID'], []).append((f'{m.group(1)}-{m.group(2)}', c['Layer'], c['Type']))
    out = []
    for r in csv.DictReader(open(ROOT + '/docs/traceability/matrix.csv', encoding='utf-8-sig', newline='')):
        if r['MVP_Scope'] != 'Extended':
            continue
        cases = [c for c in cat.get(r['FR_ID'], []) if c[1] in ('BE', 'DB')]  # backend layer only (FE is WO-421~427)
        n_pass = sum(1 for c in cases if res.get(c[0]) == 'pass')
        bad = [(c[0], res.get(c[0], 'missing')) for c in cases if res.get(c[0]) != 'pass']
        reason = []
        if r['BE_Status'] not in ('Done', 'N/A'):
            reason.append('BE ' + r['BE_Status'])
        if r['FE_Status'] not in ('Done', 'N/A'):
            reason.append('FE ' + r['FE_Status'] + ' (not in scope of WO-416)')
        if r['DB_Status'] not in ('Done', 'N/A'):
            reason.append('DB ' + r['DB_Status'])
        if bad:
            reason.append(f'cases {n_pass}/{len(cases)} pass; not pass: ' + ', '.join(f'{a}={b}' for a, b in bad[:6]) + (' ...' if len(bad) > 6 else ''))
        if not reason and not (r['Evidence'] or '').strip():
            reason.append('all green, commit Evidence pending')
        out.append({'fr': r['FR_ID'], 'be': r['BE_Status'], 'fe': r['FE_Status'], 'db': r['DB_Status'], 'test': r['Test_Status'], 'overall': r['Overall'],
                    'cases': len(cases), 'pass': n_pass, 'reason': '; '.join(reason), 'evidence': (r['Evidence'] or '')[:60]})
    if '--json' in sys.argv:
        json.dump(out, open(sys.argv[sys.argv.index('--json') + 1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for o in out:
        print(f"{o['fr']:14} BE={o['be']:11} FE={o['fe']:11} DB={o['db']:7} T={o['test']:11} cases {o['pass']}/{o['cases']} overall={o['overall']:11} {o['reason'][:150]}")
    print(len(out), 'Extended FRs;', sum(1 for o in out if o['overall'] == 'Done'), 'Done;', sum(1 for o in out if not o['reason']), 'with no open reason')


main()
