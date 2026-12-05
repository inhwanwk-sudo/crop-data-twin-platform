// @trace FR-PLAN-06
// Pure rules of SCR-NOTIF-01 (WO-227): response parsing, filters, relative time, the target screen of a notification.
import { describe, expect, it } from 'vitest'
import { parseNotifications, parsePushConfig, parseSubscriptions } from '@/features/notification/types'
import { filterNotifications, relativeTime, targetFor, typeLabel, unreadCount } from '@/features/notification/rules'
import type { NotificationRecord } from '@/features/notification/types'

const n = (over: Partial<NotificationRecord> = {}): NotificationRecord => ({
  notification_id: 'n1',
  trigger_domain: 'DOM-04',
  notification_type: 'WORK_PLAN_OVERDUE',
  occurred_at: '2027-05-10T00:50:00+00:00',
  message: '파종 작업이 3일 지연되었습니다.',
  delivery_status: 'SENT',
  read_at: null,
  is_read: false,
  related_entity_type: 'work_plan',
  related_entity_id: 'p1',
  related_data: { work_plan_id: 'p1' },
  ...over,
})

describe('parsers (a body of another shape is an error, never an empty list)', () => {
  it('parses the inbox body', () => {
    const list = parseNotifications({ items: [{ ...n(), extra: 1 }] })
    expect(list).toHaveLength(1)
    expect(list[0].notification_id).toBe('n1')
  })
  it('rejects a malformed inbox', () => {
    expect(() => parseNotifications({})).toThrow()
    expect(() => parseNotifications({ items: [{ notification_id: 1 }] })).toThrow()
  })
  it('push config: key or null, nothing else is read', () => {
    expect(parsePushConfig({ vapid_public_key: 'BKey' }).vapid_public_key).toBe('BKey')
    expect(parsePushConfig({ vapid_public_key: null }).vapid_public_key).toBeNull()
    expect(() => parsePushConfig({ vapid_public_key: 5 })).toThrow()
  })
  it('subscriptions: id, push service host, active, created', () => {
    const d = parseSubscriptions({ items: [{ subscription_id: 's1', push_service: 'fcm.googleapis.com', is_active: true, created_at: '2027-05-01T00:00:00+00:00' }] })
    expect(d[0].push_service).toBe('fcm.googleapis.com')
    expect(() => parseSubscriptions({ items: [{ subscription_id: 's1' }] })).toThrow()
  })
})

describe('labels, counts, relative time', () => {
  it('type labels', () => {
    expect(typeLabel('WORK_PLAN_OVERDUE')).toBe('미진행 작업')
    expect(typeLabel('MARKET_RISK_ALERT')).toBe('시장위험')
    expect(typeLabel('SOMETHING')).toBe('알림')
  })
  it('unread count', () => {
    expect(unreadCount([n(), n({ notification_id: 'n2', is_read: true })])).toBe(1)
  })
  it('relative time', () => {
    const now = new Date('2027-05-10T01:00:00Z')
    expect(relativeTime('2027-05-10T00:59:40Z', now)).toBe('방금 전')
    expect(relativeTime('2027-05-10T00:50:00Z', now)).toBe('10분 전')
    expect(relativeTime('2027-05-09T22:00:00Z', now)).toBe('3시간 전')
    expect(relativeTime('2027-05-07T01:00:00Z', now)).toBe('3일 전')
    expect(relativeTime('2027-03-01T01:00:00Z', now)).toBe('2027-03-01')
  })
})

describe('filters (read state, type, period)', () => {
  const list = [
    n({ notification_id: 'a', occurred_at: '2027-05-10T01:00:00+00:00' }),
    n({ notification_id: 'b', is_read: true, read_at: 'x', occurred_at: '2027-05-05T01:00:00+00:00' }),
    n({ notification_id: 'c', notification_type: 'MARKET_RISK_ALERT', trigger_domain: 'DOM-22', occurred_at: '2027-04-01T01:00:00+00:00' }),
  ]
  const ids = (f: Parameters<typeof filterNotifications>[1]) => filterNotifications(list, f).map((x) => x.notification_id)
  it('read state', () => {
    expect(ids({ read: 'all', type: 'all', from: '', to: '' })).toEqual(['a', 'b', 'c'])
    expect(ids({ read: 'unread', type: 'all', from: '', to: '' })).toEqual(['a', 'c'])
    expect(ids({ read: 'read', type: 'all', from: '', to: '' })).toEqual(['b'])
  })
  it('type and period (KST dates, inclusive)', () => {
    expect(ids({ read: 'all', type: 'MARKET_RISK_ALERT', from: '', to: '' })).toEqual(['c'])
    expect(ids({ read: 'all', type: 'all', from: '2027-05-01', to: '2027-05-10' })).toEqual(['a', 'b'])
    expect(ids({ read: 'all', type: 'all', from: '2027-05-06', to: '' })).toEqual(['a'])
  })
})

describe('target screen of a notification (ADR-0052, ADR-0057: never a screen the user cannot open)', () => {
  const can = (...codes: string[]) => (c: string) => codes.includes(c)
  it('plan managers open SCR-PLAN-01', () => {
    expect(targetFor(n(), can('WORK_PLAN_VIEW', 'WORK_PLAN_CREATE'))).toEqual({ kind: 'path', path: '/work-plans' })
  })
  it('a field worker (WORK_PLAN_VIEW only) opens SCR-HOME-M-01', () => {
    expect(targetFor(n(), can('WORK_PLAN_VIEW'))).toEqual({ kind: 'path', path: '/m/home' })
  })
  it('no plan permission: blocked with a reason', () => {
    expect(targetFor(n(), can()).kind).toBe('blocked')
  })
  // WO-428 (ADR-0075 lifted for the market-risk alert, RESULT-WO-427 section 6-1): the alert opens SCR-RISK-M-01 with ?notification_id=.
  // Replaces the former case 'market risk is MVP-Extended: blocked with the Extended note' (original assertion: kind 'blocked', reason containing 'Extended 단계에서 활성화').
  it('market risk opens SCR-RISK-M-01 with the notification id when the user holds MARKET_RISK_VIEW', () => {
    const t = targetFor(n({ notification_id: 'n9', notification_type: 'MARKET_RISK_ALERT', related_entity_id: 'r1' }), can('MARKET_RISK_VIEW'))
    expect(t).toEqual({ kind: 'path', path: '/m/market-risks/r1?notification_id=n9' })
  })
  it('market risk does not depend on the plan permissions', () => {
    expect(targetFor(n({ notification_type: 'MARKET_RISK_ALERT', related_entity_id: 'r1' }), can('MARKET_RISK_VIEW')).kind).toBe('path')
    expect(targetFor(n({ notification_type: 'MARKET_RISK_ALERT', related_entity_id: 'r1' }), can('WORK_PLAN_VIEW', 'WORK_PLAN_CREATE')).kind).toBe('blocked')
  })
  it('market risk without MARKET_RISK_VIEW is blocked with the permission reason, not the Extended note', () => {
    const t = targetFor(n({ notification_type: 'MARKET_RISK_ALERT', related_entity_id: 'r1' }), can('WORK_PLAN_VIEW'))
    expect(t).toEqual({ kind: 'blocked', reason: '이 알림의 화면을 열 권한이 없습니다.' })
  })
  it('market risk without a related record id is blocked', () => {
    expect(targetFor(n({ notification_type: 'MARKET_RISK_ALERT', related_entity_id: null }), can('MARKET_RISK_VIEW')).kind).toBe('blocked')
  })
  it('the record id is path-encoded', () => {
    const t = targetFor(n({ notification_id: 'a b', notification_type: 'MARKET_RISK_ALERT', related_entity_id: 'x/y' }), can('MARKET_RISK_VIEW'))
    expect(t).toEqual({ kind: 'path', path: '/m/market-risks/x%2Fy?notification_id=a%20b' })
  })
})
