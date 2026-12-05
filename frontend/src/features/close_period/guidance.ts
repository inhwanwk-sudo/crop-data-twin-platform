// @trace FR-AUTH-22 FR-WORK-09
// Closed-period guidance (ADR-0043, FR-WORK-09): a write that the server refuses with 409 CLOSED_PERIOD must never turn into a generic "save failed"
// or a permission error. The user is told the period is closed and is guided to the reopen request (SCR-CLOSE-02). Other screens reuse this file and
// the component `components/CloseGuidance.vue` (see RESULT-WO-326 for how to connect them).
import { isApiError } from '@/api'

export const REOPEN_ROUTE = '/close/reopen'

/** True for the standard error of a write into a closed month / closed season. */
export function isClosedPeriodError(e: unknown): boolean {
  return isApiError(e) && e.status === 409 && e.errorCode === 'CLOSED_PERIOD'
}

export interface ReopenTarget {
  closePeriodId?: string
  /** YYYY-MM of a month close. */
  month?: string
  /** Crop cycle of a season close. */
  cropCycleId?: string
}

/** Link to SCR-CLOSE-02 with the period it concerns (the screen resolves the close_period_id from month / crop cycle when it is not given). */
export function reopenRequestPath(t: ReopenTarget): string {
  const q: string[] = []
  if (t.closePeriodId) q.push(`close_period_id=${encodeURIComponent(t.closePeriodId)}`)
  if (t.month) q.push(`month=${encodeURIComponent(t.month)}`)
  if (t.cropCycleId) q.push(`crop_cycle_id=${encodeURIComponent(t.cropCycleId)}`)
  return q.length > 0 ? `${REOPEN_ROUTE}?${q.join('&')}` : REOPEN_ROUTE
}

/** The sentence under the heading. A user who may request a reopening gets the procedure; the others are told whom to ask. */
export function closedPeriodMessage(canRequest: boolean): string {
  return canRequest
    ? '이 기간의 기록은 일반 수정으로 바꿀 수 없습니다. 재오픈 요청을 올리고 대표자의 승인을 받은 뒤 다시 시도해 주세요.'
    : '이 기간의 기록은 일반 수정으로 바꿀 수 없습니다. 재오픈 요청은 농장 관리자 또는 대표자만 할 수 있으니 관리자에게 요청을 부탁해 주세요.'
}

/**
 * True for a banner text that is the closed-period guidance (the screens' `CLOSED_PERIOD_GUIDE` constants and the server's CLOSED_PERIOD message both name the
 * closed period and the reopen request). Used by `ClosedAwareBanner` to attach the reopen-request link to the screens' own wording.
 */
export function isClosedGuideText(text: string): boolean {
  return /마감/.test(text) && /재오픈/.test(text)
}
