// @trace FR-PLAN-06
// Browser push helpers (WO-227, ADR-0086): support detection, state resolution, key conversion. No value is logged.
import { describe, expect, it } from 'vitest'
import { pushSupport, resolvePushState, toServerBody, urlBase64ToUint8Array, type PushEnv } from '@/features/notification/push'

const env = (over: Partial<PushEnv> = {}): PushEnv => ({
  isSecureContext: true,
  hasNotification: true,
  hasPushManager: true,
  hasServiceWorker: true,
  permission: 'default',
  userAgent: 'Mozilla/5.0 (Linux; Android 14) Chrome/120',
  maxTouchPoints: 5,
  standalone: false,
  ...over,
})

describe('pushSupport', () => {
  it('ok on a capable browser', () => expect(pushSupport(env())).toEqual({ kind: 'ok' }))
  it('iOS outside the home-screen app: install guidance', () => {
    expect(pushSupport(env({ userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Safari', hasPushManager: false }))).toEqual({ kind: 'unsupported', reason: 'ios-install' })
  })
  it('iPadOS reporting a Mac user agent is still iOS', () => {
    expect(pushSupport(env({ userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari', maxTouchPoints: 5, hasPushManager: false }))).toEqual({ kind: 'unsupported', reason: 'ios-install' })
  })
  it('iOS in the installed app with the API present is ok', () => {
    expect(pushSupport(env({ userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)', standalone: true }))).toEqual({ kind: 'ok' })
  })
  it('missing APIs / insecure context', () => {
    expect(pushSupport(env({ hasPushManager: false }))).toEqual({ kind: 'unsupported', reason: 'no-support' })
    expect(pushSupport(env({ hasServiceWorker: false }))).toEqual({ kind: 'unsupported', reason: 'no-support' })
    expect(pushSupport(env({ isSecureContext: false }))).toEqual({ kind: 'unsupported', reason: 'insecure' })
  })
})

describe('resolvePushState (the four states of SCR-NOTIF-M-02 plus "not configured")', () => {
  const base = { support: { kind: 'ok' } as const, permission: 'default' as const, vapidKey: 'BKey', subscribedHere: false }
  it('unsupported wins', () => expect(resolvePushState({ ...base, support: { kind: 'unsupported', reason: 'no-support' } })).toBe('unsupported'))
  it('denied', () => expect(resolvePushState({ ...base, permission: 'denied' })).toBe('denied'))
  it('not configured on the server', () => expect(resolvePushState({ ...base, vapidKey: null })).toBe('unavailable'))
  it('subscribed', () => expect(resolvePushState({ ...base, permission: 'granted', subscribedHere: true })).toBe('subscribed'))
  it('unsubscribed', () => expect(resolvePushState(base)).toBe('unsubscribed'))
  it('a subscribed device stays releasable when the server key is gone', () => {
    expect(resolvePushState({ ...base, permission: 'granted', subscribedHere: true, vapidKey: null })).toBe('subscribed')
  })
})

describe('key conversion', () => {
  it('base64url to bytes', () => {
    expect(Array.from(urlBase64ToUint8Array('AQID'))).toEqual([1, 2, 3])
    expect(Array.from(urlBase64ToUint8Array('-_8'))).toEqual([251, 255])
  })
  it('subscription JSON to the POST body', () => {
    expect(toServerBody({ endpoint: 'https://push.example.test/x', keys: { p256dh: 'P', auth: 'A' } })).toEqual({ endpoint: 'https://push.example.test/x', p256dh_key: 'P', auth_key: 'A' })
  })
  it('an incomplete subscription is an error that never carries the values', () => {
    let message = ''
    try {
      toServerBody({ endpoint: 'https://push.example.test/secret-token', keys: { p256dh: 'P' } })
    } catch (e) {
      message = String((e as Error).message)
    }
    expect(message).not.toBe('')
    expect(message).not.toContain('secret-token')
  })
})
