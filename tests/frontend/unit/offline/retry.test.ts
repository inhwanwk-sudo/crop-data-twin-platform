// @trace FR-WORK-03 FR-WORK-04
// Retry policy of the offline outbox (ADR-0085, architecture v1.2 section 8): network errors and 5xx are retried after 30 s,
// 2 min, 10 min and then every 15 min; a 4xx validation error is never retried.
import { describe, expect, it } from 'vitest'
import { backoffMs, isRetryable } from '@/offline/retry'

describe('backoff schedule', () => {
  it('30 s, 2 min, 10 min, then 15 min for ever', () => {
    expect([1, 2, 3, 4, 5, 9, 50].map(backoffMs)).toEqual([30_000, 120_000, 600_000, 900_000, 900_000, 900_000, 900_000])
  })
  it('a count below 1 still waits the first step', () => {
    expect(backoffMs(0)).toBe(30_000)
  })
})

describe('retryable statuses', () => {
  it('network (0), 408, 429 and every 5xx are retried', () => {
    for (const s of [0, 408, 429, 500, 502, 503, 504]) expect(isRetryable(s)).toBe(true)
  })
  it('other 4xx are never retried (400 validation, 403 scope, 409 closed period / conflict, 413, 415, 422)', () => {
    for (const s of [400, 401, 403, 404, 409, 413, 415, 422]) expect(isRetryable(s)).toBe(false)
  })
})
