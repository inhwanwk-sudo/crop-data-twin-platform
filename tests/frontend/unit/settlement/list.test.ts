// @trace FR-SETTLE-03 FR-SETTLE-01
// WO-330 (ADR-0179 decision 1): the answer of GET /farm-businesses/{id}/settlements is parsed strictly (a body of another shape is a load error, never an empty
// list), amounts and receivables are the server's, and the list row title is built from what the server sends. No TC- prefix: supporting evidence.
import { describe, expect, it } from 'vitest'
import { parseSettlementList } from '@/features/settlement/types'
import { listItemTitle, toListRow } from '@/features/settlement/rules'

const ITEM = {
  settlement_log_id: 's1', sales_log_id: 'sl1', crop_cycle_id: '2027-A01-RICE-KOS-TG-0001', approval_status: 'CONFIRMED', approved_by: 'u1',
  commission_amount: 400000, transport_cost_amount: 100000, other_deduction_amount: 0, settlement_amount: 1500000, sales_amount: 2000000,
  sold_at: '2027-05-02', buyer_name: '청주농협', created_at: 'c', updated_at: 'u', paid_total: 1000000, receivable_amount: 500000, over_amount: 0,
}

describe('parseSettlementList', () => {
  it('reads the items and the server total', () => {
    const r = parseSettlementList({ items: [ITEM], total: 7, limit: 100, offset: 0 })
    expect(r.total).toBe(7)
    expect(r.items).toHaveLength(1)
    expect(r.items[0]).toMatchObject({ settlement_log_id: 's1', crop_cycle_id: '2027-A01-RICE-KOS-TG-0001', approval_status: 'CONFIRMED', settlement_amount: 1500000, sales_amount: 2000000, paid_total: 1000000, receivable_amount: 500000, over_amount: 0, buyer_name: '청주농협', sold_at: '2027-05-02' })
  })
  it('accepts numeric strings (Decimal) and a signed receivable', () => {
    const r = parseSettlementList({ items: [{ ...ITEM, settlement_amount: '1500000.00', paid_total: '1700000.00', receivable_amount: '-200000.00', over_amount: '200000.00' }], total: 1, limit: 100, offset: 0 })
    expect(r.items[0].receivable_amount).toBe(-200000)
    expect(r.items[0].over_amount).toBe(200000)
  })
  it('an unknown buyer is an empty text, not an error', () => {
    expect(parseSettlementList({ items: [{ ...ITEM, buyer_name: null }], total: 1, limit: 1, offset: 0 }).items[0].buyer_name).toBe('')
  })
  it('a body of another shape is an error (fail-closed)', () => {
    expect(() => parseSettlementList(null)).toThrow()
    expect(() => parseSettlementList({ total: 1 })).toThrow()
    expect(() => parseSettlementList({ items: [{ ...ITEM, settlement_amount: 'x' }], total: 1, limit: 1, offset: 0 })).toThrow()
    expect(() => parseSettlementList({ items: [{ ...ITEM, settlement_log_id: 5 }], total: 1, limit: 1, offset: 0 })).toThrow()
    expect(() => parseSettlementList({ items: [ITEM], limit: 1, offset: 0 })).toThrow()
  })
})

describe('list row', () => {
  it('title is the buyer and the sold date; a missing buyer falls back to the id prefix', () => {
    const [a] = parseSettlementList({ items: [ITEM], total: 1, limit: 1, offset: 0 }).items
    expect(listItemTitle(a)).toBe('청주농협 (2027-05-02)')
    expect(listItemTitle({ ...a, buyer_name: '' })).toBe('정산 s1 (2027-05-02)')
  })
  it('maps to the receivable row without any client arithmetic', () => {
    const [a] = parseSettlementList({ items: [ITEM], total: 1, limit: 1, offset: 0 }).items
    expect(toListRow(a)).toEqual({ id: 's1', title: '청주농협 (2027-05-02)', status: 'CONFIRMED', settlement_amount: 1500000, paid_total: 1000000, receivable_amount: 500000 })
  })
})
