// @trace FR-PROFIT-01 FR-PROFIT-02 FR-PROFIT-04 FR-PROFIT-06 FR-PROFIT-07 FR-PROFIT-08 FR-PROFIT-09 FR-PROFIT-03 FR-PROFIT-05
// Strict parsing of the profit and dashboard responses (REAL backend shapes of WO-308/309: numbers as JSON numbers, dashboard keys of a view the role does
// not hold are ABSENT, the worker view carries no money key). A body of another shape is an error, never an empty screen.
import { describe, expect, it } from 'vitest'
import { parseProfit } from '@/features/profit/types'
import { parseMetrics, parsePending, parseWorker } from '@/features/dashboard/types'

const view = {
  basis: 'CASH', total_cost_amount: 4000000, total_sales_amount: 9000000, other_income_amount: 300000, asset_investment_amount: 500000, net_profit_amount: 5300000,
  profit_rate_pct: 58.9, profit_rate_reason: null, breakeven_qty_kg: 1777.78, breakeven_price_per_kg: 1052.63, realized_unit_price: 2250,
  breakeven_unavailable_reason: null, breakeven_unavailable_message: null,
  target_gap: { status: 'SET', harvest: { target_qty_kg: 3000, actual_qty_kg: 3800, gap_qty_kg: 800, gap_pct: 26.7 }, profit: { target_amount: 5000000, actual_amount: 5300000, gap_amount: 300000, gap_pct: 6 } },
}
const body = {
  crop_cycle_id: '2027-A01-RICE-KOS-TG-0001', profit_basis: 'CASH', ...view,
  subsidy_breakdown: { operating_offset_amount: 200000, income_offset_amount: 300000, asset_investment_amount: 500000 },
  confirmation_status: 'PARTIALLY_CONFIRMED', confirmation_label: '예상손익(부분확정)', sales_count: 3, confirmed_sales_count: 2, settled_sales_count: 1,
  settled_amount: 6000000, received_amount: 4000000, outstanding_amount: 2000000, data_notice: null, loss_factors: [],
  by_basis: { CASH: view, MANAGEMENT: { ...view, basis: 'MANAGEMENT', total_cost_amount: 5200000 } },
  basis_comparison: { cost_difference_amount: 1200000, net_profit_difference_amount: 1200000 },
  calculated_at: '2027-05-10T01:00:10+00:00',
}

describe('parseProfit', () => {
  it('reads the chosen basis, subsidies, breakeven, target gap, status and comparison', () => {
    const p = parseProfit(body)
    expect(p.basis).toBe('CASH')
    expect(p.total_sales_amount).toBe(9000000)
    expect(p.net_profit_amount).toBe(5300000)
    expect(p.profit_rate_pct).toBe(58.9)
    expect(p.subsidy_breakdown).toEqual({ operating_offset_amount: 200000, income_offset_amount: 300000, asset_investment_amount: 500000 })
    expect(p.breakeven_qty_kg).toBe(1777.78)
    expect(p.confirmation_status).toBe('PARTIALLY_CONFIRMED')
    expect(p.settled_sales_count).toBe(1)
    expect(p.target_gap.status).toBe('SET')
    expect(p.target_gap.harvest.gap_qty_kg).toBe(800)
    expect(p.basis_comparison.cost_difference_amount).toBe(1200000)
    expect(p.calculated_at).toBe('2027-05-10T01:00:10+00:00')
    expect(p.data_notice).toBeNull()
    expect(p.loss_factors).toEqual([])
  })
  it('keeps null for what the server could not compute (rate, breakeven) and its reason', () => {
    const p = parseProfit({ ...body, profit_rate_pct: null, profit_rate_reason: 'NO_SALES', breakeven_qty_kg: null, breakeven_price_per_kg: null, realized_unit_price: null, breakeven_unavailable_reason: 'NO_CONFIRMED_SALES', breakeven_unavailable_message: '확정된 판매가 없어 손익분기를 계산할 수 없습니다', data_notice: { code: 'NO_SALES', message: '판매 데이터가 없습니다' } })
    expect(p.profit_rate_pct).toBeNull()
    expect(p.profit_rate_reason).toBe('NO_SALES')
    expect(p.breakeven_qty_kg).toBeNull()
    expect(p.breakeven_unavailable_message).toContain('확정된 판매가 없어')
    expect(p.data_notice).toEqual({ code: 'NO_SALES', message: '판매 데이터가 없습니다' })
  })
  it('accepts a target that is not set', () => {
    const p = parseProfit({ ...body, target_gap: { status: 'TARGET_NOT_SET', harvest: { target_qty_kg: null, actual_qty_kg: 0, gap_qty_kg: null, gap_pct: null }, profit: { target_amount: null, actual_amount: 0, gap_amount: null, gap_pct: null }, message: '목표 미설정' } })
    expect(p.target_gap.status).toBe('TARGET_NOT_SET')
    expect(p.target_gap.message).toBe('목표 미설정')
  })
  it('numeric strings are accepted (decimal serialisation), junk is not', () => {
    expect(parseProfit({ ...body, total_cost_amount: '4000000.00' }).total_cost_amount).toBe(4000000)
    expect(() => parseProfit({ ...body, total_cost_amount: 'abc' })).toThrow()
  })
  it('rejects a body of another shape', () => {
    expect(() => parseProfit(null)).toThrow()
    expect(() => parseProfit({})).toThrow()
    expect(() => parseProfit({ ...body, subsidy_breakdown: undefined })).toThrow()
    expect(() => parseProfit({ ...body, confirmation_status: 3 })).toThrow()
  })
  it('loss_factors are kept for display only (any list; objects are read leniently)', () => {
    const p = parseProfit({ ...body, loss_factors: [{ type: 'DISASTER', label: '재해 손실', amount: 120000 }, 'x'] })
    expect(p.loss_factors).toEqual([{ label: '재해 손실', amount: 120000 }, { label: 'x', amount: null }])
  })
})

describe('parsePending (GET /approvals/pending)', () => {
  it('reads the items and the total', () => {
    const v = parsePending({ items: [{ type: 'SALES_CONFIRM', target_id: 's1', title: '판매 확정 대기 - 무안농협 1000', crop_cycle_id: 'C1', requested_at: '2027-05-09T01:00:00+00:00', requested_by: 'u2' }], total: 1, limit: 100, offset: 0 })
    expect(v.total).toBe(1)
    expect(v.items[0]).toMatchObject({ type: 'SALES_CONFIRM', target_id: 's1', crop_cycle_id: 'C1' })
  })
  it('rejects another shape', () => {
    expect(() => parsePending({ rows: [] })).toThrow()
    expect(() => parsePending({ items: [{ title: 1 }], total: 1 })).toThrow()
  })
})

const group = { group_key: 'farm-1', group_type: 'farm_business', name: null, cycle_count: 3, total_cost_amount: 4000000 }
describe('parseMetrics (GET /dashboard/metrics)', () => {
  it('a view the role does not hold is absent and stays absent (null), never zero', () => {
    const m = parseMetrics({ farm_business_id: 'farm-1', scope: 'farm_business', period: 2027, basis: 'CASH', role_view: 'MANAGER', views: ['COST', 'OPERATIONS'], cycle_count: 3, totals: { cycle_count: 3, total_cost_amount: 4000000, plan_total_count: 10, plan_completed_count: 4, plan_delayed_count: 1, work_log_count: 7 }, groups: [group], operations: { today_plan_count: 2, delayed_plan_count: 1, open_plan_count: 6, work_log_count: 14 } })
    expect(m.views).toEqual(['COST', 'OPERATIONS'])
    expect(m.totals.total_cost_amount).toBe(4000000)
    expect(m.totals.total_sales_amount).toBeNull()
    expect(m.totals.net_profit_amount).toBeNull()
    expect(m.operations?.delayed_plan_count).toBe(1)
    expect(m.approvals).toBeNull()
  })
  it('the owner view carries finance and approvals', () => {
    const m = parseMetrics({ farm_business_id: 'farm-1', scope: 'field', period: 2027, basis: 'CASH', role_view: 'OWNER', views: ['APPROVALS', 'COST', 'FINANCE', 'OPERATIONS'], cycle_count: 3, totals: { total_sales_amount: 9000000, net_profit_amount: 5300000, profit_rate_pct: 58.9, confirmation_status: 'PARTIALLY_CONFIRMED', confirmation_label: '예상손익(부분확정)', total_cost_amount: 4000000 }, groups: [{ ...group, group_type: 'field', name: 'A01 필지', total_sales_amount: 6750000, net_profit_amount: 3975000, profit_rate_pct: 58.9 }], approvals: { pending_sales_confirm_count: 1, pending_settlement_count: 1 }, extended: { loss_factors: [] } })
    expect(m.totals.net_profit_amount).toBe(5300000)
    expect(m.totals.confirmation_label).toBe('예상손익(부분확정)')
    expect(m.groups[0].name).toBe('A01 필지')
    expect(m.groups[0].total_sales_amount).toBe(6750000)
    expect(m.approvals).toEqual({ pending_sales_confirm_count: 1, pending_settlement_count: 1 })
  })
  it('rejects another shape', () => {
    expect(() => parseMetrics(null)).toThrow()
    expect(() => parseMetrics({ views: 'x' })).toThrow()
  })
})

describe('parseWorker (GET /dashboard/worker): work only', () => {
  const raw = { role_view: 'WORKER', cycles: [{ crop_cycle_id: 'C1', field_id: 'f', field_name: 'A01 필지', crop_name: '벼', status: 'IN_PROGRESS' }], plans: [], today_plans: [{ work_plan_id: 'p1', crop_cycle_id: 'C1', planned_date: '2027-05-10', status: 'PLANNED', work_code: 'WC-WEED', work_name: '제초', target_quantity: 1, target_unit: 'ha' }], today_plan_count: 1, my_work_log_count: 5 }
  it('reads cycles, today plans and counts', () => {
    const w = parseWorker(raw)
    expect(w.today_plan_count).toBe(1)
    expect(w.my_work_log_count).toBe(5)
    expect(w.today_plans[0].work_name).toBe('제초')
    expect(w.cycles[0].field_name).toBe('A01 필지')
  })
  it('never carries a money key even when the server sent one by mistake', () => {
    const w = parseWorker({ ...raw, total_sales_amount: 1, today_plans: [{ ...raw.today_plans[0], unit_price_amount: 5 }] })
    expect(JSON.stringify(w)).not.toMatch(/amount|price|cost|profit/i)
  })
  it('rejects another shape', () => {
    expect(() => parseWorker({})).toThrow()
  })
})
