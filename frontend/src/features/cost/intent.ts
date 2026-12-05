// @trace FR-COST-03 FR-COST-05 FR-COST-08 FR-COST-09
// One Idempotency-Key per user intent (API spec 0.5.3, ADR-0157): the same content retried (timeout, lost answer) keeps the key; changed content or a finished
// intent takes a new one. The signature is the JSON of what is sent.
import { newIdempotencyKey } from '@/api'

export interface Intent {
  keyFor(signature: string): string
  done(): void
}
export function createIntent(): Intent {
  let sig: string | null = null
  let key = ''
  return {
    keyFor(signature) {
      if (sig !== signature) {
        sig = signature
        key = newIdempotencyKey()
      }
      return key
    },
    done() {
      sig = null
      key = ''
    },
  }
}
