// @trace FR-LABOR-01 FR-LABOR-02 FR-LABOR-03 FR-LABOR-04 FR-AUTH-04
// Strict parsing of the labor API bodies (API spec Core v1.26 section 7; backend WO-207). Field names are the API names.
// A FIELD_WORKER body has no money keys: they stay undefined (never 0).
import { describe, expect, it } from 'vitest'
import { parseFarmHours, parseUpdatedAt, parseRate, parseRates, parseSummary, parseUsage, parseUsages } from '@/features/labor/types'

const rateBody = { labor_rate_id: 'r1', farm_business_id: 'f', labor_type: 'SELF', standard_daily_rate: 100000, effective_start_date: '2027-01-01', effective_end_date: null, created_at: '2027-01-01T00:00:00+00:00', created_by: 'u' }

describe('parseRates', () => {
  it('reads {items:[...]} keeping the API field names', () => {
    const [r] = parseRates({ items: [rateBody] })
    expect(r.standard_daily_rate).toBe(100000)
    expect(r.effective_end_date).toBeNull()
    expect(parseRate(rateBody).labor_type).toBe('SELF')
  })
  it('another shape is an error, never an empty list', () => {
    expect(() => parseRates({ rates: [] })).toThrow()
    expect(() => parseRates({ items: [{ labor_rate_id: 'x' }] })).toThrow()
    expect(() => parseRate({ ...rateBody, standard_daily_rate: 'abc' })).toThrow()
  })
})

describe('parseFarmHours', () => {
  it('reads labor_hours_per_day (null = not set, the default 8 applies)', () => {
    expect(parseFarmHours({ labor_hours_per_day: 7.5 })).toBe(7.5)
    expect(parseFarmHours({ labor_hours_per_day: null })).toBeNull()
    expect(parseFarmHours({})).toBeNull()
  })
})

const usageBody = { labor_usage_id: 'u', work_log_id: 'w', worker_id: null, labor_type: 'HIRED', pay_basis: 'DAY', paid_yn: true, work_hours: 4, work_days: 0.5, unit_rate_amount: 120000, cash_cost_amount: 60000, management_cost_amount: 60000, is_cancelled: false, cost_log_ids: ['c'], cost_cash_amount: null, cost_management_amount: 60000, created_at: 'x', updated_at: '2027-05-10T01:00:00+00:00', warnings: [{ code: 'UNIT_RATE_MISSING', message: '단가 없음' }] }

describe('parseUsage', () => {
  it('manager body keeps money and the warnings', () => {
    const u = parseUsage(usageBody)
    expect(u.cash_cost_amount).toBe(60000)
    expect(u.warnings[0].code).toBe('UNIT_RATE_MISSING')
    expect(u.pay_basis).toBe('DAY')
  })
  it('FIELD_WORKER body: the money keys are absent, so they stay undefined', () => {
    const { unit_rate_amount: _a, cash_cost_amount: _b, management_cost_amount: _c, ...fw } = usageBody
    void _a
    void _b
    void _c
    const u = parseUsage(fw)
    expect(u.unit_rate_amount).toBeUndefined()
    expect(u.cash_cost_amount).toBeUndefined()
    expect(u.management_cost_amount).toBeUndefined()
  })
  it('lists and shape errors', () => {
    expect(parseUsages({ items: [usageBody] })).toHaveLength(1)
    expect(() => parseUsages({})).toThrow()
    expect(() => parseUsage({ ...usageBody, pay_basis: 'HOUR' })).toThrow()
  })
})

describe('parseSummary', () => {
  const body = { crop_cycle_id: 'c', usage_count: 3, cash_cost_amount: 800000, management_cost_amount: 1040000, difference_amount: 240000, by_labor_type: [{ labor_type: 'SELF', usage_count: 1, work_days: 1, cash_cost_amount: 0, management_cost_amount: 100000 }] }
  it('reads both bases and the difference', () => {
    const s = parseSummary(body)
    expect(s.cash_cost_amount).toBe(800000)
    expect(s.difference_amount).toBe(240000)
    expect(s.by_labor_type[0].cash_cost_amount).toBe(0)
  })
  it('without money keys they stay undefined', () => {
    const s = parseSummary({ crop_cycle_id: 'c', usage_count: 3, by_labor_type: [{ labor_type: 'SELF', usage_count: 1, work_days: 1 }] })
    expect(s.cash_cost_amount).toBeUndefined()
    expect(s.by_labor_type[0].management_cost_amount).toBeUndefined()
  })
})

describe('parseUpdatedAt (QA-D-064, labor-settings)', () => {
  it('reads updated_at of the labor-settings answer, null when absent', () => {
    expect(parseUpdatedAt({ farm_business_id: 'f', labor_hours_per_day: 7, updated_at: '2027-01-01T00:00:00+00:00' })).toBe('2027-01-01T00:00:00+00:00')
    expect(parseUpdatedAt({ labor_hours_per_day: 7 })).toBeNull()
  })
})
