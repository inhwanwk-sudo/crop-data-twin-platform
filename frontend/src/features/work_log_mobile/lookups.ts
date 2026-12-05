// @trace FR-WORK-01 FR-WORK-02 FR-WORK-03 FR-WORK-05 FR-PLAN-03
// Pick lists of SCR-WORK-M-01 (cycles, work codes, open plans, equipment codes). Each list is read online and stored in IndexedDB
// (`cache`), so the form still opens with the LAST RECEIVED lists when the network is gone ("오프라인에서 계획 목록은 마지막 조회본").
// No price, cost or amount field is read or kept: the plan rows are cut down to what the form shows.
import { listAllByGroup } from '@/features/master/api'
import { listCycles, listPlans, listWorkCodes } from '@/features/work_plan/api'
import type { CycleOption, WorkCodeOption } from '@/features/work_plan/types'
import { getStore } from '@/offline/service'

export interface PlanOption {
  work_plan_id: string
  crop_cycle_id: string
  work_code_id: string
  work_name: string
  planned_date: string
  target_quantity: number | null
  target_unit: string | null
  status: string
}
export interface EquipmentOption {
  detail_id: string
  detail_name: string
}

export interface Lookups {
  cycles: CycleOption[]
  workCodes: WorkCodeOption[]
  plans: PlanOption[]
  equipment: EquipmentOption[]
  /** At least one list is the stored copy (the network or the API did not answer). */
  fromCache: boolean
  /** A list that neither the API nor the cache could give. */
  missing: string[]
}

export interface LookupWant {
  farmId: string
  owner: string
  plans: boolean
  equipment: boolean
}

/** Cycles a work log can still be written for (the server decides the rest: closed / cancelled / failed answer 409). */
export const OPEN_CYCLE = (c: CycleOption): boolean => c.status !== 'CLOSED' && c.status !== 'CANCELLED' && c.status !== 'FAILED'

async function viaCache<T>(key: string, fetcher: () => Promise<T>, fell: { cache: boolean }): Promise<T | null> {
  const s = getStore()
  try {
    const fresh = await fetcher()
    await s.setCache(key, fresh)
    return fresh
  } catch {
    const old = await s.getCache<T>(key)
    if (old !== undefined) {
      fell.cache = true
      return old
    }
    return null
  }
}

export async function loadLookups(want: LookupWant): Promise<Lookups> {
  const k = (n: string) => `lookup:${want.owner}:${want.farmId}:${n}`
  const fell = { cache: false }
  const missing: string[] = []
  const [cycles, codes, plans, equipment] = await Promise.all([
    viaCache(k('cycles'), () => listCycles(want.farmId), fell),
    viaCache(k('work-codes'), () => listWorkCodes(), fell),
    want.plans
      ? viaCache(
          k('plans'),
          async () =>
            (await listPlans({ farmBusinessId: want.farmId }))
              .filter((p) => p.status === 'PLANNED' || p.status === 'DELAYED')
              .map<PlanOption>((p) => ({
                work_plan_id: p.work_plan_id,
                crop_cycle_id: p.crop_cycle_id,
                work_code_id: p.work_code_id,
                work_name: p.work_name ?? p.work_code ?? '',
                planned_date: p.planned_date,
                target_quantity: p.target_quantity,
                target_unit: p.target_unit,
                status: p.status,
              })),
          fell,
        )
      : Promise.resolve([] as PlanOption[]),
    want.equipment
      ? viaCache(
          k('equipment'),
          async () =>
            (await listAllByGroup('EQUIPMENT_TYPE'))
              .filter((d) => d.parent_detail_id !== null && d.is_active && d.review_status !== 'DEPRECATED')
              .map<EquipmentOption>((d) => ({ detail_id: d.detail_id, detail_name: d.detail_name })),
          fell,
        )
      : Promise.resolve([] as EquipmentOption[]),
  ])
  if (cycles === null) missing.push('작형')
  if (codes === null) missing.push('작업코드')
  if (want.plans && plans === null) missing.push('작업계획')
  if (want.equipment && equipment === null) missing.push('장비 코드')
  return {
    cycles: (cycles ?? []).filter(OPEN_CYCLE),
    workCodes: codes ?? [],
    plans: plans ?? [],
    equipment: equipment ?? [],
    fromCache: fell.cache,
    missing,
  }
}

const lastKey = (owner: string, farmId: string) => `last_cycle:${owner}:${farmId}`
/** "최근 사용 작형으로 사전입력" (spec header): the cycle of the last saved entry. */
export const readLastCycle = (owner: string, farmId: string): Promise<string | undefined> => getStore().getCache<string>(lastKey(owner, farmId))
export const writeLastCycle = (owner: string, farmId: string, cycleId: string): Promise<void> => getStore().setCache(lastKey(owner, farmId), cycleId)
