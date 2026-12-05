// @trace FR-PLAN-06 FR-RISK-04
// Pure rules of SCR-NOTIF-01 (screen spec Core v1.33): labels, relative time, filters (A-10: 읽음 여부·유형·기간), the target
// screen of a notification (ADR-0052: trigger domain decides; ADR-0057/0061: never lead to a screen the user cannot open).
import type { NotificationRecord } from './types'

export const TYPE_WORK_PLAN_OVERDUE = 'WORK_PLAN_OVERDUE'
export const TYPE_MARKET_RISK = 'MARKET_RISK_ALERT'

export function typeLabel(type: string): string {
  if (type === TYPE_WORK_PLAN_OVERDUE) return '미진행 작업'
  if (type === TYPE_MARKET_RISK) return '시장위험'
  return '알림'
}

export const unreadCount = (list: readonly NotificationRecord[]): number => list.filter((n) => !n.is_read).length

const KST_MS = 9 * 3_600_000
/** `YYYY-MM-DD` of an instant in Asia/Seoul. */
export const kstDate = (iso: string): string => new Date(new Date(iso).getTime() + KST_MS).toISOString().slice(0, 10)

/** Spec: 상대시간 표시(예: 10분 전). Older than a week falls back to the date. */
export function relativeTime(iso: string, now: Date = new Date()): string {
  const diff = now.getTime() - new Date(iso).getTime()
  if (Number.isNaN(diff)) return ''
  const min = Math.floor(diff / 60_000)
  if (min < 1) return '방금 전'
  if (min < 60) return `${min}분 전`
  const hours = Math.floor(min / 60)
  if (hours < 24) return `${hours}시간 전`
  const days = Math.floor(hours / 24)
  if (days < 7) return `${days}일 전`
  return kstDate(iso)
}

export interface NotificationFilter {
  read: 'all' | 'unread' | 'read'
  type: 'all' | string
  /** `YYYY-MM-DD` KST, inclusive; empty = open. */
  from: string
  to: string
}
export const EMPTY_FILTER: NotificationFilter = { read: 'all', type: 'all', from: '', to: '' }

export function filterNotifications(list: readonly NotificationRecord[], f: NotificationFilter): NotificationRecord[] {
  return list.filter((n) => {
    if (f.read === 'unread' && n.is_read) return false
    if (f.read === 'read' && !n.is_read) return false
    if (f.type !== 'all' && n.notification_type !== f.type) return false
    const day = kstDate(n.occurred_at)
    if (f.from && day < f.from) return false
    if (f.to && day > f.to) return false
    return true
  })
}

export type Target = { kind: 'path'; path: string } | { kind: 'blocked'; reason: string }

export const NO_PERMISSION_REASON = '이 알림의 화면을 열 권한이 없습니다.'
export const NO_RECORD_REASON = '이 알림이 가리키는 시장위험 기록을 찾을 수 없습니다.'

/**
 * Where "알림 열기" leads. Plan notifications: plan managers (WORK_PLAN_VIEW plus a management permission, the guard of
 * SCR-PLAN-01) open the plan list; other plan viewers (FIELD_WORKER) open SCR-HOME-M-01. Market risk (WO-428; the MVP-Extended block of
 * ADR-0075 is lifted for this alert): users with MARKET_RISK_VIEW open SCR-RISK-M-01 of the record (related_entity_id = risk_id) with
 * ?notification_id=; without the permission or without a record id the alert stays readable but cannot be opened.
 */
export function targetFor(n: NotificationRecord, can: (code: string) => boolean): Target {
  if (n.notification_type === TYPE_MARKET_RISK) {
    if (!can('MARKET_RISK_VIEW')) return { kind: 'blocked', reason: NO_PERMISSION_REASON }
    if (!n.related_entity_id) return { kind: 'blocked', reason: NO_RECORD_REASON }
    return { kind: 'path', path: `/m/market-risks/${encodeURIComponent(n.related_entity_id)}?notification_id=${encodeURIComponent(n.notification_id)}` }
  }
  if (!can('WORK_PLAN_VIEW')) return { kind: 'blocked', reason: NO_PERMISSION_REASON }
  const manager = can('WORK_PLAN_CREATE') || can('WORK_PLAN_UPDATE') || can('WORK_PLAN_REASSIGN')
  return { kind: 'path', path: manager ? '/work-plans' : '/m/home' }
}
