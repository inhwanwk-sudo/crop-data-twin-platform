// @trace FR-DISASTER-02 FR-STORE-03
// WO-434 (QA-D-088): parseProfit reads the server's real loss_factors object (5 keys, WO-407) into Korean-labelled rows with the right unit; the W3 empty list
// and the earlier list shape still parse. Amounts may be numbers or Decimal strings. Unit-level support for TC-FR-DISASTER-02-08 / TC-FR-STORE-03-08.
import { describe, expect, it } from 'vitest'
import { parseProfit } from '@/features/profit/types'

const view = {
  basis: 'CASH', total_cost_amount: 4000000, total_sales_amount: 9000000, other_income_amount: 0, asset_investment_amount: 0, net_profit_amount: 5000000,
  profit_rate_pct: 55, profit_rate_reason: null, breakeven_qty_kg: null, breakeven_price_per_kg: null, realized_unit_price: null,
  breakeven_unavailable_reason: null, breakeven_unavailable_message: null,
  target_gap: { status: 'NOT_SET', harvest: { target_qty_kg: null, actual_qty_kg: null, gap_qty_kg: null, gap_pct: null }, profit: { target_amount: null, actual_amount: null, gap_amount: null, gap_pct: null } },
}
const base = {
  crop_cycle_id: 'C1', profit_basis: 'CASH', ...view,
  subsidy_breakdown: { operating_offset_amount: 0, income_offset_amount: 0, asset_investment_amount: 0 },
  confirmation_status: 'CONFIRMED', confirmation_label: '확정', sales_count: 1, confirmed_sales_count: 1, settled_sales_count: 1,
  settled_amount: 0, received_amount: 0, outstanding_amount: 0, data_notice: null,
  by_basis: { CASH: view, MANAGEMENT: view }, basis_comparison: { cost_difference_amount: 0, net_profit_difference_amount: 0 }, calculated_at: '2027-05-10T01:00:10+00:00',
}
const OBJ = { storage_loss_qty: '50.000', storage_loss_amount: '62197.50', unit_cost_per_kg: '1243.95', disaster_estimated_loss_amount: '250000', disaster_is_estimate: true }
const labels = (v: unknown) => parseProfit({ ...base, loss_factors: v }).loss_factors.map((l) => l.label)

describe('parseProfit loss_factors (server object)', () => {
  it('reads the five keys as Korean-named rows, never as English key names', () => {
    const rows = parseProfit({ ...base, loss_factors: OBJ }).loss_factors
    expect(rows.map((r) => r.label)).toEqual(['저장 손실 수량', '저장 손실 금액', 'kg당 생산원가', '재해 손실 추정액'])
    expect(rows.map((r) => r.label).join(' ')).not.toMatch(/storage_|disaster_|unit_cost/)
  })
  it('quantity is kg, unit cost is won per kg, amounts are won; Decimal strings and numbers both parse', () => {
    const rows = parseProfit({ ...base, loss_factors: OBJ }).loss_factors
    expect(rows[0]).toMatchObject({ amount: 50, unit: 'kg' })
    expect(rows[1]).toMatchObject({ amount: 62197.5 })
    expect(rows[1].unit).toBeUndefined()
    expect(rows[2]).toMatchObject({ amount: 1243.95, unit: 'won_per_kg' })
    expect(rows[3]).toMatchObject({ amount: 250000 })
    const nums = parseProfit({ ...base, loss_factors: { ...OBJ, storage_loss_qty: 50, storage_loss_amount: 62197.5, disaster_estimated_loss_amount: 250000 } }).loss_factors
    expect(nums.map((r) => r.amount)).toEqual([50, 62197.5, 1243.95, 250000])
  })
  it('the disaster estimate is flagged as an estimate; the flag is not a row of its own', () => {
    const rows = parseProfit({ ...base, loss_factors: OBJ }).loss_factors
    expect(rows[3].note).toBe('추정값')
    expect(parseProfit({ ...base, loss_factors: { ...OBJ, disaster_is_estimate: false } }).loss_factors[3].note).toBeUndefined()
  })
  it('null amount/unit cost (no marketable quantity) stays a row with no figure', () => {
    const rows = parseProfit({ ...base, loss_factors: { ...OBJ, storage_loss_amount: null, unit_cost_per_kg: null } }).loss_factors
    expect(rows.map((r) => [r.label, r.amount])).toEqual([['저장 손실 수량', 50], ['저장 손실 금액', null], ['kg당 생산원가', null], ['재해 손실 추정액', 250000]])
  })
  it('a partial object only gives the rows it has; the W3 empty list and absence give none', () => {
    expect(labels({ disaster_estimated_loss_amount: 1000, disaster_is_estimate: true })).toEqual(['재해 손실 추정액'])
    expect(labels([])).toEqual([])
    expect(labels(undefined)).toEqual([])
    expect(labels(null)).toEqual([])
  })
  it('a non-number amount is an error, not a silent zero', () => {
    expect(() => parseProfit({ ...base, loss_factors: { ...OBJ, storage_loss_qty: 'abc' } })).toThrow()
  })
})
