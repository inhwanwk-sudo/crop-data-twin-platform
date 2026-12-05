// @trace FR-AUTH-20 FR-AUTH-21 FR-AUTH-22 FR-WORK-09
// SCR-CLOSE-01/02 API calls (API spec Core v1.26 section 14; backend WO-310, qa-checked in WO-316; close-status = ADR-0177 item 2). The active farm
// (/auth/me, ADR-0162) is passed as farm_business_id. The four writes (month close, season close, reopen request, reopen approval) are money/approval APIs:
// each carries the Idempotency-Key the caller owns (see intent.ts) and gives up after WRITE_TIMEOUT_MS so a lost response becomes a retry with the SAME
// key. The ApiClient does token handling; no fetch here.
import { useAuthStore } from '@/stores/auth'
import { parseCloseStatus, parseCycles, parseFarmType, parsePeriod, parseReopenList, type ClosePeriod, type CloseStatus, type CycleOption, type ReopenList } from './types'

const api = () => useAuthStore().api()
export const WRITE_TIMEOUT_MS = 20_000
export const PAGE_SIZE = 100

/** GET /farm-businesses/{id}/close-status?month=YYYY-MM: is the month closed and which crop cycles are season-closed (the server's own close guard decides). */
export async function getCloseStatus(farm: string, month: string): Promise<CloseStatus> {
  return parseCloseStatus(await api().get(`/farm-businesses/${farm}/close-status`, { query: { month } }))
}
export async function listCycles(farm: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farm } }))
}
/** Account type of the active farm (needs ACCOUNT_MANAGE; callers ignore a failure). */
export async function getFarmType(farm: string): Promise<string> {
  return parseFarmType(await api().get(`/farm-businesses/${farm}`))
}
/** GET /close-periods/reopen-requests?status=REQUESTED (CLOSE_PERIOD_REOPEN_REQUEST). */
export async function listReopenRequests(farm: string): Promise<ReopenList> {
  return parseReopenList(await api().get('/close-periods/reopen-requests', { query: { farm_business_id: farm, status: 'REQUESTED', limit: PAGE_SIZE } }))
}
export async function closeMonth(farm: string, month: string, key: string): Promise<ClosePeriod> {
  return parsePeriod(await api().post(`/farm-businesses/${farm}/close-monthly`, { period_year_month: month }, { idempotencyKey: key, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function closeSeason(farm: string, cropCycleId: string, key: string): Promise<ClosePeriod> {
  return parsePeriod(await api().post(`/crop-cycles/${encodeURIComponent(cropCycleId)}/close-season`, undefined, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function requestReopen(farm: string, closePeriodId: string, reason: string, key: string): Promise<ClosePeriod> {
  return parsePeriod(await api().post(`/close-periods/${closePeriodId}/reopen-requests`, { reason }, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function approveReopen(farm: string, closePeriodId: string, reason: string, key: string): Promise<ClosePeriod> {
  return parsePeriod(await api().post(`/close-periods/${closePeriodId}/reopen`, { reason }, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
