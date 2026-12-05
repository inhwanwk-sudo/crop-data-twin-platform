// @trace FR-AUTH-20 FR-AUTH-21 FR-AUTH-22
// One Idempotency-Key per user intent (API spec 0.5.3, ADR-0157). Month close, season close, reopen request and reopen approval are money/approval APIs:
// the key is created when the user first presses the button and reused for every retry of the SAME content while the outcome is unknown (no response,
// timeout, 5xx). A definite answer (success or any 4xx, which the server does not store) ends the intent; changed content is a different intent.
// Never reuse a key for another action.
import { newIdempotencyKey } from '@/api/idempotency'

export type Outcome = 'ok' | 'rejected' | 'unknown'

export interface Intent {
  /** The key for this content: the current one while the same content is still unresolved, otherwise a new one. */
  keyFor(fingerprint: string): string
  /** Record how the attempt ended. */
  settle(outcome: Outcome): void
  /** Classify a failed request: no response or a 5xx = unknown, any other status = a definite rejection. */
  outcomeOf(e: { status?: number }): Outcome
}

export function createIntent(): Intent {
  let current: { fingerprint: string; key: string } | null = null
  return {
    keyFor(fingerprint) {
      if (!current || current.fingerprint !== fingerprint) current = { fingerprint, key: newIdempotencyKey() }
      return current.key
    },
    settle(outcome) {
      if (outcome !== 'unknown') current = null
    },
    outcomeOf(e) {
      const s = typeof e.status === 'number' ? e.status : 0
      return s === 0 || s >= 500 ? 'unknown' : 'rejected'
    },
  }
}
