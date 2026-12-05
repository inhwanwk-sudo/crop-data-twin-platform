// @trace FR-MATERIAL-01 FR-MATERIAL-02 FR-MATERIAL-03 FR-MATERIAL-04 FR-MATERIAL-05 FR-MATERIAL-07 FR-MATERIAL-08
// Pure rules of SCR-MATERIAL-01 and the mobile material rows of SCR-WORK-M-01 (kept in .ts so tsc checks them): the four fixed
// classes (ADR-0077), item-name suggestion by the normalised key, form validation with API field names, request bodies,
// which action is available (ADR-0057/0061) and number/date helpers. The server stays the final judge of every rule.
import type { StockItem, UsageRow } from './types'

export const MATERIAL_TYPES: Array<[string, string]> = [
  ['SEED', '종자'],
  ['FERTILIZER', '비료'],
  ['PESTICIDE', '농약'],
  ['OTHER', '기타'],
]
export const typeLabel = (t: string | null): string => MATERIAL_TYPES.find(([v]) => v === t)?.[1] ?? (t ?? '미분류')

export const TXN_LABEL: Record<string, string> = {
  PURCHASE: '구매',
  INBOUND: '입고',
  USAGE_DEDUCTION: '사용 차감',
  ADJUSTMENT: '조정',
  DISPOSAL: '폐기',
}
export const txnLabel = (t: string): string => TXN_LABEL[t] ?? t

/** Safety-stock states of GET /materials/stock (ADR-0066). The UNIT_CHECK case is shown, never judged. */
export const SAFETY_LABEL: Record<string, string> = {
  OK: '정상',
  LOW: '부족',
  UNIT_CHECK: '단위 확인',
  NO_BASELINE: '기준 없음',
}
export const safetyLabel = (s: string): string => SAFETY_LABEL[s] ?? s

export const PRICE_SOURCE_LABEL: Record<string, string> = { ACTUAL: '실거래 단가', STANDARD: '표준 단가', UNKNOWN: '단가 없음' }
export const priceTypeLabel = (t: string): string => (t === 'STANDARD' ? '표준 단가' : '실거래 단가')

const MS_HOUR = 3_600_000
/** The Asia/Seoul calendar day of a moment. */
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
export const quantityText = (n: number, unit: string | null): string => `${formatNumber(n)}${unit ? ` ${unit}` : ''}`

/** The item key the server builds (ADR-0077: half-width, lower case, no spaces). Used only to suggest an existing spelling. */
export function materialNameKey(name: string): string {
  return name.normalize('NFKC').toLowerCase().replace(/\s+/g, '')
}

/** An existing item (same class) whose normalised key equals the typed name but whose spelling differs: shown as a hint, never a block. */
export function similarSpelling(items: StockItem[], materialType: string, name: string): string | null {
  const key = materialNameKey(name)
  if (key === '') return null
  const hit = items.find((i) => i.material_name_key === key && (materialType === '' || i.material_type === materialType) && i.material_name !== name.trim())
  return hit ? hit.material_name : null
}

// ---- forms ------------------------------------------------------------------------------------------------------------

export type FormErrors<T> = Partial<Record<keyof T, string>>

export interface InboundForm {
  txn_type: string
  material_type: string
  material_name: string
  txn_qty: string
  unit: string
  unit_price_amount: string
  txn_date: string
  crop_cycle_id: string
}
export const emptyInbound = (today: string, preset: Partial<InboundForm> = {}): InboundForm => ({
  txn_type: 'PURCHASE', material_type: '', material_name: '', txn_qty: '', unit: '', unit_price_amount: '', txn_date: today, crop_cycle_id: '', ...preset,
})

export function validateInbound(f: InboundForm, today: string): FormErrors<InboundForm> {
  const e: FormErrors<InboundForm> = {}
  if (!MATERIAL_TYPES.some(([v]) => v === f.material_type)) e.material_type = '대분류를 선택해 주세요.'
  if (f.material_name.trim() === '') e.material_name = '자재명을 입력해 주세요.'
  const q = parseNumber(f.txn_qty)
  if (f.txn_qty.trim() === '') e.txn_qty = '수량을 입력해 주세요.'
  else if (!(q > 0)) e.txn_qty = '수량은 0보다 큰 숫자로 입력해 주세요.'
  if (f.unit.trim() === '') e.unit = '단위를 입력해 주세요.'
  if (f.unit_price_amount.trim() !== '' && !(parseNumber(f.unit_price_amount) >= 0)) e.unit_price_amount = '단가는 0 이상의 숫자로 입력해 주세요.'
  if (!isValidDate(f.txn_date)) e.txn_date = '거래일을 입력해 주세요.'
  else if (f.txn_date > today) e.txn_date = '거래일은 오늘 이전 날짜여야 합니다.'
  return e
}

/** farm_business_id goes in the body (POST /materials/stock). `unit_price_amount` is sent only when the user may enter prices. */
export function inboundBody(farm: string, f: InboundForm, withPrice: boolean): Record<string, unknown> {
  const body: Record<string, unknown> = {
    farm_business_id: farm,
    material_type: f.material_type,
    material_name: f.material_name.trim(),
    txn_type: f.txn_type,
    txn_qty: parseNumber(f.txn_qty),
    unit: f.unit.trim(),
    txn_date: f.txn_date,
  }
  if (withPrice && f.unit_price_amount.trim() !== '') body.unit_price_amount = parseNumber(f.unit_price_amount)
  if (f.txn_type === 'PURCHASE' && f.crop_cycle_id) body.crop_cycle_id = f.crop_cycle_id
  return body
}

export interface AdjustForm {
  txn_qty: string
  txn_date: string
  reason: string
}
export const emptyAdjust = (today: string): AdjustForm => ({ txn_qty: '', txn_date: today, reason: '' })
export function validateAdjust(f: AdjustForm, today: string): FormErrors<AdjustForm> {
  const e: FormErrors<AdjustForm> = {}
  const q = parseNumber(f.txn_qty)
  if (f.txn_qty.trim() === '') e.txn_qty = '증감 수량을 입력해 주세요.'
  else if (Number.isNaN(q) || q === 0) e.txn_qty = '0이 아닌 숫자로 입력해 주세요(감소는 -5처럼 마이너스).'
  if (!isValidDate(f.txn_date)) e.txn_date = '거래일을 입력해 주세요.'
  else if (f.txn_date > today) e.txn_date = '거래일은 오늘 이전 날짜여야 합니다.'
  if (f.reason.trim() === '') e.reason = '조정 사유를 입력해 주세요.'
  return e
}
export function adjustBody(farm: string, item: Pick<StockItem, 'material_type' | 'material_name' | 'unit'>, f: AdjustForm): Record<string, unknown> {
  return {
    farm_business_id: farm,
    material_type: item.material_type ?? 'OTHER',
    material_name: item.material_name,
    txn_type: 'ADJUSTMENT',
    txn_qty: parseNumber(f.txn_qty),
    unit: item.unit ?? '',
    txn_date: f.txn_date,
    reason: f.reason.trim(),
  }
}

export interface SafetyForm {
  material_type: string
  material_name: string
  unit: string
  min_qty: string
  effective_start_date: string
  reason: string
}
export const emptySafety = (today: string, preset: Partial<SafetyForm> = {}): SafetyForm => ({
  material_type: '', material_name: '', unit: '', min_qty: '', effective_start_date: today, reason: '', ...preset,
})
/** `change` = replace the open row (PATCH: min_qty + reason). Otherwise a new baseline (POST). */
export function validateSafety(f: SafetyForm, change: boolean): FormErrors<SafetyForm> {
  const e: FormErrors<SafetyForm> = {}
  if (!change) {
    if (!MATERIAL_TYPES.some(([v]) => v === f.material_type)) e.material_type = '대분류를 선택해 주세요.'
    if (f.material_name.trim() === '') e.material_name = '자재명을 입력해 주세요.'
    if (f.unit.trim() === '') e.unit = '단위를 입력해 주세요.'
    if (!isValidDate(f.effective_start_date)) e.effective_start_date = '적용 시작일을 입력해 주세요.'
  }
  const q = parseNumber(f.min_qty)
  if (f.min_qty.trim() === '') e.min_qty = '기준 수량을 입력해 주세요.'
  else if (!(q >= 0)) e.min_qty = '기준 수량은 0 이상의 숫자로 입력해 주세요.'
  if (change && f.reason.trim() === '') e.reason = '변경 사유를 입력해 주세요.'
  return e
}
export function safetyCreateBody(farm: string, f: SafetyForm): Record<string, unknown> {
  return {
    farm_business_id: farm,
    material_type: f.material_type,
    material_name: f.material_name.trim(),
    unit: f.unit.trim(),
    min_qty: parseNumber(f.min_qty),
    effective_start_date: f.effective_start_date,
  }
}
export const safetyChangeBody = (f: SafetyForm): Record<string, unknown> => ({ min_qty: parseNumber(f.min_qty), reason: f.reason.trim() })

export interface UsageForm {
  material_type: string
  material_name: string
  quantity: string
  unit: string
  unit_price_type: string
  unit_price_amount: string
  npk_ratio: string
  application_method: string
  application_amount_per_area: string
  target_pest: string
  active_ingredient: string
  phi_days: string
  dilution_ratio: string
}
export const emptyUsage = (): UsageForm => ({
  material_type: '', material_name: '', quantity: '', unit: '', unit_price_type: 'ACTUAL', unit_price_amount: '',
  npk_ratio: '', application_method: '', application_amount_per_area: '', target_pest: '', active_ingredient: '', phi_days: '', dilution_ratio: '',
})
export function validateUsage(f: UsageForm, withPrice: boolean): FormErrors<UsageForm> {
  const e: FormErrors<UsageForm> = {}
  if (!MATERIAL_TYPES.some(([v]) => v === f.material_type)) e.material_type = '대분류를 선택해 주세요.'
  if (f.material_name.trim() === '') e.material_name = '자재명을 입력해 주세요.'
  const q = parseNumber(f.quantity)
  if (f.quantity.trim() === '') e.quantity = '사용량을 입력해 주세요.'
  else if (!(q > 0)) e.quantity = '사용량은 0보다 큰 숫자로 입력해 주세요.'
  if (f.unit.trim() === '') e.unit = '단위를 입력해 주세요.'
  if (withPrice && f.unit_price_amount.trim() !== '' && !(parseNumber(f.unit_price_amount) >= 0)) e.unit_price_amount = '단가는 0 이상의 숫자로 입력해 주세요.'
  if (f.material_type === 'FERTILIZER' && f.application_amount_per_area.trim() !== '' && !(parseNumber(f.application_amount_per_area) >= 0)) e.application_amount_per_area = '면적당 시용량은 0 이상의 숫자로 입력해 주세요.'
  if (f.material_type === 'PESTICIDE' && f.phi_days.trim() !== '') {
    const d = parseNumber(f.phi_days)
    if (!Number.isInteger(d) || d < 0 || d > 365) e.phi_days = '안전사용기준 일수는 0~365 사이 정수로 입력해 주세요.'
  }
  return e
}

/**
 * Body of POST /work-logs/{id}/materials. FIELD_WORKER (`withPrice` false) never sends a price or amount: the server answers 403
 * for it (ADR-0176 section 2) and prices from the standard rates; `unit_price_type` is a required, non-money field and stays ACTUAL.
 * Only the detail block of the chosen class is sent, only filled fields.
 */
export function usageBody(f: UsageForm, withPrice: boolean): Record<string, unknown> {
  const body: Record<string, unknown> = {
    material_type: f.material_type,
    material_name: f.material_name.trim(),
    quantity: parseNumber(f.quantity),
    unit: f.unit.trim(),
    unit_price_type: withPrice ? f.unit_price_type : 'ACTUAL',
  }
  if (withPrice && f.unit_price_amount.trim() !== '') body.unit_price_amount = parseNumber(f.unit_price_amount)
  if (f.material_type === 'FERTILIZER') {
    const d: Record<string, unknown> = {}
    if (f.npk_ratio.trim()) d.npk_ratio = f.npk_ratio.trim()
    if (f.application_method.trim()) d.application_method = f.application_method.trim()
    if (f.application_amount_per_area.trim()) d.application_amount_per_area = parseNumber(f.application_amount_per_area)
    if (Object.keys(d).length > 0) body.fertilizer_detail = d
  }
  if (f.material_type === 'PESTICIDE') {
    const d: Record<string, unknown> = {}
    if (f.target_pest.trim()) d.target_pest = f.target_pest.trim()
    if (f.active_ingredient.trim()) d.active_ingredient = f.active_ingredient.trim()
    if (f.phi_days.trim()) d.phi_days = parseNumber(f.phi_days)
    if (f.dilution_ratio.trim()) d.dilution_ratio = f.dilution_ratio.trim()
    if (Object.keys(d).length > 0) body.pesticide_detail = d
  }
  return body
}

export interface CorrectForm {
  quantity: string
  unit: string
  unit_price_type: string
  unit_price_amount: string
  reason: string
}
export const correctFormOf = (u: UsageRow): CorrectForm => ({
  quantity: String(u.quantity),
  unit: u.unit,
  unit_price_type: u.unit_price_type,
  unit_price_amount: u.unit_price_amount === null || u.unit_price_amount === undefined ? '' : String(u.unit_price_amount),
  reason: '',
})
export function validateCorrect(f: CorrectForm, withPrice: boolean): FormErrors<CorrectForm> {
  const e: FormErrors<CorrectForm> = {}
  const q = parseNumber(f.quantity)
  if (f.quantity.trim() === '') e.quantity = '수량을 입력해 주세요.'
  else if (!(q >= 0)) e.quantity = '수량은 0 이상의 숫자로 입력해 주세요(0은 취소 정정).'
  if (f.unit.trim() === '') e.unit = '단위를 입력해 주세요.'
  if (withPrice && f.unit_price_amount.trim() !== '' && !(parseNumber(f.unit_price_amount) >= 0)) e.unit_price_amount = '단가는 0 이상의 숫자로 입력해 주세요.'
  if (f.reason.trim() === '') e.reason = '정정 사유를 입력해 주세요.'
  return e
}
/** PATCH body: only what changed (omitted = unchanged) plus the mandatory reason. */
export function correctBody(before: UsageRow, f: CorrectForm, withPrice: boolean): Record<string, unknown> {
  const body: Record<string, unknown> = { reason: f.reason.trim() }
  const q = parseNumber(f.quantity)
  if (q !== before.quantity) body.quantity = q
  if (f.unit.trim() !== before.unit) body.unit = f.unit.trim()
  if (withPrice) {
    if (f.unit_price_type !== before.unit_price_type) body.unit_price_type = f.unit_price_type
    const prev = before.unit_price_amount === null || before.unit_price_amount === undefined ? '' : String(before.unit_price_amount)
    if (f.unit_price_amount.trim() !== prev) body.unit_price_amount = f.unit_price_amount.trim() === '' ? null : parseNumber(f.unit_price_amount)
  }
  return body
}
/** True when the form changes nothing besides the reason (the server would answer 400 "nothing to change"). */
export const correctIsEmpty = (body: Record<string, unknown>): boolean => Object.keys(body).filter((k) => k !== 'reason').length === 0

// ---- actions (ADR-0057/0061: no permission = hidden; not possible now = visible, disabled, with the reason) ------------------

export interface ActionState {
  visible: boolean
  enabled: boolean
  reason: string
}
export const CYCLE_CLOSED_REASON = '시즌 마감된 작형이라 수정할 수 없습니다. 재오픈 요청 후 다시 시도해 주세요.'
export const PERIOD_CLOSED_REASON = '마감된 기간의 투입이라 수정할 수 없습니다. 재오픈 요청 후 다시 시도해 주세요.'
export const ALREADY_CANCELLED_REASON = '이미 취소된 투입입니다(수량 0). 다시 고칠 수 없으니 새 투입을 추가해 주세요.'

export function usageActions(row: UsageRow, ctx: { canCorrect: boolean; cycleClosed: boolean; periodClosed: boolean }): { correct: ActionState; cancel: ActionState } {
  const base = (): ActionState => {
    if (!ctx.canCorrect) return { visible: false, enabled: false, reason: '' }
    if (row.is_cancelled) return { visible: true, enabled: false, reason: ALREADY_CANCELLED_REASON }
    if (ctx.cycleClosed) return { visible: true, enabled: false, reason: CYCLE_CLOSED_REASON }
    if (ctx.periodClosed) return { visible: true, enabled: false, reason: PERIOD_CLOSED_REASON }
    return { visible: true, enabled: true, reason: '' }
  }
  return { correct: base(), cancel: base() }
}

export const ZERO_CORRECTION_NOTE = '수량을 0으로 정정하면 이 투입은 취소 처리됩니다. 삭제가 아니며 사유와 함께 기록되고, 자재비와 재고 차감이 함께 되돌려집니다.'
