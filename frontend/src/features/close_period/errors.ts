// @trace FR-AUTH-20 FR-AUTH-21 FR-AUTH-22 FR-WORK-09
// Standard error model (API spec 0.5.2) -> what SCR-CLOSE-01/02 show. Never a bare "save failed": a closed period guides to the reopen request
// (ADR-0043), a lost response says the input is kept and that pressing again is safe (same Idempotency-Key), a refused state change shows the server's
// reason and re-reads the data, a 403 shows the server's reason (for example the requester cannot approve his own request).
import { isApiError } from '@/api'
import { PREP_REASON } from './rules'

export interface ErrorView {
  fields: Record<string, string>
  banner: string
  /** The request never reached the server or the answer was lost: the input stays and the same action can be sent again. */
  network: boolean
  /** The data on screen is stale: read it again. */
  refresh: boolean
  /** 409 CLOSED_PERIOD: show the closed-period guidance with the reopen request link instead of a plain message. */
  closed: boolean
}

export const NETWORK_KEPT = '응답을 받지 못했습니다. 입력한 내용은 그대로 남아 있습니다. 같은 버튼을 다시 누르면 중복 없이 처리됩니다.'
export const IDEMPOTENCY_MISMATCH = '같은 요청 번호로 다른 내용이 전송되어 처리하지 않았습니다. 화면을 새로 고친 뒤 처음부터 다시 시도해 주세요.'

export function describeCloseError(e: unknown, known: readonly string[]): ErrorView {
  const base: ErrorView = { fields: {}, banner: '', network: false, refresh: false, closed: false }
  if (!isApiError(e)) return { ...base, banner: '요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.' }
  if (e.status === 0 || e.status >= 500) return { ...base, banner: NETWORK_KEPT, network: true }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { ...base, closed: true, refresh: true }
  if (e.status === 409 && e.errorCode === 'IDEMPOTENCY_CONFLICT') return { ...base, banner: IDEMPOTENCY_MISMATCH }
  if (e.status === 409) return { ...base, banner: `${e.message || '지금 상태에서는 처리할 수 없습니다.'} 목록을 새로 불러왔습니다.`, refresh: true }
  if (e.status === 403) {
    if (e.message.includes('준비 계정')) return { ...base, banner: PREP_REASON }
    return { ...base, banner: e.message || '이 작업을 할 권한이 없습니다.' }
  }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { ...base, fields }
  return { ...base, fields, banner: stray.length > 0 ? stray.join(' ') : e.message || '요청을 처리하지 못했습니다.' }
}
