// @trace FR-SETTLE-01 FR-SETTLE-02 FR-SETTLE-03 FR-SETTLE-05 FR-SETTLE-06
// Response shapes of the settlement and payment API (API spec Core v1.26 section 12; backend WO-306 settlement, WO-307 payment, qa-checked in WO-316) and
// of the approval list and lookups the screens use. Parsed strictly at the boundary: a body of another shape is a load error, never an empty list. Field
// names are the API field names. Numbers arrive as JSON numbers (Decimal -> float on the server); a numeric string is accepted too.

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

function obj(v: unknown, what: string): Obj {
  if (!isObj(v)) throw new Error(`Unexpected ${what}`)
  return v
}
function str(o: Obj, k: string, what: string): string {
  const v = o[k]
  if (typeof v !== 'string') throw new Error(`Unexpected ${what}.${k}`)
  return v
}
const optStr = (v: unknown): string | null => (typeof v === 'string' ? v : null)
function toNum(v: unknown): number {
  return typeof v === 'number' ? v : typeof v === 'string' && v.trim() !== '' ? Number(v) : Number.NaN
}
function num(o: Obj, k: string, what: string): number {
  const n = toNum(o[k])
  if (!Number.isFinite(n)) throw new Error(`Unexpected ${what}.${k}`)
  return n
}
const optNum = (v: unknown): number | null => {
  const n = toNum(v)
  return Number.isFinite(n) ? n : null
}

/** One item of GET /approvals/pending?type=SETTLEMENT_CONFIRM: a CONFIRMED sale waiting for the settlement step (target_id = sales_log_id). */
export interface PendingItem {
  type: string
  target_id: string
  title: string
  crop_cycle_id: string
  /** The sales amount; absent when the caller holds no amount permission. */
  amount: number | null
  requested_at: string | null
  /** The confirmer of the sale (app user id): he may not settle it (BMD-0017). */
  requested_by: string | null
}

export function parsePending(body: unknown): PendingItem[] {
  const o = obj(body, 'approval list')
  if (!Array.isArray(o.items)) throw new Error('Unexpected approval list.items')
  return o.items
    .map((raw) => obj(raw, 'approval item'))
    .filter((i) => i.type === 'SETTLEMENT_CONFIRM')
    .map((i) => ({
      type: 'SETTLEMENT_CONFIRM',
      target_id: str(i, 'target_id', 'approval item'),
      title: str(i, 'title', 'approval item'),
      crop_cycle_id: str(i, 'crop_cycle_id', 'approval item'),
      amount: optNum(i.amount),
      requested_at: optStr(i.requested_at),
      requested_by: optStr(i.requested_by),
    }))
}

/** settlement_log row (POST /sales-logs/{id}/settlement and POST /settlements/{id}/cancel answer). approval_status: PENDING / CONFIRMED / CANCELLED. */
export interface Settlement {
  settlement_log_id: string
  sales_log_id: string
  commission_amount: number
  transport_cost_amount: number
  other_deduction_amount: number
  settlement_amount: number
  approval_status: string
  approved_by: string | null
  updated_at: string | null
  /** From the answer's `calculation` block when present. */
  sales_amount: number | null
}

function parseSettlementRow(o: Obj): Settlement {
  const calc = isObj(o.calculation) ? o.calculation : null
  return {
    settlement_log_id: str(o, 'settlement_log_id', 'settlement'),
    sales_log_id: str(o, 'sales_log_id', 'settlement'),
    commission_amount: num(o, 'commission_amount', 'settlement'),
    transport_cost_amount: num(o, 'transport_cost_amount', 'settlement'),
    other_deduction_amount: num(o, 'other_deduction_amount', 'settlement'),
    settlement_amount: num(o, 'settlement_amount', 'settlement'),
    approval_status: str(o, 'approval_status', 'settlement'),
    approved_by: optStr(o.approved_by),
    updated_at: optStr(o.updated_at),
    sales_amount: calc ? optNum(calc.sales_amount) : null,
  }
}
export const parseSettlement = (body: unknown): Settlement => parseSettlementRow(obj(body, 'settlement'))

/** payment_log row as the API gives it (updated_at is the optimistic lock of a correction). */
export interface PaymentRow {
  payment_log_id: string
  paid_amount: number
  paid_at: string
  payment_method: string
  updated_at: string
  cancelled_at: string | null
}
function parsePaymentRow(v: unknown): PaymentRow {
  const o = obj(v, 'payment')
  return {
    payment_log_id: str(o, 'payment_log_id', 'payment'),
    paid_amount: num(o, 'paid_amount', 'payment'),
    paid_at: str(o, 'paid_at', 'payment'),
    payment_method: optStr(o.payment_method) ?? '',
    updated_at: str(o, 'updated_at', 'payment'),
    cancelled_at: optStr(o.cancelled_at),
  }
}

/** GET /settlements/{id}: the settlement, the live paid total, the receivable (signed: below 0 = overpaid) and the payments. */
export interface SettlementView extends Settlement {
  paid_total: number
  receivable_amount: number
  over_amount: number
  payments: PaymentRow[]
}
export function parseSettlementView(body: unknown): SettlementView {
  const o = obj(body, 'settlement view')
  if (!Array.isArray(o.payments)) throw new Error('Unexpected settlement view.payments')
  return {
    ...parseSettlementRow(o),
    paid_total: num(o, 'paid_total', 'settlement view'),
    receivable_amount: num(o, 'receivable_amount', 'settlement view'),
    over_amount: optNum(o.over_amount) ?? 0,
    payments: o.payments.map(parsePaymentRow),
  }
}

/** POST/PATCH answer of a payment: the row, the live totals and the overpayment warning (PAYMENT_EXCEEDS_SETTLEMENT, ADR-0054). */
export interface PaymentSaved {
  payment: PaymentRow
  paid_total: number
  receivable_amount: number
  /** > 0 when the warning came with the answer. */
  over_amount: number
}
export function parsePaymentSaved(body: unknown): PaymentSaved {
  const o = obj(body, 'payment answer')
  let over = 0
  if (Array.isArray(o.warnings)) {
    for (const w of o.warnings) {
      if (isObj(w) && w.code === 'PAYMENT_EXCEEDS_SETTLEMENT' && isObj(w.detail)) over = optNum(w.detail.over_amount) ?? 0
    }
  }
  return { payment: parsePaymentRow(o), paid_total: num(o, 'paid_total', 'payment answer'), receivable_amount: num(o, 'receivable_amount', 'payment answer'), over_amount: over }
}

export interface CycleOption {
  crop_cycle_id: string
  status: string
}
export function parseCycles(body: unknown): CycleOption[] {
  const o = obj(body, 'crop cycles')
  if (!Array.isArray(o.items)) throw new Error('Unexpected crop cycles.items')
  return o.items.map((raw) => {
    const c = obj(raw, 'crop cycle')
    return { crop_cycle_id: str(c, 'crop_cycle_id', 'crop cycle'), status: optStr(c.status) ?? '' }
  })
}

/**
 * One row of GET /farm-businesses/{id}/settlements (ADR-0179 decision 1, backend WO-314): the settlement with the server-computed paid total, receivable (signed,
 * below 0 = overpaid) and over amount. The screens show these values as they are; nothing is summed on the client.
 */
export interface SettlementListItem {
  settlement_log_id: string
  sales_log_id: string
  crop_cycle_id: string
  approval_status: string
  approved_by: string | null
  commission_amount: number
  transport_cost_amount: number
  other_deduction_amount: number
  settlement_amount: number
  sales_amount: number
  sold_at: string
  buyer_name: string
  updated_at: string | null
  paid_total: number
  receivable_amount: number
  over_amount: number
}
export interface SettlementList {
  items: SettlementListItem[]
  /** Count of the whole filtered list on the server (not only this page). */
  total: number
  limit: number
  offset: number
}
export function parseSettlementList(body: unknown): SettlementList {
  const o = obj(body, 'settlement list')
  if (!Array.isArray(o.items)) throw new Error('Unexpected settlement list.items')
  return {
    items: o.items.map((raw): SettlementListItem => {
      const i = obj(raw, 'settlement list item')
      return {
        settlement_log_id: str(i, 'settlement_log_id', 'settlement list item'),
        sales_log_id: str(i, 'sales_log_id', 'settlement list item'),
        crop_cycle_id: str(i, 'crop_cycle_id', 'settlement list item'),
        approval_status: str(i, 'approval_status', 'settlement list item'),
        approved_by: optStr(i.approved_by),
        commission_amount: num(i, 'commission_amount', 'settlement list item'),
        transport_cost_amount: num(i, 'transport_cost_amount', 'settlement list item'),
        other_deduction_amount: num(i, 'other_deduction_amount', 'settlement list item'),
        settlement_amount: num(i, 'settlement_amount', 'settlement list item'),
        sales_amount: num(i, 'sales_amount', 'settlement list item'),
        sold_at: str(i, 'sold_at', 'settlement list item'),
        buyer_name: optStr(i.buyer_name) ?? '',
        updated_at: optStr(i.updated_at),
        paid_total: num(i, 'paid_total', 'settlement list item'),
        receivable_amount: num(i, 'receivable_amount', 'settlement list item'),
        over_amount: optNum(i.over_amount) ?? 0,
      }
    }),
    total: num(o, 'total', 'settlement list'),
    limit: num(o, 'limit', 'settlement list'),
    offset: num(o, 'offset', 'settlement list'),
  }
}
