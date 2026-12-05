// @trace FR-SALE-01 FR-SALE-02 FR-SALE-04 FR-SALE-05 FR-SALE-06 FR-SALE-07
// Pure rules of SCR-SALE-01 (register), SCR-SALE-02 (list, confirm, correct, cancel) and SCR-SALE-03 (channel comparison). Written against the API field names
// of API spec Core v1.26 section 11 and the real backend behaviour of WO-304/305 (RESULT-WO-304 section 5, RESULT-WO-305 section 5).
import { describe, expect, it } from 'vitest'
import {
  CHANNELS,
  amountOf,
  channelLabel,
  editFormOf,
  emptySaleForm,
  filterSales,
  orderBody,
  patchBody,
  saleActions,
  saleBody,
  shortageOf,
  statusLabel,
  validateEdit,
  validateSaleForm,
  type SaleForm,
} from '@/features/sales/rules'
import type { SaleRow } from '@/features/sales/types'

const TODAY = '2027-05-10'
const C1 = '2027-A01-RICE-KOS-TG-0001'
const filled = (over: Partial<SaleForm> = {}): SaleForm => ({
  ...emptySaleForm(TODAY),
  crop_cycle_id: C1,
  buyer_name: '무안농협',
  sales_channel: 'DIRECT',
  sold_qty: '1000',
  unit_price_amount: '2,500',
  ...over,
})
const row = (over: Partial<SaleRow> = {}): SaleRow => ({
  sales_log_id: '11111111-1111-4111-8111-111111111111',
  crop_cycle_id: C1,
  sales_order_id: null,
  sold_qty: 1000,
  unit_price_amount: 2500,
  sales_amount: 2_500_000,
  buyer_name: '무안농협',
  sales_channel: 'DIRECT',
  sold_at: '2027-05-01',
  approval_status: 'PENDING',
  approved_by: null,
  created_by: 'u1',
  updated_at: '2027-05-01T01:00:00+00:00',
  ...over,
})

describe('channels and status labels (ADR-0100: five codes)', () => {
  it('lists exactly the five channel codes in the spec order, with Korean labels', () => {
    expect(CHANNELS.map(([c]) => c)).toEqual(['DIRECT', 'AUCTION_MARKET', 'WHOLESALE_MARKET', 'ONLINE', 'OTHER'])
    expect(channelLabel('AUCTION_MARKET')).toBe('공판장')
    expect(channelLabel('WHOLESALE_MARKET')).toBe('도매시장')
    expect(channelLabel('UNSPECIFIED')).toBe('미지정')
    expect(channelLabel(null)).toBe('미지정')
  })
  it('labels the three approval states', () => {
    expect([statusLabel('PENDING'), statusLabel('CONFIRMED'), statusLabel('CANCELLED')]).toEqual(['대기', '확정', '취소'])
  })
})

describe('amount and shortage', () => {
  it('amount is quantity x unit price, two decimals half-up (display only; the server computes)', () => {
    expect(amountOf(1000, 2500)).toBe(2_500_000)
    expect(amountOf(3, 0.335)).toBe(1.01)
    expect(amountOf(Number.NaN, 5)).toBeNull()
  })
  it('shortage is how much the quantity exceeds the remaining sellable quantity (0 when it fits)', () => {
    expect(shortageOf(2800, 3000)).toBe(200)
    expect(shortageOf(2800, 2800)).toBe(0)
    expect(shortageOf(null, 3000)).toBe(0)
  })
})

describe('validateSaleForm (SCR-SALE-01)', () => {
  it('accepts a complete form', () => {
    expect(validateSaleForm(filled(), TODAY, 3800)).toEqual({})
  })
  it('requires cycle, buyer, channel, quantity and price (the date defaults to today)', () => {
    const e = validateSaleForm(emptySaleForm(TODAY), TODAY, null)
    expect(Object.keys(e).sort()).toEqual(['buyer_name', 'crop_cycle_id', 'sales_channel', 'sold_qty', 'unit_price_amount'])
  })
  it('quantity must be above 0 and within the remaining sellable quantity; the message names the shortage', () => {
    expect(validateSaleForm(filled({ sold_qty: '0' }), TODAY, 100).sold_qty).toBeTruthy()
    expect(validateSaleForm(filled({ sold_qty: 'abc' }), TODAY, 100).sold_qty).toBeTruthy()
    expect(validateSaleForm(filled({ sold_qty: '1000' }), TODAY, 800).sold_qty).toContain('200')
    expect(validateSaleForm(filled({ sold_qty: '800' }), TODAY, 800).sold_qty).toBeUndefined()
  })
  it('unit price must be above 0 (spec: 0 초과)', () => {
    expect(validateSaleForm(filled({ unit_price_amount: '0' }), TODAY, null).unit_price_amount).toBeTruthy()
    expect(validateSaleForm(filled({ unit_price_amount: '-5' }), TODAY, null).unit_price_amount).toBeTruthy()
  })
  it('sold date is a real date and not in the future (PastOnly)', () => {
    expect(validateSaleForm(filled({ sold_at: '2027-05-11' }), TODAY, null).sold_at).toBeTruthy()
    expect(validateSaleForm(filled({ sold_at: '2027-02-30' }), TODAY, null).sold_at).toBeTruthy()
    expect(validateSaleForm(filled({ sold_at: '' }), TODAY, null).sold_at).toBeTruthy()
  })
  it('channel OTHER needs a name; other channels never send one', () => {
    expect(validateSaleForm(filled({ sales_channel: 'OTHER' }), TODAY, null).sales_channel_name).toBeTruthy()
    expect(validateSaleForm(filled({ sales_channel: 'OTHER', sales_channel_name: '직거래 장터' }), TODAY, null)).toEqual({})
  })
  it('an order block, when switched on, needs quantity and price', () => {
    const e = validateSaleForm(filled({ with_order: true }), TODAY, null)
    expect(Object.keys(e).sort()).toEqual(['order_price_amount', 'order_qty'])
    expect(validateSaleForm(filled({ with_order: true, order_qty: '500', order_price_amount: '2400' }), TODAY, null)).toEqual({})
  })
})

describe('request bodies', () => {
  it('saleBody uses API field names, numbers (not text) and no server-owned field', () => {
    expect(saleBody(filled(), null)).toEqual({
      crop_cycle_id: C1, buyer_name: '무안농협', sales_channel: 'DIRECT', sold_qty: 1000, unit_price_amount: 2500, sold_at: TODAY,
    })
    const b = saleBody(filled({ sales_channel: 'OTHER', sales_channel_name: ' 장터 ' }), 'order-1')
    expect(b).toMatchObject({ sales_channel: 'OTHER', sales_channel_name: '장터', sales_order_id: 'order-1' })
    expect(saleBody(filled(), null)).not.toHaveProperty('sales_amount')
    expect(saleBody(filled(), null)).not.toHaveProperty('approval_status')
    expect(saleBody(filled(), null)).not.toHaveProperty('sales_channel_name')
  })
  it('orderBody carries the cycle, buyer, quantity, price and date', () => {
    expect(orderBody(filled({ with_order: true, order_qty: '500', order_price_amount: '2,400', order_date: '2027-04-01' }))).toEqual({
      crop_cycle_id: C1, buyer_name: '무안농협', ordered_qty: 500, order_price_amount: 2400, order_date: '2027-04-01',
    })
    expect(orderBody(filled({ with_order: true, order_qty: '5', order_price_amount: '1' }))).not.toHaveProperty('order_date')
  })
})

describe('correction (PATCH, only a PENDING sale): diff, reason and the optimistic lock', () => {
  it('sends only changed fields plus reason and expected_updated_at', () => {
    const r = row()
    const f = { ...editFormOf(r), sold_qty: '900', reason: '계량 오기입' }
    expect(patchBody(r, f)).toEqual({ sold_qty: 900, reason: '계량 오기입', expected_updated_at: r.updated_at })
  })
  it('an unchanged form is an error, the reason is mandatory, the quantity must fit the remaining quantity excluding this sale', () => {
    const r = row()
    expect(validateEdit(editFormOf(r), TODAY, r, 500).reason).toBeTruthy()
    expect(validateEdit({ ...editFormOf(r), reason: 'x' }, TODAY, r, 500).nothing).toBeTruthy()
    // remaining 500 + this sale's own 1000 = 1500 sellable for this row
    expect(validateEdit({ ...editFormOf(r), sold_qty: '1500', reason: 'x' }, TODAY, r, 500)).toEqual({})
    expect(validateEdit({ ...editFormOf(r), sold_qty: '1600', reason: 'x' }, TODAY, r, 500).sold_qty).toContain('100')
  })
  it('switching the channel to OTHER needs a name', () => {
    const r = row()
    expect(validateEdit({ ...editFormOf(r), sales_channel: 'OTHER', reason: 'x' }, TODAY, r, 0).sales_channel_name).toBeTruthy()
  })
})

describe('saleActions (ADR-0057/0061: roles without the permission do not see it; unavailable actions stay, disabled, with a reason)', () => {
  const owner = { create: true, confirm: true, cancel: true }
  const manager = { create: true, confirm: false, cancel: false }
  const sales = { create: true, confirm: true, cancel: false }
  const accountant = { create: false, confirm: false, cancel: false }

  it('PENDING: owner and sales manager can confirm, edit and cancel', () => {
    for (const p of [owner, sales]) {
      const a = saleActions(row(), p, { prep: false })
      expect(a.confirm).toEqual({ show: true, enabled: true, reason: '' })
      expect(a.edit.enabled).toBe(true)
      expect(a.cancel).toMatchObject({ show: true, enabled: true })
    }
  })
  it('PENDING: farm manager never sees confirm; account manager sees no write action at all', () => {
    expect(saleActions(row(), manager, { prep: false }).confirm.show).toBe(false)
    expect(saleActions(row(), manager, { prep: false }).edit.enabled).toBe(true)
    const a = saleActions(row(), accountant, { prep: false })
    expect([a.confirm.show, a.edit.show, a.cancel.show]).toEqual([false, false, false])
  })
  it('CONFIRMED: edit stays visible but disabled with a reason; cancel is shown only to SALES_CANCEL holders', () => {
    const r = row({ approval_status: 'CONFIRMED' })
    const o = saleActions(r, owner, { prep: false })
    expect(o.confirm.show).toBe(false)
    expect(o.edit).toMatchObject({ show: true, enabled: false })
    expect(o.edit.reason).toContain('확정')
    expect(o.cancel).toMatchObject({ show: true, enabled: true })
    const s = saleActions(r, sales, { prep: false })
    expect(s.cancel.show).toBe(false)
    expect(s.cancelNote).toContain('농장 대표')
  })
  it('CANCELLED is read-only: no confirm or cancel, edit disabled with a reason', () => {
    const a = saleActions(row({ approval_status: 'CANCELLED' }), owner, { prep: false })
    expect([a.confirm.show, a.cancel.show]).toEqual([false, false])
    expect(a.edit).toMatchObject({ show: true, enabled: false })
  })
  it('a preparation account (FARM_STARTUP_PREP) has every money action disabled with the reason', () => {
    const a = saleActions(row(), owner, { prep: true })
    for (const x of [a.confirm, a.edit, a.cancel]) {
      expect(x.show).toBe(true)
      expect(x.enabled).toBe(false)
      expect(x.reason).toContain('준비')
    }
  })
  it('the lot-allocation action is Extended: always disabled with the activation notice', () => {
    expect(saleActions(row(), owner, { prep: false }).allocations).toEqual({ show: true, enabled: false, reason: '확장 단계에서 활성화' })
  })
})

describe('filterSales (status, period, channel; the API lists by cycle only)', () => {
  const rows = [
    row({ sales_log_id: 'a', sold_at: '2027-05-01', approval_status: 'PENDING', sales_channel: 'DIRECT' }),
    row({ sales_log_id: 'b', sold_at: '2027-05-05', approval_status: 'CONFIRMED', sales_channel: 'ONLINE' }),
    row({ sales_log_id: 'c', sold_at: '2027-05-09', approval_status: 'CANCELLED', sales_channel: null }),
  ]
  const ids = (f: Parameters<typeof filterSales>[1]) => filterSales(rows, f).map((r) => r.sales_log_id)
  it('filters by status, by period (inclusive) and by channel (UNSPECIFIED = no channel)', () => {
    expect(ids({ status: '', from: '', to: '', channel: '' })).toEqual(['a', 'b', 'c'])
    expect(ids({ status: 'CONFIRMED', from: '', to: '', channel: '' })).toEqual(['b'])
    expect(ids({ status: '', from: '2027-05-05', to: '2027-05-09', channel: '' })).toEqual(['b', 'c'])
    expect(ids({ status: '', from: '', to: '', channel: 'UNSPECIFIED' })).toEqual(['c'])
    expect(ids({ status: '', from: '', to: '', channel: 'DIRECT' })).toEqual(['a'])
  })
})
