// @trace FR-PLAN-04
// "마지막으로 받은 계획" of SCR-HOME-M-01 (spec: 네트워크 단절 → 마지막으로 받은 계획 표시). Module memory only: tokens are memory-only
// too (nothing is persisted to web storage, ADR-0160), so a reload needs a login anyway; the cache covers leaving and re-entering
// the screen, or a failed refresh, without network. It holds plans without any money field (FIELD_WORKER never receives cost).
import type { KpiRecord, OverdueRecord, PlanRecord } from '@/features/work_plan/types'

export interface HomeSnapshot {
  today: PlanRecord[]
  overdue: OverdueRecord[]
  kpis: KpiRecord[]
  /** ISO time the data was received. */
  receivedAt: string
}

const store = new Map<string, HomeSnapshot>()
export const cacheKey = (farm: string, user: string, day: string): string => `${farm}|${user}|${day}`
export const readSnapshot = (key: string): HomeSnapshot | null => store.get(key) ?? null
export function writeSnapshot(key: string, s: HomeSnapshot): void {
  store.set(key, s)
}
export const clearSnapshots = (): void => store.clear()
/** HH:MM of the receive time in Asia/Seoul for the offline note. */
export function receivedText(iso: string): string {
  return new Date(new Date(iso).getTime() + 9 * 3_600_000).toISOString().slice(11, 16)
}
