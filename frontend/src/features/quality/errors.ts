// @trace FR-QUAL-01 FR-QUAL-04 FR-AUTH-22
// Standard error model (API spec 0.5.2) -> what the quality screens show. A closed month guides to the reopen request (ADR-0043; ClosedAwareBanner adds the link for roles that may request it), a
// conflict names the next step, a lost response says the input stays and that pressing again is safe (same Idempotency-Key, approvals).
import { isApiError } from '@/api'

export interface ErrorView {
  fields: Record<string, string>
  banner: string
  closed: boolean
  /** The request never reached the server or the answer was lost. */
  network: boolean
  /** The data on screen is stale: read it again. */
  refresh: boolean
}
export const CLOSED_PERIOD_GUIDE = '마감된 월의 기록이라 변경할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'
export const NETWORK_KEPT = '응답을 받지 못했습니다. 같은 버튼을 다시 누르면 중복 없이 처리됩니다.'
export const CONCURRENT = '다른 곳에서 먼저 수정되었습니다. 최신 내용을 새로 불러왔습니다.'
export const IDEMPOTENCY_MISMATCH = '같은 요청 번호로 다른 내용이 전송되어 처리하지 않았습니다. 화면을 새로 고친 뒤 처음부터 다시 시도해 주세요.'

export function describeError(e: unknown, known: readonly string[], verb: string): ErrorView {
  const base: ErrorView = { fields: {}, banner: '', closed: false, network: false, refresh: false }
  if (!isApiError(e) || e.status === 0) {
    if (verb === '승인' || verb === '반려') return { ...base, banner: NETWORK_KEPT, network: true }
    const banner = verb === '조회' ? '연결이 불안정해 조회하지 못했습니다. 연결을 확인한 뒤 다시 조회해 주세요.' : `${verb}하지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요. 입력한 내용은 그대로 남아 있습니다.`
    return { ...base, banner, network: true }
  }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { ...base, banner: CLOSED_PERIOD_GUIDE, closed: true }
  if (e.status === 409 && e.errorCode === 'CONCURRENT_UPDATE') return { ...base, banner: CONCURRENT, refresh: true }
  if (e.status === 409 && e.errorCode === 'IDEMPOTENCY_CONFLICT') return { ...base, banner: IDEMPOTENCY_MISMATCH }
  if (e.status === 409 && e.errorCode === 'INVALID_STATE_TRANSITION') return { ...base, banner: `${e.message || '지금 상태에서는 처리할 수 없습니다.'} 최신 상태를 새로 불러왔습니다.`, refresh: true }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (e.status === 403) return { ...base, fields, banner: e.message || '이 작업을 할 권한이 없습니다.' }
  if (e.status === 409) return { ...base, fields, banner: `${e.message || '현재 상태에서는 할 수 없습니다.'} 내용을 확인한 뒤 다시 시도해 주세요.` }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { ...base, fields }
  return { ...base, fields, banner: stray.length > 0 ? stray.join(' ') : e.message || `${verb}하지 못했습니다.` }
}
