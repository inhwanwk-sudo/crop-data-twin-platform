// @trace FR-MATERIAL-01 FR-MATERIAL-03 FR-MATERIAL-04 FR-MATERIAL-07 FR-MATERIAL-08
// SCR-MATERIAL-01 / SCR-WORK-M-01 material API calls (API spec Core v1.26 section 6 DOM-06; backend WO-205/206, qa-reviewed in
// WO-216). The active farm (/auth/me, ADR-0162) is passed as farm_business_id. Money fields are requested only by screens whose
// user may see them; FIELD_WORKER never reaches the stock/safety/cost endpoints (MATERIAL_MANAGE / MATERIAL_VIEW).
import { useAuthStore } from '@/stores/auth'
import {
  parseCostSummary,
  parseCycles,
  parseSafety,
  parseStock,
  parseStockSaved,
  parseUsageList,
  parseUsageOne,
  parseWorkLogs,
  type CostSummary,
  type CycleOption,
  type SafetyRow,
  type StockSaved,
  type StockView,
  type UsageRow,
  type WorkLogOption,
} from './types'

const api = () => useAuthStore().api()

export async function getStock(farm: string, q: { materialType?: string; nameKey?: string } = {}): Promise<StockView> {
  return parseStock(await api().get('/materials/stock', { query: { farm_business_id: farm, material_type: q.materialType || undefined, material_name_key: q.nameKey || undefined } }))
}
export async function postStock(body: Record<string, unknown>): Promise<StockSaved> {
  return parseStockSaved(await api().post('/materials/stock', body))
}
export async function getSafetyStocks(farm: string): Promise<SafetyRow[]> {
  return parseSafety(await api().get('/materials/safety-stocks', { query: { farm_business_id: farm } }))
}
export function postSafetyStock(body: Record<string, unknown>): Promise<unknown> {
  return api().post('/materials/safety-stocks', body)
}
export function patchSafetyStock(id: string, body: Record<string, unknown>): Promise<unknown> {
  return api().patch(`/materials/safety-stocks/${id}`, body)
}
export async function getCostSummary(cropCycleId: string, farm: string): Promise<CostSummary> {
  return parseCostSummary(await api().get('/materials/cost-summary', { query: { crop_cycle_id: cropCycleId, farm_business_id: farm } }))
}
export async function listUsages(workLogId: string): Promise<UsageRow[]> {
  return parseUsageList(await api().get(`/work-logs/${workLogId}/materials`))
}
export async function createUsage(workLogId: string, body: Record<string, unknown>): Promise<UsageRow> {
  return parseUsageOne(await api().post(`/work-logs/${workLogId}/materials`, body))
}
export async function correctUsage(usageId: string, body: Record<string, unknown>): Promise<UsageRow> {
  return parseUsageOne(await api().patch(`/material-usages/${usageId}`, body))
}

// ---- lookups ----------------------------------------------------------------------------------------------------------
export async function listCycles(farm: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farm } }))
}
export async function listWorkLogs(cropCycleId: string, farm: string): Promise<WorkLogOption[]> {
  return parseWorkLogs(await api().get('/work-logs', { query: { crop_cycle_id: cropCycleId, farm_business_id: farm } }))
}
