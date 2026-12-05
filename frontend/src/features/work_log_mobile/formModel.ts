// @trace FR-WORK-01 FR-WORK-02 FR-WORK-03 FR-WORK-05 FR-PLAN-03 FR-AUTH-04
// Pure rules of the mobile quick-entry form SCR-WORK-M-01 (screen design Core v1.33, API Core v1.26 section 5). Kept free of Vue so it is
// type-checked and unit-tested: defaults, required fields, the payload of POST /work-logs/sync, the plan comparison hint.
//
// FIELD_WORKER rule (FR-AUTH-04, ADR-0176 item 2): this screen has NO price, rate or amount field for any role. Materials are sent with
// unit_price_type STANDARD and no amount, labor with days or hours only, equipment with hours only; the server computes the cost.
import type { SubRow, WorkLogPayload } from '@/offline/types'

/** Default path of the screen (spec item 11): confirm the cycle, pick the work code, save. */
export const QUICK_PATH_STEPS = ['작형 확인', '작업코드', '저장'] as const

export const MATERIAL_TYPES = [
  { value: 'SEED', label: '종자' },
  { value: 'FERTILIZER', label: '비료' },
  { value: 'PESTICIDE', label: '농약' },
  { value: 'OTHER', label: '기타 자재' },
] as const
export const LABOR_TYPES = [
  { value: 'SELF', label: '본인' },
  { value: 'FAMILY', label: '가족' },
  { value: 'HIRED', label: '고용' },
  { value: 'CONTRACTED', label: '도급' },
] as const
export const OWNERSHIP_TYPES = [
  { value: 'OWNED', label: '보유 장비' },
  { value: 'RENTED', label: '임차 장비' },
] as const

export type MaterialType = (typeof MATERIAL_TYPES)[number]['value']
export type LaborType = (typeof LABOR_TYPES)[number]['value']
export type Ownership = (typeof OWNERSHIP_TYPES)[number]['value']

export interface MaterialRow {
  id: string
  material_type: MaterialType | ''
  material_name: string
  quantity: string
  unit: string
}
export interface LaborRow {
  id: string
  labor_type: LaborType | ''
  paid_yn: boolean
  measure: 'DAYS' | 'HOURS'
  amount: string
}
export interface EquipmentRow {
  id: string
  equipment_code_id: string
  ownership_type: Ownership
  usage_hours: string
}

/** Everything the worker can type, as the form holds it (numbers stay text until the payload is built). */
export interface Draft {
  client_temp_id: string
  crop_cycle_id: string
  work_code_id: string
  log_date: string
  work_plan_id: string
  is_exception_work: boolean
  complete_plan: boolean
  details: string
  actual_qty: string
  actual_unit: string
  materials: MaterialRow[]
  labor: LaborRow[]
  equipment: EquipmentRow[]
}

export interface PlanChoice {
  work_plan_id: string
  crop_cycle_id: string
  work_code_id: string
  target_unit: string | null
  target_quantity: number | null
}

export const newMaterialRow = (id: () => string): MaterialRow => ({ id: id(), material_type: '', material_name: '', quantity: '', unit: '' })
export const newLaborRow = (id: () => string): LaborRow => ({ id: id(), labor_type: 'SELF', paid_yn: false, measure: 'DAYS', amount: '' })
export const newEquipmentRow = (id: () => string): EquipmentRow => ({ id: id(), equipment_code_id: '', ownership_type: 'OWNED', usage_hours: '' })

/** The client id is created once per entry and kept for every resend and edit: it is the idempotency key of the server. */
export function newDraft(today: string, id: () => string): Draft {
  return {
    client_temp_id: id(),
    crop_cycle_id: '',
    work_code_id: '',
    log_date: today,
    work_plan_id: '',
    is_exception_work: false,
    complete_plan: false,
    details: '',
    actual_qty: '',
    actual_unit: '',
    materials: [],
    labor: [],
    equipment: [],
  }
}

/** Choosing a plan fills cycle, work code and unit; saving then completes the plan (ADR-0064, FR-PLAN-03). */
export function applyPlan(d: Draft, p: PlanChoice): Draft {
  return {
    ...d,
    work_plan_id: p.work_plan_id,
    crop_cycle_id: p.crop_cycle_id,
    work_code_id: p.work_code_id,
    actual_unit: p.target_unit ?? d.actual_unit,
    is_exception_work: false,
    complete_plan: true,
  }
}

const NUMBER = /^\d+(\.\d+)?$/
const REQUIRED = '필수 항목입니다'

/** Errors by field key (`crop_cycle_id`, `materials[0].quantity` ...); empty = valid. `today` (YYYY-MM-DD) enables the PastOnly rule. */
export function validateDraft(d: Draft, today?: string): Record<string, string> {
  const e: Record<string, string> = {}
  if (!d.crop_cycle_id) e.crop_cycle_id = '작형을 선택해 주세요'
  if (!d.work_code_id) e.work_code_id = '작업코드를 선택해 주세요'
  if (!d.log_date) e.log_date = '작업일을 입력해 주세요'
  else if (today && d.log_date > today) e.log_date = '작업일은 오늘 이전이어야 합니다'
  const qty = d.actual_qty.trim()
  if (qty !== '') {
    if (!NUMBER.test(qty)) e.actual_qty = '작업량은 0 이상의 숫자로 입력해 주세요'
    else if (d.actual_unit.trim() === '') e.actual_unit = '작업량의 단위를 입력해 주세요'
  }
  d.materials.forEach((m, i) => {
    const k = `materials[${i}]`
    if (!m.material_type) e[`${k}.material_type`] = '자재 유형을 선택해 주세요'
    if (!m.material_name.trim()) e[`${k}.material_name`] = '자재명을 입력해 주세요'
    if (!NUMBER.test(m.quantity.trim()) || Number(m.quantity) <= 0) e[`${k}.quantity`] = '수량은 0보다 큰 숫자로 입력해 주세요'
    if (!m.unit.trim()) e[`${k}.unit`] = '단위를 입력해 주세요'
  })
  d.labor.forEach((l, i) => {
    const k = `labor[${i}]`
    if (!l.labor_type) e[`${k}.labor_type`] = '인력 구분을 선택해 주세요'
    if (!NUMBER.test(l.amount.trim()) || Number(l.amount) <= 0) e[`${k}.amount`] = '투입량은 0보다 큰 숫자로 입력해 주세요'
  })
  d.equipment.forEach((q, i) => {
    const k = `equipment[${i}]`
    if (!q.equipment_code_id) e[`${k}.equipment_code_id`] = '장비 코드를 선택해 주세요'
    if (!NUMBER.test(q.usage_hours.trim()) || Number(q.usage_hours) <= 0) e[`${k}.usage_hours`] = '사용 시간은 0보다 큰 숫자로 입력해 주세요'
  })
  return e
}

/** The item of POST /work-logs/sync: only what was entered, every sub row with its own client_temp_id. Never a price, rate or worker id. */
export function buildPayload(d: Draft): WorkLogPayload {
  const exception = d.is_exception_work
  const withPlan = !exception && d.work_plan_id !== ''
  const p: WorkLogPayload = {
    client_temp_id: d.client_temp_id,
    crop_cycle_id: d.crop_cycle_id,
    work_code_id: d.work_code_id,
    log_date: d.log_date,
    is_exception_work: exception,
    complete_plan: withPlan && d.complete_plan,
  }
  if (withPlan) p.work_plan_id = d.work_plan_id
  const details = d.details.trim()
  if (details) p.details = details
  const qty = d.actual_qty.trim()
  if (qty !== '') {
    p.actual_qty = Number(qty)
    p.actual_unit = d.actual_unit.trim()
  }
  if (d.materials.length) {
    p.materials = d.materials.map<SubRow>((m) => ({
      client_temp_id: m.id,
      material_type: m.material_type,
      material_name: m.material_name.trim(),
      quantity: Number(m.quantity),
      unit: m.unit.trim(),
      unit_price_type: 'STANDARD',
    }))
  }
  if (d.labor.length) {
    p.labor = d.labor.map<SubRow>((l) => ({
      client_temp_id: l.id,
      labor_type: l.labor_type,
      paid_yn: l.paid_yn,
      [l.measure === 'DAYS' ? 'work_days' : 'work_hours']: Number(l.amount),
    }))
  }
  if (d.equipment.length) {
    p.equipment = d.equipment.map<SubRow>((q) => ({
      client_temp_id: q.id,
      equipment_code_id: q.equipment_code_id,
      ownership_type: q.ownership_type,
      usage_hours: Number(q.usage_hours),
    }))
  }
  return p
}

/** Opens a saved entry for editing (same ids: the resend stays idempotent). */
export function draftFromPayload(p: WorkLogPayload): Draft {
  const str = (v: unknown): string => (v === undefined || v === null ? '' : String(v))
  return {
    client_temp_id: p.client_temp_id,
    crop_cycle_id: p.crop_cycle_id,
    work_code_id: p.work_code_id,
    log_date: p.log_date,
    work_plan_id: p.work_plan_id ?? '',
    is_exception_work: p.is_exception_work,
    complete_plan: p.complete_plan,
    details: p.details ?? '',
    actual_qty: str(p.actual_qty),
    actual_unit: p.actual_unit ?? '',
    materials: (p.materials ?? []).map((m) => ({
      id: m.client_temp_id,
      material_type: (m.material_type as MaterialType) ?? '',
      material_name: str(m.material_name),
      quantity: str(m.quantity),
      unit: str(m.unit),
    })),
    labor: (p.labor ?? []).map((l) => ({
      id: l.client_temp_id,
      labor_type: (l.labor_type as LaborType) ?? '',
      paid_yn: l.paid_yn === true,
      measure: 'work_hours' in l ? 'HOURS' : 'DAYS',
      amount: str('work_hours' in l ? l.work_hours : l.work_days),
    })),
    equipment: (p.equipment ?? []).map((q) => ({
      id: q.client_temp_id,
      equipment_code_id: str(q.equipment_code_id),
      ownership_type: (q.ownership_type as Ownership) ?? 'OWNED',
      usage_hours: str(q.usage_hours),
    })),
  }
}

/** Paid by default for hired and contracted labor (the worker only changes it for the exception). */
export const defaultPaid = (t: LaborType | ''): boolean => t === 'HIRED' || t === 'CONTRACTED'

export interface PlanComparison {
  planText: string
  actualText: string | null
  rate: number | null
  note: string | null
}

/** "계획 100 kg · 실적 80 kg · 달성률 80%" (FR-WORK-05 on the phone: target, actual and achievement while typing). */
export function planComparison(target: number | null, targetUnit: string | null, actualQty: string, actualUnit: string): PlanComparison | null {
  if (target === null || target <= 0) return null
  const unit = (targetUnit ?? '').trim()
  const planText = `계획 ${target}${unit ? ' ' + unit : ''}`
  const q = actualQty.trim()
  if (!NUMBER.test(q)) return { planText, actualText: null, rate: null, note: '실적을 입력하면 달성률이 표시됩니다' }
  const au = actualUnit.trim()
  const actualText = `실적 ${Number(q)}${au ? ' ' + au : ''}`
  if (unit && au && unit !== au) return { planText, actualText, rate: null, note: '계획과 단위가 달라 달성률을 계산하지 않습니다' }
  return { planText, actualText, rate: Math.round((Number(q) / target) * 100), note: null }
}
