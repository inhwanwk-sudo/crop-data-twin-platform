// @trace FR-PROFIT-03 FR-PROFIT-05 FR-SALE-04 FR-SETTLE-01
// SCR-HOME-PC-01 API calls (API spec Core v1.26 section 13 and 18; backend WO-309 dashboard, WO-305 approvals, qa-checked in WO-316). The active farm
// (/auth/me, ADR-0162) is passed as farm_business_id. All reads; the ApiClient does token handling; no fetch here.
import { useAuthStore } from '@/stores/auth'
import { parseMetrics, parsePending, parseWorker, type Metrics, type PendingList, type WorkerView } from './types'

const api = () => useAuthStore().api()

/** GET /dashboard/metrics (PROFIT_VIEW): the body is shaped by the caller's role. period = season year. */
export async function getMetrics(farm: string, scope: string, period: number, basis: string): Promise<Metrics> {
  return parseMetrics(await api().get('/dashboard/metrics', { query: { farm_business_id: farm, scope, period: String(period), basis } }))
}
/** GET /dashboard/worker (WORK_LOG_VIEW): the money-free work view of FIELD_WORKER and other holders of no PROFIT_VIEW. */
export async function getWorker(farm: string, period: number): Promise<WorkerView> {
  return parseWorker(await api().get('/dashboard/worker', { query: { farm_business_id: farm, period: String(period) } }))
}
/** GET /approvals/pending (SALES_VIEW): the server keeps only what the caller may approve. */
export async function getPending(farm: string): Promise<PendingList> {
  return parsePending(await api().get('/approvals/pending', { query: { farm_business_id: farm } }))
}
