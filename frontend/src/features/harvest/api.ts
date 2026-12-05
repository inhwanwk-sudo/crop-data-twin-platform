// @trace FR-HARV-01 FR-HARV-02 FR-HARV-05
// Harvest API calls (API spec Core v1.26 section 11; backend WO-303, qa-reviewed WO-316). Online only (ADR-0065): no outbox. Not an Idempotency-Key API
// (API 0.5.3); double sends are prevented by the screen (busy button) and a retry after a lost answer first looks for the record (reconcile).
import { useAuthStore } from '@/stores/auth'
import { parseCycles, parseHarvest, parseHarvestList, type CycleOption, type HarvestList, type HarvestRecord } from './types'

const api = () => useAuthStore().api()

export async function listCycles(farmBusinessId: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farmBusinessId } }))
}
export async function listHarvests(cropCycleId: string): Promise<HarvestList> {
  return parseHarvestList(await api().get('/harvest-logs', { query: { crop_cycle_id: cropCycleId } }))
}
export async function createHarvest(body: Record<string, unknown>): Promise<HarvestRecord> {
  return parseHarvest(await api().post('/harvest-logs', body))
}
export async function patchHarvest(id: string, body: Record<string, unknown>): Promise<HarvestRecord> {
  return parseHarvest(await api().patch(`/harvest-logs/${id}`, body))
}
export async function cancelHarvest(id: string, reason: string): Promise<HarvestRecord> {
  return parseHarvest(await api().post(`/harvest-logs/${id}/cancel`, { reason }))
}
