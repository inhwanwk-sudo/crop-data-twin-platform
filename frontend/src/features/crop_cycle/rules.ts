// @trace FR-CYCLE-01 FR-CYCLE-02 FR-CYCLE-03 FR-CYCLE-05 FR-CYCLE-06 FR-CYCLE-07 FR-CYCLE-08
// Pure rules of SCR-CYCLE-01/02 (screen spec Core v1.33, API spec Core v1.26 section 3, backend WO-201): form checks,
// request bodies, the state table as the UI offers it. The server stays the final judge of every rule (409/422).
// Field names are the API field names. `crop_cycle_id`, `cycle_seq`, `status` and the plot code are server-owned and never
// part of a body (FR-CYCLE-08, ADR-0050).
import type { CycleRecord, CycleStatus } from './types'

export interface CycleForm {
  season_year: string
  field_id: string
  field_plot_id: string
  crop_id: string
  variety_id: string
  cultivation_type: string
  planned_start_date: string
  end_date: string
  cultivation_area_m2: string
  target_harvest_qty: string
  target_revenue_amount: string
}
export type CycleFormErrors = Partial<Record<keyof CycleForm | 'reason', string>>

export const MIN_YEAR = 2000
export const MAX_YEAR = 2100

export const emptyCycleForm = (): CycleForm => ({
  season_year: '',
  field_id: '',
  field_plot_id: '',
  crop_id: '',
  variety_id: '',
  cultivation_type: '',
  planned_start_date: '',
  end_date: '',
  cultivation_area_m2: '',
  target_harvest_qty: '',
  target_revenue_amount: '',
})

/** "5,000" -> 5000; blank -> null; anything else that is not a finite number -> NaN. */
export function parseNumber(text: string): number | null {
  const t = text.replace(/[,\s]/g, '')
  if (t === '') return null
  return /^-?\d+(\.\d+)?$/.test(t) ? Number(t) : Number.NaN
}

export function formatNumber(n: number | null | undefined): string {
  return n === null || n === undefined ? '-' : n.toLocaleString('ko-KR', { maximumFractionDigits: 2 })
}

function checkTargets(form: Pick<CycleForm, 'target_harvest_qty' | 'target_revenue_amount'>, errors: CycleFormErrors) {
  const qty = parseNumber(form.target_harvest_qty)
  if (qty !== null && !(qty > 0)) errors.target_harvest_qty = '목표수확량은 0보다 큰 숫자로 입력해 주세요.'
  const revenue = parseNumber(form.target_revenue_amount)
  if (revenue !== null && !(revenue >= 0)) errors.target_revenue_amount = '목표수익은 0 이상의 숫자로 입력해 주세요.'
}

/** Registration (SCR-CYCLE-02): year, field, crop, variety and cultivation type are required (API: variety_id required). */
export function validateCycleForm(form: CycleForm): CycleFormErrors {
  const e: CycleFormErrors = {}
  const year = form.season_year.trim()
  if (year === '') e.season_year = '재배연도를 입력해 주세요.'
  else if (!/^\d{4}$/.test(year) || Number(year) < MIN_YEAR || Number(year) > MAX_YEAR) e.season_year = `재배연도는 ${MIN_YEAR}~${MAX_YEAR} 사이의 4자리 숫자로 입력해 주세요.`
  if (form.field_id === '') e.field_id = '필지를 선택해 주세요.'
  if (form.crop_id === '') e.crop_id = '작물을 선택해 주세요.'
  if (form.variety_id === '') e.variety_id = '품종을 선택해 주세요.'
  if (form.cultivation_type === '') e.cultivation_type = '재배방식을 선택해 주세요.'
  const area = parseNumber(form.cultivation_area_m2)
  if (area !== null && !(area > 0)) e.cultivation_area_m2 = '재배면적은 0보다 큰 숫자로 입력해 주세요.'
  if (form.planned_start_date !== '' && form.end_date !== '' && form.end_date < form.planned_start_date) e.end_date = '종료 예정일은 계획 시작일보다 빠를 수 없습니다.'
  checkTargets(form, e)
  return e
}

/** Edit of the two targets only (PATCH /crop-cycles/{id}). */
export function validateTargetForm(form: CycleForm, reason?: string, before?: CycleRecord): CycleFormErrors {
  const e: CycleFormErrors = {}
  checkTargets(form, e)
  // ADR-0182 decision 1: the correction reason is required (only when a target changes; an unchanged form sends nothing).
  if (reason !== undefined && reason.trim() === '' && Object.keys(e).length === 0) {
    const changed = before ? Object.keys(buildTargetPatch(before, form, '')).length > 0 : true
    if (changed) e.reason = '수정 사유를 입력해 주세요.'
  }
  return e
}

export interface CreateBody {
  field_id: string
  field_plot_id?: string
  season_year: number
  crop_id: string
  variety_id: string
  cultivation_type: string
  planned_start_date?: string
  end_date?: string
  cultivation_area_m2?: number
  target_harvest_qty?: number
  target_revenue_amount?: number
}

/** Only API fields; blanks are left out (the targets and the period are optional). */
export function buildCreateBody(form: CycleForm): CreateBody {
  const body: CreateBody = {
    field_id: form.field_id,
    season_year: Number(form.season_year.trim()),
    crop_id: form.crop_id,
    variety_id: form.variety_id,
    cultivation_type: form.cultivation_type,
  }
  if (form.field_plot_id !== '') body.field_plot_id = form.field_plot_id
  if (form.planned_start_date !== '') body.planned_start_date = form.planned_start_date
  if (form.end_date !== '') body.end_date = form.end_date
  const area = parseNumber(form.cultivation_area_m2)
  if (area !== null) body.cultivation_area_m2 = area
  const qty = parseNumber(form.target_harvest_qty)
  if (qty !== null) body.target_harvest_qty = qty
  const revenue = parseNumber(form.target_revenue_amount)
  if (revenue !== null) body.target_revenue_amount = revenue
  return body
}

export function formFromCycle(c: CycleRecord): CycleForm {
  const num = (n: number | null | undefined) => (n === null || n === undefined ? '' : String(n))
  return {
    season_year: String(c.season_year),
    field_id: c.field_id,
    field_plot_id: c.field_plot_id ?? '',
    crop_id: c.crop_id,
    variety_id: c.variety_id ?? '',
    cultivation_type: c.cultivation_type,
    planned_start_date: c.planned_start_date ?? '',
    end_date: c.end_date ?? '',
    cultivation_area_m2: num(c.cultivation_area_m2),
    target_harvest_qty: num(c.target_harvest_qty),
    target_revenue_amount: num(c.target_revenue_amount),
  }
}

export interface TargetPatch {
  target_harvest_qty?: number | null
  target_revenue_amount?: number | null
  reason?: string
}

/** Only the changed targets; a cleared target is an explicit null ("목표 미설정"). Nothing changed = `{}` (no request). */
export function buildTargetPatch(c: CycleRecord, form: CycleForm, reason: string): TargetPatch {
  const patch: TargetPatch = {}
  const qty = parseNumber(form.target_harvest_qty)
  if (qty !== c.target_harvest_qty) patch.target_harvest_qty = qty
  if (c.target_revenue_amount !== undefined) {
    const revenue = parseNumber(form.target_revenue_amount)
    if (revenue !== c.target_revenue_amount) patch.target_revenue_amount = revenue
  }
  if (Object.keys(patch).length > 0 && reason.trim() !== '') patch.reason = reason.trim()
  return patch
}

const READ_ONLY = '종료·취소·실패한 작형은 읽기 전용입니다.'

/** Why the targets cannot be edited now (null = editable). Only a planned cycle can (FR-CYCLE-07: 계획 확정 전까지). */
export function targetEditReason(status: CycleStatus): string | null {
  if (status === 'PLANNED') return null
  if (status === 'CLOSED' || status === 'CANCELLED' || status === 'FAILED') return READ_ONLY
  return '계획 확정 후 수정 불가'
}

export interface NextStep {
  to: CycleStatus
  label: string
  /** The effect shown in the confirm box (screen spec: 확인 창에 영향 설명). */
  explain: string
}

/** The one forward move the Primary button offers; none after harvest (the season close lives on SCR-CLOSE-01). */
export function nextStep(status: CycleStatus): NextStep | null {
  if (status === 'PLANNED') {
    return { to: 'IN_PROGRESS', label: '작업 시작', explain: '작업을 시작하면 계획 단계가 끝나 목표값을 더 수정할 수 없고, 이 작형의 작업계획이 활성화됩니다.' }
  }
  if (status === 'IN_PROGRESS') {
    return { to: 'HARVESTED', label: '수확 완료', explain: '수확이 끝났음을 기록합니다. 수확 기록이 이 작형에 모두 연결되었는지 확인한 뒤 정산 단계로 넘어갑니다.' }
  }
  return null
}

/** Why 작형 중단 is not available (null = available). A harvested cycle goes on to settlement, never back. */
export function interruptReason(status: CycleStatus): string | null {
  if (status === 'PLANNED' || status === 'IN_PROGRESS') return null
  if (status === 'HARVESTED') return '수확 완료된 작형은 중단할 수 없습니다. 정산 단계로 진행합니다.'
  if (status === 'SETTLED') return '정산완료된 작형은 중단할 수 없습니다. 시즌 마감은 마감 관리에서 진행합니다.'
  return READ_ONLY
}

export interface CycleNames {
  crop?: string
  variety?: string
  cultivation?: string
}

/** "2027 · 벼 · 신동진 · 일반이앙" (screen spec 작형 표시명); codes stand in for names that are not loaded. */
export function cycleTitle(c: CycleRecord, names: CycleNames): string {
  return [String(c.season_year), names.crop ?? c.crop_code, names.variety ?? c.variety_code ?? '품종 미지정', names.cultivation ?? c.cultivation_type].join(' · ')
}
