// @trace FR-SALE-01 FR-SALE-02 FR-SALE-04 FR-SALE-05 FR-SALE-06 FR-SALE-07
// SCR-SALE-01/02/03 API calls (API spec Core v1.26 section 11; backend WO-304/305, qa-checked in WO-316). The active farm (/auth/me, ADR-0162) is passed
// as farm_business_id. Money writes (register, correct, cancel, confirm) carry the Idempotency-Key the caller owns (see intent.ts) and give up after
// WRITE_TIMEOUT_MS so a lost response becomes a retry with the SAME key. The ApiClient does token handling; no fetch here.
import { useAuthStore } from '@/stores/auth'
import { parseChannelSummary, parseCycles, parseOrderId, parseSaleList, parseSaleOne, type ChannelSummary, type CycleOption, type SaleList, type SaleSaved } from './types'

const api = () => useAuthStore().api()
export const WRITE_TIMEOUT_MS = 20_000
export const PAGE_SIZE = 100

export async function listCycles(farm: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farm } }))
}
/** GET /sales-logs: cancelled rows included (the list shows them read-only); remaining_sellable_qty counts live sales only. */
export async function getSales(cycle: string, farm: string, page = 0, limit = PAGE_SIZE): Promise<SaleList> {
  return parseSaleList(await api().get('/sales-logs', { query: { crop_cycle_id: cycle, farm_business_id: farm, include_cancelled: true, limit, offset: page * limit } }))
}
/** The remaining sellable quantity of a cycle (one row read, the server computes the figure). */
export async function getRemaining(cycle: string, farm: string): Promise<number> {
  return parseSaleList(await api().get('/sales-logs', { query: { crop_cycle_id: cycle, farm_business_id: farm, limit: 1 } })).remaining_sellable_qty
}
export async function createOrder(body: Record<string, unknown>, farm: string): Promise<string> {
  return parseOrderId(await api().post('/sales-orders', body, { query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function createSale(body: Record<string, unknown>, key: string, farm: string): Promise<SaleSaved> {
  return parseSaleOne(await api().post('/sales-logs', body, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function patchSale(id: string, body: Record<string, unknown>, key: string, farm: string): Promise<SaleSaved> {
  return parseSaleOne(await api().patch(`/sales-logs/${id}`, body, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function confirmSale(id: string, comment: string, key: string, farm: string): Promise<SaleSaved> {
  return parseSaleOne(await api().post(`/sales-logs/${id}/confirm`, comment ? { comment } : {}, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function cancelSale(id: string, reason: string, key: string, farm: string): Promise<SaleSaved> {
  return parseSaleOne(await api().post(`/sales-logs/${id}/cancel`, { reason }, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function getChannelSummary(cycle: string, farm: string): Promise<ChannelSummary> {
  return parseChannelSummary(await api().get('/sales-logs/channel-summary', { query: { crop_cycle_id: cycle, farm_business_id: farm } }))
}
