// @trace FR-QUAL-04
// One Idempotency-Key per user intent of an approval (API spec 0.5.3, ADR-0157): created when the user first presses the button and reused for every retry of the SAME content while the outcome is
// unknown (no response, timeout, 5xx). A definite answer (success or any 4xx, which the server does not store) ends the intent; changed content is another intent. Same rule as the settlement screens.
import { newIdempotencyKey } from '@/api/idempotency'

export type Outcome = 'ok' | 'rejected' | 'unknown'

export interface Intent {
  keyFor(fingerprint: string): string
  settle(outcome: Outcome): void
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
