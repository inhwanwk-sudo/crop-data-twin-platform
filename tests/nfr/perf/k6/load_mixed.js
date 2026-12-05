// TC-NFR-03-01(LOAD): NFR-03 (20 concurrent users) and NFR-11 (10-20 TPS) together: 30 minutes of mixed traffic.
// Arrival rate stages 10 TPS (10 min), 15 TPS (10 min), 20 TPS (10 min); at most 20 VUs, one fixed user per VU. A VU refreshes
// its own tokens (rotation) after 12 minutes and that call is measured (class refresh). Mix (assumption, see RESULT): read 60 %,
// code 10 %, write 18 %, profit 7 %, dashboard 5 % (a class a role may not use is replaced by a read).
import { cfg, setupData, elapsedS, me, ensureFresh, readOne, writeOne, dashboardOne, profitOne, thr, READ_IDS, CODE_IDS, DASH_IDS, WRITE_IDS } from './lib.js';
const S = cfg.load_stage_s;
const stageTags = ['s10', 's15', 's20'];
const stageThr = {};
['read:2000', 'write:3000', 'code:1000', 'dashboard:3000', 'profit:5000'].forEach((c) => {
  const [cls, lim] = c.split(':');
  stageTags.forEach((s) => { stageThr['http_req_duration{class:' + cls + ',phase:steady,stage:' + s + '}'] = ['p(95)<' + lim]; });
});
export const options = {
  scenarios: {
    mixed: {
      executor: 'ramping-arrival-rate', startRate: 10, timeUnit: '1s', preAllocatedVUs: 20, maxVUs: 20,
      stages: [{ target: 10, duration: S + 's' }, { target: 15, duration: '1s' }, { target: 15, duration: S + 's' },
               { target: 20, duration: '1s' }, { target: 20, duration: S + 's' }],
    },
  },
  thresholds: Object.assign(
    thr('read', 2000, READ_IDS), thr('write', 3000, WRITE_IDS), thr('code', 1000, CODE_IDS), thr('dashboard', 3000, DASH_IDS), thr('profit', 5000, []),
    stageThr, { 'http_req_failed': ['rate<0.01'], 'dropped_iterations': ['count<1'], 'http_req_duration{class:refresh}': ['p(95)<3000'] }),
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)', 'count'],
};
export function setup() { return setupData(); }
export default function (data) {
  const u = me();
  ensureFresh(u, data);
  const t = elapsedS(data);
  const stage = t < S ? 's10' : (t < 2 * S + 1 ? 's15' : 's20');
  const x = { stage };
  const r = Math.random();
  let res = null;
  if (r < 0.60) res = readOne(cfg.ep.read, u, data, 'read', x);
  else if (r < 0.70) res = readOne(cfg.ep.code, u, data, 'code', x);
  else if (r < 0.88) res = writeOne(u, data, x);
  else if (r < 0.95) res = profitOne(u, data, Math.floor(Math.random() * 200), x);
  else res = dashboardOne(u, data, x);
  if (res === null) readOne(cfg.ep.read, u, data, 'read', x);   // role may not use the drawn class
}
