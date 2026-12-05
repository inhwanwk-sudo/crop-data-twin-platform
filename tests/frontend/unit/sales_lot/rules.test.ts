// @trace FR-SALE-03 FR-SALE-08
// Pure rules of the lot-allocation area: sum = sale quantity (in 1/10000 units, no float noise), per-lot stock limit (stock + what the sale already holds on
// edit), duplicate lots, the FIFO suggestion as input rows only, the request body part and the stale-input comparison.
import { describe, expect, it } from 'vitest'
import {
  LOT_PROBE_QTY, MSG, NO_LOT, allocationsChanged, availableOf, choicesFor, evaluate, formatQty, mergeLots, ownOf, parseQty, qtyText, rowsFromAllocations, rowsFromSuggestion, suggestionNote,
  withAllocations, type LotRow,
} from '@/features/sales_lot/rules'
import type { AllocationRow, LotOption, Suggestion } from '@/features/sales_lot/types'

const A: LotOption = { storage_lot_id: 'A', lot_code: 'LOT-A', location: null, stored_at: '2027-04-01', balance_qty: 600, unit: 'kg' }
const B: LotOption = { storage_lot_id: 'B', lot_code: 'LOT-B', location: null, stored_at: '2027-04-10', balance_qty: 500, unit: 'kg' }
let k = 0
const row = (lot: string, qty: string): LotRow => ({ key: ++k, storage_lot_id: lot, qty })

describe('parseQty / qtyText', () => {
  it('parses plain decimals with thousands commas and nothing else', () => {
    expect(parseQty('1,200.5')).toBe(1200.5)
    expect(parseQty(' 3 ')).toBe(3)
    for (const bad of ['', 'x', '1e3', '--1', '1.']) expect(parseQty(bad)).toBeNaN()
  })
  it('prints without float noise', () => {
    expect(qtyText(0.1 + 0.2)).toBe('0.3')
    expect(qtyText(600)).toBe('600')
    expect(formatQty(1100)).toBe('1,100')
    expect(formatQty(null)).toBe('-')
  })
})

describe('evaluate: sum = sale quantity, stock, duplicates', () => {
  it('is ok when the rows add up exactly and each fits its lot', () => {
    const e = evaluate([row('A', '500'), row('B', '300')], '800', [A, B])
    expect(e.state).toMatchObject({ active: true, ok: true, reason: '' })
    expect(e.state.allocations).toEqual([{ storage_lot_id: 'A', allocated_qty: 500 }, { storage_lot_id: 'B', allocated_qty: 300 }])
    expect(e.summary).toBe('배분 합계 800 / 판매수량 800')
    expect(e.diff).toBe(0)
  })
  it('compares in 1/10000 units so 0.1 + 0.2 equals 0.3', () => {
    expect(evaluate([row('A', '0.1'), row('B', '0.2')], '0.3', [A, B]).state.ok).toBe(true)
  })
  it('tells how far the sum is from the sale quantity', () => {
    expect(evaluate([row('A', '500')], '800', [A, B]).state.reason).toBe('배분 합계(500)가 판매수량(800)과 300 모자랍니다.')
    expect(evaluate([row('A', '500'), row('B', '400')], '800', [A, B]).state.reason).toBe('배분 합계(900)가 판매수량(800)과 100 많습니다.')
  })
  it('needs a sale quantity and at least one row', () => {
    expect(evaluate([row('A', '5')], '', [A]).state.reason).toBe(MSG.needQty)
    expect(evaluate([row('A', '5')], '0', [A]).state.reason).toBe(MSG.needQty)
    expect(evaluate([row('', '')], '5', [A]).state.reason).toBe(MSG.needRows)
  })
  it('flags a row over its lot stock, a missing lot or quantity, a non-positive quantity and a duplicate lot', () => {
    const over = row('A', '700')
    const noLot = row('', '3')
    const noQty = row('B', '')
    const zero = row('C', '0')
    const e = evaluate([over, noLot, noQty, zero], '10', [A, B])
    expect(e.rowErrors[over.key]).toBe('이 로트의 재고 잔량(600)보다 100 많습니다.')
    expect(e.rowErrors[noLot.key]).toBe(MSG.needLot)
    expect(e.rowErrors[noQty.key]).toBe(MSG.needAllocQty)
    expect(e.rowErrors[zero.key]).toBe(MSG.positive)
    expect(e.state.ok).toBe(false)
    const d1 = row('A', '100')
    const d2 = row('A', '100')
    expect(evaluate([d1, d2], '200', [A]).rowErrors[d2.key]).toBe(MSG.duplicate)
  })
  it('lets an edit use the stock plus what the sale already holds of the lot', () => {
    const r = row('A', '900')
    expect(evaluate([r], '900', [A], { own: { A: 300 } }).state.ok).toBe(true)
    const r2 = row('A', '901')
    expect(evaluate([r2], '901', [A], { own: { A: 300 } }).rowErrors[r2.key]).toBe('이 로트의 재고 잔량(900)보다 1 많습니다.')
    expect(availableOf(A, { A: 300 })).toBe(900)
    expect(availableOf(A)).toBe(600)
  })
  it('reports a change against the initial rows (edit)', () => {
    const init = [row('A', '300')]
    expect(evaluate([{ ...init[0] }], '300', [A], { initial: init }).state.changed).toBe(false)
    expect(evaluate([row('A', '250'), row('B', '50')], '300', [A, B], { initial: init }).state.changed).toBe(true)
  })
})

describe('allocationsChanged', () => {
  it('ignores blank rows and order, notices lots and quantities', () => {
    const a = [row('A', '300'), row('B', '100')]
    expect(allocationsChanged(a, [row('B', '100'), row('A', '300'), row('', '')])).toBe(false)
    expect(allocationsChanged(a, [row('A', '300')])).toBe(true)
    expect(allocationsChanged(a, [row('A', '300'), row('B', '101')])).toBe(true)
  })
})

describe('FIFO suggestion fills inputs only', () => {
  const s: Suggestion = {
    crop_cycle_id: 'c', requested_qty: 1500, suggested_total_qty: 1100, shortage_qty: 400,
    items: [
      { rank: 1, storage_lot_id: 'A', lot_code: 'LOT-A', location: null, stored_at: '2027-04-01', balance_qty: 600, suggested_qty: 600 },
      { rank: 2, storage_lot_id: 'B', lot_code: 'LOT-B', location: null, stored_at: '2027-04-10', balance_qty: 500, suggested_qty: 500 },
    ],
  }
  it('turns the items into input rows in rank order', () => {
    const rows = rowsFromSuggestion(s, () => ++k)
    expect(rows.map((r) => [r.storage_lot_id, r.qty])).toEqual([['A', '600'], ['B', '500']])
  })
  it('says what is short, or that there is nothing to allocate', () => {
    expect(suggestionNote(s)).toContain('부족 수량 400')
    expect(suggestionNote({ ...s, shortage_qty: 0 })).not.toContain('부족')
    expect(suggestionNote({ ...s, items: [], suggested_total_qty: 0 })).toBe(MSG.noLots)
  })
  it('probes with a quantity above any stock and below the server limit (1e12)', () => {
    expect(LOT_PROBE_QTY).toBeGreaterThan(1e9)
    expect(LOT_PROBE_QTY).toBeLessThan(1e12)
  })
})

describe('edit helpers and the request body', () => {
  const alloc = (id: string, lot: string, q: number, cancelled = false): AllocationRow => ({ allocation_id: id, storage_lot_id: lot, allocated_qty: q, lot_code: `LOT-${lot}`, location: null, stored_at: null, balance_qty: 10, lot_cancelled: cancelled })
  it('builds rows and ownership from the stored allocations, skipping zero rows', () => {
    const items = [alloc('1', 'A', 300), alloc('2', 'B', 0)]
    expect(rowsFromAllocations(items, () => ++k).map((r) => [r.storage_lot_id, r.qty])).toEqual([['A', '300']])
    expect(ownOf(items)).toEqual({ A: 300, B: 0 })
  })
  it('adds the lots a sale holds when the list lacks them', () => {
    const merged = mergeLots([B], [alloc('1', 'A', 300)])
    expect(merged.map((l) => l.storage_lot_id)).toEqual(['B', 'A'])
  })
  it('offers a row its own lot and every lot no other row uses', () => {
    const r1 = row('A', '1')
    const r2 = row('', '')
    expect(choicesFor([A, B], [r1, r2], r1).map((l) => l.storage_lot_id)).toEqual(['A', 'B'])
    expect(choicesFor([A, B], [r1, r2], r2).map((l) => l.storage_lot_id)).toEqual(['B'])
  })
  it('adds allocations to the body only in lot mode', () => {
    const body = { sold_qty: 800 }
    expect(withAllocations(body, NO_LOT)).toBe(body)
    const lot = evaluate([row('A', '800')], '800', [A, B]).state
    expect(withAllocations(body, lot)).toEqual({ sold_qty: 800, allocations: [{ storage_lot_id: 'A', allocated_qty: 800 }] })
  })
})
