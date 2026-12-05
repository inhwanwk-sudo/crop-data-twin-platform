// @trace FR-WORK-07
// API calls of the correction mode (API spec Core v1.26 section 5): the same endpoints the admin screen uses, through the shared client.
import { useAuthStore } from '@/stores/auth'
import { parseLog, parseLogs, type WorkLog } from '@/features/work_log_admin/types'

const api = () => useAuthStore().api()

export async function listMyLogs(farmId: string): Promise<WorkLog[]> {
  return parseLogs(await api().get('/work-logs', { query: { farm_business_id: farmId || undefined } }))
}
export async function getLog(workLogId: string, farmId: string): Promise<WorkLog> {
  return parseLog(await api().get(`/work-logs/${encodeURIComponent(workLogId)}`, { query: { farm_business_id: farmId || undefined } }))
}
export async function correctLog(workLogId: string, farmId: string, body: { details: string; reason: string }, updatedAt: string): Promise<WorkLog> {
  const payload: Record<string, unknown> = { ...body }
  if (updatedAt) payload.expected_updated_at = updatedAt
  return parseLog(await api().patch(`/work-logs/${encodeURIComponent(workLogId)}`, payload, { query: { farm_business_id: farmId || undefined } }))
}
