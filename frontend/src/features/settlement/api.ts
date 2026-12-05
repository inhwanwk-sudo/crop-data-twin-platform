// @trace FR-SETTLE-01 FR-SETTLE-02 FR-SETTLE-03 FR-SETTLE-04 FR-SETTLE-05 FR-SETTLE-06
// SCR-SETTLE-01/02 API calls (API spec Core v1.26 section 12 + section 18; backend WO-306/307, qa-checked in WO-316). The active farm (/auth/me, ADR-0162)
// is passed as farm_business_id. Money writes (confirm, cancel, record, correct, cancel payment) carry the Idempotency-Key the caller owns (see intent.ts)
// and give up after WRITE_TIMEOUT_MS so a lost response becomes a retry with the SAME key. The ApiClient does token handling; no fetch here.
import { useAuthStore } from '@/stores/auth'
import {
  parseCycles, parsePaymentSaved, parsePending, parseSettlement, parseSettlementList, parseSettlementView,
  type CycleOption, type PaymentSaved, type PendingItem, type Settlement, type SettlementList, type SettlementView,
} from './types'

const api = () => useAuthStore().api()
export const WRITE_TIMEOUT_MS = 20_000
export const PENDING_LIMIT = 500
export const LIST_LIMIT = 500

export async function listCycles(farm: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farm } }))
}
/** GET /approvals/pending?type=SETTLEMENT_CONFIRM: the confirmed sales this user may settle now (his own confirmations are left out by the server). */
export async function getPending(farm: string, cycle: string): Promise<PendingItem[]> {
  return parsePending(await api().get('/approvals/pending', { query: { type: 'SETTLEMENT_CONFIRM', crop_cycle_id: cycle || undefined, farm_business_id: farm, limit: PENDING_LIMIT } }))
}
/**
 * GET /farm-businesses/{id}/settlements (ADR-0179 decision 1, SETTLEMENT_VIEW): the settlements of the account with the server-computed paid total and receivable.
 * `status` and `crop_cycle_id` are the server's filters; cancelled rows are left out unless `includeCancelled` (or status CANCELLED).
 */
export async function listSettlements(farm: string, f: { cycle?: string; status?: string; includeCancelled?: boolean } = {}): Promise<SettlementList> {
  return parseSettlementList(await api().get(`/farm-businesses/${encodeURIComponent(farm)}/settlements`, {
    query: { crop_cycle_id: f.cycle || undefined, status: f.status || undefined, include_cancelled: f.includeCancelled ? true : undefined, limit: LIST_LIMIT },
  }))
}
/** GET /settlements/{id}: settlement + live paid total + receivable + payments (cancelled ones included, shown read-only). */
export async function getSettlement(id: string, farm: string): Promise<SettlementView> {
  return parseSettlementView(await api().get(`/settlements/${encodeURIComponent(id)}`, { query: { farm_business_id: farm, include_cancelled: true } }))
}
export async function confirmSettlement(saleId: string, body: Record<string, unknown>, key: string, farm: string): Promise<Settlement> {
  return parseSettlement(await api().post(`/sales-logs/${encodeURIComponent(saleId)}/settlement`, body, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function cancelSettlement(id: string, reason: string, key: string, farm: string): Promise<Settlement> {
  return parseSettlement(await api().post(`/settlements/${encodeURIComponent(id)}/cancel`, { reason }, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function createPayment(settlementId: string, body: Record<string, unknown>, key: string, farm: string): Promise<PaymentSaved> {
  return parsePaymentSaved(await api().post(`/settlements/${encodeURIComponent(settlementId)}/payments`, body, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
/** The lock value (expected_updated_at) is part of `body` (built by patchPayBody). */
export async function patchPayment(id: string, body: Record<string, unknown>, key: string, farm: string): Promise<PaymentSaved> {
  return parsePaymentSaved(await api().patch(`/payments/${encodeURIComponent(id)}`, body, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
/** Not an idempotent route on the server (a second call is 409 INVALID_STATE_TRANSITION); the key is sent anyway and ignored there. */
export async function cancelPayment(id: string, reason: string, key: string, farm: string): Promise<PaymentSaved> {
  return parsePaymentSaved(await api().post(`/payments/${encodeURIComponent(id)}/cancel`, { reason }, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
