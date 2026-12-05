// @trace FR-WORK-03 FR-WORK-04
// Retry policy of the outbox (ADR-0085): network errors and 5xx wait 30 s, 2 min, 10 min and then 15 min; a 4xx validation error is
// final (SYNC_FAILED with the reason). 408 and 429 are "try later" answers, not validation errors, so they are retried too.

export const BACKOFF_MS: readonly number[] = [30_000, 120_000, 600_000]
export const BACKOFF_CAP_MS = 900_000

/** Wait before the next try after `attempts` failed deliveries (1 = the first failure). */
export function backoffMs(attempts: number): number {
  const i = Math.max(1, Math.floor(attempts)) - 1
  return i < BACKOFF_MS.length ? BACKOFF_MS[i] : BACKOFF_CAP_MS
}

/** Status 0 = no network. */
export function isRetryable(status: number): boolean {
  return status === 0 || status === 408 || status === 429 || status >= 500
}
