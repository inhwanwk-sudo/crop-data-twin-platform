// @trace FR-QUAL-04 FR-WORK-09
// One Idempotency-Key per approval intent (API spec 0.5.3) and the error wording of the quality screens (closed period guides to the reopen request, WO-424).
import { ApiError } from '@/api/errors'
import { createIntent } from '@/features/quality/intent'
import { describeError } from '@/features/quality/errors'

describe('intent', () => {
  it('the same content keeps its key while the outcome is unknown, a definite answer ends the intent', () => {
    const i = createIntent()
    const k1 = i.keyFor('p1|approve')
    expect(i.keyFor('p1|approve')).toBe(k1)
    i.settle('unknown')
    expect(i.keyFor('p1|approve')).toBe(k1)
    i.settle('rejected')
    expect(i.keyFor('p1|approve')).not.toBe(k1)
  })
  it('another target or action is another intent; keys are UUID v4', () => {
    const i = createIntent()
    const a = i.keyFor('p1|approve')
    expect(i.keyFor('p1|reject:x')).not.toBe(a)
    expect(a).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/)
  })
  it('outcomeOf: no response or 5xx = unknown, other statuses = rejected', () => {
    const i = createIntent()
    expect([i.outcomeOf({}), i.outcomeOf({ status: 0 }), i.outcomeOf({ status: 502 })]).toEqual(['unknown', 'unknown', 'unknown'])
    expect([i.outcomeOf({ status: 409 }), i.outcomeOf({ status: 403 })]).toEqual(['rejected', 'rejected'])
  })
})

describe('describeError', () => {
  const api = (status: number, code: string, message = '', fields: { field: string; code: string; message: string }[] = []) => new ApiError(status, code, message, fields, null)
  it('closed period names the reopen request', () => {
    const v = describeError(api(409, 'CLOSED_PERIOD'), [], '저장')
    expect(v.closed).toBe(true)
    expect(v.banner).toMatch(/마감/)
    expect(v.banner).toMatch(/재오픈/)
  })
  it('network error keeps the input and says pressing again is safe for approvals', () => {
    const v = describeError(new ApiError(0, 'NETWORK_ERROR', '', [], null), [], '승인')
    expect(v.network).toBe(true)
    expect(v.banner).toBe('응답을 받지 못했습니다. 같은 버튼을 다시 누르면 중복 없이 처리됩니다.')
  })
  it('concurrent update and a state conflict ask for a refresh', () => {
    expect(describeError(api(409, 'CONCURRENT_UPDATE'), [], '승인')).toMatchObject({ refresh: true, banner: '다른 곳에서 먼저 수정되었습니다. 최신 내용을 새로 불러왔습니다.' })
    const s = describeError(api(409, 'INVALID_STATE_TRANSITION', '이미 처리됨'), [], '승인')
    expect(s.refresh).toBe(true)
    expect(s.banner).toBe('이미 처리됨 최신 상태를 새로 불러왔습니다.')
  })
  it('idempotency conflict', () => expect(describeError(api(409, 'IDEMPOTENCY_CONFLICT'), [], '승인').banner).toMatch(/새로 고친 뒤/))
  it('known fields go beside the field, others to the banner, 403 shows the server text', () => {
    expect(describeError(api(400, 'VALIDATION_FAILED', 'x', [{ field: 'moisture_percent', code: 'c', message: '범위 밖' }]), ['moisture_percent'], '저장').fields).toEqual({ moisture_percent: '범위 밖' })
    expect(describeError(api(400, 'VALIDATION_FAILED', 'x', [{ field: 'zzz', code: 'c', message: '기타' }]), ['moisture_percent'], '저장').banner).toBe('기타')
    expect(describeError(api(403, 'PERMISSION_DENIED', '요청자 본인은 처리할 수 없습니다.'), [], '승인').banner).toBe('요청자 본인은 처리할 수 없습니다.')
  })
  it('a plain 409 conflict (pending request blocks the cancel) shows the server message', () => {
    expect(describeError(api(409, 'CONFLICT', '대기 중인 등급 변경 요청이 있어 취소할 수 없습니다.'), [], '취소').banner).toMatch(/^대기 중인 등급 변경 요청이 있어 취소할 수 없습니다\./)
  })
})
