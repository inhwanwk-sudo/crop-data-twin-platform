// TC-NFR-08-01(PERF): NFR-08 GET /crop-cycles/{id}/profit-summary over the 200 cycles of one farm (10 heavy: ~1,500 cost rows and
// 150 sales each), 20 concurrent users, p95 <= 5 s. Each VU walks the 200 cycles from its own offset (uniform coverage).
import { cfg, setupData, actor, profitOne, thinkTime, thr } from './lib.js';
export const options = {
  scenarios: { perf: { executor: 'constant-vus', vus: cfg.vus || 20, duration: cfg.perf_duration_s + 's' } },
  thresholds: Object.assign(thr('profit', 5000, []), {
    'http_req_duration{class:profit,kind:heavy,phase:steady}': ['p(95)<5000'],
    'http_req_duration{class:profit,kind:normal,phase:steady}': ['p(95)<5000'],
  }),
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)', 'count'],
};
export function setup() { return setupData(); }
export default function (data) {
  const roles = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER'];
  profitOne(actor(roles), data, (__VU - 1) * 10 + __ITER);
  thinkTime();
}
