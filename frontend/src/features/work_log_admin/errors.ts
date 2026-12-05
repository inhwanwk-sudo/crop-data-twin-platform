// @trace FR-WORK-06 FR-WORK-07 FR-WORK-08 FR-WORK-09 FR-WORK-10
// Standard error model (API spec 0.5.2) -> what SCR-WORK-01/02 show: field_errors go under their field, everything else in one banner.
// Never a bare "save failed": a closed period (ADR-0043/FR-WORK-09) guides to the reopen request, a lost connection says the input is
// kept, a stale update says what to do. The server's own message is passed on for other conflicts and rejections.
import { isApiError } from '@/api'
import { CLOSED_REASON } from './rules'

export type ErrorKind = 'network' | 'closed' | 'concurrent' | 'forbidden' | 'other'
export interface ErrorView {
  fields: Record<string, string>
  banner: string
  kind: ErrorKind
}

export const NETWORK_KEPT = '네트워크 연결이 불안정해 저장하지 못했습니다. 입력한 내용은 그대로 남아 있으니 연결을 확인한 뒤 다시 저장해 주세요.'
export const CONCURRENT = '다른 곳에서 먼저 수정되었습니다. 최신 내용을 다시 불러왔으니 확인한 뒤 다시 저장해 주세요.'
const GENERIC = '요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.'

export function describeError(e: unknown, known: readonly string[]): ErrorView {
  if (!isApiError(e)) return { fields: {}, banner: GENERIC, kind: 'other' }
  if (e.status === 0) return { fields: {}, banner: NETWORK_KEPT, kind: 'network' }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { fields: {}, banner: CLOSED_REASON, kind: 'closed' }
  if (e.status === 409 && e.errorCode === 'CONCURRENT_UPDATE') return { fields: {}, banner: CONCURRENT, kind: 'concurrent' }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (e.status === 403) return { fields, banner: e.message || '이 작업을 할 권한이 없습니다.', kind: 'forbidden' }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '', kind: 'other' }
  return { fields, banner: stray.length > 0 ? stray.join(' ') : e.message || GENERIC, kind: 'other' }
}

/** A failed read (list, detail, history, photos): never "empty", always says what failed and that a retry exists. */
export function loadMessage(e: unknown, what: string): string {
  if (isApiError(e) && e.status === 403) return `${what}을(를) 볼 권한이 없습니다.`
  if (isApiError(e) && e.status === 404) return `${what}을(를) 찾을 수 없습니다.`
  return `${what}을(를) 불러오지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요.`
}
