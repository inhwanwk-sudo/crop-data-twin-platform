// @trace FR-SETTLE-01 FR-SETTLE-02 FR-SETTLE-03 FR-SETTLE-04 FR-SETTLE-05 FR-SETTLE-06
// Pure rules of SCR-SETTLE-01 (confirm, cancel) and SCR-SETTLE-02 (payments): validation with API field names, request bodies, who may do what
// (ADR-0057/0061, BMD-0017), the receivable status badge. The server stays the final judge; amounts computed here are previews only.
import { describe, expect, it } from 'vitest'
import {
  cancelAction, confirmAction, confirmBody, editPayForm, filterRows, formatNumber, parseNumber, patchPayBody, payBody, paymentActions, previewSettlement,
  recordAction, statusBadge, summarize, validateConfirm, validateEditPay, validatePay, type ConfirmForm, type ListRow, type PayForm,
} from '@/features/settlement/rules'

const confirmForm = (o: Partial<ConfirmForm> = {}): ConfirmForm => ({ commission_amount: '', transport_cost_amount: '', other_deduction_amount: '', ...o })

describe('numbers', () => {
  it('parses plain decimals with thousands commas and rejects the rest', () => {
    expect(parseNumber('1,234.5')).toBe(1234.5)
    expect(parseNumber(' 0 ')).toBe(0)
    expect(Number.isNaN(parseNumber('abc'))).toBe(true)
    expect(Number.isNaN(parseNumber('1e5'))).toBe(true)
    expect(formatNumber(1500000)).toBe('1,500,000')
    expect(formatNumber(null)).toBe('-')
  })
})

describe('confirm form (SCR-SETTLE-01)', () => {
  it('requires commission and transport, the other deduction is optional', () => {
    const e = validateConfirm(confirmForm(), 2_000_000)
    expect(e.commission_amount).toBe('수수료를 입력해 주세요.')
    expect(e.transport_cost_amount).toBe('운송비를 입력해 주세요.')
    expect(e.other_deduction_amount).toBeUndefined()
    expect(validateConfirm(confirmForm({ commission_amount: '0', transport_cost_amount: '0' }), 2_000_000)).toEqual({})
  })
  it('accepts only numbers >= 0', () => {
    const e = validateConfirm(confirmForm({ commission_amount: '-1', transport_cost_amount: 'abc', other_deduction_amount: '-5' }), null)
    expect(e.commission_amount).toBe('수수료는 0 이상의 숫자로 입력해 주세요.')
    expect(e.transport_cost_amount).toBe('운송비는 0 이상의 숫자로 입력해 주세요.')
    expect(e.other_deduction_amount).toBe('기타공제액은 0 이상의 숫자로 입력해 주세요.')
  })
  it('stops a deduction total above the sales amount; equal is allowed (settlement 0)', () => {
    expect(validateConfirm(confirmForm({ commission_amount: '1,500,000', transport_cost_amount: '600,000' }), 2_000_000).total).toBe('공제 합계가 판매금액을 넘을 수 없습니다.')
    expect(validateConfirm(confirmForm({ commission_amount: '1,500,000', transport_cost_amount: '500,000' }), 2_000_000)).toEqual({})
    expect(validateConfirm(confirmForm({ commission_amount: '9,999,999', transport_cost_amount: '0' }), null)).toEqual({}) // amount unknown: the server decides
  })
  it('previews the settlement amount (two decimals, half up) and never from invalid input', () => {
    expect(previewSettlement(2_000_000, confirmForm({ commission_amount: '400,000', transport_cost_amount: '100,000' }))).toBe(1_500_000)
    expect(previewSettlement(100, confirmForm({ commission_amount: '0.333', transport_cost_amount: '0' }))).toBe(99.67)
    expect(previewSettlement(2_000_000, confirmForm({ commission_amount: 'x', transport_cost_amount: '0' }))).toBeNull()
    expect(previewSettlement(null, confirmForm({ commission_amount: '1', transport_cost_amount: '0' }))).toBeNull()
  })
  it("sends the three deductions only (settlement_amount is the server's), a blank other deduction is 0", () => {
    expect(confirmBody(confirmForm({ commission_amount: '400,000', transport_cost_amount: '100,000' }))).toEqual({ commission_amount: 400000, transport_cost_amount: 100000, other_deduction_amount: 0 })
    expect(Object.keys(confirmBody(confirmForm({ commission_amount: '1', transport_cost_amount: '2', other_deduction_amount: '3' })))).not.toContain('settlement_amount')
  })
})

describe('who may confirm / cancel / record (ADR-0057/0061, BMD-0017)', () => {
  const perms = { confirm: true, cancel: false, create: false }
  it('confirm: hidden without SETTLEMENT_CONFIRM, disabled with the reason for the sale confirmer himself and for a preparation account', () => {
    expect(confirmAction({ requested_by: 'u2' }, { ...perms, confirm: false }, { prep: false, me: 'u1' }).show).toBe(false)
    expect(confirmAction({ requested_by: 'u2' }, perms, { prep: false, me: 'u1' })).toMatchObject({ show: true, enabled: true })
    const own = confirmAction({ requested_by: 'u1' }, perms, { prep: false, me: 'u1' })
    expect(own).toMatchObject({ show: true, enabled: false })
    expect(own.reason).toContain('판매를 확정한 본인은 정산을 확정할 수 없습니다')
    expect(confirmAction({ requested_by: 'u2' }, perms, { prep: true, me: 'u1' }).reason).toContain('준비 계정에서는 정산을 처리할 수 없습니다')
  })
  it('cancel: PENDING needs confirm, CONFIRMED only the owner (others get a note), live payments disable it with the reason, CANCELLED is read-only', () => {
    const owner = { confirm: true, cancel: true, create: true }
    const am = { confirm: true, cancel: false, create: true }
    expect(cancelAction({ approval_status: 'CONFIRMED', live_payments: 0 }, owner, { prep: false })).toMatchObject({ show: true, enabled: true })
    const withPay = cancelAction({ approval_status: 'CONFIRMED', live_payments: 2 }, owner, { prep: false })
    expect(withPay).toMatchObject({ show: true, enabled: false })
    expect(withPay.reason).toContain('입금 취소 후 가능')
    const note = cancelAction({ approval_status: 'CONFIRMED', live_payments: 0 }, am, { prep: false })
    expect(note.show).toBe(false)
    expect(note.note).toContain('농장 대표')
    expect(cancelAction({ approval_status: 'PENDING', live_payments: 0 }, am, { prep: false })).toMatchObject({ show: true, enabled: true })
    expect(cancelAction({ approval_status: 'CANCELLED', live_payments: 0 }, owner, { prep: false }).show).toBe(false)
    expect(cancelAction({ approval_status: 'CONFIRMED', live_payments: 0 }, owner, { prep: true }).reason).toContain('준비 계정에서는 정산을 처리할 수 없습니다')
  })
  it('record: needs SETTLEMENT_CREATE, a CONFIRMED settlement and a receivable above 0', () => {
    const p = { confirm: true, cancel: false, create: true }
    expect(recordAction({ approval_status: 'CONFIRMED', receivable_amount: 500 }, { ...p, create: false }, { prep: false }).show).toBe(false)
    expect(recordAction({ approval_status: 'CONFIRMED', receivable_amount: 500 }, p, { prep: false })).toMatchObject({ show: true, enabled: true })
    expect(recordAction({ approval_status: 'CONFIRMED', receivable_amount: 0 }, p, { prep: false }).reason).toContain('완납된 정산입니다')
    expect(recordAction({ approval_status: 'CONFIRMED', receivable_amount: -10 }, p, { prep: false }).enabled).toBe(false)
    expect(recordAction({ approval_status: 'CANCELLED', receivable_amount: 500 }, p, { prep: false }).reason).toContain('취소된 정산은 읽기 전용입니다')
    expect(recordAction({ approval_status: 'PENDING', receivable_amount: 500 }, p, { prep: false }).enabled).toBe(false)
    expect(recordAction({ approval_status: 'CONFIRMED', receivable_amount: 500 }, p, { prep: true }).reason).toContain('준비 계정에서는 입금을 기록할 수 없습니다')
  })
  it('payment rows: edit and cancel only for live payments of a live settlement', () => {
    expect(paymentActions({ cancelled_at: null }, 'CONFIRMED', { create: true }, { prep: false })).toMatchObject({ show: true, enabled: true })
    expect(paymentActions({ cancelled_at: '2027-05-10T00:00:00+00:00' }, 'CONFIRMED', { create: true }, { prep: false }).show).toBe(false)
    expect(paymentActions({ cancelled_at: null }, 'CANCELLED', { create: true }, { prep: false }).show).toBe(false)
    expect(paymentActions({ cancelled_at: null }, 'CONFIRMED', { create: false }, { prep: false }).show).toBe(false)
    expect(paymentActions({ cancelled_at: null }, 'CONFIRMED', { create: true }, { prep: true }).enabled).toBe(false)
  })
})

describe('payment form (SCR-SETTLE-02)', () => {
  const f = (o: Partial<PayForm> = {}): PayForm => ({ paid_amount: '', paid_at: '2027-05-10', payment_method: '', ...o })
  it('requires amount above 0, a date not in the future, a payment method', () => {
    const e = validatePay(f(), '2027-05-10')
    expect(e.paid_amount).toBe('입금액을 입력해 주세요.')
    expect(e.payment_method).toBe('결제수단을 입력해 주세요.')
    expect(validatePay(f({ paid_amount: '0', payment_method: 'x' }), '2027-05-10').paid_amount).toBe('입금액은 0보다 큰 숫자로 입력해 주세요.')
    expect(validatePay(f({ paid_amount: '5', payment_method: 'x', paid_at: '2027-05-11' }), '2027-05-10').paid_at).toBe('입금일은 오늘 이전 날짜여야 합니다.')
    expect(validatePay(f({ paid_amount: '5', payment_method: 'x', paid_at: '' }), '2027-05-10').paid_at).toBe('입금일을 입력해 주세요.')
    expect(validatePay(f({ paid_amount: '5', payment_method: 'x' }), '2027-05-10')).toEqual({})
  })
  it('builds the body with API field names', () => {
    expect(payBody(f({ paid_amount: '300,000', payment_method: ' 계좌이체 ' }))).toEqual({ paid_amount: 300000, paid_at: '2027-05-10', payment_method: '계좌이체' })
  })
  it('correction: reason required, only changed fields + reason + expected_updated_at, nothing changed is a form error', () => {
    const p = { payment_log_id: 'p1', paid_amount: 600000, paid_at: '2027-05-05', payment_method: '계좌이체', updated_at: '2027-05-05T02:00:00+00:00', cancelled_at: null }
    const same = editPayForm(p)
    expect(validateEditPay(same, '2027-05-10', p).nothing).toBe('수정할 값을 바꿔 주세요.')
    const changed = { ...same, paid_amount: '650,000' }
    expect(validateEditPay(changed, '2027-05-10', p)).toEqual({ reason: '수정 사유를 입력해 주세요.' })
    const ok = { ...changed, reason: ' 금액 오기입 ' }
    expect(validateEditPay(ok, '2027-05-10', p)).toEqual({})
    expect(patchPayBody(p, ok)).toEqual({ paid_amount: 650000, reason: '금액 오기입', expected_updated_at: '2027-05-05T02:00:00+00:00' })
    expect(validateEditPay({ ...ok, paid_at: '2027-05-11' }, '2027-05-10', p).paid_at).toBe('입금일은 오늘 이전 날짜여야 합니다.')
  })
})

describe('list rows', () => {
  const row = (o: Partial<ListRow>): ListRow => ({ id: 'x', title: 't', status: 'CONFIRMED', settlement_amount: 1000, paid_total: 400, receivable_amount: 600, ...o })
  it('badge: cancelled, pending, over, fully paid, receivable', () => {
    expect(statusBadge(row({ status: 'CANCELLED' }))).toBe('취소')
    expect(statusBadge(row({ status: 'PENDING' }))).toBe('대기')
    expect(statusBadge(row({ receivable_amount: -10 }))).toBe('초과')
    expect(statusBadge(row({ receivable_amount: 0, paid_total: 1000 }))).toBe('완납')
    expect(statusBadge(row({}))).toBe('미수')
  })
  it('summary counts live settlements (cancelled left out), receivable and fully paid ones', () => {
    const s = summarize([row({}), row({ receivable_amount: 0 }), row({ status: 'CANCELLED' }), row({ receivable_amount: -1 }), row({ status: 'PENDING' })])
    expect(s).toEqual({ total: 4, receivable: 1, paid: 2 })
  })
  it('filters by status', () => {
    const rows = [row({ id: 'a', status: 'PENDING' }), row({ id: 'b' }), row({ id: 'c', status: 'CANCELLED' })]
    expect(filterRows(rows, '').map((r) => r.id)).toEqual(['a', 'b', 'c'])
    expect(filterRows(rows, 'CONFIRMED').map((r) => r.id)).toEqual(['b'])
  })
})
