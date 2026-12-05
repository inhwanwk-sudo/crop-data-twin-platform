// @trace FR-PEST-01 FR-PEST-02 FR-PEST-03
// Standard error model (API spec 0.5.2) -> what the pest screens show. A closed month guides to the reopen request (ADR-0043); AI failures (503 AI_UNAVAILABLE in
// stub mode, 429 limits, 409 in flight) are normal notices that never touch the pest record; a dead network keeps the input and offers a retry; the requester's own
// review attempt (403) says why.
import { isApiError } from '@/api'

export type ErrorKind = 'closed' | 'network' | 'ai_unavailable' | 'rate' | 'inflight' | 'concurrent' | 'own_request' | 'forbidden' | 'conflict' | 'fields' | 'other'
export interface ErrorView {
  fields: Record<string, string>
  banner: string
  kind: ErrorKind
}
export const CLOSED_PERIOD_GUIDE = '마감된 월의 기록이라 변경할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'
export const AI_UNAVAILABLE_TEXT = '지금은 AI 조언을 받을 수 없습니다. 병해충 기록은 그대로 저장되어 있습니다. 잠시 후 다시 시도해 주세요.'
const SAVED_NOTE = '병해충 기록은 그대로 저장되어 있습니다.'

export function describeError(e: unknown, known: readonly string[], verb = '저장'): ErrorView {
  if (!isApiError(e) || e.status === 0) {
    if (verb === '조회') return { fields: {}, banner: '연결이 불안정해 조회하지 못했습니다. 연결을 확인한 뒤 다시 조회해 주세요.', kind: 'network' }
    if (verb === 'AI 조언') return { fields: {}, banner: `연결이 불안정해 AI 조언을 받지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요. ${SAVED_NOTE}`, kind: 'network' }
    return { fields: {}, banner: `${verb}하지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요. 입력한 내용은 그대로 남아 있습니다.`, kind: 'network' }
  }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { fields: {}, banner: CLOSED_PERIOD_GUIDE, kind: 'closed' }
  if (e.status === 409 && e.errorCode === 'CONCURRENT_UPDATE') return { fields: {}, banner: '다른 사용자가 먼저 수정했습니다. 최신 내용을 새로 불러온 뒤 다시 시도해 주세요.', kind: 'concurrent' }
  if (e.status === 429) return { fields: {}, banner: e.message || 'AI 조언 요청이 너무 잦습니다. 잠시 후 다시 시도해 주세요.', kind: 'rate' }
  if (e.status === 503 && e.fieldErrors.some((f) => f.code === 'AI_UNAVAILABLE' || f.code === 'AI_BUDGET_REACHED')) {
    const msg = e.fieldErrors[0]?.message || e.message || AI_UNAVAILABLE_TEXT
    return { fields: {}, banner: msg.includes('병해충 기록') ? msg : `${msg} ${SAVED_NOTE}`, kind: 'ai_unavailable' }
  }
  if (e.status >= 500) return { fields: {}, banner: `${verb}하지 못했습니다. 잠시 후 다시 시도해 주세요.`, kind: 'other' }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (e.status === 403) {
    if (e.message.includes('본인이 요청한')) return { fields, banner: '본인이 요청한 AI 조언은 검토할 수 없습니다. 요청자와 검토자는 달라야 합니다.', kind: 'own_request' }
    return { fields, banner: '이 작업을 할 권한이 없습니다.', kind: 'forbidden' }
  }
  if (e.status === 409) return { fields, banner: `${e.message || '현재 상태에서는 할 수 없습니다.'} 내용을 확인한 뒤 다시 시도해 주세요.`, kind: e.message.includes('이미 요청하는 중') ? 'inflight' : 'conflict' }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '', kind: 'fields' }
  return { fields, banner: stray.length > 0 ? stray.join(' ') : e.message || `${verb}하지 못했습니다.`, kind: 'other' }
}
