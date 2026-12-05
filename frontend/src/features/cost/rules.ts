// @trace FR-COST-01 FR-COST-02 FR-COST-03 FR-COST-04 FR-COST-05 FR-COST-06 FR-COST-07 FR-COST-08 FR-COST-09 FR-EQUIP-03
// Pure rules of SCR-COST-01/02 (kept in .ts so tsc checks them). The server stays the final judge of every rule; these only guide the screen.
// Amounts are handled as exact cents (never floating point sums); the screen never adds up server money for display - totals are the server's.
import type { CostRow } from './types'

// ---- labels -----------------------------------------------------------------------------------------------------------------------------------
export const CATEGORY_LABEL: Record<string, string> = { MATERIAL: '자재비', LABOR: '인건비', EQUIPMENT: '장비비', POST_HARVEST: '수확후관리비', LOGISTICS: '유통비', ETC: '기타비용' }
export const CATEGORY_ORDER = ['MATERIAL', 'LABOR', 'EQUIPMENT', 'POST_HARVEST', 'LOGISTICS', 'ETC'] as const
export const categoryLabel = (c: string): string => CATEGORY_LABEL[c] ?? c

export const RECOGNITION_LABEL: Record<string, string> = { CASH: '현금', MANAGEMENT: '경영원가' }
export const recognitionLabel = (b: string): string => RECOGNITION_LABEL[b] ?? b

export const SUBSIDY_TYPES = [
  { code: 'OPERATING_OFFSET', label: '운영비 보전형', help: '운영비 보전형: 해당 비용 항목에서 직접 차감합니다.' },
  { code: 'INCOME_OFFSET', label: '소득 보전형', help: '소득 보전형: 기타수익으로 계상합니다.' },
  { code: 'ASSET_INVESTMENT', label: '자산성 투자 지원', help: '자산성 투자 지원: 손익 계산에서 제외하고 별도로 표시합니다.' },
] as const
export const subsidyTypeLabel = (c: string | null): string => SUBSIDY_TYPES.find((t) => t.code === c)?.label ?? (c ?? '')
export const subsidyTypeHelp = (c: string): string => SUBSIDY_TYPES.find((t) => t.code === c)?.help ?? ''

export const ALLOCATION_BASES = [
  { code: 'AREA', label: '면적' },
  { code: 'PERIOD', label: '기간' },
  { code: 'USAGE', label: '사용량' },
] as const
export const allocationLabel = (c: string | null): string => ALLOCATION_BASES.find((b) => b.code === c)?.label ?? (c ?? '')

export const HOLDING_KIND_LABEL: Record<string, string> = { OWNED: '보유 장비', RENTAL: '임차 장비' }

// ---- numbers ----------------------------------------------------------------------------------------------------------------------------------
export function formatNumber(n: number | null | undefined): string {
  if (n === null || n === undefined) return '-'
  return n.toLocaleString('en-US', { maximumFractionDigits: 2 })
}
export const won = (n: number | null | undefined): string => (n === null || n === undefined ? '-' : `${formatNumber(n)}원`)
export const monthOf = (date: string): string => date.slice(0, 7)

export const MAX_AMOUNT = 1_000_000_000_000
/** '1,234.5' -> 123450. null when empty, not a plain non-negative number, or with more than two decimals (never rounded). */
export function toCents(s: string): number | null {
  const t = s.replace(/[,\s]/g, '')
  if (!/^\d+(\.\d{1,2})?$/.test(t)) return null
  const [whole, frac = ''] = t.split('.')
  return Number(whole) * 100 + Number(frac.padEnd(2, '0'))
}
export const fromCents = (c: number): number => c / 100

/** '' when valid. */
export function amountError(s: string): string {
  const t = s.replace(/[,\s]/g, '')
  if (t === '') return '금액을 입력해 주세요.'
  if (!/^-?\d*\.?\d+$|^-?\d+\.$/.test(t)) return '금액은 숫자로 입력해 주세요.'
  const n = Number(t)
  if (!Number.isFinite(n)) return '금액은 숫자로 입력해 주세요.'
  if (n <= 0) return '금액은 0보다 커야 합니다.'
  if (!/^\d+(\.\d{1,2})?$/.test(t)) return '금액은 소수 둘째 자리까지 입력할 수 있습니다.'
  if (n >= MAX_AMOUNT) return '금액이 너무 큽니다.'
  return ''
}
const centsOrZero = (s: string): number => toCents(s) ?? 0
const amountOf = (s: string): number => fromCents(centsOrZero(s))

// ---- row kind and actions ----------------------------------------------------------------------------------------------------------------------
export type RowKind = 'MANUAL' | 'AUTO' | 'ALLOCATED' | 'SUBSIDY'
export function kindOf(r: Pick<CostRow, 'subsidy_type_code' | 'cost_origin' | 'is_manual'>): RowKind {
  if (r.subsidy_type_code) return 'SUBSIDY'
  if (r.cost_origin === 'ALLOCATED') return 'ALLOCATED'
  return r.is_manual ? 'MANUAL' : 'AUTO'
}
export const KIND_LABEL: Record<RowKind, string> = { MANUAL: '수기', AUTO: '자동', ALLOCATED: '배분', SUBSIDY: '보조금' }
export const kindLabel = (k: RowKind): string => KIND_LABEL[k]

export interface ActionState {
  visible: boolean
  enabled: boolean
  reason: string
}
export interface RowActions {
  edit: ActionState
  cancel: ActionState
  /** Re-allocate / cancel the whole allocation group (allocated rows only). */
  group: ActionState
}
export const AUTO_REASON = '자재·인력·장비 사용에서 자동 생성된 비용은 원천 작업일지에서 처리합니다. 작업일지의 사용 기록을 정정하면 비용이 다시 계산됩니다.'
export const ALLOCATED_REASON = '배분된 비용은 묶음 단위로만 재배분·취소할 수 있습니다.'
export const CLOSED_ROW_REASON = '마감된 월의 비용이라 변경할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도하세요.'
export const CANCELLED_REASON = '취소된 비용은 다시 정정하거나 취소할 수 없습니다.'
/** ADR-0179 decision 2: a preparation account (FARM_STARTUP_PREP, FR-AUTH-06) cannot write costs; the server answers 403 too. */
export const PREP_REASON = '준비 계정에서는 비용을 변경할 수 없습니다. 정식 영농경영계정으로 전환한 뒤 이용해 주세요.'
export const PREP_REGISTER_REASON = '준비 계정에서는 비용을 등록할 수 없습니다. 정식 영농경영계정으로 전환한 뒤 이용해 주세요.'
const HIDDEN: ActionState = { visible: false, enabled: false, reason: '' }
const OFF = (reason: string): ActionState => ({ visible: true, enabled: false, reason })
const ON: ActionState = { visible: true, enabled: true, reason: '' }

export function rowActions(r: CostRow, o: { canEdit: boolean; lockedMonths: ReadonlySet<string>; prep?: boolean }): RowActions {
  if (!o.canEdit) return { edit: HIDDEN, cancel: HIDDEN, group: HIDDEN }
  const kind = kindOf(r)
  if (o.prep) return { edit: OFF(PREP_REASON), cancel: OFF(PREP_REASON), group: kind === 'ALLOCATED' ? OFF(PREP_REASON) : HIDDEN }
  const locked = o.lockedMonths.has(monthOf(r.incurred_date))
  if (kind === 'ALLOCATED') {
    const group = r.is_cancelled ? OFF(CANCELLED_REASON) : locked ? OFF(CLOSED_ROW_REASON) : ON
    return { edit: OFF(ALLOCATED_REASON), cancel: OFF(ALLOCATED_REASON), group }
  }
  if (kind === 'AUTO') return { edit: OFF(AUTO_REASON), cancel: OFF(AUTO_REASON), group: HIDDEN }
  if (r.is_cancelled) return { edit: OFF(CANCELLED_REASON), cancel: OFF(CANCELLED_REASON), group: HIDDEN }
  if (locked) return { edit: OFF(CLOSED_ROW_REASON), cancel: OFF(CLOSED_ROW_REASON), group: HIDDEN }
  return { edit: ON, cancel: ON, group: HIDDEN }
}

// ---- cost items (COST_CATEGORY master codes, ADR-0053) -------------------------------------------------------------------------------------------
export interface CodeNode {
  detail_id: string
  parent_detail_id: string | null
  detail_code: string
  detail_name: string
  is_active: boolean
}
export interface ItemOption {
  id: string
  code: string
  name: string
  category: string
  categoryName: string
}
/** Labor and material costs come from the work log (ADR-0067): they are not registered on SCR-COST-02. */
const NOT_REGISTERED_HERE = new Set(['MATERIAL', 'LABOR'])
export const EQUIPMENT_ITEM_CODES = ['DEPRECIATION_COST', 'FUEL_COST', 'REPAIR_COST', 'INSURANCE_COST', 'EQUIPMENT_RENTAL_COST'] as const
export const isEquipmentItem = (code: string | null | undefined): boolean => !!code && (EQUIPMENT_ITEM_CODES as readonly string[]).includes(code)
export const LAND_RENT_CODE = 'LAND_RENT_COST'

export function costItemOptions(details: CodeNode[]): ItemOption[] {
  const byId = new Map(details.map((d) => [d.detail_id, d]))
  const hasChild = new Set(details.filter((d) => d.is_active && d.parent_detail_id).map((d) => d.parent_detail_id as string))
  const rootOf = (d: CodeNode): CodeNode => {
    let cur = d
    for (let i = 0; i < 5 && cur.parent_detail_id; i++) {
      const p = byId.get(cur.parent_detail_id)
      if (!p) break
      cur = p
    }
    return cur
  }
  const out: ItemOption[] = []
  for (const d of details) {
    if (!d.is_active || d.parent_detail_id === null || hasChild.has(d.detail_id)) continue
    const root = rootOf(d)
    if (NOT_REGISTERED_HERE.has(root.detail_code)) continue
    out.push({ id: d.detail_id, code: d.detail_code, name: d.detail_name, category: root.detail_code, categoryName: root.detail_name })
  }
  return out
}
export const categoryOfItem = (options: ItemOption[], id: string): string | undefined => options.find((o) => o.id === id)?.category

// ---- other-cost form (POST /cost-logs) ---------------------------------------------------------------------------------------------------------
export interface OtherForm {
  crop_cycle_id: string
  cost_detail_code_id: string
  amount: string
  incurred_date: string
  equipment_code_id: string
}
export function validateOther(f: OtherForm): Record<string, string> {
  const e: Record<string, string> = {}
  if (!f.crop_cycle_id) e.crop_cycle_id = '작형을 선택해 주세요.'
  if (!f.cost_detail_code_id) e.cost_detail_code_id = '비용 항목을 선택해 주세요.'
  const a = amountError(f.amount)
  if (a) e.amount = a
  if (!f.incurred_date) e.incurred_date = '발생일을 입력해 주세요.'
  return e
}
export function buildOtherBody(f: OtherForm, category: string): Record<string, unknown> {
  const body: Record<string, unknown> = {
    crop_cycle_id: f.crop_cycle_id,
    cost_category: category,
    cost_detail_code_id: f.cost_detail_code_id,
    amount: amountOf(f.amount),
    incurred_date: f.incurred_date,
  }
  if (f.equipment_code_id) body.equipment_code_id = f.equipment_code_id
  return body
}

// ---- allocation form (POST/PUT /cost-logs/allocations) -----------------------------------------------------------------------------------------
export interface AllocTarget {
  crop_cycle_id: string
  selected: boolean
  amount: string
}
export interface AllocForm {
  cost_detail_code_id: string
  amount: string
  allocation_basis: string
  incurred_date: string
  targets: AllocTarget[]
}
const chosen = (f: AllocForm): AllocTarget[] => f.targets.filter((t) => t.selected)
/** amount - sum of the chosen shares, in cents (0 = they add up). */
export function allocationDiffCents(f: AllocForm): number {
  return centsOrZero(f.amount) - chosen(f).reduce((a, t) => a + centsOrZero(t.amount), 0)
}
export function sumCents(f: AllocForm): number {
  return chosen(f).reduce((a, t) => a + centsOrZero(t.amount), 0)
}
/** `needItem`/`needDate` false for a re-allocation (the item and the date of a group do not change). */
export function validateAllocation(f: AllocForm, o: { needItem?: boolean; needDate?: boolean } = {}): Record<string, string> {
  const e: Record<string, string> = {}
  if (o.needItem !== false && !f.cost_detail_code_id) e.cost_detail_code_id = '비용 항목을 선택해 주세요.'
  const a = amountError(f.amount)
  if (a) e.amount = a
  if (!ALLOCATION_BASES.some((b) => b.code === f.allocation_basis)) e.allocation_basis = '배분 기준을 선택해 주세요.'
  if (o.needDate !== false && !f.incurred_date) e.incurred_date = '발생일을 입력해 주세요.'
  const sel = chosen(f)
  if (sel.length < 2) e.targets = '대상 작형을 2개 이상 선택해 주세요.'
  else if (sel.some((t) => amountError(t.amount))) e.targets = '선택한 작형마다 0보다 큰 배분 금액을 입력해 주세요.'
  else if (!a && allocationDiffCents(f) !== 0) e.sum = '배분 합계가 금액과 다릅니다.'
  return e
}
function shares(f: AllocForm) {
  const sel = chosen(f)
  return { target_crop_cycle_ids: sel.map((t) => t.crop_cycle_id), allocated_amounts: sel.map((t) => ({ crop_cycle_id: t.crop_cycle_id, amount: amountOf(t.amount) })) }
}
export function buildAllocationBody(f: AllocForm, category: string): Record<string, unknown> {
  return {
    cost_category: category,
    cost_detail_code_id: f.cost_detail_code_id,
    amount: amountOf(f.amount),
    allocation_basis: f.allocation_basis,
    incurred_date: f.incurred_date,
    ...shares(f),
  }
}
export function buildReallocationBody(f: AllocForm, reason: string, expectedUpdatedAt: string): Record<string, unknown> {
  return { amount: amountOf(f.amount), allocation_basis: f.allocation_basis, ...shares(f), reason: reason.trim(), expected_updated_at: expectedUpdatedAt }
}

// ---- subsidy form (POST /cost-logs/subsidies) ---------------------------------------------------------------------------------------------------
export const SUBSIDY_NAME_MAX = 200
export interface SubsidyForm {
  crop_cycle_id: string
  subsidy_type_code: string
  subsidy_name: string
  amount: string
  incurred_date: string
}
export function validateSubsidy(f: SubsidyForm): Record<string, string> {
  const e: Record<string, string> = {}
  if (!f.crop_cycle_id) e.crop_cycle_id = '작형을 선택해 주세요.'
  if (!SUBSIDY_TYPES.some((t) => t.code === f.subsidy_type_code)) e.subsidy_type_code = '보조금 유형을 선택해 주세요.'
  const name = f.subsidy_name.trim()
  if (name === '') e.subsidy_name = '보조금 명칭을 입력해 주세요.'
  else if (name.length > SUBSIDY_NAME_MAX) e.subsidy_name = `보조금 명칭은 ${SUBSIDY_NAME_MAX}자 이내로 입력해 주세요.`
  const a = amountError(f.amount)
  if (a) e.amount = a
  if (!f.incurred_date) e.incurred_date = '발생일을 입력해 주세요.'
  return e
}
export function buildSubsidyBody(f: SubsidyForm): Record<string, unknown> {
  return { crop_cycle_id: f.crop_cycle_id, subsidy_type_code: f.subsidy_type_code, subsidy_name: f.subsidy_name.trim(), amount: amountOf(f.amount), incurred_date: f.incurred_date }
}

// ---- correction and cancel of a manual row (PATCH /cost-logs/{id}, POST /cost-logs/{id}/cancel) ---------------------------------------------------
export interface CorrectionForm {
  cost_detail_code_id: string
  amount: string
  incurred_date: string
  reason: string
}
export const REASON_REQUIRED = '사유를 입력해 주세요.'
export const validateReason = (s: string): string => (s.trim() === '' ? REASON_REQUIRED : '')
export function formFromRow(r: CostRow): CorrectionForm {
  return { cost_detail_code_id: r.cost_detail_code_id ?? '', amount: r.amount === undefined ? '' : String(r.amount), incurred_date: r.incurred_date, reason: '' }
}
function changed(f: CorrectionForm, r: CostRow): Record<string, unknown> {
  const body: Record<string, unknown> = {}
  if (f.cost_detail_code_id !== (r.cost_detail_code_id ?? '')) body.cost_detail_code_id = f.cost_detail_code_id
  if (toCents(f.amount) !== null && r.amount !== undefined && toCents(f.amount) !== Math.round(r.amount * 100)) body.amount = amountOf(f.amount)
  if (f.incurred_date !== r.incurred_date) body.incurred_date = f.incurred_date
  return body
}
export function validateCorrection(f: CorrectionForm, r: CostRow): Record<string, string> {
  const e: Record<string, string> = {}
  if (f.reason.trim() === '') e.reason = '정정 사유를 입력해 주세요.'
  const a = amountError(f.amount)
  if (a) e.amount = a
  if (!f.incurred_date) e.incurred_date = '발생일을 입력해 주세요.'
  if (!f.cost_detail_code_id) e.cost_detail_code_id = '비용 항목을 선택해 주세요.'
  if (Object.keys(e).length === 0 || (Object.keys(e).length === 1 && e.reason)) {
    if (Object.keys(changed(f, r)).length === 0) e._form = '변경한 값이 없습니다.'
  }
  return e
}
export function buildPatchBody(f: CorrectionForm, r: CostRow): Record<string, unknown> {
  return { ...changed(f, r), reason: f.reason.trim(), expected_updated_at: r.updated_at }
}
export function buildCancelBody(reason: string, r: Pick<CostRow, 'updated_at'>): Record<string, unknown> {
  return { reason: reason.trim(), expected_updated_at: r.updated_at }
}
