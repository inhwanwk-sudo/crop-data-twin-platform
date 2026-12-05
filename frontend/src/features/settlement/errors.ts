// @trace FR-SETTLE-01 FR-SETTLE-02 FR-SETTLE-05 FR-SETTLE-06
// Standard error model (API spec 0.5.2) -> what the settlement and payment screens show. Never a bare "save failed": a closed period guides to the reopen
// request (ADR-0043; a settlement is locked by the month of the linked sale's sold_at, a payment by the month of its paid_at, ADR-0070/0073), a conflict
// names the next step, a lost response says the input is kept and that pressing again is safe (same Idempotency-Key).
import { isApiError } from '@/api'

export interface ErrorView {
  fields: Record<string, string>
  banner: string
  /** The request never reached the server (status 0) or the answer was lost: the input stays and the same action can be sent again. */
  network: boolean
  /** The data on screen is stale: read the settlement (or the list) again. */
  refresh: boolean
  /** An edit form must be closed (it was written against an older version). */
  reopen: boolean
}

export type Subject = 'settlement' | 'payment'

export const NETWORK_KEPT = '응답을 받지 못했습니다. 입력한 내용은 그대로 남아 있습니다. 같은 버튼을 다시 누르면 중복 없이 처리됩니다.'
export const CLOSED_SETTLEMENT = '마감된 기간(월 마감 또는 시즌 마감)이라 처리할 수 없습니다. 정산 확정·취소는 연결된 판매의 판매일이 속한 월을 기준으로 막힙니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'
export const CLOSED_PAYMENT = '마감된 기간(월 마감 또는 시즌 마감)이라 처리할 수 없습니다. 입금 기록·정정·취소는 입금일이 속한 월을 기준으로 막힙니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'
export const CONCURRENT = '다른 곳에서 먼저 수정되었습니다. 최신 내용을 새로 불러왔습니다. 다시 확인한 뒤 수정해 주세요.'
export const IDEMPOTENCY_MISMATCH = '같은 요청 번호로 다른 내용이 전송되어 처리하지 않았습니다. 화면을 새로 고친 뒤 처음부터 다시 시도해 주세요.'
export const NOT_FOUND_SETTLEMENT = '정산을 찾을 수 없습니다. 번호를 확인해 주세요.'

export function describeError(e: unknown, known: readonly string[], subject: Subject): ErrorView {
  const base: ErrorView = { fields: {}, banner: '', network: false, refresh: false, reopen: false }
  if (!isApiError(e)) return { ...base, banner: '요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.' }
  if (e.status === 0) return { ...base, banner: NETWORK_KEPT, network: true }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { ...base, banner: subject === 'settlement' ? CLOSED_SETTLEMENT : CLOSED_PAYMENT }
  if (e.status === 409 && e.errorCode === 'CONCURRENT_UPDATE') return { ...base, banner: CONCURRENT, refresh: true, reopen: true }
  if (e.status === 409 && e.errorCode === 'IDEMPOTENCY_CONFLICT') return { ...base, banner: IDEMPOTENCY_MISMATCH }
  if (e.status === 409) return { ...base, banner: `${e.message || '지금 상태에서는 처리할 수 없습니다.'} 최신 상태를 새로 불러왔습니다.`, refresh: true }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (e.status === 403) return { ...base, fields, banner: e.message || '이 작업을 할 권한이 없습니다.' }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { ...base, fields }
  return { ...base, fields, banner: stray.length > 0 ? stray.join(' ') : e.message || '요청을 처리하지 못했습니다.' }
}

/** A failed read of one settlement by number: 403/404 are "not found" for the user (the server hides what is outside the account). */
export function describeLoadError(e: unknown): string {
  if (isApiError(e) && (e.status === 404 || e.status === 403)) return NOT_FOUND_SETTLEMENT
  return '정산을 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
}
