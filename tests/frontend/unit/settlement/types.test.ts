// @trace FR-SETTLE-01 FR-SETTLE-02 FR-SETTLE-03 FR-SETTLE-05 FR-SETTLE-06
// Response shapes of the settlement and payment API (API spec Core v1.26 section 12; backend WO-306/307, qa-checked in WO-316) are parsed strictly:
// a body of another shape is a load error, never an empty list. Numbers arrive as JSON numbers; a numeric string is accepted too.
import { describe, expect, it } from 'vitest'
import { parseCycles, parsePaymentSaved, parsePending, parseSettlement, parseSettlementView } from '@/features/settlement/types'

const ST = {
  settlement_log_id: 's1', sales_log_id: 'sl1', commission_amount: 400000, transport_cost_amount: 100000, other_deduction_amount: 0, settlement_amount: 1500000,
  approval_status: 'CONFIRMED', approved_by: 'u1', created_at: '2027-05-05T01:00:00+00:00', updated_at: '2027-05-05T01:00:00+00:00',
}
const PAY = { payment_log_id: 'p1', settlement_log_id: 's1', paid_amount: 600000, paid_at: '2027-05-05', payment_method: '계좌이체', created_at: 'c', updated_at: 'u', cancelled_at: null, cancelled_by: null, cancel_reason: null }

describe('parsePending', () => {
  it('reads the approval items of SETTLEMENT_CONFIRM', () => {
    const items = parsePending({ items: [{ type: 'SETTLEMENT_CONFIRM', target_id: 'sl1', title: '정산 확정 대기 - 대구청과 500', crop_cycle_id: 'C', amount: 2000000, requested_at: 't', requested_by: 'u2' }], total: 1, limit: 100, offset: 0 })
    expect(items).toEqual([{ type: 'SETTLEMENT_CONFIRM', target_id: 'sl1', title: '정산 확정 대기 - 대구청과 500', crop_cycle_id: 'C', amount: 2000000, requested_at: 't', requested_by: 'u2' }])
  })
  it('amount may be absent (no amount permission) and other types are dropped', () => {
    const items = parsePending({ items: [{ type: 'SETTLEMENT_CONFIRM', target_id: 'a', title: 't', crop_cycle_id: 'C', requested_at: null, requested_by: null }, { type: 'SALES_CONFIRM', target_id: 'b', title: 't', crop_cycle_id: 'C' }] })
    expect(items).toHaveLength(1)
    expect(items[0].amount).toBeNull()
  })
  it('a body of another shape is an error', () => {
    expect(() => parsePending({ nope: [] })).toThrow()
    expect(() => parsePending({ items: [{ type: 'SETTLEMENT_CONFIRM' }] })).toThrow()
  })
})

describe('parseSettlement / parseSettlementView', () => {
  it('reads the confirm/cancel answer (row + calculation)', () => {
    const s = parseSettlement({ ...ST, calculation: { sales_amount: 2000000, deduction_total: 500000, settlement_amount: 1500000 } })
    expect(s).toMatchObject({ settlement_log_id: 's1', sales_log_id: 'sl1', settlement_amount: 1500000, approval_status: 'CONFIRMED', approved_by: 'u1' })
    expect(s.sales_amount).toBe(2000000)
  })
  it('reads the view with totals and payments; numeric strings are accepted', () => {
    const v = parseSettlementView({ ...ST, settlement_amount: '1500000', paid_total: 1000000, receivable_amount: 500000, over_amount: 0, payments: [PAY] })
    expect(v.settlement_amount).toBe(1500000)
    expect(v).toMatchObject({ paid_total: 1000000, receivable_amount: 500000, over_amount: 0 })
    expect(v.payments[0]).toMatchObject({ payment_log_id: 'p1', paid_amount: 600000, paid_at: '2027-05-05', payment_method: '계좌이체', cancelled_at: null })
  })
  it('a view without totals or with a bad payment is an error', () => {
    expect(() => parseSettlementView({ ...ST, payments: [] })).toThrow()
    expect(() => parseSettlementView({ ...ST, paid_total: 0, receivable_amount: 0, over_amount: 0, payments: [{ payment_log_id: 'p' }] })).toThrow()
    expect(() => parseSettlement({ ...ST, approval_status: 5 })).toThrow()
  })
})

describe('parsePaymentSaved', () => {
  it('reads the payment, the live totals and the overpayment warning', () => {
    const r = parsePaymentSaved({ ...PAY, paid_total: 1300000, receivable_amount: 200000, warnings: [{ code: 'PAYMENT_EXCEEDS_SETTLEMENT', detail: { over_amount: 100000 } }] })
    expect(r.payment.payment_log_id).toBe('p1')
    expect(r.receivable_amount).toBe(200000)
    expect(r.over_amount).toBe(100000)
    expect(parsePaymentSaved({ ...PAY, paid_total: 0, receivable_amount: 5, warnings: [] }).over_amount).toBe(0)
  })
})

describe('other lookups', () => {
  // WO-330: parseFarmType (GET /farm-businesses/{id} for the account type) is removed from this feature; the account type now comes from /auth/me (shell_business_type.test.ts).
  it('crop cycles', () => {
    expect(parseCycles({ items: [{ crop_cycle_id: 'C1', status: 'IN_PROGRESS' }] })).toEqual([{ crop_cycle_id: 'C1', status: 'IN_PROGRESS' }])
  })
})
