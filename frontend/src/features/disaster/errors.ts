// @trace FR-DISASTER-01 FR-DISASTER-04 FR-DISASTER-05
// Standard error model (API spec 0.5.2) -> what the disaster screens show. A closed month guides to the reopen request (ADR-0043, ClosedAwareBanner adds the link for
// roles that may request it); a dead network keeps the input and offers a retry; a 403 for money is never expected (the screen sends none).
import { isApiError } from '@/api'

export interface ErrorView {
  fields: Record<string, string>
  banner: string
  closed: boolean
  network: boolean
}
export const CLOSED_PERIOD_GUIDE = '마감된 월의 기록이라 변경할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'

export function describeError(e: unknown, known: readonly string[], verb = '저장'): ErrorView {
  if (!isApiError(e) || e.status === 0) {
    const read = verb === '조회'
    return {
      fields: {},
      banner: read ? '연결이 불안정해 조회하지 못했습니다. 연결을 확인한 뒤 다시 조회해 주세요.' : `${verb}하지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요. 입력한 내용은 그대로 남아 있습니다.`,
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
  if (e.status === 409) return { fields, banner: `${e.message || '현재 상태에서는 할 수 없습니다.'} 내용을 확인한 뒤 다시 시도해 주세요.`, closed: false, network: false }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '', closed: false, network: false }
  return { fields, banner: stray.length > 0 ? stray.join(' ') : e.message || `${verb}하지 못했습니다.`, closed: false, network: false }
}
