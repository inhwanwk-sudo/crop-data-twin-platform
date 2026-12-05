// @trace FR-QUAL-01 FR-QUAL-03 FR-QUAL-04
// Response parsing of the quality API (WO-424): strict at the boundary, numbers or numeric text for every amount-like value (RESULT-WO-423 finding: Decimal may arrive as text).
import { parseChange, parseChangeList, parseDecision, parseRates, parseTest, parseTestList } from '@/features/quality/types'

const grade = { detail_id: 'g', detail_code: 'GRADE1', detail_name: '상', review_status: 'DRAFT', is_confirmed: false }
const raw = { quality_test_id: 'q', harvest_log_id: 'h', crop_cycle_id: 'C1', test_date: '2027-09-25', moisture_percent: 14.5, defect_rate: null, marketable_rate: '95', whole_grain_rate: 70, official_grade: grade, buyer_grade: null, updated_at: 'T', cancelled_at: null, cancel_reason: null }

describe('parseTest', () => {
  it('numbers and numeric text, null stays null, grades keep their confirmation', () => {
    const t = parseTest(raw)
    expect(t.marketable_rate).toBe(95)
    expect(t.defect_rate).toBeNull()
    expect(t.official_grade?.is_confirmed).toBe(false)
    expect(t.buyer_grade).toBeNull()
    expect(t.cancelled).toBe(false)
  })
  it('cancelled mark', () => expect(parseTest({ ...raw, cancelled_at: '2027-10-01T00:00:00+00:00', cancel_reason: 'x' }).cancelled).toBe(true))
  it('rejects a body without an id or with a text moisture', () => {
    expect(() => parseTest({ ...raw, quality_test_id: '' })).toThrow()
    expect(() => parseTest({ ...raw, moisture_percent: 'abc' })).toThrow()
    expect(() => parseTest(null)).toThrow()
  })
  it('list: items and total', () => expect(parseTestList({ items: [raw], total: 1 })).toMatchObject({ total: 1, items: [{ quality_test_id: 'q' }] }))
})

describe('parseRates', () => {
  const body = { crop_cycle_id: 'C1', raw_harvest_qty_total: '7100', marketable_qty_total: 3890, non_marketable_qty_total: 210, harvest_count: 3, marketable_missing_count: 1, non_marketable_missing_count: 1, marketable_rate_pct: 54.8, defect_rate_pct: '3.0', null_reason: null, basis: 'HARVEST_LOG_RAW', sample_rates: { test_count: 4, marketable_rate_avg: 95.3, defect_rate_avg: null, whole_grain_rate_avg: 71.7, moisture_avg: 15, is_reference_only: true } }
  it('KPI and the sample values stay in separate objects', () => {
    const r = parseRates(body)
    expect(r.kpi).toMatchObject({ marketable_rate_pct: 54.8, defect_rate_pct: 3, raw_total: 7100, null_reason: null, marketable_missing: 1 })
    expect(r.sample).toMatchObject({ test_count: 4, marketable_rate_avg: 95.3, defect_rate_avg: null, moisture_avg: 15 })
  })
  it('no harvest: null rates with a reason', () => {
    const r = parseRates({ ...body, marketable_rate_pct: null, defect_rate_pct: null, null_reason: 'NO_HARVEST', harvest_count: 0 })
    expect(r.kpi.marketable_rate_pct).toBeNull()
    expect(r.kpi.null_reason).toBe('NO_HARVEST')
  })
})

describe('grade changes', () => {
  const h = { history_id: 'p', quality_test_id: 'q', crop_cycle_id: 'C1', test_date: '2027-10-06', grade_type: 'BUYER', previous_grade_detail_id: 'a', new_grade_detail_id: 'b', previous_grade_code: 'BUYER_A', new_grade_code: 'BUYER_B', reason: 'r', approval_status: 'PENDING', requested_by: 'u', requested_at: 'T', approved_by: null, approved_at: null }
  it('parses a row', () => expect(parseChange(h)).toMatchObject({ history_id: 'p', grade_type: 'BUYER', approval_status: 'PENDING', requested_by: 'u' }))
  it('falls back to changed_by / changed_at when the alias is absent', () => {
    const { requested_by: _a, requested_at: _b, ...rest } = h
    expect(parseChange({ ...rest, changed_by: 'z', changed_at: 'T2' })).toMatchObject({ requested_by: 'z', requested_at: 'T2' })
  })
  it('rejects an unknown status or type', () => {
    expect(() => parseChange({ ...h, approval_status: 'DONE' })).toThrow()
    expect(() => parseChange({ ...h, grade_type: 'X' })).toThrow()
  })
  it('list', () => expect(parseChangeList({ items: [h], total: 1 }).items).toHaveLength(1))
  it('decision keeps affects_existing_sales (false = existing sales keep their price)', () => {
    expect(parseDecision({ ...h, approval_status: 'APPROVED', affects_existing_sales: false }).affects_existing_sales).toBe(false)
    expect(parseDecision({ ...h, approval_status: 'APPROVED' }).affects_existing_sales).toBe(false)
  })
})
