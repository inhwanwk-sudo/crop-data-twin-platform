// @trace FR-WORK-05 FR-WORK-06 FR-WORK-07 FR-WORK-08 FR-WORK-10
// SCR-WORK-01/02 API calls (API spec Core v1.26 section 5; backend WO-203/209/210, qa-reviewed in WO-216). The active farm
// (/auth/me, ADR-0162) is passed as farm_business_id. The usage lists and corrections of material/labor/equipment come from their own
// features (WO-225/226/228). Photo bytes go through ./files.ts.
import { useAuthStore } from '@/stores/auth'
import { fetchPhotoBlob, postPhoto } from './files'
import { parseCascadeResult, parseCycles, parseHistory, parseLog, parseLogs, parsePhoto, parsePhotos, type Cascade, type CycleOption, type HistoryRecord, type Photo, type WorkLog } from './types'

const api = () => useAuthStore().api()
const farmQ = (farm: string | null) => ({ farm_business_id: farm ?? undefined })

export interface LogQuery {
  farmBusinessId: string
  cropCycleId?: string
  logDate?: string
  syncStatus?: string
  /** QA-D-057: include_cancelled=true, WORK_PLAN_UPDATE holders only (the server answers 403 otherwise). */
  includeCancelled?: boolean
}
export async function listLogs(q: LogQuery): Promise<WorkLog[]> {
  return parseLogs(await api().get('/work-logs', { query: { farm_business_id: q.farmBusinessId, crop_cycle_id: q.cropCycleId || undefined, log_date: q.logDate || undefined, sync_status: q.syncStatus || undefined, include_cancelled: q.includeCancelled ? 'true' : undefined } }))
}
export async function getLog(workLogId: string, farm: string | null): Promise<WorkLog> {
  return parseLog(await api().get(`/work-logs/${workLogId}`, { query: farmQ(farm) }))
}
export async function patchLog(workLogId: string, body: Record<string, unknown>, farm: string | null): Promise<WorkLog> {
  return parseLog(await api().patch(`/work-logs/${workLogId}`, body, { query: farmQ(farm) }))
}
export async function cancelLog(workLogId: string, reason: string, expectedUpdatedAt: string, farm: string | null): Promise<{ log: WorkLog; cascade: Cascade }> {
  const body: Record<string, unknown> = { reason }
  if (expectedUpdatedAt) body.expected_updated_at = expectedUpdatedAt
  return parseCascadeResult(await api().post(`/work-logs/${workLogId}/cancel`, body, { query: farmQ(farm) }))
}
export async function resolveConflict(workLogId: string, resolution: 'KEEP_LOCAL' | 'KEEP_SERVER', reason: string, expectedUpdatedAt: string, farm: string | null): Promise<WorkLog> {
  const body: Record<string, unknown> = { resolution }
  if (reason.trim() !== '') body.reason = reason.trim()
  if (expectedUpdatedAt) body.expected_updated_at = expectedUpdatedAt
  return parseLog(await api().post(`/work-logs/${workLogId}/resolve-conflict`, body, { query: farmQ(farm) }))
}
export async function listHistory(workLogId: string, farm: string | null): Promise<HistoryRecord[]> {
  return parseHistory(await api().get(`/work-logs/${workLogId}/history`, { query: farmQ(farm) }))
}

export async function listPhotos(workLogId: string, farm: string | null): Promise<Photo[]> {
  return parsePhotos(await api().get(`/work-logs/${workLogId}/photos`, { query: farmQ(farm) }))
}
export async function uploadPcPhoto(workLogId: string, file: File, description: string, farm: string | null): Promise<Photo> {
  return parsePhoto(await postPhoto(workLogId, file, 'PC', description, farm))
}
export async function cancelPhoto(workLogId: string, fileId: string, reason: string, farm: string | null): Promise<void> {
  await api().post(`/work-logs/${workLogId}/photos/${fileId}/cancel`, { reason }, { query: farmQ(farm) })
}
export const photoBlob = fetchPhotoBlob

export async function listCycles(farm: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farm } }))
}
