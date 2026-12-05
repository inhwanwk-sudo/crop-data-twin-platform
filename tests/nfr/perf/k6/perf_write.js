// TC-NFR-05-01(PERF): NFR-05 create / correct (POST, PATCH of work logs, costs, sales, harvests), 20 concurrent users, p95 <= 3 s.
// Money APIs carry an Idempotency-Key (ADR-0059); photo upload is NFR-09's and not measured here.
import { cfg, setupData, me, writeOne, thinkTime, thr, WRITE_IDS } from './lib.js';
export const options = {
  scenarios: { perf: { executor: 'constant-vus', vus: cfg.vus || 20, duration: cfg.perf_duration_s + 's' } },
  thresholds: thr('write', 3000, WRITE_IDS),
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)', 'count'],
};
export function setup() { return setupData(); }
export default function (data) { writeOne(me(), data); thinkTime(); }
