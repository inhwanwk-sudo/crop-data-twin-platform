// @trace FR-CYCLE-02 FR-CYCLE-03 FR-CYCLE-05 FR-CYCLE-08
// What the screens show for the standard error model (API spec 0.5.2) on the crop-cycle calls: field errors under their
// field, closed-period answers with the reopen guidance (ADR-0043), a changed state with the refresh hint (screen spec).
import { describe, expect, it } from 'vitest'
import { ApiError } from '@/api/errors'
import { describeCycleError } from '@/features/crop_cycle/errors'

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) =>
  new ApiError(status, code, message, fields, 'c-1')

describe('describeCycleError', () => {
  it('puts a field error under its field and keeps the banner empty', () => {
    const v = describeCycleError(err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', [{ field: 'cultivation_type', code: 'hyphen_not_allowed', message: '재배방식 코드에는 하이픈(-)을 쓸 수 없습니다' }]), ['cultivation_type'])
    expect(v.fields.cultivation_type).toMatch(/하이픈/)
    expect(v.banner).toBe('')
    expect(v.refresh).toBe(false)
  })
  it('a field error of a field not on the screen goes to the banner', () => {
    const v = describeCycleError(err(400, 'VALIDATION_FAILED', 'x', [{ field: 'zzz', code: 'c', message: '알 수 없는 항목' }]), ['season_year'])
    expect(v.banner).toBe('알 수 없는 항목')
  })
  it('a conflict keeps the server message and the field hints (overlap)', () => {
    const v = describeCycleError(err(409, 'CONFLICT', '같은 필지의 다른 작형과 재배 기간이 겹칩니다.', [{ field: 'planned_start_date', code: 'period_overlap', message: '다른 작형과 기간이 겹칩니다' }]), ['planned_start_date'])
    expect(v.fields.planned_start_date).toBe('다른 작형과 기간이 겹칩니다')
    expect(v.banner).toMatch(/겹칩니다/)
  })
  it('a changed state is the spec message plus a refresh action', () => {
    const v = describeCycleError(err(409, 'INVALID_STATE_TRANSITION', '작형 상태를 PLANNED에서 HARVESTED(으)로 바꿀 수 없습니다.'), [])
    expect(v.banner).toContain('상태가 바뀌었습니다. 새로고침 후 다시 시도')
    expect(v.refresh).toBe(true)
  })
  it('a closed period leads to the reopen request procedure, not a bare failure', () => {
    const v = describeCycleError(err(409, 'CLOSED_PERIOD', '작형 X 은(는) 시즌 마감되어 변경할 수 없습니다.'), [])
    expect(v.banner).toContain('시즌 마감되어')
    expect(v.banner).toMatch(/재오픈 요청/)
    expect(v.refresh).toBe(false)
  })
  it('403 and a network failure have their own texts', () => {
    expect(describeCycleError(err(403, 'PERMISSION_DENIED', 'x'), []).banner).toBe('이 작업을 할 권한이 없습니다.')
    expect(describeCycleError(new Error('boom'), []).banner).toMatch(/네트워크/)
  })
})
