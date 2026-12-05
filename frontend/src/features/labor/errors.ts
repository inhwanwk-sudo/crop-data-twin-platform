// @trace FR-LABOR-04 FR-LABOR-05 FR-LABOR-06 FR-LABOR-07
// Standard error model (API spec 0.5.2) -> what the labor screens show: field_errors go under their field, everything else in one
// banner. Never a bare "save failed": a closed period (ADR-0043/FR-WORK-09) guides to the reopen request.
import { isApiError } from '@/api'

export interface ErrorView {
  fields: Record<string, string>
  banner: string
}

const NETWORK = '요청을 처리하지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요.'
export const CLOSED_PERIOD_GUIDE = '마감된 기간이라 저장할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'

/** `conflictField`: where a plain 409 CONFLICT is shown (the duplicate start date of a rate). */
export function describeError(e: unknown, known: readonly string[], conflictField?: string): ErrorView {
  if (!isApiError(e) || e.status === 0) return { fields: {}, banner: NETWORK }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { fields: {}, banner: CLOSED_PERIOD_GUIDE }
  if (e.status === 409 && e.errorCode === 'CONFLICT' && conflictField) return { fields: { [conflictField]: e.message }, banner: '' }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (e.status === 403) return { fields, banner: '이 작업을 할 권한이 없습니다.' }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '' }
  return { fields, banner: stray.length > 0 ? stray.join(' ') : e.message || NETWORK }
}
