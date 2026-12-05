// @trace FR-COST-01 FR-COST-03 FR-COST-04 FR-COST-05 FR-COST-06 FR-COST-07 FR-COST-08 FR-COST-09 FR-EQUIP-03
// SCR-COST-01/02 API calls (API spec Core v1.26 section 9; backend WO-301/302, qa-reviewed WO-316). Writes are money requests: the caller passes the
// Idempotency-Key of the user intent. farm_business_id = active farm.
import { listSelectableByGroup } from '@/features/master/api'
import { getCostSummary as getMaterialSummary } from '@/features/material/api'
import { getCostSummary as getLaborSummary } from '@/features/labor/api'
import { getSummary as getEquipmentSummary } from '@/features/equipment/api'
import { useAuthStore } from '@/stores/auth'
import { parseCostList, parseCostRow, parseCycles, parseGroup, parseHolding, parseSummary, type AllocationGroup, type CostList, type CostRow, type CostSummary, type CycleOption, type HoldingSummary } from './types'
import type { CodeNode } from './rules'

const api = () => useAuthStore().api()

export interface ListFilter {
  date_from?: string
  date_to?: string
  cost_category?: string
  recognition_basis?: string
  include_cancelled?: boolean
}
export async function listCosts(cycle: string, farm: string, f: ListFilter = {}): Promise<CostList> {
  return parseCostList(
    await api().get('/cost-logs', {
      query: {
        crop_cycle_id: cycle,
        farm_business_id: farm,
        limit: 500,
        date_from: f.date_from || undefined,
        date_to: f.date_to || undefined,
        cost_category: f.cost_category || undefined,
        recognition_basis: f.recognition_basis || undefined,
        include_cancelled: f.include_cancelled ? true : undefined,
      },
    }),
  )
}
export async function getSummary(cycle: string, farm: string, basis: 'CASH' | 'MANAGEMENT'): Promise<CostSummary> {
  return parseSummary(await api().get('/cost-logs/summary', { query: { crop_cycle_id: cycle, farm_business_id: farm, basis } }))
}
export async function listCycles(farm: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farm } }))
}
const node = (x: { detail_id: string; parent_detail_id: string | null; detail_code: string; detail_name: string; is_active: boolean }): CodeNode => ({
  detail_id: x.detail_id,
  parent_detail_id: x.parent_detail_id,
  detail_code: x.detail_code,
  detail_name: x.detail_name,
  is_active: x.is_active,
})
/** COST_CATEGORY master codes (classes without parent, items with parent; the five equipment items two levels down). Needs CODE_MASTER_VIEW. */
export async function listCostCodes(): Promise<CodeNode[]> {
  return (await listSelectableByGroup('COST_CATEGORY')).map(node)
}
export async function listEquipmentTypes(): Promise<CodeNode[]> {
  return (await listSelectableByGroup('EQUIPMENT_TYPE')).map(node)
}

const money = (key: string) => ({ idempotencyKey: key })
export async function createCost(body: Record<string, unknown>, key: string): Promise<CostRow> {
  return parseCostRow(await api().post('/cost-logs', body, money(key)))
}
export async function patchCost(id: string, body: Record<string, unknown>, key: string): Promise<CostRow> {
  return parseCostRow(await api().patch(`/cost-logs/${encodeURIComponent(id)}`, body, money(key)))
}
export async function cancelCost(id: string, body: Record<string, unknown>, key: string): Promise<CostRow> {
  return parseCostRow(await api().post(`/cost-logs/${encodeURIComponent(id)}/cancel`, body, money(key)))
}
export async function createAllocation(body: Record<string, unknown>, key: string): Promise<AllocationGroup> {
  return parseGroup(await api().post('/cost-logs/allocations', body, money(key)))
}
export async function reallocate(groupId: string, body: Record<string, unknown>, key: string): Promise<AllocationGroup> {
  return parseGroup(await api().put(`/cost-logs/allocations/${encodeURIComponent(groupId)}`, body, money(key)))
}
export async function cancelAllocation(groupId: string, body: Record<string, unknown>, key: string): Promise<AllocationGroup> {
  return parseGroup(await api().post(`/cost-logs/allocations/${encodeURIComponent(groupId)}/cancel`, body, money(key)))
}
export async function createSubsidy(body: Record<string, unknown>, key: string): Promise<CostRow> {
  return parseCostRow(await api().post('/cost-logs/subsidies', body, money(key)))
}

/** FR-EQUIP-03: holding costs of one machine (or all) and a period, account level (no crop cycle). */
export async function getHolding(farm: string, q: { equipment_code_id?: string; period_from?: string; period_to?: string } = {}): Promise<HoldingSummary> {
  return parseHolding(
    await api().get('/equipment/cost-summary', {
      query: { farm_business_id: farm, equipment_code_id: q.equipment_code_id || undefined, period_from: q.period_from || undefined, period_to: q.period_to || undefined },
    }),
  )
}

// The three automatic summaries of SCR-COST-01 are the owners' calls (material / labor / equipment features), reused as they are.
export { getMaterialSummary, getLaborSummary, getEquipmentSummary }
