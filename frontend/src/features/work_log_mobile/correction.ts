// @trace FR-WORK-07 FR-WORK-09 FR-AUTH-04
// SCR-WORK-M-01 정정 모드 (QA-D-058, ADR-0177 item 4): a FIELD_WORKER corrects a work log he wrote himself. Online only (API 0.5.5), before the
// month is closed, a reason is required, and there is no price/rate/amount field for any role (ADR-0176 item 2). The server decides who may
// (own log, assigned cycle, open month); this file keeps the screen's own rules and texts pure and unit-testable.
// Only `details` is corrected here: PATCH /work-logs/{id} takes details, category, extra_data + reason + expected_updated_at, and the quantity is
// not editable through it (ADR-0148). Route /m/work/mine -> /m/work/:workLogId/edit is a WO-231 assumption (see RESULT-WO-231).
import { isApiError } from '@/api'
import { describeError, type ErrorView } from '@/features/work_log_admin/errors'
import type { WorkLog } from '@/features/work_log_admin/types'

export const MAX_DETAILS = 2000
export const MAX_REASON = 500
export const NOT_MINE = '본인이 작성한 작업일지만 정정할 수 있습니다. 다른 사람이 쓴 일지는 농장 관리자에게 요청해 주세요.'
export const CANCELLED_LOG = '취소된 작업일지는 정정할 수 없습니다.'
export const OFFLINE_REASON = '오프라인에서는 정정할 수 없습니다. 연결된 뒤에 저장해 주세요. 입력한 내용은 이 화면에 남아 있습니다.'
export const CLOSED_FOR_WORKER = '해당 월이 마감되어 정정할 수 없습니다. 농장 관리자에게 요청해 주세요.'
export const NOT_EDITABLE_FIELDS = '작업량·자재·인력·장비는 이 화면에서 바꿀 수 없습니다. 바꿔야 하면 농장 관리자에게 요청해 주세요.'

/** My live logs, newest first. The server already scopes a FIELD_WORKER; the author check is a second line of defence on the client. */
export function ownLogs(logs: readonly WorkLog[], me: string): WorkLog[] {
  return logs.filter((l) => l.user_id === me && !l.cancelled_at).sort((a, b) => b.log_date.localeCompare(a.log_date) || a.work_log_id.localeCompare(b.work_log_id))
}

/** Why this log cannot be corrected by `me` at all (null = open for correction). */
export function blockReason(log: WorkLog, me: string): string | null {
  if (log.user_id !== me) return NOT_MINE
  if (log.cancelled_at) return CANCELLED_LOG
  return null
}

export interface CorrectionInput {
  details: string
  reason: string
}
export interface CorrectionCheck {
  errors: Record<string, string>
  /** The PATCH body (without expected_updated_at); null while something is wrong. */
  body: { details: string; reason: string } | null
}

export function checkCorrection(original: string | null, input: CorrectionInput): CorrectionCheck {
  const errors: Record<string, string> = {}
  const details = input.details.trim()
  const reason = input.reason.trim()
  if (!reason) errors.reason = '정정 사유를 입력해 주세요'
  else if (reason.length > MAX_REASON) errors.reason = `정정 사유는 ${MAX_REASON}자 이하로 입력해 주세요`
  if (details.length > MAX_DETAILS) errors.details = `작업 내용은 ${MAX_DETAILS}자 이하로 입력해 주세요`
  else if (details === '' && (original ?? '') !== '') errors.details = '작업 내용을 비워서 정정할 수 없습니다'
  else if (details === (original ?? '').trim() && !errors.reason) errors.details = '바꾼 내용이 없습니다'
  if (Object.keys(errors).length > 0) return { errors, body: null }
  return { errors, body: { details, reason } }
}

/** Server answer -> what the worker sees. Closed month: ask the manager (the worker has no reopen right, so no link). */
export function correctionError(e: unknown): ErrorView {
  const v = describeError(e, ['details', 'reason', 'change_reason'])
  if (v.kind === 'closed') return { ...v, banner: CLOSED_FOR_WORKER }
  if (v.fields.change_reason) {
    const { change_reason, ...rest } = v.fields
    return { ...v, fields: { ...rest, reason: change_reason } }
  }
  return v
}

/** A failed read of the log or the list: says what failed and that a retry exists. */
export function readError(e: unknown): string {
  if (isApiError(e) && e.status === 403) return '이 작업일지를 볼 권한이 없습니다.'
  if (isApiError(e) && e.status === 404) return '작업일지를 찾을 수 없습니다.'
  return '작업일지를 불러오지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요.'
}
