# -*- coding: utf-8 -*-
"""WO-506 final audit of the 157 MVP FRs (Core 128 + Extended 29) - read-only (writes only the two result files).

Combines matrix.csv (state columns), test_cases.csv (every layer: BE, DB, FE) and the latest JUnit reports exactly like
scripts/trace_check.py does (worst result wins: fail > skip > pass; archived / first-run / before-impl files are history),
and additionally checks, per FR:
  * the production code carries ``@trace FR-xxx`` (backend/app for BE, frontend/src for FE; cross-cutting FRs included, QA-D-077),
  * every defined TC-ID shows up by name in a JUnit report (no 'missing'),
  * skips / strict xfails and the reason text carried in the JUnit (a skip without a reason is reported, never counted as pass),
  * Evidence (commit) present or not.
Done = every layer Done/N/A + every case passes + @trace + Evidence.  Done candidate = same without Evidence (commit pending).

Usage:  python QA-WO-506-audit.py [--csv results/w5_final_audit.csv] [--json results/w5_done_candidates.json] [--quiet]
"""
import csv
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = 'd:/WKS/crop-data-twin-platform'
sys.path.insert(0, ROOT + '/scripts')
import trace_check as t  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    pass

OUT_CSV = ROOT + '/docs/orchestration/results/w5_final_audit.csv'
OUT_JSON = ROOT + '/docs/orchestration/results/w5_done_candidates.json'
for i, a in enumerate(sys.argv):
    if a == '--csv':
        OUT_CSV = sys.argv[i + 1]
    if a == '--json':
        OUT_JSON = sys.argv[i + 1]

RANK = {'pass': 0, 'skip': 1, 'fail': 2}


def junit():
    res, src, reason = {}, {}, {}
    files = 0
    for path in glob.glob(t.JUNIT_GLOB, recursive=True):
        low = path.replace('\\', '/').lower()
        base = os.path.basename(low)
        if '/archive' in low or 'first' in base or 'before-impl' in base or '/node_modules/' in low:
            continue
        try:
            tree = ET.parse(path)
        except ET.ParseError:
            continue
        files += 1
        for tc in tree.iter('testcase'):
            name = tc.get('name', '') + ' ' + ' '.join(m.get('value', '') for m in tc.findall('properties/property'))
            m = t.TC_ID_RE.search(name)
            if not m:
                continue
            tid = f'{m.group(1)}-{m.group(2)}'
            if tc.find('failure') is not None or tc.find('error') is not None:
                st = 'fail'
            elif tc.find('skipped') is not None:
                st = 'skip'
            else:
                st = 'pass'
            if tid not in res or RANK[st] > RANK[res[tid]]:
                res[tid] = st
                src[tid] = base
                if st == 'skip':
                    sk = tc.find('skipped')
                    reason[tid] = ((sk.get('message') or '') + ' ' + (sk.text or '')).strip()[:200]
                else:
                    reason.pop(tid, None)
    return res, src, reason, files


def prod_trace(base):
    """FRs with @trace in production code only (no tests)."""
    found = {}
    for dirpath, _d, fnames in os.walk(base):
        if 'node_modules' in dirpath or '__pycache__' in dirpath:
            continue
        for fn in fnames:
            if not fn.endswith(('.py', '.vue', '.ts', '.tsx', '.js')):
                continue
            p = os.path.join(dirpath, fn)
            try:
                text = open(p, encoding='utf-8', errors='ignore').read()
            except OSError:
                continue
            for m in t.TRACE_RE.finditer(text):
                for fr in t.FR_RE.findall(m.group(1)):
                    found.setdefault(fr, set()).add(os.path.relpath(p, ROOT).replace('\\', '/'))
    return found


def main():
    res, src, reason, nfiles = junit()
    be_tags = prod_trace(ROOT + '/backend/app')
    fe_tags = prod_trace(ROOT + '/frontend/src')
    cat = {}
    for c in csv.DictReader(open(ROOT + '/docs/traceability/test_cases.csv', encoding='utf-8-sig', newline='')):
        m = t.TC_ID_RE.fullmatch(c['TC_ID'].strip())
        if m:
            cat.setdefault(c['Req_ID'], []).append((f'{m.group(1)}-{m.group(2)}', c['Layer'], c['Type'], c['Status']))
    rows = []
    for r in csv.DictReader(open(ROOT + '/docs/traceability/matrix.csv', encoding='utf-8-sig', newline='')):
        if r['MVP_Scope'] not in ('Core', 'Extended'):
            continue
        fr = r['FR_ID']
        cases = cat.get(fr, [])
        by = {'BE': [0, 0], 'FE': [0, 0], 'DB': [0, 0]}
        bad, skips, nores = [], [], []
        for tid, layer, typ, _stt in cases:
            by.setdefault(layer, [0, 0])
            by[layer][1] += 1
            s = res.get(tid)
            if s == 'pass':
                by[layer][0] += 1
            else:
                bad.append(f'{tid}={s or "missing"}')
                if s == 'skip':
                    skips.append(tid)
                    if not reason.get(tid):
                        nores.append(tid)
        why = []
        for k, lbl in (('BE_Status', 'BE'), ('FE_Status', 'FE'), ('DB_Status', 'DB')):
            if r[k] not in ('Done', 'N/A'):
                why.append(f'{lbl} {r[k]}')
        be_needed = r['BE_Status'] != 'N/A'
        fe_needed = r['FE_Status'] != 'N/A'
        has_be = fr in be_tags
        has_fe = fr in fe_tags
        if be_needed and not has_be:
            why.append('no @trace in backend/app')
        if fe_needed and not has_fe:
            why.append('no @trace in frontend/src')
        if not cases:
            why.append('no cases defined')
        if bad:
            why.append(f'{len(cases) - len(bad)}/{len(cases)} cases pass; not pass: ' + ', '.join(bad[:5]) + (' ...' if len(bad) > 5 else ''))
        if nores:
            why.append('skip without reason: ' + ', '.join(nores[:5]))
        evidence = (r['Evidence'] or '').strip()
        green = not why
        status = ('Done' if evidence else 'Done-candidate(Evidence pending)') if green else 'Hold'
        rows.append({
            'fr': fr, 'scope': r['MVP_Scope'], 'be': r['BE_Status'], 'fe': r['FE_Status'], 'db': r['DB_Status'], 'test': r['Test_Status'],
            'matrix_overall': r['Overall'], 'cases': len(cases),
            'be_pass': f'{by["BE"][0]}/{by["BE"][1]}', 'fe_pass': f'{by["FE"][0]}/{by["FE"][1]}', 'db_pass': f'{by["DB"][0]}/{by["DB"][1]}',
            'trace_be': 'Y' if has_be else ('-' if not be_needed else 'N'), 'trace_fe': 'Y' if has_fe else ('-' if not fe_needed else 'N'),
            'skip_cases': ';'.join(skips), 'evidence': 'Y' if evidence else 'N', 'audit_status': status, 'reason': '; '.join(why),
        })
    with open(OUT_CSV, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    cands = [x['fr'] for x in rows if x['audit_status'].startswith('Done-candidate')]
    done = [x['fr'] for x in rows if x['audit_status'] == 'Done']
    hold = {x['fr']: x['reason'] for x in rows if x['audit_status'] == 'Hold'}
    json.dump({'junit_files_used': nfiles, 'done': done, 'done_candidates_evidence_pending': cands, 'hold': hold,
               'counts': {'frs': len(rows), 'done': len(done), 'candidates': len(cands), 'hold': len(hold),
                          'core': sum(1 for x in rows if x['scope'] == 'Core'), 'extended': sum(1 for x in rows if x['scope'] == 'Extended')}},
              open(OUT_JSON, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # the 7 FRs outside the MVP must stay Not Started / N/A, with no code tag and no defined case (never mistaken for a pass)
    oom = []
    all_trace_tests = prod_trace(ROOT + '/tests')
    for r in csv.DictReader(open(ROOT + '/docs/traceability/matrix.csv', encoding='utf-8-sig', newline='')):
        if r['MVP_Scope'] != 'Out of MVP':
            continue
        fr = r['FR_ID']
        oom.append({'fr': fr, 'overall': r['Overall'], 'be': r['BE_Status'], 'fe': r['FE_Status'], 'db': r['DB_Status'], 'test': r['Test_Status'],
                    'trace_backend_app': sorted(be_tags.get(fr, [])), 'trace_frontend_src': sorted(fe_tags.get(fr, [])),
                    'trace_in_tests': sorted(all_trace_tests.get(fr, [])), 'cases_defined': len(cat.get(fr, [])),
                    'clean': r['Overall'] in ('Not Started', 'N/A') and fr not in be_tags and fr not in fe_tags and not cat.get(fr)})
    json.dump(oom, open(OUT_JSON.replace('.json', '_out_of_mvp.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('out-of-MVP FRs clean (Not Started/N/A, no @trace, no cases):', sum(1 for o in oom if o['clean']), '/', len(oom))
    if '--quiet' not in sys.argv:
        for x in rows:
            if x['audit_status'] != 'Done':
                print(f"{x['fr']:14} {x['audit_status']:36} be={x['be_pass']:>7} fe={x['fe_pass']:>7} db={x['db_pass']:>5} {x['reason'][:140]}")
    print(f"{len(rows)} MVP FRs: {len(done)} Done, {len(cands)} Done-candidate, {len(hold)} Hold; junit files used={nfiles}")


main()
