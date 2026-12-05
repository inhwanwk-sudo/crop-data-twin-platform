// @trace FR-EQUIP-01 FR-EQUIP-07
// Standard error model (API spec 0.5.2) -> what SCR-EQUIP-01 shows. A closed period guides to the reopen request (ADR-0043).
import { isApiError } from '@/api'

export interface ErrorView {
  fields: Record<string, string>
  banner: string
  closed: boolean
}
const NETWORK = '요청을 처리하지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요.'
export const CLOSED_PERIOD_GUIDE = '마감된 월의 기록이라 정정할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'

export function describeError(e: unknown, known: readonly string[]): ErrorView {
  if (!isApiError(e)) return { fields: {}, banner: NETWORK, closed: false }
  if (e.status === 409 && e.errorCode === 'CLOSED_PERIOD') return { fields: {}, banner: CLOSED_PERIOD_GUIDE, closed: true }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (e.status === 403) return { fields, banner: '이 작업을 할 권한이 없습니다.', closed: false }
  if (e.status === 409) return { fields, banner: `${e.message || '다른 곳에서 먼저 바뀌었습니다.'} 화면을 새로고침한 뒤 다시 시도해 주세요.`, closed: false }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '', closed: false }
  return { fields, banner: stray.length > 0 ? stray.join(' ') : e.message || NETWORK, closed: false }
}
