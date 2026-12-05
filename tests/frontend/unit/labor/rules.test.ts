// @trace FR-LABOR-01 FR-LABOR-03 FR-LABOR-04 FR-LABOR-05 FR-LABOR-06 FR-LABOR-07
// Pure rules of SCR-LABOR-01 (WO-226): rate versions (ADR-0054 pattern C), action availability (ADR-0057/0061), DAY/JOB and
// hours -> days (ADR-0067), usage correction bodies (ADR-0176: FIELD_WORKER never sends money).
import { describe, expect, it } from 'vitest'
import {
  allowedPayBases,
  buildCorrectionBody,
  buildEndBody,
  buildRateBody,
  cashBasisText,
  correctionAction,
  endAction,
  exampleConversion,
  formatWon,
  isCancelCorrection,
  prevDay,
  rateState,
  startNotice,
  todayKst,
  toCorrectionForm,
  validateCorrection,
  validateEnd,
  validateHours,
  validateRateForm,
} from '@/features/labor/rules'
import type { RateRecord, UsageRecord } from '@/features/labor/types'

const rate = (over: Partial<RateRecord> = {}): RateRecord => ({
  labor_rate_id: 'r1',
  farm_business_id: 'farm-1',
  labor_type: 'SELF',
  standard_daily_rate: 100000,
  effective_start_date: '2027-01-01',
  effective_end_date: null,
  created_at: '2027-01-01T00:00:00+00:00',
  ...over,
})
const usage = (over: Partial<UsageRecord> = {}): UsageRecord => ({
  labor_usage_id: 'u1',
  work_log_id: 'w1',
  worker_id: null,
  labor_type: 'HIRED',
  pay_basis: 'DAY',
  paid_yn: true,
  work_hours: 4,
  work_days: 0.5,
  unit_rate_amount: 120000,
  cash_cost_amount: 60000,
  management_cost_amount: 60000,
  is_cancelled: false,
  warnings: [],
  updated_at: '2027-05-10T01:00:00+00:00',
  ...over,
})

describe('dates', () => {
  it('today is the Asia/Seoul date', () => {
    expect(todayKst(new Date('2027-05-09T15:30:00Z'))).toBe('2027-05-10')
  })
  it('prevDay crosses month and year ends', () => {
    expect(prevDay('2027-07-01')).toBe('2027-06-30')
    expect(prevDay('2027-01-01')).toBe('2026-12-31')
    expect(prevDay('2028-03-01')).toBe('2028-02-29')
  })
})

describe('rateState / endAction (FR-LABOR-06: history is kept, an ended row never changes)', () => {
  const today = '2027-05-10'
  it('classifies open, ending, scheduled and ended versions', () => {
    expect(rateState(rate(), today)).toBe('current')
    expect(rateState(rate({ effective_end_date: '2027-08-31' }), today)).toBe('ending')
    expect(rateState(rate({ effective_start_date: '2027-09-01' }), today)).toBe('scheduled')
    expect(rateState(rate({ effective_end_date: '2026-12-31' }), today)).toBe('ended')
  })
  it('only a current version can be ended, and only with LABOR_MANAGE; the others stay visible but disabled with a reason', () => {
    expect(endAction(rate(), today, true)).toEqual({ visible: true, enabled: true, reason: '' })
    expect(endAction(rate(), today, false).visible).toBe(false)
    const ended = endAction(rate({ effective_end_date: '2026-12-31' }), today, true)
    expect(ended.visible).toBe(true)
    expect(ended.enabled).toBe(false)
    expect(ended.reason).toContain('과거 기록')
    for (const r of [rate({ effective_end_date: '2027-08-31' }), rate({ effective_start_date: '2027-09-01' })]) {
      const a = endAction(r, today, true)
      expect(a.enabled).toBe(false)
      expect(a.reason).not.toBe('')
    }
  })
})

describe('validateRateForm / buildRateBody (spec field table: labor_type, standard_daily_rate > 0, effective_start_date)', () => {
  const ok = { labor_type: 'SELF', standard_daily_rate: '110000', effective_start_date: '2027-07-01' }
  it('accepts the three standard-rate types only; contracted (도급) is not a rate type', () => {
    expect(validateRateForm(ok, [])).toEqual({})
    expect(validateRateForm({ ...ok, labor_type: '' }, []).labor_type).toBeTruthy()
    expect(validateRateForm({ ...ok, labor_type: 'CONTRACTED' }, []).labor_type).toContain('도급')
  })
  it('rate must be a number above 0, the start date a real date', () => {
    expect(validateRateForm({ ...ok, standard_daily_rate: '' }, []).standard_daily_rate).toBeTruthy()
    expect(validateRateForm({ ...ok, standard_daily_rate: '0' }, []).standard_daily_rate).toBeTruthy()
    expect(validateRateForm({ ...ok, standard_daily_rate: '-5' }, []).standard_daily_rate).toBeTruthy()
    expect(validateRateForm({ ...ok, standard_daily_rate: 'abc' }, []).standard_daily_rate).toBeTruthy()
    expect(validateRateForm({ ...ok, effective_start_date: '' }, []).effective_start_date).toBeTruthy()
    expect(validateRateForm({ ...ok, effective_start_date: '2027-02-30' }, []).effective_start_date).toBeTruthy()
  })
  it('a start date already used by the same type is a duplicate (the server answers 409 too)', () => {
    const e = validateRateForm({ ...ok, effective_start_date: '2027-01-01' }, [rate()])
    expect(e.effective_start_date).toContain('이미')
    expect(validateRateForm({ ...ok, labor_type: 'FAMILY', effective_start_date: '2027-01-01' }, [rate()])).toEqual({})
  })
  it('the body carries the farm, the type, a number and the date; never an end date (the server closes the previous row)', () => {
    expect(buildRateBody('farm-1', ok)).toEqual({ farm_business_id: 'farm-1', labor_type: 'SELF', standard_daily_rate: 110000, effective_start_date: '2027-07-01' })
  })
})

describe('startNotice: what the server will do with the previous version', () => {
  const rows = [
    rate({ labor_rate_id: 'a', effective_start_date: '2026-01-01', effective_end_date: '2026-12-31', standard_daily_rate: 90000 }),
    rate({ labor_rate_id: 'b' }),
  ]
  it('announces the automatic end date of the previous open version', () => {
    const n = startNotice({ labor_type: 'SELF', effective_start_date: '2027-07-01' }, rows)
    expect(n.kind).toBe('close-prev')
    expect(n.text).toContain('2027-06-30')
    expect(n.text).toContain('100,000')
  })
  it('no previous version / other type / empty date = nothing to announce', () => {
    expect(startNotice({ labor_type: 'HIRED', effective_start_date: '2027-07-01' }, rows).kind).toBe('none')
    expect(startNotice({ labor_type: 'SELF', effective_start_date: '' }, rows).kind).toBe('none')
  })
  it('a version inserted before the first one is bounded by the next one', () => {
    const later = startNotice({ labor_type: 'SELF', effective_start_date: '2025-06-01' }, rows)
    expect(later.kind).toBe('bounded')
    expect(later.text).toContain('2025-12-31')
  })
  it('a version inserted between two closes the earlier one and is bounded by the later one', () => {
    const n = startNotice({ labor_type: 'SELF', effective_start_date: '2026-06-01' }, rows)
    expect(n.kind).toBe('close-prev')
    expect(n.text).toContain('2026-05-31')
  })
  it('same start date = duplicate', () => {
    expect(startNotice({ labor_type: 'SELF', effective_start_date: '2027-01-01' }, rows).kind).toBe('duplicate')
  })
})

describe('end form (POST /labor/standard-rates/{id}/end)', () => {
  it('reason is mandatory; the end date is optional (server default: today) but not before the start', () => {
    expect(validateEnd({ reason: '', end_date: '' }, rate()).reason).toBeTruthy()
    expect(validateEnd({ reason: '  ', end_date: '' }, rate()).reason).toBeTruthy()
    expect(validateEnd({ reason: '단가 개정', end_date: '' }, rate())).toEqual({})
    expect(validateEnd({ reason: '단가 개정', end_date: '2026-12-31' }, rate()).end_date).toBeTruthy()
    expect(validateEnd({ reason: '단가 개정', end_date: '2027-06-30' }, rate())).toEqual({})
  })
  it('body: reason trimmed, end_date only when given', () => {
    expect(buildEndBody({ reason: ' 단가 개정 ', end_date: '' })).toEqual({ reason: '단가 개정' })
    expect(buildEndBody({ reason: '단가 개정', end_date: '2027-06-30' })).toEqual({ reason: '단가 개정', end_date: '2027-06-30' })
  })
})

describe('hours per day (FR-LABOR-07, ADR-0067: 1..24, default 8)', () => {
  it('validates 1..24 with at most two decimals', () => {
    for (const v of ['1', '8', '24', '7.5', '7.25']) expect(validateHours(v)).toBe('')
    for (const v of ['', '0', '0.5', '25', '-1', 'x', '7.123']) expect(validateHours(v)).not.toBe('')
  })
  it('the example conversion is half a day from the configured hours', () => {
    expect(exampleConversion(8)).toBe('4시간 = 0.5일')
    expect(exampleConversion(6)).toBe('3시간 = 0.5일')
    expect(exampleConversion(7.5)).toBe('3.75시간 = 0.5일')
  })
  it('money is shown with a thousands separator and 원', () => {
    expect(formatWon(100000)).toBe('100,000원')
    expect(formatWon(0)).toBe('0원')
  })
})

describe('DAY / JOB (FR-LABOR-07)', () => {
  it('SELF and FAMILY are daily only, CONTRACTED is a job only, HIRED may be both', () => {
    expect(allowedPayBases('SELF')).toEqual(['DAY'])
    expect(allowedPayBases('FAMILY')).toEqual(['DAY'])
    expect(allowedPayBases('CONTRACTED')).toEqual(['JOB'])
    expect(allowedPayBases('HIRED')).toEqual(['DAY', 'JOB'])
  })
})

describe('usage correction (FR-LABOR-05, ADR-0054 pattern B: reason + before close)', () => {
  it('visible only with LABOR_CREATE; a closed month or a cancelled row is disabled with the way forward', () => {
    expect(correctionAction({ canEdit: false, closedMonth: false, cancelled: false }).visible).toBe(false)
    expect(correctionAction({ canEdit: true, closedMonth: false, cancelled: false })).toEqual({ visible: true, enabled: true, reason: '' })
    const closed = correctionAction({ canEdit: true, closedMonth: true, cancelled: false })
    expect(closed.enabled).toBe(false)
    expect(closed.reason).toContain('재오픈')
    const cancelled = correctionAction({ canEdit: true, closedMonth: false, cancelled: true })
    expect(cancelled.enabled).toBe(false)
    expect(cancelled.reason).toContain('취소')
  })
  it('form starts from the stored row; nothing changed is an error; reason is required', () => {
    const u = usage()
    const f = toCorrectionForm(u)
    expect(f.work_hours).toBe('4')
    expect(f.unit_rate_amount).toBe('120000')
    expect(validateCorrection(f, u, true).reason).toBeTruthy()
    expect(validateCorrection({ ...f, reason: '시간 정정' }, u, true)._form).toContain('변경')
    expect(validateCorrection({ ...f, reason: '시간 정정', work_hours: '6' }, u, true)).toEqual({})
  })
  it('numbers must be 0 or more; SELF/FAMILY cannot be a job (400 in the API)', () => {
    const u = usage()
    const f = { ...toCorrectionForm(u), reason: 'x' }
    expect(validateCorrection({ ...f, work_hours: '-1' }, u, true).work_hours).toBeTruthy()
    expect(validateCorrection({ ...f, work_days: 'a' }, u, true).work_days).toBeTruthy()
    expect(validateCorrection({ ...f, labor_type: 'SELF', pay_basis: 'JOB' }, u, true).pay_basis).toBeTruthy()
    expect(validateCorrection({ ...f, labor_type: 'HIRED', pay_basis: 'JOB' }, u, true).pay_basis).toBeUndefined()
  })
  it('body has the changed fields, the reason and the optimistic lock only', () => {
    const u = usage()
    const f = { ...toCorrectionForm(u), reason: ' 시간 정정 ', work_hours: '6' }
    expect(buildCorrectionBody(f, u, true)).toEqual({ work_hours: 6, reason: '시간 정정', expected_updated_at: '2027-05-10T01:00:00+00:00' })
  })
  it('a rate change is sent only to roles that see money; FIELD_WORKER never sends a rate (ADR-0176 -> 403)', () => {
    const u = usage({ unit_rate_amount: undefined, cash_cost_amount: undefined, management_cost_amount: undefined })
    const f = { ...toCorrectionForm(u), reason: 'x', work_hours: '6', unit_rate_amount: '999999' }
    expect('unit_rate_amount' in buildCorrectionBody(f, u, false)).toBe(false)
    const manager = usage()
    const m = { ...toCorrectionForm(manager), reason: 'x', unit_rate_amount: '130000' }
    expect(buildCorrectionBody(m, manager, true).unit_rate_amount).toBe(130000)
    expect(toCorrectionForm(u).unit_rate_amount).toBe('')
  })
  it('clearing the rate asks the server to read the standard rate again (null)', () => {
    const u = usage()
    const f = { ...toCorrectionForm(u), reason: 'x', unit_rate_amount: '' }
    expect(buildCorrectionBody(f, u, true).unit_rate_amount).toBeNull()
  })
  it('0 days is the cancel correction; it is named as such', () => {
    const u = usage()
    const f = { ...toCorrectionForm(u), reason: '잘못 입력', work_days: '0' }
    expect(isCancelCorrection(f)).toBe(true)
    expect(isCancelCorrection({ ...f, work_days: '1' })).toBe(false)
    expect(buildCorrectionBody(f, u, true).work_days).toBe(0)
  })
})

describe('cash basis text (FR-LABOR-03: unpaid self/family labour is 0 won in cash, standard rate in management cost)', () => {
  it('unpaid day labour with a 0 cash figure reads 0원 (무급)', () => {
    expect(cashBasisText(usage({ labor_type: 'SELF', paid_yn: false, cash_cost_amount: 0, management_cost_amount: 100000 }))).toBe('0원 (무급)')
  })
  it('paid labour shows the figure; hidden figure (FIELD_WORKER) shows a dash', () => {
    expect(cashBasisText(usage())).toBe('60,000원')
    expect(cashBasisText(usage({ cash_cost_amount: undefined }))).toBe('-')
  })
  it('a job has the same cash and management figure', () => {
    expect(cashBasisText(usage({ pay_basis: 'JOB', labor_type: 'CONTRACTED', cash_cost_amount: 300000, management_cost_amount: 300000 }))).toBe('300,000원')
  })
})
