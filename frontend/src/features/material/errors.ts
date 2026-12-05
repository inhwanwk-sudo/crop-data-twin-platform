// @trace FR-MATERIAL-01 FR-MATERIAL-04 FR-MATERIAL-07 FR-MATERIAL-08
// Standard error model (API spec 0.5.2) -> what the material screens show: field_errors go under their field, everything else
// in one banner. Never a bare "save failed": a closed period (ADR-0043/FR-WORK-09) guides to the reopen request, a conflict
// passes the server's reason on, a lost connection says the input is kept.
import { isApiError } from '@/api'

export interface ErrorView {
  fields: Record<string, string>
  banner: string
  /** The request never reached the server (status 0): the input stays as typed and can be sent again. */
  network: boolean
}

export const NETWORK_KEPT = '네트워크 연결이 불안정해 저장하지 못했습니다. 입력한 내용은 그대로 남아 있으니 연결을 확인한 뒤 다시 저장해 주세요.'
export const CLOSED_PERIOD_GUIDE = '마감된 기간(월 마감 또는 시즌 마감)이라 저장할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'
const CONCURRENT = '다른 곳에서 먼저 수정되었습니다. 화면을 새로 불러온 뒤 다시 시도해 주세요.'

export const isNetworkError = (e: unknown): boolean => isApiError(e) && e.status === 0

export function describeError(e: unknown, known: readonly string[]): ErrorView {
  if (!isApiError(e)) return { fields: {}, banner: '요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.', network: false }
  if (e.status === 0) return { fields: {}, banner: NETWORK_KEPT, network: true }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { fields: {}, banner: CLOSED_PERIOD_GUIDE, network: false }
  if (e.status === 409 && e.errorCode === 'CONCURRENT_UPDATE') return { fields: {}, banner: CONCURRENT, network: false }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (e.status === 403) return { fields, banner: e.message || '이 작업을 할 권한이 없습니다.', network: false }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '', network: false }
  const banner = stray.length > 0 ? stray.join(' ') : e.message || '요청을 처리하지 못했습니다.'
  return { fields, banner, network: false }
}
