// @trace FR-RISK-01 FR-RISK-02 FR-DATASRC-01 FR-WORK-09
// Standard error model (API spec 0.5.2) -> what the market-risk and data-source screens show. A closed month guides to the reopen request (ADR-0043; ClosedAwareBanner adds the link for the roles that
// may request it); a dead network keeps the input and offers a retry (`network`: the attempt may or may not have reached the server); a 409 asks for a fresh look; a 403 for money is never expected
// (the screen sends none to a worker).
import { isApiError } from '@/api'

export interface ErrorView {
  fields: Record<string, string>
  banner: string
  closed: boolean
  /** The request got no answer: the write may have been applied. The next save looks before it sends again. */
  network: boolean
}
export const CLOSED_PERIOD_GUIDE = '마감된 월의 기록이라 변경할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'
export const OFFLINE_REASON = '연결이 없어 저장할 수 없습니다. 입력한 내용은 그대로 유지됩니다. 연결되면 다시 저장해 주세요.'

export function describeError(e: unknown, known: readonly string[], verb = '저장'): ErrorView {
  if (!isApiError(e) || e.status === 0) {
    const read = verb === '조회'
    return {
      fields: {},
      banner: read ? '연결이 불안정해 조회하지 못했습니다. 온라인에서만 확인할 수 있으니 연결을 확인한 뒤 다시 시도해 주세요.' : `${verb}하지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요. 입력한 내용은 그대로 남아 있습니다.`,
      closed: false,
      network: true,
    }
  }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { fields: {}, banner: CLOSED_PERIOD_GUIDE, closed: true, network: false }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (e.status === 403) return { fields, banner: e.message || '이 작업을 할 권한이 없습니다.', closed: false, network: false }
  if (e.status === 409) return { fields, banner: `${e.message || '현재 상태에서는 할 수 없습니다.'} 화면을 새로 고쳐 내용을 확인한 뒤 다시 시도해 주세요.`, closed: false, network: false }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '', closed: false, network: false }
  return { fields, banner: stray.length > 0 ? stray.join(' ') : e.message || `${verb}하지 못했습니다.`, closed: false, network: false }
}
