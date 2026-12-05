// @trace FR-DISASTER-01 FR-DISASTER-02 FR-DISASTER-04 FR-DISASTER-05
// Disaster API calls (API spec Extended v1.10 section 3; backend WO-404, qa-reviewed in WO-416). ONLINE ONLY (ADR-0065): no outbox. Registration is multipart through
// `ApiClient.postForm` (no Idempotency-Key API: the screen prevents double sends and looks for the stored record before a retry); the photo upload carries one
// Idempotency-Key per user action (ADR-0177 #1). Everything goes through the shared client (bearer, refresh, standard errors); no direct fetch.
import { useAuthStore } from '@/stores/auth'
import { listSelectableByGroup } from '@/features/master/api'
import { parseCycles, parseList, parseLog, parseLoss, parsePhoto, type CycleOption, type DisasterList, type DisasterLog, type Loss, type Photo } from './types'
import type { CodeLike } from './rules'

const api = () => useAuthStore().api()
const TIMEOUT_MS = 60_000

export interface ListFilter {
  cropCycleId?: string
  ongoing?: boolean
  /** Money roles only: a field worker's request never carries it (the server answers 403). */
  lossMissing?: boolean
  disasterDetailId?: string
  dateFrom?: string
  dateTo?: string
}

export async function listCycles(farmBusinessId: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farmBusinessId } }))
}
/** DISASTER_TYPE codes (Core /code-details?selectable=true): groups + details. */
export async function loadCodes(): Promise<CodeLike[]> {
  return (await listSelectableByGroup('DISASTER_TYPE')).map((d) => ({ detail_id: d.detail_id, parent_detail_id: d.parent_detail_id, detail_code: d.detail_code, detail_name: d.detail_name }))
}
export async function listLogs(farmBusinessId: string, f: ListFilter, showMoney: boolean): Promise<DisasterList> {
  const query: Record<string, string | boolean | undefined> = {
    farm_business_id: farmBusinessId,
    crop_cycle_id: f.cropCycleId || undefined,
    ongoing: f.ongoing ? true : undefined,
    loss_missing: showMoney && f.lossMissing ? true : undefined,
    disaster_detail_id: f.disasterDetailId || undefined,
    date_from: f.dateFrom || undefined,
    date_to: f.dateTo || undefined,
  }
  return parseList(await api().get('/disaster-logs', { query, timeoutMs: TIMEOUT_MS }), showMoney)
}
export async function listCycleLogs(cropCycleId: string, farmBusinessId: string, showMoney: boolean): Promise<DisasterList> {
  return listLogs(farmBusinessId, { cropCycleId }, showMoney)
}
export async function getLog(id: string, showMoney: boolean): Promise<DisasterLog> {
  return parseLog(await api().get(`/disaster-logs/${encodeURIComponent(id)}`, { timeoutMs: TIMEOUT_MS }), showMoney)
}
export async function createLog(form: FormData, showMoney: boolean): Promise<DisasterLog> {
  return parseLog(await api().postForm('/disaster-logs', form, { timeoutMs: TIMEOUT_MS }), showMoney)
}
export async function patchLog(id: string, body: Record<string, unknown>, showMoney: boolean): Promise<DisasterLog> {
  return parseLog(await api().patch(`/disaster-logs/${encodeURIComponent(id)}`, body, { timeoutMs: TIMEOUT_MS }), showMoney)
}
export async function cancelLog(id: string, reason: string, showMoney: boolean): Promise<DisasterLog> {
  return parseLog(await api().post(`/disaster-logs/${encodeURIComponent(id)}/cancel`, { reason }, { timeoutMs: TIMEOUT_MS }), showMoney)
}
/** One photo, channel PC, description required by the server; `key` = the Idempotency-Key of this user action (a retry passes the same one). */
export async function addPhoto(id: string, file: File, description: string, key: string): Promise<Photo> {
  const form = new FormData()
  form.append('file', file, file.name)
  form.append('channel', 'PC')
  form.append('description', description.trim())
  return parsePhoto(await api().postForm(`/disaster-logs/${encodeURIComponent(id)}/evidence-photos`, form, { idempotencyKey: key, timeoutMs: TIMEOUT_MS }))
}
/** `GET /files/{file_id}`: the id is the only handle; an <img src> cannot carry the token, hence the Blob. */
export function photoBlob(fileId: string): Promise<Blob> {
  return api().getBlob(`/files/${encodeURIComponent(fileId)}`, { timeoutMs: TIMEOUT_MS })
}
export async function getLoss(cropCycleId: string): Promise<Loss> {
  return parseLoss(await api().get(`/crop-cycles/${encodeURIComponent(cropCycleId)}/disaster-loss`, { timeoutMs: TIMEOUT_MS }))
}
