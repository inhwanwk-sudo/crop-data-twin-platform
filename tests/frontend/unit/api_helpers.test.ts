import { newIdempotencyKey } from '@/api/idempotency'
import { withUpdatedAt } from '@/api/concurrency'

describe('Idempotency-Key helper (API spec 0.5.3)', () => {
  it('generates UUID v4, unique, within 128 chars', () => {
    const keys = new Set(Array.from({ length: 200 }, () => newIdempotencyKey()))
    expect(keys.size).toBe(200)
    for (const k of keys) {
      expect(k).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/)
      expect(k.length).toBeLessThanOrEqual(128)
    }
  })
})

describe('updated_at optimistic-lock helper', () => {
  it('adds the fetched updated_at to a PATCH/PUT body without mutating the input', () => {
    const input = { a: 1 }
    const out = withUpdatedAt(input, '2026-11-19T01:02:03Z')
    expect(out).toEqual({ a: 1, updated_at: '2026-11-19T01:02:03Z' })
    expect(input).toEqual({ a: 1 })
  })
  it('refuses an empty updated_at (would silently skip the lock)', () => {
    expect(() => withUpdatedAt({ a: 1 }, '')).toThrow()
  })
})
