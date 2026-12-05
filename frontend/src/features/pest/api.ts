// @trace FR-PEST-01 FR-PEST-02 FR-PEST-03 FR-PEST-04
// Pest and AI-advice API calls (API spec Extended v1.10 section 2; backend WO-402 / WO-403, qa-checked in WO-416). Online only (ADR-0065): no outbox. None of these is
// an Idempotency-Key API of 0.5.3 except the photo upload (ADR-0177 #1 applied to the Extended photos): a new key per photo, the same key for the retry of that photo.
// The AI advice request has NO body and no query: the server builds the six allowed items from the record id (ADR-0103); no free text, field or money leaves here.
import { listSelectableByGroup } from '@/features/master/api'
import { useAuthStore } from '@/stores/auth'
import {
  groupPestTypes,
  parseAdvice,
  parseCycles,
  parseHistory,
  parsePending,
  parsePestList,
  parsePestRecord,
  parsePhoto1,
  type AiView,
  type Channel,
  type CycleOption,
  type HistoryItem,
  type PendingItem,
  type PestList,
  type PestPhoto,
  type PestRecord,
  type PestTypeGroup,
} from './types'

const api = () => useAuthStore().api()
const PHOTO_TIMEOUT_MS = 60_000
export const DEFAULT_PHOTO_DESCRIPTION = '병해충 현장 사진'
const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

export async function listCycles(farmBusinessId: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farmBusinessId } }))
}
/** Field names for the list (best effort: a failure leaves the names out, the list still opens). */
export async function listFieldNames(farmBusinessId: string): Promise<Record<string, string>> {
  const body = await api().get('/fields', { query: { farm_business_id: farmBusinessId } })
  const out: Record<string, string> = {}
  if (isObj(body) && Array.isArray(body.items)) for (const f of body.items) if (isObj(f) && typeof f.field_id === 'string' && typeof f.name === 'string') out[f.field_id] = f.name
  return out
}
/** FR-PEST-04: the selectable PEST_TYPE details (active, not DEPRECATED) grouped by 병/충; the codes themselves are managed in SCR-MASTER-01. */
export async function listPestTypes(): Promise<PestTypeGroup[]> {
  return groupPestTypes(await listSelectableByGroup('PEST_TYPE'))
}
export async function listPests(q: { farmBusinessId: string | null; cropCycleId?: string; pestDetailId?: string; limit?: number; offset?: number }): Promise<PestList> {
  return parsePestList(
    await api().get('/pest-logs', { query: { farm_business_id: q.cropCycleId ? undefined : (q.farmBusinessId ?? undefined), crop_cycle_id: q.cropCycleId || undefined, pest_detail_id: q.pestDetailId || undefined, limit: q.limit, offset: q.offset } }),
  )
}
export async function listPestsOfCycle(cropCycleId: string): Promise<PestList> {
  return parsePestList(await api().get('/pest-logs', { query: { crop_cycle_id: cropCycleId, limit: 500 } }))
}
export async function getPest(id: string): Promise<PestRecord> {
  return parsePestRecord(await api().get(`/pest-logs/${encodeURIComponent(id)}`))
}
export async function createPest(body: Record<string, unknown>): Promise<PestRecord> {
  return parsePestRecord(await api().post('/pest-logs', body))
}
export async function patchPest(id: string, body: Record<string, unknown>): Promise<PestRecord> {
  return parsePestRecord(await api().patch(`/pest-logs/${encodeURIComponent(id)}`, body))
}
export async function cancelPest(id: string, reason: string): Promise<PestRecord> {
  return parsePestRecord(await api().post(`/pest-logs/${encodeURIComponent(id)}/cancel`, { reason }))
}
export async function postPhoto(pestLogId: string, file: File, channel: Channel, description: string, idempotencyKey: string): Promise<PestPhoto> {
  const form = new FormData()
  form.append('file', file, file.name)
  form.append('channel', channel)
  // The real backend requires `description` (RESULT-WO-402 PEST-01-08) although the screen spec has no such field: a short default keeps the 1-minute input budget.
  form.append('description', description.trim() !== '' ? description.trim() : DEFAULT_PHOTO_DESCRIPTION)
  return parsePhoto1(await api().postForm(`/pest-logs/${encodeURIComponent(pestLogId)}/photos`, form, { idempotencyKey, timeoutMs: PHOTO_TIMEOUT_MS }))
}
export async function photoBlob(fileId: string): Promise<Blob> {
  return api().getBlob(`/files/${encodeURIComponent(fileId)}`, { timeoutMs: PHOTO_TIMEOUT_MS })
}

/** POST .../ai-advice: no body, no query. Resolves with the advice and whether the earlier one was reused (200). */
export async function requestAdvice(pestLogId: string): Promise<AiView> {
  return parseAdvice(await api().post(`/pest-logs/${encodeURIComponent(pestLogId)}/ai-advice`))
}
export async function getAdvice(responseId: string): Promise<AiView> {
  return parseAdvice(await api().get(`/ai-responses/${encodeURIComponent(responseId)}`))
}
export async function reviewAdvice(responseId: string, body: Record<string, unknown>): Promise<AiView> {
  return parseAdvice(await api().patch(`/ai-responses/${encodeURIComponent(responseId)}/review`, body))
}
export async function reviewHistory(responseId: string): Promise<HistoryItem[]> {
  return parseHistory(await api().get(`/ai-responses/${encodeURIComponent(responseId)}/review-history`))
}
export async function sendFeedback(responseId: string, rating: 'HELPFUL' | 'NOT_HELPFUL', comment: string): Promise<void> {
  const body: Record<string, unknown> = { rating }
  if (comment.trim() !== '') body.comment = comment.trim()
  await api().post(`/ai-responses/${encodeURIComponent(responseId)}/feedback`, body)
}
export async function listPending(farmBusinessId: string | null): Promise<PendingItem[]> {
  return parsePending(await api().get('/approvals/pending', { query: { type: 'PEST_DISEASE_APPROVE', farm_business_id: farmBusinessId ?? undefined } }))
}
