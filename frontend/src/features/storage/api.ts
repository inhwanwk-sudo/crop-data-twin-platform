// @trace FR-STORE-01 FR-STORE-02 FR-STORE-03 FR-STORE-04
// Storage API calls (API spec Extended v1.10 section 5; backend WO-407 / WO-408, qa-reviewed in WO-416). ONLINE ONLY (ADR-0065): no outbox. Lot entry, events and transfers are
// JSON with no Idempotency-Key API (the screens prevent double sends and look for the stored record before a retry); the disposal request is multipart through `ApiClient.postForm`;
// approve / reject are IdempotentRoute (ONE Idempotency-Key per intent, the caller passes it); a PC photo carries its own key (ADR-0177 #1). Everything goes through the shared
// client (bearer, refresh, standard errors); no direct fetch.
import { useAuthStore } from '@/stores/auth'
import { parseCycles, parseDecision, parseDisposal, parseLoss, parseLot, parseLots, parsePending, parsePhoto, parseTxnList, type CycleOption, type Decision, type Loss, type Lot, type LotList, type PendingItem, type Photo, type TxnList } from './types'
import { DEFAULT_PHOTO_DESCRIPTION } from './rules'

const api = () => useAuthStore().api()
const TIMEOUT_MS = 60_000
const enc = encodeURIComponent

export async function listCycles(farmBusinessId: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farmBusinessId } }))
}
/** Live lots of one cycle, or of the whole account (no cycle). */
export async function listLots(farmBusinessId: string, cropCycleId?: string): Promise<LotList> {
  return parseLots(await api().get('/storage-lots', { query: { farm_business_id: farmBusinessId, crop_cycle_id: cropCycleId || undefined, limit: 500 }, timeoutMs: TIMEOUT_MS }))
}
export async function createLot(body: Record<string, unknown>): Promise<Lot> {
  return parseLot(await api().post('/storage-lots', body, { timeoutMs: TIMEOUT_MS }))
}
export async function patchLot(id: string, body: Record<string, unknown>): Promise<Lot> {
  return parseLot(await api().patch(`/storage-lots/${enc(id)}`, body, { timeoutMs: TIMEOUT_MS }))
}
export async function cancelLot(id: string, reason: string): Promise<Lot> {
  return parseLot(await api().post(`/storage-lots/${enc(id)}/cancel`, { reason }, { timeoutMs: TIMEOUT_MS }))
}
export async function listTransactions(lotId: string): Promise<TxnList> {
  return parseTxnList(await api().get(`/storage-lots/${enc(lotId)}/transactions`, { query: { limit: 500 }, timeoutMs: TIMEOUT_MS }))
}
export async function postTransaction(lotId: string, body: Record<string, unknown>): Promise<void> {
  await api().post(`/storage-lots/${enc(lotId)}/transactions`, body, { timeoutMs: TIMEOUT_MS })
}
export async function postTransfer(lotId: string, body: Record<string, unknown>): Promise<void> {
  await api().post(`/storage-lots/${enc(lotId)}/transfers`, body, { timeoutMs: TIMEOUT_MS })
}
/** `showMoney` false (a role without the money right) = the amount keys of the answer are dropped by the parser. */
export async function getLoss(cropCycleId: string, showMoney: boolean): Promise<Loss> {
  return parseLoss(await api().get(`/crop-cycles/${enc(cropCycleId)}/storage-loss`, { timeoutMs: TIMEOUT_MS }), showMoney)
}
export async function createDisposal(lotId: string, form: FormData): Promise<Decision> {
  return parseDisposal(await api().postForm(`/storage-lots/${enc(lotId)}/disposals`, form, { timeoutMs: TIMEOUT_MS }))
}
/** One photo, channel PC; `key` = the Idempotency-Key of this user action (a retry passes the same one). */
export async function addPhoto(txnId: string, file: File, description: string, key: string): Promise<Photo> {
  const form = new FormData()
  form.append('file', file, file.name)
  form.append('channel', 'PC')
  form.append('description', description.trim() !== '' ? description.trim() : DEFAULT_PHOTO_DESCRIPTION)
  return parsePhoto(await api().postForm(`/inventory-txns/${enc(txnId)}/evidence-photos`, form, { idempotencyKey: key, timeoutMs: TIMEOUT_MS }))
}
/** `GET /files/{file_id}`: the id is the only handle; an <img src> cannot carry the token, hence the Blob. */
export function photoBlob(fileId: string): Promise<Blob> {
  return api().getBlob(`/files/${enc(fileId)}`, { timeoutMs: TIMEOUT_MS })
}
/** GET /approvals/pending?type=STORAGE_DISPOSAL: the disposals this user may decide now (the server leaves his own requests out, ADR-0056). */
export async function listPending(farmBusinessId: string): Promise<PendingItem[]> {
  return parsePending(await api().get('/approvals/pending', { query: { type: 'STORAGE_DISPOSAL', farm_business_id: farmBusinessId, limit: 500 }, timeoutMs: TIMEOUT_MS }))
}
/** Approve: IdempotentRoute, `key` = the intent's Idempotency-Key. The answer is the event and the lot figures after it. */
export async function approveDisposal(txnId: string, key: string): Promise<Decision> {
  return parseDecision(await api().post(`/inventory-txns/${enc(txnId)}/approve`, {}, { idempotencyKey: key, timeoutMs: TIMEOUT_MS }))
}
export async function rejectDisposal(txnId: string, reason: string, key: string): Promise<Decision> {
  return parseDecision(await api().post(`/inventory-txns/${enc(txnId)}/reject`, { reason }, { idempotencyKey: key, timeoutMs: TIMEOUT_MS }))
}
