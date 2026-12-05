// @trace FR-EQUIP-01 FR-EQUIP-02 FR-EQUIP-05 FR-EQUIP-06 FR-EQUIP-07
// SCR-EQUIP-01 API calls (API spec Core v1.26 section 8; backend WO-208, qa-reviewed WO-216). farm_business_id = active farm.
import { listAllByGroup } from '@/features/master/api'
import { useAuthStore } from '@/stores/auth'
import { parseCycles, parseLogs, parseSummary, parseUsage, parseUsages, type CycleOption, type LogOption, type SummaryRecord, type UsageRecord } from './types'

const api = () => useAuthStore().api()

export async function getSummary(cropCycleId: string, farmBusinessId: string): Promise<SummaryRecord> {
  return parseSummary(await api().get('/equipment/cost-summary', { query: { crop_cycle_id: cropCycleId, farm_business_id: farmBusinessId } }))
}
export async function listLogs(cropCycleId: string, farmBusinessId: string): Promise<LogOption[]> {
  return parseLogs(await api().get('/work-logs', { query: { crop_cycle_id: cropCycleId, farm_business_id: farmBusinessId } }))
}
export async function listUsages(workLogId: string): Promise<UsageRecord[]> {
  return parseUsages(await api().get(`/work-logs/${workLogId}/equipment`))
}
export async function patchUsage(usageId: string, body: Record<string, unknown>): Promise<UsageRecord> {
  return parseUsage(await api().patch(`/equipment-usages/${usageId}`, body))
}
export async function listCycles(farmBusinessId: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farmBusinessId } }))
}
/** EQUIPMENT_TYPE master codes (classes = no parent, details = with parent; ADR-0076). Needs CODE_MASTER_VIEW. */
export const listEquipmentTypes = () => listAllByGroup('EQUIPMENT_TYPE')
