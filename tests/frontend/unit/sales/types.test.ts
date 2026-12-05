// @trace FR-SALE-01 FR-SALE-05 FR-SALE-06
// Strict parsing of the sales responses (real backend shapes of WO-304/305: numbers as JSON numbers, list with remaining_sellable_qty,
// channel summary items with net_amount). A body of another shape is an error, never an empty list.
import { describe, expect, it } from 'vitest'
import { parseChannelSummary, parseSaleList, parseSaleOne } from '@/features/sales/types'

const sale = {
  sales_log_id: '11111111-1111-4111-8111-111111111111', crop_cycle_id: '2027-A01-RICE-KOS-TG-0001', sales_order_id: null, sold_qty: 1000,
  unit_price_amount: 2500, sales_amount: 2500000, buyer_name: '무안농협', sales_channel: 'DIRECT', quality_grade_detail_id: null, sold_at: '2027-05-01',
  approval_status: 'PENDING', approved_by: null, created_at: '2027-05-01T01:00:00+00:00', created_by: 'u1', updated_at: '2027-05-01T01:00:00+00:00', updated_by: 'u1',
}

describe('parseSaleList', () => {
  it('reads items, paging and the remaining sellable quantity', () => {
    const v = parseSaleList({ items: [sale], total: 1, limit: 100, offset: 0, remaining_sellable_qty: 2800 })
    expect(v.items).toHaveLength(1)
    expect(v.items[0]).toMatchObject({ sold_qty: 1000, sales_amount: 2500000, approval_status: 'PENDING', sales_channel: 'DIRECT' })
    expect(v.remaining_sellable_qty).toBe(2800)
    expect(v.total).toBe(1)
  })
  it('rejects a body of another shape', () => {
    expect(() => parseSaleList({ rows: [] })).toThrow()
    expect(() => parseSaleList({ items: [{ ...sale, approval_status: 7 }], total: 1, limit: 1, offset: 0, remaining_sellable_qty: 0 })).toThrow()
    expect(() => parseSaleList(null)).toThrow()
  })
})

describe('parseSaleOne', () => {
  it('reads a created or corrected sale (with the remaining quantity the server adds)', () => {
    expect(parseSaleOne({ ...sale, remaining_sellable_qty: 100 })).toMatchObject({ sales_log_id: sale.sales_log_id, updated_at: sale.updated_at })
  })
})

describe('parseChannelSummary', () => {
  it('reads the per-channel metrics the server computed (never recomputed here)', () => {
    const v = parseChannelSummary({
      crop_cycle_id: sale.crop_cycle_id,
      items: [{ sales_channel: 'WHOLESALE_MARKET', sales_count: 2, sold_qty: 1000, sales_amount: 4000000, avg_unit_price: 4000, deduction_amount: 500000, net_amount: 3500000 }],
    })
    expect(v.items[0]).toEqual({ sales_channel: 'WHOLESALE_MARKET', sales_count: 2, sold_qty: 1000, sales_amount: 4000000, avg_unit_price: 4000, deduction_amount: 500000, net_amount: 3500000 })
  })
  it('rejects a missing metric', () => {
    expect(() => parseChannelSummary({ crop_cycle_id: 'x', items: [{ sales_channel: 'DIRECT', sales_count: 1 }] })).toThrow()
  })
})
