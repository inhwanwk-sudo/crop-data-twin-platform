# -*- coding: utf-8 -*-
"""WO-506 step 4/5/6 - case catalog consistency (read-only).  Prints a summary; with --json writes the details.

Checks (all computed from files, nothing by hand):
  1. catalog rows by Layer / Level / Type / Status family
  2. every defined TC-ID has a result in a current JUnit (non archived, not 'first'), and what the results are (pass / skip / fail / missing)
  3. skips and xfails: reason text carried by the JUnit; a skip without a reason is reported (and never counted as pass)
  4. TC-IDs in JUnit that the catalog does not define (undefined IDs)
  5. TC-IDs that appear in more than one JUnit file (PD-19: could hide a result) and whether their statuses differ
  6. leftover old proposal IDs ``NEW-*`` in test names / sources
  7. DB cases TC-DB-xx and NFR cases (same worst-wins rule as scripts/nfr_gate.py)
"""
import collections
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

RANK = {'pass': 0, 'skip': 1, 'fail': 2}


def collect():
    per = collections.defaultdict(list)  # tid -> [(file, status, reason)]
    undefined_names = []
    nfiles = 0
    for path in glob.glob(t.JUNIT_GLOB, recursive=True):
        low = path.replace('\\', '/').lower()
        base = os.path.basename(low)
        if '/archive' in low or 'first' in base or 'before-impl' in base or '/node_modules/' in low:
            continue
        try:
            tree = ET.parse(path)
        except ET.ParseError:
            continue
        nfiles += 1
        for tc in tree.iter('testcase'):
            name = tc.get('name', '') + ' ' + ' '.join(m.get('value', '') for m in tc.findall('properties/property'))
            m = t.TC_ID_RE.search(name)
            if not m:
                continue
            tid = f'{m.group(1)}-{m.group(2)}'
            if tc.find('failure') is not None or tc.find('error') is not None:
                st, why = 'fail', ''
            elif tc.find('skipped') is not None:
                sk = tc.find('skipped')
                st, why = 'skip', ((sk.get('message') or '') + ' ' + (sk.text or '')).strip()[:160]
            else:
                st, why = 'pass', ''
            per[tid].append((base, st, why))
    return per, nfiles


def main():
    per, nfiles = collect()
    rows = list(csv.DictReader(open(ROOT + '/docs/traceability/test_cases.csv', encoding='utf-8-sig', newline='')))
    cat = {}
    for c in rows:
        m = t.TC_ID_RE.fullmatch(c['TC_ID'].strip())
        if m:
            cat[f'{m.group(1)}-{m.group(2)}'] = c
    out = {'junit_files': nfiles, 'catalog_rows': len(rows), 'catalog_ids': len(cat)}
    out['by_layer'] = dict(collections.Counter(c['Layer'] for c in rows))
    out['by_level'] = dict(collections.Counter(c['Level'] for c in rows))
    out['by_status_family'] = dict(collections.Counter(re.split(r'[( ]', c['Status'])[0] for c in rows))
    final = {}
    for tid in cat:
        res = per.get(tid)
        if not res:
            final[tid] = 'missing'
        else:
            final[tid] = max((r[1] for r in res), key=lambda s: RANK[s])
    out['result_by_layer'] = {}
    for layer in sorted({c['Layer'] for c in cat.values()}):
        ids = [i for i, c in cat.items() if c['Layer'] == layer]
        out['result_by_layer'][layer] = dict(collections.Counter(final[i] for i in ids)) | {'defined': len(ids)}
    out['not_pass'] = {i: final[i] for i in cat if final[i] != 'pass'}
    skip_detail = {}
    for tid in cat:
        for f, st, why in per.get(tid, []):
            if st == 'skip':
                skip_detail.setdefault(tid, []).append((f, why))
    out['skip_detail'] = skip_detail
    out['skip_without_reason'] = [tid for tid, v in skip_detail.items() if any(not w for _f, w in v)]
    out['undefined_ids_in_junit'] = sorted(set(per) - set(cat))
    multi = {}
    for tid, res in per.items():
        files = {r[0] for r in res}
        if len(files) > 1:
            multi[tid] = {'files': sorted(files), 'statuses': sorted({r[1] for r in res})}
    out['ids_in_multiple_files'] = len(multi)
    out['ids_in_multiple_files_with_different_status'] = {k: v for k, v in multi.items() if len(v['statuses']) > 1}
    out['ids_in_multiple_files_sample'] = dict(list(multi.items())[:5])
    # old proposal IDs
    pat = re.compile(r'\bNEW-[A-Z][A-Z0-9-]*-\d')
    resid = []
    for base in ('tests', 'frontend/src', 'backend/app'):
        for dirpath, _d, fnames in os.walk(os.path.join(ROOT, base)):
            if 'node_modules' in dirpath or '__pycache__' in dirpath:
                continue
            for fn in fnames:
                if fn.endswith(('.py', '.ts', '.tsx', '.vue', '.js')):
                    p = os.path.join(dirpath, fn)
                    try:
                        for n, line in enumerate(open(p, encoding='utf-8', errors='ignore'), 1):
                            if pat.search(line):
                                resid.append(f'{os.path.relpath(p, ROOT)}:{n}'.replace('\\', '/'))
                    except OSError:
                        pass
    out['new_id_residue'] = resid
    out['catalog_new_ids'] = [i for i in cat if i.startswith('TC-NEW')]
    out['db_cases'] = {i: final[i] for i in sorted(cat) if i.startswith('TC-DB-')}
    out['nfr_cases'] = {i: final[i] for i in sorted(cat) if i.startswith('TC-NFR-')}
    # correction history families
    out['corrected_rows'] = sum(1 for c in rows if c['Status'].startswith(('Corrected', 'Redefined')))
    if '--json' in sys.argv:
        json.dump(out, open(sys.argv[sys.argv.index('--json') + 1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    show = dict(out)
    for k in ('skip_detail', 'ids_in_multiple_files_sample'):
        show[k] = {a: b for a, b in list(show[k].items())[:12]}
    print(json.dumps(show, ensure_ascii=False, indent=1)[:9000])


main()
