// @trace FR-CYCLE-01 FR-CYCLE-02 FR-CYCLE-03 FR-CYCLE-04 FR-CYCLE-05 FR-CYCLE-06 FR-CYCLE-07 FR-CYCLE-08
// SCR-CYCLE-01/02 API calls (API spec Core v1.26 section 3; backend WO-201 passed qa review WO-216). The account comes
// from the active farm of the user (/auth/me, ADR-0162): the list and the create call name it, the calls on one cycle do
// not (the cycle decides). The id is composed by the server (ADR-0050) and only ever read here.
import { useAuthStore } from '@/stores/auth'
import type { CreateBody, TargetPatch } from './rules'
import { parseCycle, parseCycles, parseHistory, type CycleRecord, type CycleStatus, type HistoryRecord } from './types'

const api = () => useAuthStore().api()
const seg = (id: string) => encodeURIComponent(id)

export interface CycleFilter {
  status?: CycleStatus | ''
  field_id?: string
  crop_id?: string
}

export async function listCycles(farmBusinessId: string, filter: CycleFilter = {}): Promise<CycleRecord[]> {
  return parseCycles(
    await api().get('/crop-cycles', {
      query: { farm_business_id: farmBusinessId, status: filter.status || undefined, field_id: filter.field_id || undefined, crop_id: filter.crop_id || undefined },
    }),
  )
}

export async function getCycle(cycleId: string): Promise<CycleRecord> {
  return parseCycle(await api().get(`/crop-cycles/${seg(cycleId)}`))
}

export async function createCycle(farmBusinessId: string, body: CreateBody): Promise<CycleRecord> {
  return parseCycle(await api().post('/crop-cycles', body, { query: { farm_business_id: farmBusinessId } }))
}

export async function patchCycle(cycleId: string, body: TargetPatch): Promise<CycleRecord> {
  return parseCycle(await api().patch(`/crop-cycles/${seg(cycleId)}`, body))
}

export async function transitionCycle(cycleId: string, newStatus: CycleStatus, reason: string): Promise<CycleRecord> {
  return parseCycle(await api().post(`/crop-cycles/${seg(cycleId)}/transitions`, { new_status: newStatus, reason }))
}

export async function getHistory(cycleId: string): Promise<HistoryRecord[]> {
  return parseHistory(await api().get(`/crop-cycles/${seg(cycleId)}/history`))
}
