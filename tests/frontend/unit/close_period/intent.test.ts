// @trace FR-AUTH-20 FR-AUTH-21 FR-AUTH-22
// One Idempotency-Key per user intent (API spec 0.5.3, ADR-0157) for close / request / approve: a retry of the SAME action after a lost response reuses
// the key, a new action gets a new one, a definite answer ends the intent.
import { describe, expect, it } from 'vitest'
import { createIntent } from '@/features/close_period/intent'

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/

describe('createIntent', () => {
  it('keeps the key for the same content while the outcome is unknown (network, timeout, 5xx)', () => {
    const i = createIntent()
    const k = i.keyFor('close|2027-04')
    expect(k).toMatch(UUID_V4)
    i.settle(i.outcomeOf({ status: 0 }))
    expect(i.keyFor('close|2027-04')).toBe(k)
    i.settle(i.outcomeOf({ status: 503 }))
    expect(i.keyFor('close|2027-04')).toBe(k)
  })
  it('another content or another target is another intent', () => {
    const i = createIntent()
    const k = i.keyFor('close|2027-04')
    i.settle('unknown')
    expect(i.keyFor('close|2027-05')).not.toBe(k)
  })
  it('success and any 4xx end the intent', () => {
    const i = createIntent()
    const k = i.keyFor('a')
    i.settle('ok')
    const k2 = i.keyFor('a')
    expect(k2).not.toBe(k)
    i.settle(i.outcomeOf({ status: 409 }))
    expect(i.keyFor('a')).not.toBe(k2)
  })
})
