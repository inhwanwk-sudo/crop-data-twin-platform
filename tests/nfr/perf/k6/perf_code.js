// TC-NFR-06-01(PERF): NFR-06 code / master lookups, 20 concurrent users, p95 <= 1 s.
import { cfg, setupData, me, readOne, thinkTime, thr, CODE_IDS } from './lib.js';
export const options = {
  scenarios: { perf: { executor: 'constant-vus', vus: cfg.vus || 20, duration: cfg.perf_duration_s + 's' } },
  thresholds: thr('code', 1000, CODE_IDS),
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)', 'count'],
};
export function setup() { return setupData(); }
export default function (data) { readOne(cfg.ep.code, me(), data, 'code'); thinkTime(); }
