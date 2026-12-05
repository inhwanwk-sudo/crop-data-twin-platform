// TC-NFR-07-01(PERF): NFR-07 GET /dashboard/metrics (yearly), 20 concurrent users, p95 <= 3 s.
// A VU whose own role holds no PROFIT_VIEW borrows a permitted user's access token (see lib.js actor()).
import { cfg, setupData, actor, readOne, thinkTime, thr, DASH_IDS } from './lib.js';
export const options = {
  scenarios: { perf: { executor: 'constant-vus', vus: cfg.vus || 20, duration: cfg.perf_duration_s + 's' } },
  thresholds: thr('dashboard', 3000, DASH_IDS),
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)', 'count'],
};
export function setup() { return setupData(); }
export default function (data) {
  const roles = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER'];
  readOne(cfg.ep.dashboard, actor(roles), data, 'dashboard'); thinkTime();
}
