// @trace FR-SALE-01 FR-SALE-02 FR-SALE-04 FR-SALE-05 FR-SALE-06 FR-SALE-07
// Pure rules of SCR-SALE-01 (register), SCR-SALE-02 (list, confirm, correct, cancel) and SCR-SALE-03 (channel comparison), kept in .ts so tsc checks
// them: channel and status labels (ADR-0100), form validation with API field names, request bodies, the correction diff, which action is available
// to whom (ADR-0057/0061) and list filtering. The server stays the final judge of every rule; amounts shown here are previews only.
import type { SaleRow } from './types'

export const CHANNELS: Array<[string, string]> = [
  ['DIRECT', '직판'],
  ['AUCTION_MARKET', '공판장'],
  ['WHOLESALE_MARKET', '도매시장'],
  ['ONLINE', '온라인'],
  ['OTHER', '기타'],
]
export const channelLabel = (c: string | null): string => (c === null || c === 'UNSPECIFIED' ? '미지정' : (CHANNELS.find(([v]) => v === c)?.[1] ?? c))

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

/** quantity x unit price, two decimals half-up. A preview: the server computes sales_amount. */
export function amountOf(qty: number, price: number): number | null {
  if (!Number.isFinite(qty) || !Number.isFinite(price)) return null
  return Math.round(qty * price * 100 + 1e-9) / 100
}
/** How much `qty` exceeds the remaining sellable quantity (0 when it fits or the remainder is unknown). */
export function shortageOf(remaining: number | null, qty: number): number {
  if (remaining === null || !Number.isFinite(qty)) return 0
  return Math.max(0, Math.round((qty - remaining) * 10000) / 10000)
}

export type FormErrors<T> = Partial<Record<keyof T, string>>

export interface SaleForm {
  crop_cycle_id: string
  buyer_name: string
  sales_channel: string
  sales_channel_name: string
  sold_at: string
  sold_qty: string
  unit_price_amount: string
  with_order: boolean
  order_qty: string
  order_price_amount: string
  order_date: string
}
export const emptySaleForm = (today: string): SaleForm => ({
  crop_cycle_id: '', buyer_name: '', sales_channel: '', sales_channel_name: '', sold_at: today, sold_qty: '', unit_price_amount: '',
  with_order: false, order_qty: '', order_price_amount: '', order_date: '',
})

export function validateSaleForm(f: SaleForm, today: string, remaining: number | null): FormErrors<SaleForm> {
  const e: FormErrors<SaleForm> = {}
  if (f.crop_cycle_id === '') e.crop_cycle_id = '작형을 선택해 주세요.'
  if (f.buyer_name.trim() === '') e.buyer_name = '구매처를 입력해 주세요.'
  if (!CHANNELS.some(([v]) => v === f.sales_channel)) e.sales_channel = '판매채널을 선택해 주세요.'
  else if (f.sales_channel === 'OTHER' && f.sales_channel_name.trim() === '') e.sales_channel_name = '채널 명칭을 입력해 주세요.'
  if (!isValidDate(f.sold_at)) e.sold_at = '판매일을 입력해 주세요.'
  else if (f.sold_at > today) e.sold_at = '판매일은 오늘 이전 날짜여야 합니다.'
  const q = parseNumber(f.sold_qty)
  if (f.sold_qty.trim() === '') e.sold_qty = '판매수량을 입력해 주세요.'
  else if (!(q > 0)) e.sold_qty = '판매수량은 0보다 큰 숫자로 입력해 주세요.'
  else if (shortageOf(remaining, q) > 0) e.sold_qty = `잔여 판매가능 수량보다 ${formatNumber(shortageOf(remaining, q))} 많습니다.`
  const p = parseNumber(f.unit_price_amount)
  if (f.unit_price_amount.trim() === '') e.unit_price_amount = '단가를 입력해 주세요.'
  else if (!(p > 0)) e.unit_price_amount = '단가는 0보다 큰 숫자로 입력해 주세요.'
  if (f.with_order) {
    if (f.order_qty.trim() === '') e.order_qty = '주문 수량을 입력해 주세요.'
    else if (!(parseNumber(f.order_qty) > 0)) e.order_qty = '주문 수량은 0보다 큰 숫자로 입력해 주세요.'
    if (f.order_price_amount.trim() === '') e.order_price_amount = '주문 단가를 입력해 주세요.'
    else if (!(parseNumber(f.order_price_amount) >= 0)) e.order_price_amount = '주문 단가는 0 이상의 숫자로 입력해 주세요.'
    if (f.order_date.trim() !== '' && !isValidDate(f.order_date)) e.order_date = '주문일을 확인해 주세요.'
  }
  return e
}

export function saleBody(f: SaleForm, orderId: string | null): Record<string, unknown> {
  const b: Record<string, unknown> = {
    crop_cycle_id: f.crop_cycle_id,
    buyer_name: f.buyer_name.trim(),
    sales_channel: f.sales_channel,
    sold_qty: parseNumber(f.sold_qty),
    unit_price_amount: parseNumber(f.unit_price_amount),
    sold_at: f.sold_at,
  }
  if (f.sales_channel === 'OTHER') b.sales_channel_name = f.sales_channel_name.trim()
  if (orderId) b.sales_order_id = orderId
  return b
}
export function orderBody(f: SaleForm): Record<string, unknown> {
  const b: Record<string, unknown> = {
    crop_cycle_id: f.crop_cycle_id,
    buyer_name: f.buyer_name.trim(),
    ordered_qty: parseNumber(f.order_qty),
    order_price_amount: parseNumber(f.order_price_amount),
  }
  if (f.order_date.trim() !== '') b.order_date = f.order_date
  return b
}

// ---- correction (PATCH of a PENDING sale) -----------------------------------------------------------------------------
export interface EditForm {
  sold_qty: string
  unit_price_amount: string
  buyer_name: string
  sales_channel: string
  sales_channel_name: string
  sold_at: string
  reason: string
}
export const editFormOf = (r: SaleRow): EditForm => ({
  sold_qty: String(r.sold_qty), unit_price_amount: String(r.unit_price_amount), buyer_name: r.buyer_name ?? '', sales_channel: r.sales_channel ?? '',
  sales_channel_name: '', sold_at: r.sold_at, reason: '',
})

/** Only the fields that differ from the stored sale (PATCH is a partial update). */
function changed(r: SaleRow, f: EditForm): Record<string, unknown> {
  const c: Record<string, unknown> = {}
  const q = parseNumber(f.sold_qty)
  if (q !== r.sold_qty) c.sold_qty = q
  const p = parseNumber(f.unit_price_amount)
  if (p !== r.unit_price_amount) c.unit_price_amount = p
  if (f.buyer_name.trim() !== (r.buyer_name ?? '')) c.buyer_name = f.buyer_name.trim()
  if (f.sales_channel !== (r.sales_channel ?? '')) {
    c.sales_channel = f.sales_channel
    if (f.sales_channel === 'OTHER') c.sales_channel_name = f.sales_channel_name.trim()
  }
  if (f.sold_at !== r.sold_at) c.sold_at = f.sold_at
  return c
}

export type EditErrors = FormErrors<EditForm> & { nothing?: string }
export function validateEdit(f: EditForm, today: string, r: SaleRow, remaining: number | null): EditErrors {
  const e: EditErrors = {}
  const q = parseNumber(f.sold_qty)
  if (!(q > 0)) e.sold_qty = '판매수량은 0보다 큰 숫자로 입력해 주세요.'
  else if (remaining !== null && shortageOf(remaining + r.sold_qty, q) > 0) e.sold_qty = `잔여 판매가능 수량보다 ${formatNumber(shortageOf(remaining + r.sold_qty, q))} 많습니다.`
  if (!(parseNumber(f.unit_price_amount) > 0)) e.unit_price_amount = '단가는 0보다 큰 숫자로 입력해 주세요.'
  if (f.buyer_name.trim() === '') e.buyer_name = '구매처를 입력해 주세요.'
  if (!CHANNELS.some(([v]) => v === f.sales_channel)) e.sales_channel = '판매채널을 선택해 주세요.'
  else if (f.sales_channel === 'OTHER' && f.sales_channel !== (r.sales_channel ?? '') && f.sales_channel_name.trim() === '') e.sales_channel_name = '채널 명칭을 입력해 주세요.'
  if (!isValidDate(f.sold_at)) e.sold_at = '판매일을 입력해 주세요.'
  else if (f.sold_at > today) e.sold_at = '판매일은 오늘 이전 날짜여야 합니다.'
  if (f.reason.trim() === '') e.reason = '수정 사유를 입력해 주세요.'
  if (Object.keys(e).length === 0 || (Object.keys(e).length === 1 && e.reason)) {
    if (Object.keys(changed(r, f)).length === 0) e.nothing = '수정할 값을 바꿔 주세요.'
  }
  return e
}
export function patchBody(r: SaleRow, f: EditForm): Record<string, unknown> {
  return { ...changed(r, f), reason: f.reason.trim(), expected_updated_at: r.updated_at }
}

// ---- who may do what (ADR-0057/0061) -------------------------------------------------------------------------------------
export interface SalePerms {
  create: boolean
  confirm: boolean
  cancel: boolean
}
export interface ActionState {
  show: boolean
  enabled: boolean
  reason: string
}
export const PREP_REASON = '준비 계정에서는 판매를 처리할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.'
export const PREP_REGISTER_REASON = '준비 계정에서는 판매를 등록할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.'
const EDIT_CONFIRMED = '확정된 판매는 수정할 수 없습니다. 수정이 필요하면 판매 취소 후 다시 등록하세요.'
const EDIT_CANCELLED = '취소된 판매는 수정할 수 없습니다(읽기 전용).'
const CANCEL_OWNER_ONLY = '확정된 판매의 취소는 농장 대표만 할 수 있습니다.'

export interface SaleActions {
  confirm: ActionState
  edit: ActionState
  cancel: ActionState
  /** Shown instead of the cancel button of a CONFIRMED sale to roles without SALES_CANCEL. */
  cancelNote: string
  allocations: ActionState
}

/** Roles without the permission do not see the action; an action that exists but cannot run now stays, disabled, with its reason. */
export function saleActions(row: SaleRow, p: SalePerms, ctx: { prep: boolean }): SaleActions {
  const s = row.approval_status
  const money = (show: boolean, ok: boolean, why: string): ActionState =>
    ctx.prep && show ? { show, enabled: false, reason: PREP_REASON } : { show, enabled: show && ok, reason: show && !ok ? why : '' }
  const confirm = money(s === 'PENDING' && p.confirm, true, '')
  const edit = s === 'PENDING' ? money(p.create, true, '') : money(p.create, false, s === 'CONFIRMED' ? EDIT_CONFIRMED : EDIT_CANCELLED)
  const cancel = s === 'PENDING' ? money(p.create, true, '') : s === 'CONFIRMED' ? money(p.cancel, true, '') : money(false, false, '')
  return {
    confirm,
    edit,
    cancel,
    cancelNote: s === 'CONFIRMED' && !p.cancel && (p.create || p.confirm) ? CANCEL_OWNER_ONLY : '',
    allocations: { show: true, enabled: false, reason: '확장 단계에서 활성화' },
  }
}

export interface ListFilter {
  status: string
  from: string
  to: string
  channel: string
}
export function filterSales(rows: SaleRow[], f: ListFilter): SaleRow[] {
  return rows.filter((r) => {
    if (f.status && r.approval_status !== f.status) return false
    if (f.from && r.sold_at < f.from) return false
    if (f.to && r.sold_at > f.to) return false
    if (f.channel && (r.sales_channel ?? 'UNSPECIFIED') !== f.channel) return false
    return true
  })
}
