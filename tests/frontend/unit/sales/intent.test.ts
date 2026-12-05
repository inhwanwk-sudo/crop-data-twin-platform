// @trace FR-SALE-01 FR-SALE-04 FR-SALE-07
// One Idempotency-Key per user intent (API spec 0.5.3, ADR-0157): a retry of the SAME action after a lost response reuses the key, a new action
// (or the same screen with changed content) gets a new key, and a definite server answer ends the intent.
import { describe, expect, it } from 'vitest'
import { createIntent } from '@/features/sales/intent'

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/

describe('createIntent', () => {
  it('creates a UUID v4 and keeps it for the same content while the outcome is unknown (timeout, network, 5xx)', () => {
    const i = createIntent()
    const k1 = i.keyFor('a')
    expect(k1).toMatch(UUID_V4)
    i.settle('unknown')
    expect(i.keyFor('a')).toBe(k1)
    i.settle('unknown')
    expect(i.keyFor('a')).toBe(k1)
  })
  it('a different content is a different intent: new key', () => {
    const i = createIntent()
    const k1 = i.keyFor('a')
    i.settle('unknown')
    expect(i.keyFor('b')).not.toBe(k1)
  })
  it('success or a definite rejection (4xx) ends the intent: the next action has a new key', () => {
    const i = createIntent()
    const k1 = i.keyFor('a')
    i.settle('ok')
    const k2 = i.keyFor('a')
    expect(k2).not.toBe(k1)
    i.settle('rejected')
    expect(i.keyFor('a')).not.toBe(k2)
  })
  it('without a settle the same content keeps its key (a double submit while in flight)', () => {
    const i = createIntent()
    expect(i.keyFor('a')).toBe(i.keyFor('a'))
  })
  it('classifies an error: no response / 5xx = unknown, any other status = rejected', () => {
    const i = createIntent()
    expect(i.outcomeOf({ status: 0 })).toBe('unknown')
    expect(i.outcomeOf({ status: 504 })).toBe('unknown')
    expect(i.outcomeOf({ status: 409 })).toBe('rejected')
    expect(i.outcomeOf({ status: 400 })).toBe('rejected')
  })
})
