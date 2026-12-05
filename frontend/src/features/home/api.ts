// @trace FR-PLAN-04 FR-PLAN-06 FR-AUTH-04
// SCR-HOME-M-01 API calls (API spec Core v1.26 section 4): today's plans of the user, overdue plans, KPI of a cycle.
// Money fields are never requested or shown (FIELD_WORKER: the server also leaves expected_cost_amount out).
import { useAuthStore } from '@/stores/auth'
import { getKpi, listCycles } from '@/features/work_plan/api'
import { parseOverdue, parsePlans, type CycleOption, type KpiRecord, type OverdueRecord, type PlanRecord } from '@/features/work_plan/types'

const api = () => useAuthStore().api()

export async function listTodayPlans(farmBusinessId: string, day: string, assigneeId: string): Promise<PlanRecord[]> {
  return parsePlans(await api().get('/work-plans', { query: { farm_business_id: farmBusinessId, planned_date: day, assignee_id: assigneeId } }))
}
export async function listOverdue(farmBusinessId: string): Promise<OverdueRecord[]> {
  return parseOverdue(await api().get('/work-plans/overdue', { query: { farm_business_id: farmBusinessId } }))
}
export { getKpi, listCycles }
export type { CycleOption, KpiRecord }
