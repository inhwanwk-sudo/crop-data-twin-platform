// @trace FR-CYCLE-02 FR-CYCLE-03 FR-CYCLE-05 FR-CYCLE-08
// Standard error model (API spec 0.5.2) -> what the crop-cycle screens show. Never a bare "save failed": field errors go
// under their field, a changed state gets the spec text and a refresh action, a closed period gets the reopen request
// procedure (ADR-0043, FR-WORK-09 UX).
import { isApiError } from '@/api'

export interface CycleErrorView {
  /** form key -> message, shown under the field */
  fields: Record<string, string>
  /** everything that does not belong to a field */
  banner: string
  /** the screen should offer "새로고침" (the state changed under the user) */
  refresh: boolean
}

const NETWORK = '요청을 처리하지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요.'
export const STATE_CHANGED = '상태가 바뀌었습니다. 새로고침 후 다시 시도해 주세요.'
export const REOPEN_GUIDE = '마감된 기간의 작형은 마감 재오픈 요청(마감 관리 > 재오픈 요청)을 승인받은 뒤에 변경할 수 있습니다.'

/**
 * @param known form keys that exist on the screen; a field_error for another key goes to the banner.
 */
export function describeCycleError(e: unknown, known: readonly string[]): CycleErrorView {
  if (!isApiError(e)) return { fields: {}, banner: NETWORK, refresh: false }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (e.status === 403) return { fields, banner: '이 작업을 할 권한이 없습니다.', refresh: false }
  if (e.errorCode === 'INVALID_STATE_TRANSITION') {
    return { fields, banner: [STATE_CHANGED, e.message].filter((t) => t !== '').join(' '), refresh: true }
  }
  if (e.errorCode === 'CLOSED_PERIOD') {
    return { fields, banner: [e.message, REOPEN_GUIDE].filter((t) => t !== '').join(' '), refresh: false }
  }
  if (e.errorCode === 'CONFLICT' || e.errorCode === 'UNPROCESSABLE') {
    // The server message says why (overlap, area above the field); the field hints sit under their inputs.
    return { fields, banner: [e.message, ...stray].filter((t) => t !== '').join(' ') || NETWORK, refresh: false }
  }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '', refresh: false }
  const banner = stray.length > 0 ? stray.join(' ') : e.message || NETWORK
  return { fields, banner, refresh: false }
}
