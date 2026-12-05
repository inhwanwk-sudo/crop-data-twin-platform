// @trace FR-RISK-01 FR-RISK-02 FR-RISK-04 FR-DATASRC-02
// Market-risk API calls (API spec Extended v1.10 sections 7 and 8; backend WO-411 / WO-410, qa-reviewed in WO-416). Everything goes through the shared client (bearer, refresh, standard errors);
// no direct fetch. The registration is NOT an Idempotency-Key API (API spec 0.5.3): the screen prevents double sends and, after an unanswered attempt, looks for the stored record before it
// sends again. `farm_business_id` names the account for a user with several (the server needs it then). Market prices are typed in by hand only (FR-RISK-03): nothing here fetches external data.
import { listCrops } from '@/features/master/api'
import type { Crop } from '@/features/master/types'
import { useAuthStore } from '@/stores/auth'
import { parseCropCost, parseCycleCost, parseCycles, parseRisk, parseRiskList, parseSources, type CropCost, type CycleCost, type CycleOption, type MarketRisk, type RiskList, type Source } from './types'

const api = () => useAuthStore().api()
const TIMEOUT_MS = 60_000
const farmQuery = (farm: string | null | undefined) => ({ farm_business_id: farm ?? undefined })

export interface ListFilter {
  cropId?: string
  riskLevel?: string
  cropCycleId?: string
}

export const loadCrops = (): Promise<Crop[]> => listCrops()

export async function listCycles(farm: string | null): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { ...farmQuery(farm) }, timeoutMs: TIMEOUT_MS }))
}
/** The registry rows for the price-source pick list and the badge names (DATA_SOURCE_VIEW: everybody who may open the risk screen holds it). */
export async function loadSources(): Promise<Source[]> {
  return parseSources(await api().get('/data-sources', { timeoutMs: TIMEOUT_MS }))
}
export async function listRisks(farm: string | null, f: ListFilter = {}, showMoney = true): Promise<RiskList> {
  const query = { ...farmQuery(farm), crop_id: f.cropId || undefined, risk_level: f.riskLevel || undefined, crop_cycle_id: f.cropCycleId || undefined }
  return parseRiskList(await api().get('/market-risks', { query, timeoutMs: TIMEOUT_MS }), showMoney)
}
export async function getRisk(id: string, farm: string | null, showMoney = true): Promise<MarketRisk> {
  return parseRisk(await api().get(`/market-risks/${encodeURIComponent(id)}`, { query: { ...farmQuery(farm) }, timeoutMs: TIMEOUT_MS }), showMoney)
}
export async function createRisk(body: Record<string, unknown>, farm: string | null): Promise<MarketRisk> {
  return parseRisk(await api().post('/market-risks', body, { query: { ...farmQuery(farm) }, timeoutMs: TIMEOUT_MS }))
}
/** `body` = the changed fields; the reason is mandatory (ADR-0054 extended). */
export async function patchRisk(id: string, body: Record<string, unknown>, reason: string, farm: string | null): Promise<MarketRisk> {
  return parseRisk(await api().patch(`/market-risks/${encodeURIComponent(id)}`, { ...body, reason }, { query: { ...farmQuery(farm) }, timeoutMs: TIMEOUT_MS }))
}
export async function cancelRisk(id: string, reason: string, farm: string | null): Promise<MarketRisk> {
  return parseRisk(await api().post(`/market-risks/${encodeURIComponent(id)}/cancel`, { reason }, { query: { ...farmQuery(farm) }, timeoutMs: TIMEOUT_MS }))
}
/** Internal cost per kg of one cycle (null without a marketable quantity). */
export async function cycleUnitCost(cycleId: string, farm: string | null): Promise<CycleCost> {
  return parseCycleCost(await api().get(`/crop-cycles/${encodeURIComponent(cycleId)}/unit-cost`, { query: { ...farmQuery(farm) }, timeoutMs: TIMEOUT_MS }))
}
/** Production-weighted internal cost of a crop (ADR-0107) with the number of cycles left out. */
export async function cropUnitCost(cropId: string, farm: string | null): Promise<CropCost> {
  return parseCropCost(await api().get(`/crops/${encodeURIComponent(cropId)}/unit-cost`, { query: { ...farmQuery(farm) }, timeoutMs: TIMEOUT_MS }))
}
