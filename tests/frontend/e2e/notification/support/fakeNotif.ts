// Network-boundary fake of the notification / push API for the MOCK-mode E2E of WO-227 (SCR-NOTIF-01, SCR-NOTIF-M-02), plus a
// browser-side stub of Notification / PushManager / service worker. It follows API spec Core v1.26 section 15 and the real
// backend behaviour recorded in RESULT-WO-211 / RESULT-WO-209b: own rows only, PATCH read keeps the first read time, push-config
// answers vapid_public_key (null = not configured), POST /me/push-subscriptions accepts https public endpoints only (400 without
// echoing the input, 201 new / 200 known), the list returns subscription_id / push_service (host only) / is_active / created_at,
// DELETE answers 204 and only deactivates. MOCK: nothing here is the real backend or a real push service (never called).
import type { Page } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'

export type { RoleCode }

export const NOW_ISO = '2027-05-10T10:00:00+09:00'
export const VAPID_KEY = 'BNcRdreALRFXTkOOUHK1EtK2wtaz5Ry4YfYCA_0QTpQtUbVlUls0VJXg7A8u-Ts1XbjhazAkj7I99e8QcYP7DkM'
/** Secret-like values of the stubbed browser subscription: they must never reach the page text or the console. */
export const STUB_ENDPOINT = 'https://push.example.test/send/SECRET-ENDPOINT-TOKEN-9f3a'
export const STUB_P256DH = 'BSTUBP256DHKEYVALUE'
export const STUB_AUTH = 'STUBAUTHSECRET'

export interface FNotification {
  notification_id: string
  trigger_domain: string
  notification_type: string
  related_entity_type: string | null
  related_entity_id: string | null
  field_id: string | null
  occurred_at: string
  message: string
  related_data: Record<string, unknown> | null
  delivery_status: string
  read_at: string | null
  sent_at: string | null
  resolved: boolean
  is_read: boolean
}
export interface FSub {
  subscription_id: string
  push_service: string
  is_active: boolean
  created_at: string
}

const nid = (n: number) => `70000000-0000-4000-8000-${String(n).padStart(12, '0')}`
export const N_UNREAD = nid(1) // overdue plan, 10 minutes ago, unread
export const N_UNREAD2 = nid(2) // overdue plan, 2 days ago, unread
export const N_READ = nid(3) // overdue plan, 8 days ago, read
export const N_RISK = nid(4) // market risk (Extended), 1 hour ago, unread
export const RISK_ID = '60000000-0000-4000-8000-000000000001' // related_entity_id of N_RISK (market_risk_log.risk_id, WO-428)
const mk = (id: string, over: Partial<FNotification>): FNotification => ({
  notification_id: id,
  trigger_domain: 'DOM-04',
  notification_type: 'WORK_PLAN_OVERDUE',
  related_entity_type: 'work_plan',
  related_entity_id: '50000000-0000-4000-8000-000000000001',
  field_id: null,
  occurred_at: NOW_ISO,
  message: '',
  related_data: null,
  delivery_status: 'SENT',
  read_at: null,
  sent_at: null,
  resolved: false,
  is_read: false,
  ...over,
})
export function seedNotifications(): FNotification[] {
  return [
    mk(N_UNREAD, { message: '파종 작업이 3일 지연되었습니다.', occurred_at: '2027-05-10T09:50:00+09:00' }),
    mk(N_RISK, { trigger_domain: 'DOM-22', notification_type: 'MARKET_RISK_ALERT', related_entity_type: 'market_risk_log', related_entity_id: RISK_ID, message: '쌀 시장 위험 수준이 상승했습니다.', occurred_at: '2027-05-10T09:00:00+09:00' }),
    mk(N_UNREAD2, { message: '시비 작업이 5일 지연되었습니다.', occurred_at: '2027-05-08T09:00:00+09:00' }),
    mk(N_READ, { message: '방제 작업이 1일 지연되었습니다.', occurred_at: '2027-05-02T09:00:00+09:00', delivery_status: 'READ', read_at: '2027-05-02T10:00:00+09:00', is_read: true }),
  ]
}

/** Behaviour of the stubbed browser (Notification, PushManager, service worker). */
export interface BrowserStub {
  /** `none` = no push API at all (e.g. an iOS tab that is not the installed app). */
  api: 'full' | 'none'
  permission: 'default' | 'granted' | 'denied'
  /** What requestPermission() answers. */
  requestResult: 'granted' | 'denied'
  /** The browser already holds a push subscription (a re-visit of a subscribed device). */
  alreadySubscribed: boolean
  userAgent?: string
}

export interface FakeNotifOptions {
  role: RoleCode
  notifications?: FNotification[]
  vapidKey?: string | null
  subscriptions?: FSub[]
  browser?: Partial<BrowserStub>
  memberships?: FakeMembership[]
}

export interface FakeNotif {
  notifications: FNotification[]
  subscriptions: FSub[]
  vapidKey: string | null
  /** `METHOD /path?query` of every /me request. */
  calls: string[]
  /** Request bodies of POST /me/push-subscriptions (in order). */
  postBodies: Array<Record<string, unknown>>
  /** true = the /me API fails like a dead network. */
  offline: boolean
  /** Next list answer fails with this status (one shot). */
  failNextList: number | null
  /** The next POST /me/push-subscriptions answers 400 (one shot). */
  rejectNextPost: boolean
}

export const SUB_OTHER = '80000000-0000-4000-8000-000000000001'
export const SUB_HERE = '80000000-0000-4000-8000-0000000000aa'

/** Installs the browser-side push stub (Notification, PushManager, service worker) into every page of this test. */
export async function installBrowserStub(page: Page, partial: Partial<BrowserStub> = {}): Promise<void> {
  const stub: BrowserStub = { api: 'full', permission: 'default', requestResult: 'granted', alreadySubscribed: false, ...partial }
  await page.addInitScript(
    ({ stub, endpoint, p256dh, auth }) => {
      const state = { requestCalls: [] as boolean[], subscribeCalls: [] as string[], unsubscribeCalls: 0, registerCalls: 0 }
      ;(window as unknown as Record<string, unknown>).__pushStub = state
      delete (navigator as unknown as Record<string, unknown>).userAgent // a stub installed earlier in the same page must not leak
      if (stub.userAgent) Object.defineProperty(navigator, 'userAgent', { get: () => stub.userAgent, configurable: true })
      if (stub.api === 'none') {
        // A browser without the push API: no PushManager, and Notification missing as well (iOS Safari tab).
        delete (window as unknown as Record<string, unknown>).PushManager
        delete (window as unknown as Record<string, unknown>).Notification
        return
      }
      let current: unknown = null
      const makeSub = () => ({
        endpoint,
        toJSON: () => ({ endpoint, keys: { p256dh, auth } }),
        unsubscribe: async () => {
          state.unsubscribeCalls += 1
          current = null
          return true
        },
      })
      if (stub.alreadySubscribed) current = makeSub()
      ;(window as unknown as Record<string, unknown>).PushManager = function PushManager() {}
      let permission = stub.permission
      ;(window as unknown as Record<string, unknown>).Notification = {
        get permission() {
          return permission
        },
        requestPermission: async () => {
          state.requestCalls.push(navigator.userActivation ? navigator.userActivation.isActive : false)
          permission = stub.requestResult
          return permission
        },
      }
      const registration = {
        pushManager: {
          getSubscription: async () => current,
          subscribe: async (o: { userVisibleOnly?: boolean; applicationServerKey?: Uint8Array | string }) => {
            const k = o.applicationServerKey
            state.subscribeCalls.push(k instanceof Uint8Array ? 'bytes:' + k.length + ':' + o.userVisibleOnly : String(k))
            current = makeSub()
            return current
          },
        },
      }
      Object.defineProperty(navigator, 'serviceWorker', {
        configurable: true,
        value: {
          getRegistration: async () => registration,
          register: async () => {
            state.registerCalls += 1
            return registration
          },
          ready: Promise.resolve(registration),
        },
      })
    },
    { stub, endpoint: STUB_ENDPOINT, p256dh: STUB_P256DH, auth: STUB_AUTH },
  )
}

export async function installFakeNotif(page: Page, opts: FakeNotifOptions): Promise<FakeNotif> {
  await page.clock.setFixedTime(new Date(NOW_ISO))
  await installFakeBackend(page, { role: opts.role, memberships: opts.memberships })
  const fake: FakeNotif = {
    notifications: opts.notifications ?? seedNotifications(),
    subscriptions: opts.subscriptions ?? [],
    vapidKey: opts.vapidKey === undefined ? VAPID_KEY : opts.vapidKey,
    calls: [],
    postBodies: [],
    offline: false,
    failNextList: null,
    rejectNextPost: false,
  }
  await installBrowserStub(page, opts.browser)

  const json = (route: import('@playwright/test').Route, status: number, body: unknown) =>
    route.fulfill({ status, contentType: 'application/json', body: status === 204 ? '' : JSON.stringify(body) })
  const err = (route: import('@playwright/test').Route, status: number, code: string, message: string) =>
    json(route, status, { error_code: code, message, field_errors: [], correlation_id: 'fake-' + code.toLowerCase() })

  await page.route('**/api/v1/me/**', async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    if (fake.offline) return route.abort('connectionfailed') // a request that never arrived is not a call
    fake.calls.push(`${req.method()} ${path}${url.search}`)
    const method = req.method()
    if (method === 'GET' && path === '/me/notifications') {
      if (fake.failNextList !== null) {
        const s = fake.failNextList
        fake.failNextList = null
        return err(route, s, 'INTERNAL_ERROR', '알림을 불러오지 못했습니다.')
      }
      const unreadOnly = url.searchParams.get('unread_only') === 'true'
      const items = [...fake.notifications].sort((a, b) => b.occurred_at.localeCompare(a.occurred_at)).filter((n) => !unreadOnly || !n.is_read)
      return json(route, 200, { items })
    }
    const read = /^\/me\/notifications\/([^/]+)\/read$/.exec(path)
    if (method === 'PATCH' && read) {
      const n = fake.notifications.find((x) => x.notification_id === read[1])
      if (!n) return err(route, 404, 'NOT_FOUND', 'resource not found')
      n.is_read = true
      n.delivery_status = 'READ'
      n.read_at = n.read_at ?? NOW_ISO
      return json(route, 200, n)
    }
    if (method === 'GET' && path === '/me/push-config') return json(route, 200, { vapid_public_key: fake.vapidKey })
    if (method === 'GET' && path === '/me/push-subscriptions') return json(route, 200, { items: fake.subscriptions.filter((s) => s.is_active) })
    if (method === 'POST' && path === '/me/push-subscriptions') {
      const body = req.postDataJSON() as Record<string, unknown>
      fake.postBodies.push(body)
      if (fake.rejectNextPost || typeof body.endpoint !== 'string' || !body.endpoint.startsWith('https://')) {
        fake.rejectNextPost = false
        // The real backend never echoes the rejected value (RESULT-WO-209b).
        return json(route, 400, { error_code: 'VALIDATION_FAILED', message: '요청 값을 확인해 주세요.', field_errors: [{ field: 'endpoint', code: 'INVALID', message: '허용되지 않는 값입니다.' }], correlation_id: 'fake-validation' })
      }
      const existing = fake.subscriptions.find((s) => s.subscription_id === SUB_HERE)
      if (existing) {
        existing.is_active = true
        return json(route, 200, existing)
      }
      const row: FSub = { subscription_id: SUB_HERE, push_service: 'push.example.test', is_active: true, created_at: NOW_ISO }
      fake.subscriptions.push(row)
      return json(route, 201, row)
    }
    const del = /^\/me\/push-subscriptions\/([^/]+)$/.exec(path)
    if (method === 'DELETE' && del) {
      const s = fake.subscriptions.find((x) => x.subscription_id === del[1])
      if (!s) return err(route, 404, 'NOT_FOUND', 'resource not found')
      s.is_active = false
      return route.fulfill({ status: 204 })
    }
    return err(route, 404, 'NOT_FOUND', 'resource not found')
  })
  return fake
}

export interface StubState {
  requestCalls: boolean[]
  subscribeCalls: string[]
  unsubscribeCalls: number
  registerCalls: number
}
export const stubState = (page: Page): Promise<StubState> => page.evaluate(() => (window as unknown as { __pushStub: StubState }).__pushStub)
