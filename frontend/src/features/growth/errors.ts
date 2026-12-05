// @trace FR-GROW-01 FR-GROW-03 FR-GROW-04
// Standard error model (API spec 0.5.2) -> what the growth screens show. A closed month guides to the reopen request (ADR-0043/ADR-0177 #2); a dead network keeps the input and
// offers a retry; a 422 (REQUIRED_BY_STAGE / OUT_OF_RANGE, ADR-0078) is put beside its field; the 400 'no measured value' (AT_LEAST_ONE_REQUIRED on all seven fields) is ONE message.
import { isApiError } from '@/api'
import { FIELD_LABEL, MEASUREMENT_NEEDED_TEXT } from './rules'

export type ErrorKind = 'closed' | 'network' | 'concurrent' | 'forbidden' | 'conflict' | 'fields' | 'other'
export interface ErrorView {
  fields: Record<string, string>
  banner: string
  kind: ErrorKind
}
export const CLOSED_PERIOD_GUIDE = '마감된 월의 기록이라 변경할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'

export function describeError(e: unknown, known: readonly string[], verb = '저장'): ErrorView {
  if (!isApiError(e) || e.status === 0) {
    if (verb === '조회') return { fields: {}, banner: '연결이 불안정해 조회하지 못했습니다. 연결을 확인한 뒤 다시 조회해 주세요.', kind: 'network' }
    return { fields: {}, banner: `${verb}하지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요. 입력한 내용은 그대로 남아 있습니다.`, kind: 'network' }
  }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { fields: {}, banner: CLOSED_PERIOD_GUIDE, kind: 'closed' }
  if (e.status === 409 && e.errorCode === 'CONCURRENT_UPDATE') return { fields: {}, banner: '다른 사용자가 먼저 수정했습니다. 최신 내용을 새로 불러온 뒤 다시 시도해 주세요.', kind: 'concurrent' }
  if (e.status >= 500) return { fields: {}, banner: `${verb}하지 못했습니다. 잠시 후 다시 시도해 주세요.`, kind: 'other' }
  if (e.status === 403) return { fields: {}, banner: '이 작업을 할 권한이 없습니다.', kind: 'forbidden' }
  if (e.status === 409) return { fields: {}, banner: `${e.message || '현재 상태에서는 할 수 없습니다.'} 내용을 확인한 뒤 다시 시도해 주세요.`, kind: 'conflict' }
  if (e.fieldErrors.length > 0 && e.fieldErrors.every((f) => f.code === 'AT_LEAST_ONE_REQUIRED')) return { fields: {}, banner: MEASUREMENT_NEEDED_TEXT, kind: 'other' }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (!known.includes(f.field)) {
      stray.push(f.message)
      continue
    }
    // the server's text names the API field; the screen names the field by its label
    fields[f.field] = f.code === 'REQUIRED_BY_STAGE' ? `이 생육단계에서는 '${FIELD_LABEL[f.field] ?? f.field}' 항목이 필수입니다(잠정 기준).` : f.message
  }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '', kind: 'fields' }
  return { fields, banner: stray.length > 0 ? stray.join(' ') : e.message || `${verb}하지 못했습니다.`, kind: 'other' }
}
