// @trace FR-PLAN-06
// "마지막으로 받은 목록" of SCR-NOTIF-01 (spec: 오프라인은 마지막으로 받은 목록 표시). Module memory only (tokens are memory-only too,
// ADR-0160, so a reload needs a login anyway). Notification bodies carry no amount, so nothing sensitive is held.
import type { NotificationRecord } from './types'

const store = new Map<string, NotificationRecord[]>()
export const readCache = (userId: string): NotificationRecord[] | null => {
  const hit = userId ? store.get(userId) : undefined
  return hit ? hit.map((n) => ({ ...n })) : null
}
export function writeCache(userId: string, list: readonly NotificationRecord[]): void {
  if (userId) store.set(userId, list.map((n) => ({ ...n })))
}
export const clearCache = (): void => store.clear()
