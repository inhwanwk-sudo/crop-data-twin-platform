// @trace FR-COST-01 FR-COST-03 FR-COST-04 FR-COST-09 FR-EQUIP-03 FR-AUTH-04
// Response parsers of the cost API (API spec Core v1.26 section 9; backend WO-301/302). Parsed strictly at the boundary: another shape is an error,
// never an empty screen. Amount keys the server leaves out (FIELD_WORKER) stay undefined, never 0.
import { parseCostRow, parseCostList, parseGroup, parseHolding, parseSummary } from '@/features/cost/types'

const rowBody = {
  cost_log_id: 'r1', crop_cycle_id: 'C1', cost_category: 'ETC', cost_detail_code_id: 'd1', cost_detail_code: 'OTHER_COST', cost_detail_name: '기타비용',
  cost_origin: 'DIRECT', recognition_basis: 'MANAGEMENT', allocation_basis: null, allocation_group_id: null, amount: 100000, subsidy_type_code: null,
  subsidy_name: null, source_table: null, source_id: null, equipment_code_id: null, incurred_date: '2027-05-10', is_manual: true, editable: true,
  is_cancelled: false, cancelled_at: null, cancelled_by: null, cancel_reason: null, created_at: 't', updated_at: '2027-05-10T01:00:00+00:00',
}

describe('cost rows', () => {
  it('reads a row with the API names', () => {
    const r = parseCostRow(rowBody)
    expect(r).toMatchObject({ cost_log_id: 'r1', amount: 100000, recognition_basis: 'MANAGEMENT', is_manual: true, editable: true, is_cancelled: false })
  })
  it('a FIELD_WORKER body without amount keeps amount undefined', () => {
    const { amount: a, ...fw } = rowBody
    void a
    expect(parseCostRow(fw).amount).toBeUndefined()
  })
  it('a subsidy row has no cost item (real backend, RESULT-WO-302 B-5): cost_detail_code_id null is a valid row', () => {
    const r = parseCostRow({ ...rowBody, cost_detail_code_id: null, cost_detail_code: null, cost_detail_name: null, subsidy_type_code: 'INCOME_OFFSET', subsidy_name: '직불금' })
    expect(r.cost_detail_code_id).toBeNull()
    expect(r.subsidy_name).toBe('직불금')
  })
  it('the list needs items', () => {
    expect(parseCostList({ items: [rowBody], total: 1, limit: 100, offset: 0 }).items).toHaveLength(1)
    expect(parseCostList({ items: [rowBody], total: 5, limit: 100, offset: 0 }).total).toBe(5)
    expect(() => parseCostList({ rows: [] })).toThrow()
    expect(() => parseCostRow({ ...rowBody, cost_log_id: undefined })).toThrow()
    expect(() => parseCostRow({ ...rowBody, recognition_basis: 'OTHER' })).toThrow()
  })
})

describe('summary (GET /cost-logs/summary)', () => {
  const body = {
    crop_cycle_id: 'C1', basis: 'CASH', total_amount: 345000, row_count: 6, by_category: [{ cost_category: 'ETC', amount: 170000 }], cash_total_amount: 345000,
    management_total_amount: 495000, difference_amount: 150000, subsidy_breakdown: { OPERATING_OFFSET: 20000 }, subsidy_total_amount: 20000,
  }
  it('reads both totals, the difference, the categories and the subsidies apart', () => {
    const s = parseSummary(body)
    expect(s.basis).toBe('CASH')
    expect(s.total_amount).toBe(345000)
    expect(s.management_total_amount).toBe(495000)
    expect(s.difference_amount).toBe(150000)
    expect(s.by_category).toEqual([{ cost_category: 'ETC', amount: 170000 }])
    expect(s.subsidy_breakdown).toEqual({ OPERATING_OFFSET: 20000 })
    expect(s.subsidy_total_amount).toBe(20000)
  })
  it('keeps the money keys undefined when the server leaves them out', () => {
    const s = parseSummary({ crop_cycle_id: 'C1', basis: 'MANAGEMENT', row_count: 3 })
    expect(s.total_amount).toBeUndefined()
    expect(s.by_category).toEqual([])
    expect(s.subsidy_breakdown).toEqual({})
  })
  it('refuses a body of another shape', () => {
    expect(() => parseSummary({ basis: 'CASH' })).toThrow()
    expect(() => parseSummary({ crop_cycle_id: 'C1', basis: 'X' })).toThrow()
  })
})

describe('allocation group (PUT/POST allocations answer)', () => {
  it('reads the group and its rows', () => {
    const g = parseGroup({ allocation_group_id: 'g1', cost_category: 'ETC', cost_detail_code_id: 'd1', cost_detail_code: 'WATER_COST', allocation_basis: 'AREA', recognition_basis: 'MANAGEMENT', incurred_date: '2027-05-05', amount: 100000, live_amount: 100000, is_cancelled: false, updated_at: 'u', items: [rowBody] })
    expect(g.allocation_group_id).toBe('g1')
    expect(g.items).toHaveLength(1)
    expect(g.updated_at).toBe('u')
    expect(() => parseGroup({ allocation_group_id: 'g1' })).toThrow()
  })
})

describe('equipment holding costs (GET /equipment/cost-summary by machine and period, FR-EQUIP-03)', () => {
  it('reads the five items, the owned/rental totals and the grand total', () => {
    const h = parseHolding({ holding_costs: [{ cost_detail_code: 'DEPRECIATION_COST', cost_detail_name: '감가상각비', kind: 'OWNED', amount: 120000, row_count: 1 }, { cost_detail_code: 'EQUIPMENT_RENTAL_COST', cost_detail_name: '임차료', kind: 'RENTAL', amount: 45000, row_count: 1 }], owned_holding_total: 120000, rental_total: 45000, holding_total: 165000 })
    expect(h.items.map((i) => [i.cost_detail_code, i.kind, i.amount])).toEqual([['DEPRECIATION_COST', 'OWNED', 120000], ['EQUIPMENT_RENTAL_COST', 'RENTAL', 45000]])
    expect([h.owned_total, h.rental_total, h.total]).toEqual([120000, 45000, 165000])
  })
  it('a body without the holding keys (no amount permission) is an empty result, not a crash', () => {
    const h = parseHolding({ farm_business_id: 'f' })
    expect(h.items).toEqual([])
    expect(h.total).toBeUndefined()
  })
  it('refuses a non-object body', () => {
    expect(() => parseHolding(null)).toThrow()
  })
})
