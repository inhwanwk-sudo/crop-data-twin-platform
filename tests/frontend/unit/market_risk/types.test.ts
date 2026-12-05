// @trace FR-RISK-01 FR-RISK-02 FR-RISK-04 FR-DATASRC-02 FR-AUTH-04
// Response shapes of the market-risk API (API spec Extended v1.10 section 8; backend WO-411 / WO-410) parsed strictly at the boundary: a body of another shape is an error, never
// "empty". A viewer without the money right never gets a price out of the parser even if a misbehaving server sent it (defense in depth, ADR-0176 #2).
import { parseCropCost, parseCycleCost, parseCycles, parseRisk, parseRiskList, parseSource } from '@/features/market_risk/types'

const raw = (p: Record<string, unknown> = {}) => ({
  risk_id: 'r1',
  crop_cycle_id: '2027-A01-RICE-KOS-TG-0001',
  crop_id: 'c1',
  observed_date: '2027-10-10',
  market_price: 1200,
  price_source: '농협 도매시세',
  price_source_id: 's1',
  internal_cost_per_kg: 1500,
  target_price: 1800,
  risk_type: 'PRICE_DROP',
  risk_level: 'HIGH',
  decision_action: 'SELL_NOW',
  note: '메모',
  created_by: 'u1',
  created_at: '2027-10-10T01:00:00+00:00',
  cancelled_at: null,
  cancel_reason: null,
  source: { source_id: 's1', source_name: '도매시세', license_type: '공공누리 1유형', review_status: 'RESTRICTED_USE' },
  reference_gap: { cost_gap_pct: 25, target_gap_pct: 50, market_below_cost: true, market_below_target: true },
  ...p,
})

describe('parseRisk', () => {
  it('reads every field, the 4-key source and the reference gap', () => {
    const r = parseRisk(raw())
    expect(r).toMatchObject({ risk_id: 'r1', crop_id: 'c1', market_price: 1200, risk_level: 'HIGH', decision_action: 'SELL_NOW', cancelled_at: null })
    expect(r.source).toEqual({ source_id: 's1', source_name: '도매시세', license_type: '공공누리 1유형', review_status: 'RESTRICTED_USE' })
    expect(r.reference_gap).toEqual({ cost_gap_pct: 25, target_gap_pct: 50, market_below_cost: true, market_below_target: true })
  })
  it('nullable fields stay null; a missing source is null', () => {
    const r = parseRisk(raw({ crop_cycle_id: null, internal_cost_per_kg: null, target_price: null, risk_type: null, risk_level: null, decision_action: null, note: null, source: null, reference_gap: null }))
    expect(r).toMatchObject({ crop_cycle_id: null, internal_cost_per_kg: null, target_price: null, risk_type: null, risk_level: null, decision_action: null, note: null, source: null, reference_gap: null })
  })
  it('numeric strings are read as numbers', () => {
    expect(parseRisk(raw({ market_price: '1200.50' })).market_price).toBe(1200.5)
  })
  it('a cancelled record carries its mark', () => {
    expect(parseRisk(raw({ cancelled_at: '2027-10-11T00:00:00+00:00', cancel_reason: '입력 오류' }))).toMatchObject({ cancelled_at: '2027-10-11T00:00:00+00:00', cancel_reason: '입력 오류' })
  })
  it('throws on a body of another shape', () => {
    expect(() => parseRisk(null)).toThrow()
    expect(() => parseRisk(raw({ risk_id: 5 }))).toThrow()
    expect(() => parseRisk(raw({ observed_date: null }))).toThrow()
    expect(() => parseRisk(raw({ risk_level: 'EXTREME' }))).toThrow()
    expect(() => parseRisk(raw({ decision_action: 'SPLIT_SALE' }))).toThrow() // the API value is PARTIAL_SALE
    expect(() => parseRisk(raw({ source: { source_name: 'x', license_type: 'y', review_status: 'WEIRD' } }))).toThrow()
  })
  it('without the money right no price, cost, target or gap comes out', () => {
    const r = parseRisk(raw(), false)
    expect(r.market_price).toBeNull()
    expect(r.internal_cost_per_kg).toBeNull()
    expect(r.target_price).toBeNull()
    expect(r.reference_gap).toBeNull()
    expect(r.source).not.toBeNull() // the source is not money
  })
})

describe('parseRiskList', () => {
  it('reads items and the page numbers', () => {
    const l = parseRiskList({ items: [raw(), raw({ risk_id: 'r2' })], total: 7, limit: 100, offset: 0 })
    expect(l.items.map((x) => x.risk_id)).toEqual(['r1', 'r2'])
    expect(l.total).toBe(7)
  })
  it('an unexpected body is an error', () => {
    expect(() => parseRiskList({})).toThrow()
    expect(() => parseRiskList({ items: 'x', total: 1 })).toThrow()
    expect(() => parseRiskList({ items: [], total: 'many' })).toThrow()
  })
})

describe('parseSource (a row of GET /data-sources)', () => {
  it('reads the registry columns the badge and the pick list need', () => {
    const s = parseSource({ source_id: 's1', source_org: '기상청', source_name: '동네예보', license_type: '공공누리 1유형', review_status: 'APPROVED', usage_scope: '조회', restriction_note: '출처 표시', checked_at: '2027-09-01' })
    expect(s).toMatchObject({ source_id: 's1', source_org: '기상청', source_name: '동네예보', license_type: '공공누리 1유형', review_status: 'APPROVED', restriction_note: '출처 표시' })
  })
  it('an unknown review status is an error', () => {
    expect(() => parseSource({ source_id: 's1', source_org: 'a', source_name: 'b', review_status: 'MAYBE' })).toThrow()
  })
})

describe('unit cost', () => {
  it('a cycle cost: internal_cost_per_kg may be null (no marketable quantity)', () => {
    expect(parseCycleCost({ crop_cycle_id: 'c', basis: 'MANAGEMENT', total_cost_amount: 100, marketable_qty: 0, internal_cost_per_kg: null })).toEqual({ crop_cycle_id: 'c', internal_cost_per_kg: null, marketable_qty: 0 })
    expect(parseCycleCost({ crop_cycle_id: 'c', basis: 'MANAGEMENT', total_cost_amount: 1000, marketable_qty: 4, internal_cost_per_kg: 250 }).internal_cost_per_kg).toBe(250)
  })
  it('a crop cost carries the counts of included and excluded cycles', () => {
    expect(parseCropCost({ crop_id: 'k', basis: 'MANAGEMENT', internal_cost_per_kg: 1075, included_cycle_count: 2, excluded_cycle_count: 1, cycles: [] })).toEqual({ crop_id: 'k', internal_cost_per_kg: 1075, included_cycle_count: 2, excluded_cycle_count: 1 })
    expect(() => parseCropCost({ crop_id: 'k' })).toThrow()
  })
})

describe('parseCycles (GET /crop-cycles)', () => {
  it('keeps the id, the crop and the status; cancelled cycles are offered no more', () => {
    const list = parseCycles({
      items: [
        { crop_cycle_id: 'A', crop_id: 'c1', field_id: 'f1', status: 'IN_PROGRESS' },
        { crop_cycle_id: 'B', crop_id: 'c2', field_id: 'f2', status: 'CANCELLED' },
      ],
    })
    expect(list).toEqual([{ crop_cycle_id: 'A', crop_id: 'c1', status: 'IN_PROGRESS' }])
  })
  it('an unexpected body is an error', () => {
    expect(() => parseCycles({})).toThrow()
  })
})
