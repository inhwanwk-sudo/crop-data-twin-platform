// @trace FR-GROW-01 FR-GROW-02 FR-GROW-03 FR-GROW-04
// Growth-survey API calls (API spec Extended v1.10 section 1; backend WO-401, qa-checked in WO-416). Online only (ADR-0065): no outbox. None of these is an Idempotency-Key API of
// 0.5.3 except the photo upload (ADR-0177 #1 applied to the Extended photos): a new key per photo, the same key for the retry of that photo. ApiClient only, no fetch.
import { getCloseStatus } from '@/features/close_period/api'
import { useAuthStore } from '@/stores/auth'
import {
  parseCycles,
  parseObservation,
  parseObservationList,
  parsePhoto1,
  parseStages,
  parseSummary,
  type CycleOption,
  type GrowthObservation,
  type GrowthPhoto,
  type GrowthSummary,
  type ObservationList,
  type StageList,
} from './types'
import { DEFAULT_PHOTO_DESCRIPTION } from './rules'

const api = () => useAuthStore().api()
const PHOTO_TIMEOUT_MS = 60_000

export async function listCycles(farmBusinessId: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farmBusinessId } }))
}
export async function listStages(farmBusinessId: string | null): Promise<StageList> {
  return parseStages(await api().get('/growth-stages', { query: { farm_business_id: farmBusinessId ?? undefined } }))
}
export async function listObservations(q: { farmBusinessId: string | null; cropCycleId?: string; from?: string; to?: string; limit?: number; offset?: number }): Promise<ObservationList> {
  return parseObservationList(
    await api().get('/growth-observations', {
      query: { farm_business_id: q.cropCycleId ? undefined : (q.farmBusinessId ?? undefined), crop_cycle_id: q.cropCycleId || undefined, from: q.from || undefined, to: q.to || undefined, limit: q.limit, offset: q.offset },
    }),
  )
}
export async function listObservationsOfCycle(cropCycleId: string): Promise<ObservationList> {
  return parseObservationList(await api().get('/growth-observations', { query: { crop_cycle_id: cropCycleId, limit: 500 } }))
}
export async function getObservation(id: string): Promise<GrowthObservation> {
  return parseObservation(await api().get(`/growth-observations/${encodeURIComponent(id)}`))
}
export async function createObservation(body: Record<string, unknown>): Promise<GrowthObservation> {
  return parseObservation(await api().post('/growth-observations', body))
}
export async function patchObservation(id: string, body: Record<string, unknown>): Promise<GrowthObservation> {
  return parseObservation(await api().patch(`/growth-observations/${encodeURIComponent(id)}`, body))
}
export async function cancelObservation(id: string, reason: string): Promise<GrowthObservation> {
  return parseObservation(await api().post(`/growth-observations/${encodeURIComponent(id)}/cancel`, { reason }))
}
export async function postPhoto(observationId: string, file: File, channel: 'MOBILE' | 'PC', description: string, idempotencyKey: string): Promise<GrowthPhoto> {
  const form = new FormData()
  form.append('file', file, file.name)
  form.append('channel', channel)
  // The real backend requires `description` (RESULT-WO-401) although the screen spec has no such field: a short default keeps the 1-minute input budget (same rule as WO-422).
  form.append('description', description.trim() !== '' ? description.trim() : DEFAULT_PHOTO_DESCRIPTION)
  return parsePhoto1(await api().postForm(`/growth-observations/${encodeURIComponent(observationId)}/photos`, form, { idempotencyKey, timeoutMs: PHOTO_TIMEOUT_MS }))
}
export async function photoBlob(fileId: string): Promise<Blob> {
  return api().getBlob(`/files/${encodeURIComponent(fileId)}`, { timeoutMs: PHOTO_TIMEOUT_MS })
}
export async function getSummary(cropCycleId: string): Promise<GrowthSummary> {
  return parseSummary(await api().get(`/crop-cycles/${encodeURIComponent(cropCycleId)}/growth-summary`))
}
/** Is the month closed for this farm (ADR-0177 #2)? Best effort: the server's 409 stays the judge, a failure means 'unknown' (= not blocked). */
export async function isMonthClosed(farmBusinessId: string, month: string, cropCycleId: string): Promise<boolean> {
  try {
    const s = await getCloseStatus(farmBusinessId, month)
    return s.monthly_closed || s.season_closed_cycles.some((c) => c.crop_cycle_id === cropCycleId)
  } catch {
    return false
  }
}
