// @trace FR-SETTLE-01 FR-SETTLE-02 FR-SETTLE-03 FR-SETTLE-04 FR-SETTLE-05 FR-SETTLE-06
// Pure rules of SCR-SETTLE-01 (정산 확정·취소) and SCR-SETTLE-02 (입금 기록·정정·취소, 미수금), kept in .ts so tsc checks them: labels, form validation with API
// field names, request bodies, the correction diff, which action is available to whom (ADR-0057/0061, BMD-0017), the receivable badge and the list summary.
// The server stays the final judge of every rule; amounts computed here are previews only (the settlement amount and every total shown after a save come
// from the server's answer).
import type { PaymentRow, SettlementListItem } from './types'

const STATUS: Record<string, string> = { PENDING: '대기', CONFIRMED: '확정', CANCELLED: '취소' }
export const statusLabel = (s: string): string => STATUS[s] ?? s

const MS_HOUR = 3_600_000
export function todayKst(now: Date = new Date()): string {
  return new Date(now.getTime() + 9 * MS_HOUR).toISOString().slice(0, 10)
}
export function isValidDate(text: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return false
  const d = new Date(`${text}T00:00:00Z`)
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === text
}
const NUM_RE = /^-?\d+(\.\d+)?$/
/** Plain decimal text (thousands commas allowed); anything else is NaN. */
export function parseNumber(text: string): number {
  const t = text.trim().replace(/,/g, '')
  return NUM_RE.test(t) ? Number(t) : Number.NaN
}
export function formatNumber(n: number | null | undefined): string {
  if (n === null || n === undefined) return '-'
  return n.toLocaleString('ko-KR', { maximumFractionDigits: 4 })
}
const cents = (n: number): number => Math.round(n * 100 + (n < 0 ? -1e-9 : 1e-9))

export type FormErrors<T> = Partial<Record<keyof T, string>>

// ---- SCR-SETTLE-01 confirm form ---------------------------------------------------------------------------------------------------------------
export interface ConfirmForm {
  commission_amount: string
  transport_cost_amount: string
  other_deduction_amount: string
}
export const emptyConfirmForm = (): ConfirmForm => ({ commission_amount: '', transport_cost_amount: '', other_deduction_amount: '' })

export type ConfirmErrors = FormErrors<ConfirmForm> & { total?: string }
export const TOTAL_OVER = '공제 합계가 판매금액을 넘을 수 없습니다.'

/** 수수료·운송비 필수, 기타공제액 선택, 모두 0 이상 숫자, 합계는 판매금액 이하(금액을 알 때). */
export function validateConfirm(f: ConfirmForm, salesAmount: number | null): ConfirmErrors {
  const e: ConfirmErrors = {}
  const field = (key: keyof ConfirmForm, blank: string, subject: string) => {
    const text = f[key].trim()
    if (text === '') {
      if (blank !== '') e[key] = blank
    } else if (!(parseNumber(text) >= 0)) e[key] = `${subject} 0 이상의 숫자로 입력해 주세요.`
  }
  field('commission_amount', '수수료를 입력해 주세요.', '수수료는')
  field('transport_cost_amount', '운송비를 입력해 주세요.', '운송비는')
  field('other_deduction_amount', '', '기타공제액은')
  if (Object.keys(e).length === 0 && salesAmount !== null && deductionCents(f) > cents(salesAmount)) e.total = TOTAL_OVER
  return e
}
function deductionCents(f: ConfirmForm): number {
  return cents(parseNumber(f.commission_amount)) + cents(parseNumber(f.transport_cost_amount)) + (f.other_deduction_amount.trim() === '' ? 0 : cents(parseNumber(f.other_deduction_amount)))
}

/** 판매금액 − 세 공제, 소수 둘째 자리 반올림. 미리보기일 뿐이며 정산금액은 서버가 계산한다. 입력이 올바르지 않거나 공제가 더 크면 null. */
export function previewSettlement(salesAmount: number | null, f: ConfirmForm): number | null {
  if (salesAmount === null || !Number.isFinite(salesAmount)) return null
  const c = parseNumber(f.commission_amount)
  const t = parseNumber(f.transport_cost_amount)
  const o = f.other_deduction_amount.trim() === '' ? 0 : parseNumber(f.other_deduction_amount)
  if (!(c >= 0) || !(t >= 0) || !(o >= 0)) return null
  const left = cents(salesAmount) - cents(c) - cents(t) - cents(o)
  return left < 0 ? null : left / 100
}

/** The request body: the three deductions only. settlement_amount is the server's calculation and is never sent (API spec 0.x). */
export function confirmBody(f: ConfirmForm): Record<string, number> {
  return {
    commission_amount: parseNumber(f.commission_amount),
    transport_cost_amount: parseNumber(f.transport_cost_amount),
    other_deduction_amount: f.other_deduction_amount.trim() === '' ? 0 : parseNumber(f.other_deduction_amount),
  }
}

// ---- who may do what (ADR-0057/0061, BMD-0017) ----------------------------------------------------------------------------------------------
export interface SettlePerms {
  confirm: boolean
  cancel: boolean
  create: boolean
}
export interface ActionState {
  show: boolean
  enabled: boolean
  reason: string
  /** Shown instead of a button the role does not have (an explanation, not an action). */
  note: string
}
const hidden: ActionState = { show: false, enabled: false, reason: '', note: '' }
const ok: ActionState = { show: true, enabled: true, reason: '', note: '' }
const off = (reason: string): ActionState => ({ show: true, enabled: false, reason, note: '' })

export const PREP_SETTLE = '준비 계정에서는 정산을 처리할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.'
export const PREP_PAY = '준비 계정에서는 입금을 기록할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.'
export const PREP_PAY_EDIT = '준비 계정에서는 입금을 처리할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.'
/** The server blocks the settlement list of a preparation account (FR-AUTH-06, 403): the page tells why instead of a generic load error. */
export const PREP_LIST = '준비 계정에서는 정산 목록을 볼 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.'
export const SELF_SETTLE = '판매를 확정한 본인은 정산을 확정할 수 없습니다(판매 확정자와 정산 확정자는 달라야 합니다, BMD-0017).'
export const CANCEL_OWNER_ONLY = '확정된 정산의 취소는 농장 대표만 할 수 있습니다.'
export const CANCEL_HAS_PAYMENT = '입금이 있어 정산을 취소할 수 없습니다. 입금 취소 후 가능합니다.'

/** 정산 확정(상세 패널 Primary): 권한 없으면 숨김, 판매 확정자 본인·준비 계정은 비활성+사유. 최종 판정은 서버. */
export function confirmAction(item: { requested_by: string | null }, p: SettlePerms, ctx: { prep: boolean; me: string | null }): ActionState {
  if (!p.confirm) return hidden
  if (ctx.prep) return off(PREP_SETTLE)
  if (ctx.me !== null && item.requested_by !== null && item.requested_by === ctx.me) return off(SELF_SETTLE)
  return ok
}

/** 정산 취소: 대기 정산은 정산 확정 권한, 확정 정산은 대표자만(그 외 역할은 안내 문구), 입금이 있으면 비활성, 취소 건은 읽기 전용. */
export function cancelAction(st: { approval_status: string; live_payments: number }, p: SettlePerms, ctx: { prep: boolean }): ActionState {
  if (st.approval_status === 'CANCELLED') return hidden
  if (st.approval_status === 'CONFIRMED' && !p.cancel) return p.confirm || p.create ? { ...hidden, note: CANCEL_OWNER_ONLY } : hidden
  if (st.approval_status === 'PENDING' && !p.confirm) return hidden
  if (ctx.prep) return off(PREP_SETTLE)
  if (st.live_payments > 0) return off(CANCEL_HAS_PAYMENT)
  return ok
}

/** 입금 기록(Primary): 입금 기록 권한, 확정된 정산, 미수금 > 0. 초과 입금은 저장은 허용되지만 이미 완납이면 더 기록하지 않는다. */
export function recordAction(st: { approval_status: string; receivable_amount: number }, p: SettlePerms | { create: boolean }, ctx: { prep: boolean }): ActionState {
  if (!p.create) return hidden
  if (ctx.prep) return off(PREP_PAY)
  if (st.approval_status === 'CANCELLED') return off('취소된 정산은 읽기 전용입니다.')
  if (st.approval_status !== 'CONFIRMED') return off('확정된 정산에만 입금을 기록할 수 있습니다.')
  if (!(st.receivable_amount > 0)) return off('완납된 정산입니다. 미수금이 없어 입금을 더 기록할 수 없습니다.')
  return ok
}

/** 입금 행 더보기(입금 수정·입금 취소): 입금 기록 권한, 취소되지 않은 입금, 취소되지 않은 정산. */
export function paymentActions(p: { cancelled_at: string | null }, settlementStatus: string, perms: { create: boolean }, ctx: { prep: boolean }): ActionState {
  if (!perms.create || p.cancelled_at !== null || settlementStatus === 'CANCELLED') return hidden
  if (ctx.prep) return off(PREP_PAY_EDIT)
  return ok
}

// ---- SCR-SETTLE-02 payment forms ------------------------------------------------------------------------------------------------------------
export interface PayForm {
  paid_amount: string
  paid_at: string
  payment_method: string
}
export const emptyPayForm = (today: string): PayForm => ({ paid_amount: '', paid_at: today, payment_method: '' })

export function validatePay(f: PayForm, today: string): FormErrors<PayForm> {
  const e: FormErrors<PayForm> = {}
  if (f.paid_amount.trim() === '') e.paid_amount = '입금액을 입력해 주세요.'
  else if (!(parseNumber(f.paid_amount) > 0)) e.paid_amount = '입금액은 0보다 큰 숫자로 입력해 주세요.'
  if (!isValidDate(f.paid_at)) e.paid_at = '입금일을 입력해 주세요.'
  else if (f.paid_at > today) e.paid_at = '입금일은 오늘 이전 날짜여야 합니다.'
  if (f.payment_method.trim() === '') e.payment_method = '결제수단을 입력해 주세요.'
  return e
}
export function payBody(f: PayForm): Record<string, unknown> {
  return { paid_amount: parseNumber(f.paid_amount), paid_at: f.paid_at, payment_method: f.payment_method.trim() }
}
/** How much an entered amount is above the receivable (0 when it fits or something is unknown). Saving stays allowed (ADR-0054). */
export function overBy(receivable: number, amountText: string): number {
  const n = parseNumber(amountText)
  if (!(n > 0) || !Number.isFinite(receivable)) return 0
  return Math.max(0, (cents(n) - cents(receivable)) / 100)
}

export interface EditPayForm extends PayForm {
  reason: string
}
export const editPayForm = (p: Pick<PaymentRow, 'paid_amount' | 'paid_at' | 'payment_method'>): EditPayForm => ({
  paid_amount: formatNumber(p.paid_amount), paid_at: p.paid_at, payment_method: p.payment_method, reason: '',
})
type PayLike = Pick<PaymentRow, 'paid_amount' | 'paid_at' | 'payment_method'>
function changedPay(p: PayLike, f: EditPayForm): Record<string, unknown> {
  const c: Record<string, unknown> = {}
  const a = parseNumber(f.paid_amount)
  if (a !== p.paid_amount) c.paid_amount = a
  if (f.paid_at !== p.paid_at) c.paid_at = f.paid_at
  if (f.payment_method.trim() !== p.payment_method) c.payment_method = f.payment_method.trim()
  return c
}
export type EditPayErrors = FormErrors<EditPayForm> & { nothing?: string }
export function validateEditPay(f: EditPayForm, today: string, p: PayLike): EditPayErrors {
  const e: EditPayErrors = { ...validatePay(f, today) }
  if (f.reason.trim() === '') e.reason = '수정 사유를 입력해 주세요.'
  const keys = Object.keys(e)
  if (keys.length === 0 || (keys.length === 1 && e.reason)) {
    if (Object.keys(changedPay(p, f)).length === 0) e.nothing = '수정할 값을 바꿔 주세요.'
  }
  return e
}
/** PATCH body: only the changed fields, the mandatory reason and the lock value (the payment's updated_at as read). */
export function patchPayBody(p: PayLike & { updated_at: string }, f: EditPayForm): Record<string, unknown> {
  return { ...changedPay(p, f), reason: f.reason.trim(), expected_updated_at: p.updated_at }
}

// ---- list rows (SCR-SETTLE-01 / 02) ---------------------------------------------------------------------------------------------------------
export interface ListRow {
  id: string
  title: string
  status: string
  settlement_amount: number
  paid_total: number
  receivable_amount: number
}
/** 취소 / 대기 / 초과(미수금 < 0) / 완납(미수금 0) / 미수. Text, never colour alone. */
export function statusBadge(r: ListRow): string {
  if (r.status === 'CANCELLED') return '취소'
  if (r.status === 'PENDING') return '대기'
  if (r.receivable_amount < 0) return '초과'
  if (r.receivable_amount === 0) return '완납'
  return '미수'
}
export interface Summary {
  total: number
  receivable: number
  paid: number
}
/** Counts only (no money sums on the client): live settlements, those with a receivable, those fully paid (or over). */
export function summarize(rows: ListRow[]): Summary {
  const live = rows.filter((r) => r.status !== 'CANCELLED')
  const confirmed = live.filter((r) => r.status === 'CONFIRMED')
  return { total: live.length, receivable: confirmed.filter((r) => r.receivable_amount > 0).length, paid: confirmed.filter((r) => r.receivable_amount <= 0).length }
}
export const filterRows = <T extends { status: string }>(rows: T[], status: string): T[] => (status === '' ? rows : rows.filter((r) => r.status === status))

/** Title of a server list row: the buyer and the sold date (the id prefix when the buyer is unknown). */
export const listItemTitle = (i: Pick<SettlementListItem, 'settlement_log_id' | 'buyer_name' | 'sold_at'>): string =>
  `${i.buyer_name !== '' ? i.buyer_name : `정산 ${i.settlement_log_id.slice(0, 8)}`} (${i.sold_at})`
/** The receivable row of a server list item: every number is the server's. */
export const toListRow = (i: SettlementListItem): ListRow => ({
  id: i.settlement_log_id, title: listItemTitle(i), status: i.approval_status, settlement_amount: i.settlement_amount, paid_total: i.paid_total, receivable_amount: i.receivable_amount,
})
