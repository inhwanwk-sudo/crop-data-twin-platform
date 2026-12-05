// @trace FR-STORE-01 FR-STORE-02 FR-STORE-03 FR-STORE-04
// Standard error model (API spec 0.5.2) -> what the storage screens show. Never a bare "save failed": a closed month guides to the reopen request (ADR-0043; ClosedAwareBanner adds
// the link for roles that may request it), a stock shortage / entry limit / duplicate code is the server's own sentence shown next to its field, a dead network keeps the input and
// offers a retry (an approve / reject is then resent with the SAME Idempotency-Key and is safe to press again), a conflict names the next step.
import { isApiError } from '@/api'

export type Verb = '저장' | '조회' | '승인' | '반려' | '취소'

export interface ErrorView {
  fields: Record<string, string>
  banner: string
  /** The request never reached the server or the answer was lost (status 0). */
  network: boolean
  closed: boolean
  /** The data on screen is stale: read it again. */
  refresh: boolean
}

export const CLOSED_PERIOD_GUIDE = '마감된 월의 기록이라 변경할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'
export const CONCURRENT = '다른 곳에서 먼저 수정되었습니다. 최신 내용을 새로 불러왔습니다. 다시 확인한 뒤 진행해 주세요.'
export const IDEMPOTENCY_MISMATCH = '같은 요청 번호로 다른 내용이 전송되어 처리하지 않았습니다. 화면을 새로 고친 뒤 처음부터 다시 시도해 주세요.'
export const NETWORK_KEPT_DECIDE = '응답을 받지 못했습니다. 입력한 내용은 그대로 남아 있습니다. 같은 버튼을 다시 누르면 중복 없이 처리됩니다.'
export const NOT_FOUND_LOT = '로트를 찾을 수 없습니다. 목록에서 다시 선택해 주세요.'

const isDecide = (v: Verb) => v === '승인' || v === '반려'

export function describeError(e: unknown, known: readonly string[], verb: Verb = '저장'): ErrorView {
  const base: ErrorView = { fields: {}, banner: '', network: false, closed: false, refresh: false }
  if (!isApiError(e) || e.status === 0) {
    if (verb === '조회') return { ...base, banner: '연결이 불안정해 조회하지 못했습니다. 연결을 확인한 뒤 다시 조회해 주세요.', network: true }
    if (isDecide(verb)) return { ...base, banner: NETWORK_KEPT_DECIDE, network: true }
    return { ...base, banner: `${verb}하지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요. 입력한 내용은 그대로 남아 있습니다.`, network: true }
  }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { ...base, banner: CLOSED_PERIOD_GUIDE, closed: true }
  if (e.status === 409 && e.errorCode === 'CONCURRENT_UPDATE') return { ...base, banner: CONCURRENT, refresh: true }
  if (e.status === 409 && e.errorCode === 'IDEMPOTENCY_CONFLICT') return { ...base, banner: IDEMPOTENCY_MISMATCH }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (e.status === 403) return { ...base, fields, banner: e.message || '이 작업을 할 권한이 없습니다.' }
  if (e.status === 409) {
    const msg = e.message || '현재 상태에서는 할 수 없습니다.'
    return isDecide(verb) ? { ...base, fields, banner: `${msg} 최신 상태를 새로 불러왔습니다.`, refresh: true } : { ...base, fields, banner: `${msg} 내용을 확인한 뒤 다시 시도해 주세요.` }
  }
  if (Object.keys(fields).length > 0 && stray.length === 0 && e.status !== 422) return { ...base, fields }
  if (e.status === 422 && Object.keys(fields).length > 0) return { ...base, fields, banner: e.message || '' }
  return { ...base, fields, banner: stray.length > 0 ? stray.join(' ') : e.message || `${verb}하지 못했습니다.` }
}

/** A failed read of one lot: 403 / 404 are "not found" for the user (the server hides what is outside the account). */
export function describeLoadError(e: unknown): string {
  if (isApiError(e) && (e.status === 404 || e.status === 403)) return NOT_FOUND_LOT
  return '로트를 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
}
