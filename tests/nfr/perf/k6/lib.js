// Shared helpers of the NFR performance scripts (WO-504). Secrets: the access/refresh tokens come from a temp file that the
// runner writes outside the repository (CONFIG env) and deletes afterwards; nothing here logs a token or a password.
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Counter } from 'k6/metrics';

export const cfg = JSON.parse(open(__ENV.CONFIG));
// Only 5xx / timeouts / connection errors count as failed requests (http_req_failed); intended 4xx are not errors (WO-504).
http.setResponseCallback(http.expectedStatuses({ min: 200, max: 499 }));

export const unexpected = new Rate('unexpected_status');   // a status other than the one the step expects (incl. 4xx)
export const refreshFail = new Counter('refresh_failures');
export const BASE = cfg.base;

let sess = null;      // VU-local session (a VU is one fixed user)
let writes = null;    // VU-local ids of rows this VU created (PATCH targets)
let badLogged = 0;    // at most 3 unexpected responses per VU are written to the k6 log (status + start of the body, no tokens)

export function setupData() { return { start: Date.now() }; }
export function elapsedS(data) { return (Date.now() - data.start) / 1000; }
export function phaseOf(data) { return elapsedS(data) < cfg.warmup_s ? 'warm' : 'steady'; }

function rnd(n) { return Math.floor(Math.random() * n); }
export function pick(a) { return a[rnd(a.length)]; }
export function uuid() {
  const h = '0123456789abcdef'; let s = '';
  for (let i = 0; i < 32; i++) s += h[rnd(16)];
  return s.slice(0, 8) + '-' + s.slice(8, 12) + '-4' + s.slice(13, 16) + '-a' + s.slice(17, 20) + '-' + s.slice(20);
}

export function me() {   // the user of this VU (strict one-to-one while VUs <= users)
  if (!sess) { sess = Object.assign({ issued: Date.now() }, cfg.users[(__VU - 1) % cfg.users.length]); }
  return sess;
}
// PERF scripts: a VU whose own role may not call the endpoint class borrows a permitted user's access token (4 minute runs,
// no refresh involved). LOAD never borrows (refresh tokens rotate per user).
export function actor(allowedRoles) {
  const own = me();
  if (allowedRoles.indexOf(own.role) >= 0) return own;
  const pool = cfg.users.filter((u) => allowedRoles.indexOf(u.role) >= 0);
  return pool[(__VU - 1) % pool.length];
}

export function ensureFresh(u, data) {   // access token lives 15 minutes: refresh (rotation) after 12
  if (Date.now() - u.issued < cfg.refresh_after_s * 1000) return;
  const res = http.post(BASE + '/auth/refresh', JSON.stringify({ refresh_token: u.refresh }),
    { headers: { 'Content-Type': 'application/json' }, tags: { class: 'refresh', ep: 'AUTH', phase: data ? phaseOf(data) : 'steady' } });
  if (res.status === 200) {
    const b = res.json(); u.access = b.access_token; u.refresh = b.refresh_token; u.issued = Date.now();
  } else { refreshFail.add(1); }
}

export function fill(path) {
  return path.replace('{farm}', cfg.farm).replace('{cycle}', pick(cfg.cycles_big)).replace('{heavy}', pick(cfg.heavy_cycles))
    .replace('{crop}', pick(cfg.crop_ids));
}

export function call(method, path, body, u, tags, idem, expect) {
  const headers = { 'Content-Type': 'application/json', Authorization: 'Bearer ' + u.access };
  if (idem) headers['Idempotency-Key'] = uuid();
  const res = http.request(method, BASE + path, body === null || body === undefined ? null : JSON.stringify(body), { headers, tags });
  const ok = expect.indexOf(res.status) >= 0;
  unexpected.add(!ok, tags);
  if (!ok && badLogged < 3) { badLogged++; console.error('unexpected ' + res.status + ' ' + method + ' ' + path.split('?')[0] + ' ' + String(res.body).slice(0, 160)); }
  check(res, { ['status ' + expect.join('/')]: () => ok }, tags);
  return res;
}

export function readOne(list, u, data, cls, extra) {
  const mine = list.filter((e) => e.roles.indexOf(u.role) >= 0);
  if (!mine.length) return null;
  const e = pick(mine);
  const tags = Object.assign({ class: cls, ep: e.id, phase: phaseOf(data) }, extra || {});
  return call('GET', fill(e.path), null, u, tags, false, [200]);
}

export function thinkTime() { sleep(0.5 + Math.random()); }   // 1 s on average per virtual user

// ---- writes --------------------------------------------------------------------------------------------------------
function myWrites() { if (!writes) writes = { W01: [], W03: [], W05: [] }; return writes; }
export function writeOne(u, data, extra) {
  const ops = Object.keys(cfg.write_ops).filter((k) => cfg.write_ops[k].indexOf(u.role) >= 0);
  if (!ops.length) return null;
  const w = myWrites();
  let id = pick(ops);
  const patchOf = { W02: 'W01', W04: 'W03', W06: 'W05' };
  if (patchOf[id] && w[patchOf[id]].length === 0) id = patchOf[id];
  const cycles = (cfg.write_cycles[u.user_id] || cfg.write_cycles._default);
  const cycle = pick(cycles);
  const tags = Object.assign({ class: 'write', ep: id, phase: phaseOf(data) }, extra || {});
  const q = '?farm_business_id=' + cfg.farm;
  const cats = ['MATERIAL', 'LABOR', 'POST_HARVEST', 'LOGISTICS', 'ETC'];
  let res;
  if (id === 'W01') {
    res = call('POST', '/work-logs' + q, { crop_cycle_id: cycle, work_code_id: pick(cfg.work_code_ids), log_date: cfg.today, details: 'k6 perf' }, u, tags, false, [201]);
    if (res.status === 201) { const b = res.json(); w.W01.push({ id: b.work_log_id }); }
  } else if (id === 'W02') {
    const t = pick(w.W01);
    res = call('PATCH', '/work-logs/' + t.id + q, { details: 'k6 perf edit ' + rnd(1000000000), reason: 'perf edit' }, u, tags, false, [200]);
  } else if (id === 'W03') {
    const cat = pick(cats);
    res = call('POST', '/cost-logs' + q, { crop_cycle_id: cycle, cost_category: cat, cost_detail_code_id: cfg.cost_detail[cat], amount: String(10000 + rnd(90000)) + '.00', incurred_date: cfg.today }, u, tags, true, [201]);
    if (res.status === 201) { const b = res.json(); w.W03.push({ id: b.cost_log_id, upd: b.updated_at }); }
  } else if (id === 'W04') {
    const t = pick(w.W03);
    res = call('PATCH', '/cost-logs/' + t.id + q, { amount: String(10000 + rnd(90000)) + '.' + String(10 + rnd(90)), reason: 'perf edit', expected_updated_at: t.upd }, u, tags, true, [200]);
    if (res.status === 200) { t.upd = res.json().updated_at; }
  } else if (id === 'W05') {
    res = call('POST', '/sales-logs' + q, { crop_cycle_id: cycle, sold_qty: '0.1', unit_price_amount: String(1500 + rnd(2000)), buyer_name: 'k6 perf ' + rnd(100000), sales_channel: 'DIRECT', sold_at: cfg.today }, u, tags, true, [201]);
    if (res.status === 201) { const b = res.json(); w.W05.push({ id: b.sales_log_id, upd: b.updated_at, n: 0 }); }
  } else if (id === 'W06') {
    const t = pick(w.W05);
    res = call('PATCH', '/sales-logs/' + t.id + q, { sold_qty: (0.2 + (++t.n) * 0.01).toFixed(2), reason: 'perf edit', expected_updated_at: t.upd }, u, tags, true, [200]);
    if (res.status === 200) { t.upd = res.json().updated_at; }
  } else {   // W07
    res = call('POST', '/harvest-logs' + q, { crop_cycle_id: cycle, harvest_date: cfg.today, raw_harvest_qty: '10', moisture_percent: '14' }, u, tags, true, [201]);
  }
  return res;
}

export function dashboardOne(u, data, extra) { return readOne(cfg.ep.dashboard, u, data, 'dashboard', extra); }
export function profitOne(u, data, idx, extra) {
  if (['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER'].indexOf(u.role) < 0) return null;   // PROFIT_VIEW only
  const cycle = cfg.cycles_big[idx % cfg.cycles_big.length];
  const kind = idx % cfg.cycles_big.length < cfg.heavy_cycles.length ? 'heavy' : 'normal';
  const tags = Object.assign({ class: 'profit', ep: 'P01', kind, phase: phaseOf(data) }, extra || {});
  return call('GET', '/crop-cycles/' + cycle + '/profit-summary?farm_business_id=' + cfg.farm, null, u, tags, false, [200]);
}

// ---- thresholds (PRD v1.23 numbers, not relaxed) -----------------------------------------------------------------------
export function thr(cls, limitMs, epIds, extraTags) {
  const t = {};
  const x = extraTags || '';
  t['http_req_duration{class:' + cls + ',phase:steady' + x + '}'] = ['p(95)<' + limitMs];
  t['http_req_failed{class:' + cls + ',phase:steady' + x + '}'] = ['rate<0.01'];
  (epIds || []).forEach((id) => { t['http_req_duration{ep:' + id + ',phase:steady}'] = ['p(95)<' + limitMs]; });
  return t;
}
export const READ_IDS = ['R01','R02','R03','R04','R05','R06','R07','R08','R09','R10','R11','R12','R13','R14','R15','R16','R17','R18','R19','R20','R21','R22','R23','R24','R25','R26','R27'];
export const CODE_IDS = ['C01','C02','C03','C04','C05','C06'];
export const DASH_IDS = ['D01','D02','D03'];
export const WRITE_IDS = ['W01','W02','W03','W04','W05','W06','W07'];
