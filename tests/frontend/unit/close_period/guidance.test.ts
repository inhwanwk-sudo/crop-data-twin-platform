// @trace FR-AUTH-22 FR-WORK-09
// The closed-period guidance other screens reuse (RESULT-WO-326): a 409 CLOSED_PERIOD is recognised and routed to the reopen request screen with the
// period it concerns; it is never turned into a generic permission error.
import { describe, expect, it } from 'vitest'
import { ApiError } from '@/api/errors'
import { REOPEN_ROUTE, closedPeriodMessage, isClosedPeriodError, reopenRequestPath } from '@/features/close_period/guidance'

describe('isClosedPeriodError', () => {
  it('is true only for a 409 with the CLOSED_PERIOD code', () => {
    expect(isClosedPeriodError(new ApiError(409, 'CLOSED_PERIOD', 'x', [], null))).toBe(true)
    expect(isClosedPeriodError(new ApiError(409, 'CONCURRENT_UPDATE', 'x', [], null))).toBe(false)
    expect(isClosedPeriodError(new ApiError(403, 'PERMISSION_DENIED', 'x', [], null))).toBe(false)
    expect(isClosedPeriodError(new Error('x'))).toBe(false)
    expect(isClosedPeriodError(null)).toBe(false)
  })
})

describe('reopenRequestPath', () => {
  it('points at SCR-CLOSE-02 with the month or the crop cycle', () => {
    expect(REOPEN_ROUTE).toBe('/close/reopen')
    expect(reopenRequestPath({ month: '2027-04' })).toBe('/close/reopen?month=2027-04')
    expect(reopenRequestPath({ cropCycleId: '2027-A01-RICE-KOS-TG-0001' })).toBe('/close/reopen?crop_cycle_id=2027-A01-RICE-KOS-TG-0001')
    expect(reopenRequestPath({ closePeriodId: 'c0', month: '2027-04' })).toBe('/close/reopen?close_period_id=c0&month=2027-04')
  })
  it('without a target it is the bare screen, and a value is URL-encoded', () => {
    expect(reopenRequestPath({})).toBe('/close/reopen')
    expect(reopenRequestPath({ month: 'a b' })).toBe('/close/reopen?month=a%20b')
  })
})

describe('closedPeriodMessage', () => {
  it('names the reopen request procedure and who may start it', () => {
    expect(closedPeriodMessage(true)).toContain('재오픈 요청')
    expect(closedPeriodMessage(false)).toContain('재오픈 요청')
    expect(closedPeriodMessage(false)).toContain('관리자')
  })
})
