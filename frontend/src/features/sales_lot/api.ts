// @trace FR-SALE-03 FR-SALE-08
// Lot-allocation sales API calls (API spec Extended v1.10 section 6 and section 5 storage lots; backend WO-409 and WO-407, qa-checked in WO-416).
// Reads only: the writes (register, correct, cancel) are the Core sales requests with `allocations`, sent by the host page with its own
// Idempotency-Key (features/sales). The ApiClient does token handling; no fetch here.
import { isApiError } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { LOT_PROBE_QTY } from './rules'
import { parseAllocations, parseLotList, parseSuggestion, type AllocationList, type LotOption, type Suggestion } from './types'

const api = () => useAuthStore().api()

/** GET /storage-lots?crop_cycle_id= (STORAGE_VIEW): the live lots of the cycle with their stock. */
export async function listLots(cycle: string, farm: string): Promise<LotOption[]> {
  return parseLotList(await api().get('/storage-lots', { query: { crop_cycle_id: cycle, farm_business_id: farm, limit: 500 } }))
}
/** GET /sales-logs/allocation-suggestion (SALES_VIEW): FIFO suggestion. Read only: no stock moves. */
export async function getSuggestion(cycle: string, qty: number, farm: string): Promise<Suggestion> {
  return parseSuggestion(await api().get('/sales-logs/allocation-suggestion', { query: { crop_cycle_id: cycle, sold_qty: qty, farm_business_id: farm } }))
}
/** GET /sales-logs/{id}/allocations (SALES_VIEW): lot and quantity per allocation row. */
export async function getAllocations(saleId: string, farm: string): Promise<AllocationList> {
  return parseAllocations(await api().get(`/sales-logs/${saleId}/allocations`, { query: { farm_business_id: farm, limit: 500 } }))
}

/**
 * The lots of a cycle, or null when they cannot be known (the screen then stays in the Core mode and the server, which answers 422 for a
 * lot cycle sold without allocations, remains the judge). A role without STORAGE_VIEW (SALES_MANAGER) gets 403 on the lot list: the FIFO
 * suggestion (SALES_VIEW) with a probe quantity then lists the lots that hold stock. A lot without stock is not listed that way (nothing to take).
 */
export async function discoverLots(cycle: string, farm: string): Promise<LotOption[] | null> {
  try {
    return await listLots(cycle, farm)
  } catch (e) {
    if (!isApiError(e) || e.status !== 403) return null
  }
  try {
    const s = await getSuggestion(cycle, LOT_PROBE_QTY, farm)
    return s.items.map((i) => ({ storage_lot_id: i.storage_lot_id, lot_code: i.lot_code, location: i.location, stored_at: i.stored_at, balance_qty: i.balance_qty, unit: null }))
  } catch {
    return null
  }
}
