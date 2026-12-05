// @trace FR-PLAN-01 FR-PLAN-02 FR-PLAN-04 FR-PLAN-05
// SCR-PLAN-01/02 API calls (API spec Core v1.26 section 4; backend WO-202/203/211, qa-reviewed in WO-216).
// farm_business_id comes from the active farm (/auth/me, ADR-0162). The plan's assignee label is looked up through the
// assignments of the cycle's field (GET /fields/{id}/assignments, FIELD_ASSIGN): there is no candidate-list endpoint and no
// GET /work-plans/{id} (RESULT-WO-202), so the list row is the detail.
import { useAuthStore } from '@/stores/auth'
import {
  parseCandidates,
  parseCycles,
  parseHistory,
  parseKpi,
  parsePlans,
  parseWorkCodes,
  type Candidate,
  type CycleOption,
  type HistoryRecord,
  type KpiRecord,
  type PlanRecord,
  type WorkCodeOption,
} from './types'

const api = () => useAuthStore().api()

export interface PlanQuery {
  farmBusinessId: string
  cropCycleId?: string
  assigneeId?: string
  from?: string
  to?: string
  status?: string
}

export async function listPlans(q: PlanQuery): Promise<PlanRecord[]> {
  return parsePlans(
    await api().get('/work-plans', {
      query: { farm_business_id: q.farmBusinessId, crop_cycle_id: q.cropCycleId || undefined, assignee_id: q.assigneeId || undefined, from: q.from || undefined, to: q.to || undefined, status: q.status || undefined },
    }),
  )
}
export async function getKpi(cropCycleId: string, farmBusinessId: string): Promise<KpiRecord> {
  return parseKpi(await api().get('/work-plans/kpi', { query: { crop_cycle_id: cropCycleId, farm_business_id: farmBusinessId } }))
}
export async function listHistory(workPlanId: string, farmBusinessId: string): Promise<HistoryRecord[]> {
  return parseHistory(await api().get(`/work-plans/${workPlanId}/history`, { query: { farm_business_id: farmBusinessId } }))
}
export function createPlan(farmBusinessId: string, body: Record<string, unknown>): Promise<unknown> {
  return api().post('/work-plans', body, { query: { farm_business_id: farmBusinessId } })
}
export function patchPlan(workPlanId: string, body: Record<string, unknown>): Promise<unknown> {
  return api().patch(`/work-plans/${workPlanId}`, body)
}
export function cancelPlan(workPlanId: string, reason: string): Promise<unknown> {
  return api().post(`/work-plans/${workPlanId}/cancel`, { reason })
}
export function reassignPlan(workPlanId: string, body: { new_assignee_id: string; reason: string }): Promise<unknown> {
  return api().post(`/work-plans/${workPlanId}/reassign`, body)
}

// ---- lookups ----------------------------------------------------------------------------------------------------------
export async function listCycles(farmBusinessId: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farmBusinessId } }))
}
export async function listWorkCodes(): Promise<WorkCodeOption[]> {
  return parseWorkCodes(await api().get('/work-codes', { query: { selectable: true } }))
}
export async function listFieldAssignments(fieldId: string): Promise<Candidate[]> {
  return parseCandidates(await api().get(`/fields/${fieldId}/assignments`))
}
