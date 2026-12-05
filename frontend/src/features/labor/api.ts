// @trace FR-LABOR-01 FR-LABOR-02 FR-LABOR-04 FR-LABOR-05 FR-LABOR-06 FR-LABOR-07
// Labor API calls (API spec Core v1.26 section 7; backend WO-207, qa-reviewed in WO-216). farm_business_id comes from the active
// farm (/auth/me, ADR-0162). The standard-rate and hours calls are used by SCR-LABOR-01; the usage and summary calls are for the
// screens that own the labor input/correction/summary (SCR-WORK-M-01, SCR-WORK-01, SCR-COST-01).
import { useAuthStore } from '@/stores/auth'
import { parseFarmHours, parseUpdatedAt, parseRate, parseRates, parseSummary, parseUsage, parseUsages, type RateRecord, type SummaryRecord, type UsageRecord } from './types'

const api = () => useAuthStore().api()

export async function listRates(farmBusinessId: string, laborType?: string): Promise<RateRecord[]> {
  return parseRates(await api().get('/labor/standard-rates', { query: { farm_business_id: farmBusinessId, labor_type: laborType || undefined } }))
}
export async function createRate(body: Record<string, unknown>): Promise<RateRecord> {
  return parseRate(await api().post('/labor/standard-rates', body))
}
export async function endRate(laborRateId: string, body: Record<string, unknown>): Promise<RateRecord> {
  return parseRate(await api().post(`/labor/standard-rates/${laborRateId}/end`, body))
}
/** GET /farm-businesses/{id} (ACCOUNT_MANAGE): only labor_hours_per_day is read. */
export async function getFarmHours(farmBusinessId: string): Promise<number | null> {
  return parseFarmHours(await api().get(`/farm-businesses/${farmBusinessId}`))
}
export async function saveFarmHours(farmBusinessId: string, hours: number, reason: string): Promise<number | null> {
  return parseFarmHours(await api().patch(`/farm-businesses/${farmBusinessId}`, { labor_hours_per_day: hours, reason }))
}

/** GET /farm-businesses/{id}/labor-settings (LABOR_MANAGE: FARM_OWNER, FARM_MANAGER; ADR-0177 #5, QA-D-064): only hours per day + updated_at. */
export interface LaborSettings {
  hours: number | null
  updatedAt: string | null
}
export async function getLaborSettings(farmBusinessId: string): Promise<LaborSettings> {
  const body = await api().get(`/farm-businesses/${farmBusinessId}/labor-settings`)
  return { hours: parseFarmHours(body), updatedAt: parseUpdatedAt(body) }
}
/** PATCH /farm-businesses/{id} with labor_hours_per_day alone (+ reason, expected_updated_at): the only farm field LABOR_MANAGE may change. */
export async function saveLaborSettings(farmBusinessId: string, hours: number, reason: string, expectedUpdatedAt: string | null): Promise<LaborSettings> {
  const body: Record<string, unknown> = { labor_hours_per_day: hours, reason }
  if (expectedUpdatedAt) body.expected_updated_at = expectedUpdatedAt
  const res = await api().patch(`/farm-businesses/${farmBusinessId}`, body)
  return { hours: parseFarmHours(res), updatedAt: parseUpdatedAt(res) }
}

export async function listUsages(workLogId: string, farmBusinessId: string): Promise<UsageRecord[]> {
  return parseUsages(await api().get(`/work-logs/${workLogId}/labor`, { query: { farm_business_id: farmBusinessId } }))
}
export async function createUsage(workLogId: string, body: Record<string, unknown>, farmBusinessId: string): Promise<UsageRecord> {
  return parseUsage(await api().post(`/work-logs/${workLogId}/labor`, body, { query: { farm_business_id: farmBusinessId } }))
}
export async function correctUsage(laborUsageId: string, body: Record<string, unknown>, farmBusinessId: string): Promise<UsageRecord> {
  return parseUsage(await api().patch(`/labor-usages/${laborUsageId}`, body, { query: { farm_business_id: farmBusinessId } }))
}
export async function getCostSummary(cropCycleId: string, farmBusinessId: string): Promise<SummaryRecord> {
  return parseSummary(await api().get('/labor/cost-summary', { query: { crop_cycle_id: cropCycleId, farm_business_id: farmBusinessId } }))
}
