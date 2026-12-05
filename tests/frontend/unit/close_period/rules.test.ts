// @trace FR-AUTH-20 FR-AUTH-21 FR-AUTH-22 FR-WORK-09
// Role x state button table of SCR-CLOSE-01 / SCR-CLOSE-02 (ADR-0061: no permission = hidden, not possible = visible but disabled with the reason),
// month and reason validation, labels. The server stays the judge of every action.
import { describe, expect, it } from 'vitest'
import {
  CLOSED_REASON, NOT_SETTLED_REASON, OWN_REQUEST_REASON, PREP_REASON,
  approveAction, currentMonthKst, monthActions, periodLabel, seasonActions, validateMonth, validateReason,
  type ClosePerms,
} from '@/features/close_period/rules'

const OWNER: ClosePerms = { close: true, request: true, reopen: true }
const MANAGER: ClosePerms = { close: false, request: true, reopen: false }
const ADMIN: ClosePerms = { close: false, request: false, reopen: true }
const NONE: ClosePerms = { close: false, request: false, reopen: false }
const open = { closed: false, periodId: null }
const closed = { closed: true, periodId: 'p1' }
const ok = { prep: false }

describe('monthActions (SCR-CLOSE-01 month close)', () => {
  it('FARM_OWNER, open month: execute enabled, no reopen request', () => {
    const a = monthActions(OWNER, open, ok)
    expect(a.execute).toEqual({ show: true, enabled: true, reason: '' })
    expect(a.request.show).toBe(false)
  })
  it('FARM_OWNER, closed month: execute stays visible but disabled with the reason, reopen request is offered', () => {
    const a = monthActions(OWNER, closed, ok)
    expect(a.execute).toEqual({ show: true, enabled: false, reason: CLOSED_REASON })
    expect(a.request).toEqual({ show: true, enabled: true, reason: '' })
  })
  it('FARM_MANAGER holds no close permission: execute hidden; reopen request only for a closed month', () => {
    expect(monthActions(MANAGER, open, ok).execute.show).toBe(false)
    expect(monthActions(MANAGER, open, ok).request.show).toBe(false)
    expect(monthActions(MANAGER, closed, ok).execute.show).toBe(false)
    expect(monthActions(MANAGER, closed, ok).request).toEqual({ show: true, enabled: true, reason: '' })
  })
  it('SYS_ADMIN and roles without any close code see no month action', () => {
    for (const p of [ADMIN, NONE]) {
      const a = monthActions(p, closed, ok)
      expect(a.execute.show).toBe(false)
      expect(a.request.show).toBe(false)
    }
  })
  it('a preparation account is disabled with the reason (money/approval API is refused for it)', () => {
    const a = monthActions(OWNER, open, { prep: true })
    expect(a.execute).toEqual({ show: true, enabled: false, reason: PREP_REASON })
    const b = monthActions(OWNER, closed, { prep: true })
    expect(b.request).toEqual({ show: true, enabled: false, reason: PREP_REASON })
  })
  it('a closed month without a known period id cannot be requested (nothing to point at)', () => {
    expect(monthActions(OWNER, { closed: true, periodId: null }, ok).request.enabled).toBe(false)
  })
})

describe('seasonActions (SCR-CLOSE-01 season close, one row per crop cycle)', () => {
  it('only a SETTLED cycle can be closed', () => {
    expect(seasonActions(OWNER, { status: 'SETTLED' }, null, ok).execute).toEqual({ show: true, enabled: true, reason: '' })
    for (const s of ['PLANNED', 'IN_PROGRESS', 'HARVESTED', 'STOPPED', 'FAILED']) {
      const e = seasonActions(OWNER, { status: s }, null, ok).execute
      expect(e.show).toBe(true)
      expect(e.enabled).toBe(false)
      expect(e.reason).toContain(NOT_SETTLED_REASON)
    }
  })
  it('a season-closed cycle offers the reopen request instead', () => {
    const a = seasonActions(OWNER, { status: 'CLOSED' }, 'sp1', ok)
    expect(a.execute.show).toBe(false)
    expect(a.request).toEqual({ show: true, enabled: true, reason: '' })
    expect(seasonActions(MANAGER, { status: 'CLOSED' }, 'sp1', ok).request.show).toBe(true)
    expect(seasonActions(NONE, { status: 'CLOSED' }, 'sp1', ok).request.show).toBe(false)
  })
  it('only FARM_OWNER (CLOSE_PERIOD_CLOSE) executes; the manager sees no execute button', () => {
    expect(seasonActions(MANAGER, { status: 'SETTLED' }, null, ok).execute.show).toBe(false)
    expect(seasonActions(ADMIN, { status: 'SETTLED' }, null, ok).execute.show).toBe(false)
  })
  it('a preparation account is disabled with the reason', () => {
    expect(seasonActions(OWNER, { status: 'SETTLED' }, null, { prep: true }).execute).toEqual({ show: true, enabled: false, reason: PREP_REASON })
  })
})

describe('approveAction (SCR-CLOSE-02 detail panel)', () => {
  const req = { requested_by: 'u-other' }
  it('FARM_OWNER and SYS_ADMIN approve the request of someone else', () => {
    expect(approveAction(OWNER, req, 'u-me', ok)).toEqual({ show: true, enabled: true, reason: '' })
    expect(approveAction(ADMIN, req, 'u-me', ok)).toEqual({ show: true, enabled: true, reason: '' })
  })
  it('the requester cannot approve his own request: visible but disabled with the reason (ADR-0102)', () => {
    expect(approveAction(OWNER, { requested_by: 'u-me' }, 'u-me', ok)).toEqual({ show: true, enabled: false, reason: OWN_REQUEST_REASON })
  })
  it('FARM_MANAGER (request only) does not see an approve button', () => {
    expect(approveAction(MANAGER, req, 'u-me', ok).show).toBe(false)
  })
  it('a preparation account is disabled with the reason', () => {
    expect(approveAction(OWNER, req, 'u-me', { prep: true })).toEqual({ show: true, enabled: false, reason: PREP_REASON })
  })
})

describe('validateMonth', () => {
  it('accepts YYYY-MM with a real month', () => {
    expect(validateMonth('2027-05')).toBe('')
    expect(validateMonth('2027-12')).toBe('')
  })
  it('refuses empty, wrong format and impossible months', () => {
    expect(validateMonth('')).not.toBe('')
    for (const v of ['abc', '2027-5', '2027-13', '2027-00', '27-05', '2027/05', '2027-05-01', '1999-12', '2101-01']) expect(validateMonth(v), v).not.toBe('')
  })
})

describe('validateReason', () => {
  it('requires a non-blank reason of at most 500 characters', () => {
    expect(validateReason('   ', '재오픈 사유')).toBe('재오픈 사유를 입력해 주세요.')
    expect(validateReason('x'.repeat(501), '재오픈 사유')).toContain('500')
    expect(validateReason(' 정정 필요 ', '재오픈 사유')).toBe('')
  })
})

describe('currentMonthKst', () => {
  it('is the Asia/Seoul calendar month (a UTC evening is already the next month in Korea)', () => {
    expect(currentMonthKst(new Date('2027-05-10T01:00:00Z'))).toBe('2027-05')
    expect(currentMonthKst(new Date('2027-05-31T16:00:00Z'))).toBe('2027-06')
    expect(currentMonthKst(new Date('2026-12-31T15:30:00Z'))).toBe('2027-01')
  })
})

describe('periodLabel', () => {
  it('names a month close by its month and a season close by its crop cycle', () => {
    expect(periodLabel({ close_type: 'MONTHLY_CLOSE', period_year_month: '2027-03', crop_cycle_id: null })).toBe('2027-03 월 마감')
    expect(periodLabel({ close_type: 'SEASON_CLOSE', period_year_month: null, crop_cycle_id: '2026-A01-RICE-KOS-TG-0001' })).toBe('2026-A01-RICE-KOS-TG-0001 시즌 마감')
  })
})
