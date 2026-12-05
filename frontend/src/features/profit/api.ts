// @trace FR-PROFIT-01 FR-PROFIT-02 FR-PROFIT-04 FR-PROFIT-06 FR-PROFIT-07 FR-PROFIT-08 FR-PROFIT-09
// SCR-PROFIT-01 API calls (API spec Core v1.26 section 13; backend WO-308, qa-checked in WO-316). The active farm (/auth/me, ADR-0162) is passed as
// farm_business_id. Reading and recalculating write only derived figures (no business state), so neither carries an Idempotency-Key (spec 0.5.3 money list).
// The ApiClient does token handling; no fetch here.
import { useAuthStore } from '@/stores/auth'
import { parseCycles, parseProfit, type CycleOption, type ProfitSummary } from './types'

const api = () => useAuthStore().api()

export async function listCycles(farm: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farm } }))
}
/** GET /crop-cycles/{id}/profit-summary?basis=: the server calculates both bases, `basis` picks the one in the top-level fields. */
export async function getProfit(cycle: string, basis: string, farm: string): Promise<ProfitSummary> {
  return parseProfit(await api().get(`/crop-cycles/${encodeURIComponent(cycle)}/profit-summary`, { query: { basis, farm_business_id: farm } }))
}
/** POST /crop-cycles/{id}/profit-summary/recalculate: the manual forced refresh (PROFIT_VIEW). */
export async function recalcProfit(cycle: string, basis: string, farm: string): Promise<ProfitSummary> {
  return parseProfit(await api().post(`/crop-cycles/${encodeURIComponent(cycle)}/profit-summary/recalculate`, {}, { query: { basis, farm_business_id: farm } }))
}
