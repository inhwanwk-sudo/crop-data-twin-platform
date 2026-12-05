// @trace FR-COST-03 FR-COST-05 FR-COST-08 FR-COST-09 FR-AUTH-06
// Standard error model (API spec 0.5.2) -> what SCR-COST-01/02 show. A closed period guides to the reopen request (ADR-0043), never a generic failure.
import { isApiError } from '@/api'

export interface ErrorView {
  fields: Record<string, string>
  banner: string
  closed: boolean
}
export const NETWORK = '요청을 처리하지 못했습니다. 네트워크 상태를 확인한 뒤 같은 내용으로 다시 시도해 주세요(중복 처리되지 않습니다).'
export const CLOSED_PERIOD_GUIDE = '마감된 월의 비용이라 저장할 수 없습니다. 마감 관리에서 재오픈을 요청하고 승인된 뒤 다시 시도해 주세요(재오픈 요청 절차).'
const PREP = '준비 계정은 정식 영농경영계정으로 전환한 뒤 이용할 수 있습니다. 계정 관리에서 전환해 주세요.'

export function describeError(e: unknown, known: readonly string[]): ErrorView {
  if (!isApiError(e) || e.status === 0) return { fields: {}, banner: NETWORK, closed: false }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { fields: {}, banner: CLOSED_PERIOD_GUIDE, closed: true }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    const base = f.field.split('.')[0]
    const key = known.includes(f.field) ? f.field : known.includes(base) ? base : null
    if (key) fields[key] = fields[key] ?? f.message
    else stray.push(f.message)
  }
  if (e.status === 403) {
    const prep = e.message.includes('준비 계정')
    return { fields, banner: prep ? PREP : e.message.includes('농장 대표') ? e.message : '이 작업을 할 권한이 없습니다.', closed: false }
  }
  if (e.status === 409) {
    if (e.errorCode === 'CONCURRENT_UPDATE') return { fields, banner: '다른 곳에서 먼저 바뀌었습니다. 화면을 새로고침한 뒤 다시 시도해 주세요.', closed: false }
    if (e.errorCode === 'IDEMPOTENCY_CONFLICT') return { fields, banner: '같은 요청 키로 다른 내용이 전달되었습니다. 새로 입력해 다시 저장해 주세요.', closed: false }
    return { fields, banner: e.message || '요청이 현재 상태와 맞지 않습니다. 화면을 새로고침한 뒤 다시 시도해 주세요.', closed: false }
  }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '', closed: false }
  return { fields, banner: stray.length > 0 ? stray.join(' ') : e.message || NETWORK, closed: false }
}
