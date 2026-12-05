// @trace FR-WORK-07 FR-WORK-09 FR-AUTH-04
// Pure rules of the SCR-WORK-M-01 correction mode (QA-D-058, WO-231).
import { ApiError } from '@/api/errors'
import { CLOSED_FOR_WORKER, NOT_MINE, blockReason, checkCorrection, correctionError, ownLogs } from '@/features/work_log_mobile/correction'
import type { WorkLog } from '@/features/work_log_admin/types'

const log = (o: Partial<WorkLog>): WorkLog => ({
  work_log_id: 'w1', crop_cycle_id: 'C1', work_plan_id: null, work_code_id: null, work_code: null, work_name: '파종', user_id: 'me', log_date: '2027-05-09',
  is_exception_work: false, category: null, details: '메모', actual_qty: null, actual_unit: null, sync_status: 'SYNCED', sync_conflict_data: null,
  out_of_plan: false, plan_comparison: null, updated_at: 't', cancelled_at: null, cancel_reason: null, ...o,
})

describe('correction mode rules', () => {
  it('lists only my live logs, newest first', () => {
    const out = ownLogs([log({ work_log_id: 'a', log_date: '2027-05-01' }), log({ work_log_id: 'b', user_id: 'other' }), log({ work_log_id: 'c', cancelled_at: 'x' }), log({ work_log_id: 'd', log_date: '2027-05-09' })], 'me')
    expect(out.map((l) => l.work_log_id)).toEqual(['d', 'a'])
  })
  it('blocks another author and a cancelled log', () => {
    expect(blockReason(log({ user_id: 'other' }), 'me')).toBe(NOT_MINE)
    expect(blockReason(log({ cancelled_at: 'x' }), 'me')).toMatch(/취소/)
    expect(blockReason(log({}), 'me')).toBeNull()
  })
  it('requires a reason and a real change, and never produces a money key', () => {
    expect(checkCorrection('메모', { details: '새 메모', reason: '' }).errors).toEqual({ reason: '정정 사유를 입력해 주세요' })
    expect(checkCorrection('메모', { details: '메모 ', reason: '사유' }).errors.details).toBe('바꾼 내용이 없습니다')
    expect(checkCorrection('메모', { details: '', reason: '사유' }).errors.details).toMatch(/비워서/)
    const ok = checkCorrection('메모', { details: ' 새 메모 ', reason: ' 오기 ' })
    expect(ok.body).toEqual({ details: '새 메모', reason: '오기' })
    expect(Object.keys(ok.body ?? {})).toEqual(['details', 'reason'])
    expect(checkCorrection(null, { details: '처음 메모', reason: '추가' }).body).not.toBeNull()
  })
  it('a closed month tells the worker to ask the manager (no reopen wording)', () => {
    const v = correctionError(new ApiError(409, 'CLOSED_PERIOD', '', [], null))
    expect(v.banner).toBe(CLOSED_FOR_WORKER)
    expect(v.banner).not.toMatch(/재오픈/)
    expect(v.kind).toBe('closed')
  })
  it('a server reason error goes under the reason field', () => {
    const v = correctionError(new ApiError(400, 'VALIDATION_FAILED', 'x', [{ field: 'change_reason', code: 'required', message: '사유 필수' }], null))
    expect(v.fields).toEqual({ reason: '사유 필수' })
  })
})
