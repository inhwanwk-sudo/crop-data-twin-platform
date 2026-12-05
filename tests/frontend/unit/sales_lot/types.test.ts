// @trace FR-SALE-03 FR-SALE-08
// Strict parsing of the lot-allocation responses (real backend shapes of WO-409 / WO-407): quantities as JSON numbers OR Decimal strings, a body of another
// shape is an error and never an empty list, cancelled lots are left out of the lot list.
import { describe, expect, it } from 'vitest'
import { parseAllocations, parseLotList, parseSuggestion, qtyOf } from '@/features/sales_lot/types'

const lot = (o: Record<string, unknown> = {}) => ({
  storage_lot_id: 'l1', crop_cycle_id: 'c', lot_code: 'LOT-1', location: '1동', initial_qty: 900, unit: 'kg', stored_at: '2027-04-01', balance_qty: 600, pending_disposal_qty: 0, cancelled_at: null, ...o,
})

describe('qtyOf', () => {
  it('reads numbers and plain decimal strings', () => {
    expect(qtyOf(600, 'x')).toBe(600)
    expect(qtyOf('600.0000', 'x')).toBe(600)
    expect(qtyOf(' 12.5 ', 'x')).toBe(12.5)
  })
  it('rejects anything else', () => {
    for (const bad of [null, undefined, '', 'abc', '1,000', Number.NaN, {}, '1e3']) expect(() => qtyOf(bad, 'x')).toThrow()
  })
})

describe('parseLotList', () => {
  it('reads live lots with their stock and drops cancelled ones', () => {
    const v = parseLotList({ items: [lot(), lot({ storage_lot_id: 'l2', balance_qty: '500.0000', cancelled_at: '2027-05-01T00:00:00+00:00' }), lot({ storage_lot_id: 'l3', balance_qty: '500.0000', lot_code: null })] })
    expect(v.map((l) => l.storage_lot_id)).toEqual(['l1', 'l3'])
    expect(v[0]).toMatchObject({ lot_code: 'LOT-1', balance_qty: 600, stored_at: '2027-04-01', location: '1동' })
    expect(v[1]).toMatchObject({ lot_code: 'l3', balance_qty: 500 })
  })
  it('rejects a body of another shape', () => {
    expect(() => parseLotList({ rows: [] })).toThrow()
    expect(() => parseLotList({ items: [lot({ balance_qty: 'many' })] })).toThrow()
    expect(() => parseLotList({ items: [lot({ storage_lot_id: 5 })] })).toThrow()
    expect(() => parseLotList(null)).toThrow()
  })
})

describe('parseSuggestion', () => {
  const item = (o: Record<string, unknown> = {}) => ({ rank: 1, storage_lot_id: 'l1', lot_code: 'LOT-1', location: '1동', stored_at: '2027-04-01', balance_qty: 600, suggested_qty: 600, ...o })
  it('reads the FIFO suggestion with numbers or Decimal strings', () => {
    const v = parseSuggestion({ crop_cycle_id: 'c', requested_qty: '800.0000', suggested_total_qty: 800, shortage_qty: '0.0000', items: [item(), item({ rank: 2, storage_lot_id: 'l2', balance_qty: '500', suggested_qty: '200.0000' })] })
    expect(v.requested_qty).toBe(800)
    expect(v.shortage_qty).toBe(0)
    expect(v.items.map((i) => [i.rank, i.storage_lot_id, i.suggested_qty])).toEqual([[1, 'l1', 600], [2, 'l2', 200]])
  })
  it('rejects a body of another shape', () => {
    expect(() => parseSuggestion({ crop_cycle_id: 'c', requested_qty: 1, suggested_total_qty: 1, items: [] })).toThrow()
    expect(() => parseSuggestion({ crop_cycle_id: 'c', requested_qty: 1, suggested_total_qty: 1, shortage_qty: 0, items: [item({ suggested_qty: null })] })).toThrow()
    expect(() => parseSuggestion([])).toThrow()
  })
})

describe('parseAllocations', () => {
  const row = (o: Record<string, unknown> = {}) => ({ allocation_id: 'a1', sales_log_id: 's', storage_lot_id: 'l1', allocated_qty: 300, lot_code: 'LOT-1', location: '1동', stored_at: '2027-04-01', initial_qty: 900, balance_qty: 600, lot_cancelled: false, ...o })
  it('reads rows and the total, numbers or Decimal strings', () => {
    const v = parseAllocations({ sales_log_id: 's', items: [row(), row({ allocation_id: 'a2', storage_lot_id: 'l2', allocated_qty: '200.0000', balance_qty: '300.0000' })], total: 2, limit: 100, offset: 0, total_allocated_qty: '500.0000' })
    expect(v.items.map((i) => i.allocated_qty)).toEqual([300, 200])
    expect(v.total_allocated_qty).toBe(500)
    expect(v.items[1].balance_qty).toBe(300)
  })
  it('works out the total when the server leaves it out and never expects a price or amount', () => {
    const v = parseAllocations({ sales_log_id: 's', items: [row(), row({ allocation_id: 'a2', allocated_qty: 100 })] })
    expect(v.total_allocated_qty).toBe(400)
    expect(JSON.stringify(v)).not.toMatch(/price|amount_|sales_amount/)
  })
  it('rejects a body of another shape', () => {
    expect(() => parseAllocations({ sales_log_id: 's' })).toThrow()
    expect(() => parseAllocations({ sales_log_id: 's', items: [row({ allocated_qty: 'x' })] })).toThrow()
    expect(() => parseAllocations(undefined)).toThrow()
  })
})
