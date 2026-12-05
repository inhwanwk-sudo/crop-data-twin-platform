// @trace FR-PLAN-06
// Browser side of the web push subscription (ADR-0052 channel, ADR-0086 VAPID, ADR-0176 endpoint rules) for SCR-NOTIF-M-02.
// The subscription (endpoint, keys) is a bearer secret of the device: it only travels from the PushManager to POST
// /me/push-subscriptions. It is never rendered, logged or put into an error message (errors carry a code, never a value).

export interface PushEnv {
  isSecureContext: boolean
  hasNotification: boolean
  hasPushManager: boolean
  hasServiceWorker: boolean
  permission: 'default' | 'granted' | 'denied'
  userAgent: string
  maxTouchPoints: number
  /** Running as the installed home-screen app (iOS: push works only there). */
  standalone: boolean
}

export type SupportView = { kind: 'ok' } | { kind: 'unsupported'; reason: 'ios-install' | 'no-support' | 'insecure' }
export type PushUiState = 'unsupported' | 'denied' | 'unavailable' | 'subscribed' | 'unsubscribed'

export function readEnv(): PushEnv {
  const w = window as unknown as Record<string, unknown>
  const nav = navigator as Navigator & { standalone?: boolean }
  const perm = 'Notification' in w ? Notification.permission : 'default'
  return {
    isSecureContext: window.isSecureContext,
    hasNotification: 'Notification' in w,
    hasPushManager: 'PushManager' in w,
    hasServiceWorker: 'serviceWorker' in navigator,
    permission: perm === 'granted' || perm === 'denied' ? perm : 'default',
    userAgent: navigator.userAgent,
    maxTouchPoints: navigator.maxTouchPoints ?? 0,
    standalone: nav.standalone === true || (typeof window.matchMedia === 'function' && window.matchMedia('(display-mode: standalone)').matches),
  }
}

const isIos = (env: PushEnv): boolean => /iPad|iPhone|iPod/.test(env.userAgent) || (/Macintosh/.test(env.userAgent) && env.maxTouchPoints > 1)

/** iOS only delivers web push to the installed home-screen app, so a browser tab there is "unsupported, add to home screen". */
export function pushSupport(env: PushEnv): SupportView {
  if (isIos(env) && !env.standalone) return { kind: 'unsupported', reason: 'ios-install' }
  if (!env.isSecureContext) return { kind: 'unsupported', reason: 'insecure' }
  if (!env.hasNotification || !env.hasPushManager || !env.hasServiceWorker) return { kind: 'unsupported', reason: 'no-support' }
  return { kind: 'ok' }
}

export function resolvePushState(i: {
  support: SupportView
  permission: PushEnv['permission']
  vapidKey: string | null
  subscribedHere: boolean
}): PushUiState {
  if (i.support.kind !== 'ok') return 'unsupported'
  if (i.permission === 'denied') return 'denied'
  if (i.subscribedHere && i.permission === 'granted') return 'subscribed' // stays releasable even if the server key is gone
  if (i.vapidKey === null) return 'unavailable'
  return 'unsubscribed'
}

export function urlBase64ToUint8Array(b64url: string): Uint8Array {
  const padded = b64url + '='.repeat((4 - (b64url.length % 4)) % 4)
  const raw = atob(padded.replace(/-/g, '+').replace(/_/g, '/'))
  const out = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i)
  return out
}

export type PushErrorCode = 'INCOMPLETE' | 'NO_REGISTRATION' | 'SUBSCRIBE_FAILED' | 'DENIED'
export class PushError extends Error {
  readonly code: PushErrorCode
  constructor(code: PushErrorCode) {
    super(`push: ${code}`) // a code only, never a subscription value
    this.name = 'PushError'
    this.code = code
  }
}

export interface SubscriptionJson {
  endpoint?: string
  keys?: { p256dh?: string; auth?: string }
}
export interface SubscribeBody {
  endpoint: string
  p256dh_key: string
  auth_key: string
}
export function toServerBody(json: SubscriptionJson): SubscribeBody {
  const endpoint = json.endpoint
  const p256dh = json.keys?.p256dh
  const auth = json.keys?.auth
  if (!endpoint || !p256dh || !auth) throw new PushError('INCOMPLETE')
  return { endpoint, p256dh_key: p256dh, auth_key: auth }
}

// ---- browser operations (not unit-testable without a browser; covered by the Playwright specs with a stub) ------------------

async function registration(): Promise<ServiceWorkerRegistration> {
  const sw = navigator.serviceWorker
  let reg = await sw.getRegistration()
  if (!reg) reg = await sw.register('/sw.js') // the PWA shell registers in production builds only; subscribing needs one
  if (!reg.active) reg = await sw.ready
  if (!reg) throw new PushError('NO_REGISTRATION')
  return reg
}

/** The push subscription this browser currently holds (null = none). Never throws on a missing worker. */
export async function currentBrowserSubscription(): Promise<PushSubscription | null> {
  try {
    const reg = await navigator.serviceWorker.getRegistration()
    return reg ? await reg.pushManager.getSubscription() : null
  } catch {
    return null
  }
}

/** Must be called inside the user's tap (browsers only show the prompt for a user gesture). */
export async function askPermission(): Promise<'granted' | 'denied' | 'default'> {
  const r = await Notification.requestPermission()
  return r === 'granted' || r === 'denied' ? r : 'default'
}

/** The existing browser subscription, or a new one for the server's public VAPID key. */
export async function ensureBrowserSubscription(vapidPublicKey: string): Promise<PushSubscription> {
  try {
    const reg = await registration()
    const existing = await reg.pushManager.getSubscription()
    if (existing) return existing
    return await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlBase64ToUint8Array(vapidPublicKey) as BufferSource })
  } catch (e) {
    if (e instanceof PushError) throw e
    throw new PushError('SUBSCRIBE_FAILED')
  }
}

export async function dropBrowserSubscription(): Promise<void> {
  const sub = await currentBrowserSubscription()
  if (sub) await sub.unsubscribe()
}
