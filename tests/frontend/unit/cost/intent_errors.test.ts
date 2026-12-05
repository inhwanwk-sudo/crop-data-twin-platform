// @trace FR-COST-03 FR-COST-05 FR-COST-08 FR-COST-09 FR-AUTH-06
// Money requests (API spec 0.5.3, ADR-0157): one Idempotency-Key per user intent, the SAME key for a retry of the same content, a NEW key once the content
// changed or the intent finished. And what each standard error says to the user (closed period guides to the reopen request, ADR-0043).
import { ApiError } from '@/api'
import { describeError, CLOSED_PERIOD_GUIDE } from '@/features/cost/errors'
import { createIntent } from '@/features/cost/intent'

describe('intent keys', () => {
  it('a retry of the same content reuses the key', () => {
    const i = createIntent()
    const a = i.keyFor('{"amount":1}')
    expect(i.keyFor('{"amount":1}')).toBe(a)
    expect(a).toMatch(/^[0-9a-f-]{36}$/)
  })
  it('changed content or a finished intent takes a new key', () => {
    const i = createIntent()
    const a = i.keyFor('x')
    expect(i.keyFor('y')).not.toBe(a)
    const b = i.keyFor('y')
    i.done()
    expect(i.keyFor('y')).not.toBe(b)
  })
  it('two intents do not share keys', () => {
    expect(createIntent().keyFor('x')).not.toBe(createIntent().keyFor('x'))
  })
})

const e = (status: number, code: string, message = '', fields: Array<{ field: string; code: string; message: string }> = []) => new ApiError(status, code, message, fields, null)

describe('error messages', () => {
  it('a closed month guides to the reopen request and marks the period as closed', () => {
    const v = describeError(e(409, 'CLOSED_PERIOD', '마감'), [])
    expect(v.closed).toBe(true)
    expect(v.banner).toBe(CLOSED_PERIOD_GUIDE)
    expect(CLOSED_PERIOD_GUIDE).toMatch(/재오픈/)
  })
  it('field errors known to the form go under their field, strays go to the banner', () => {
    const v = describeError(e(400, 'VALIDATION_FAILED', '입력', [{ field: 'amount', code: 'invalid', message: '금액 오류' }]), ['amount'])
    expect(v.fields).toEqual({ amount: '금액 오류' })
    expect(v.banner).toBe('')
    const w = describeError(e(400, 'VALIDATION_FAILED', '입력', [{ field: 'zzz', code: 'invalid', message: '이상함' }]), ['amount'])
    expect(w.banner).toContain('이상함')
  })
  it('a list-item field error (target_crop_cycle_ids.1) belongs to the list field', () => {
    const v = describeError(e(400, 'VALIDATION_FAILED', '입력', [{ field: 'target_crop_cycle_ids.1', code: 'x', message: '대상 오류' }]), ['target_crop_cycle_ids'])
    expect(v.fields.target_crop_cycle_ids).toBe('대상 오류')
  })
  it('concurrent update, idempotency conflict and duplicate each say what to do next', () => {
    expect(describeError(e(409, 'CONCURRENT_UPDATE', '먼저 수정'), []).banner).toMatch(/새로고침/)
    expect(describeError(e(409, 'IDEMPOTENCY_CONFLICT', ''), []).banner).toMatch(/새로/)
    expect(describeError(e(409, 'CONFLICT', '이미 등록되어 있습니다'), []).banner).toMatch(/이미 등록/)
    expect(describeError(e(409, 'INVALID_STATE_TRANSITION', '원천 사용 기록을 정정하세요'), []).banner).toMatch(/원천/)
  })
  it('a prep account is told to convert first; other 403 says no permission; no response is a network message', () => {
    expect(describeError(e(403, 'PERMISSION_DENIED', '준비 계정(FARM_STARTUP_PREP)은 정식 영농경영계정으로 전환한 뒤 이용할 수 있습니다'), []).banner).toMatch(/전환/)
    expect(describeError(e(403, 'PERMISSION_DENIED', '권한 없음'), []).banner).toMatch(/권한/)
    expect(describeError(new Error('x'), []).banner).toMatch(/네트워크/)
    expect(describeError(e(0, 'NETWORK_ERROR'), []).banner).toMatch(/네트워크/)
  })
})
