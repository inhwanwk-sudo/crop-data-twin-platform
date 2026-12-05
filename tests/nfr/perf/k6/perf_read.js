// TC-NFR-04-01(PERF): NFR-04 general lookups (lists and details), 20 concurrent users, p95 <= 2 s.
import { cfg, setupData, me, readOne, thinkTime, thr, READ_IDS } from './lib.js';
export const options = {
  scenarios: { perf: { executor: 'constant-vus', vus: cfg.vus || 20, duration: cfg.perf_duration_s + 's' } },
  thresholds: thr('read', 2000, READ_IDS),
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)', 'count'],
};
export function setup() { return setupData(); }
export default function (data) { readOne(cfg.ep.read, me(), data, 'read'); thinkTime(); }
