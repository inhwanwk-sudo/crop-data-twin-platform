// @trace FR-GROW-01 FR-GROW-02 FR-GROW-03 FR-GROW-04
// Pure rules of the growth screens (SCR-GROW-M-01 mobile input, SCR-GROW-01 PC list and correction, SCR-GROW-02 summary): the client check of the form (key fields, one measured
// value, formats), the request bodies, the photo limits (ADR-0150), the unsent-input draft, who may correct, the chart points. The stage table of required items and the value
// ranges (heading rate 0~100 ...) are the SERVER's rules (ADR-0078, provisional): this file only gives the answer the user needs before a request; the 422 of the server is
// shown beside the field. Nothing here predicts or computes a yield or a money value.
import { todayKst } from '@/features/work_plan/rules'
import type { GrowthObservation, StageOption } from './types'

export { todayKst }

export const MEASURE_FIELDS = ['plant_height_cm', 'tiller_count', 'leaf_color', 'heading_date', 'heading_rate_pct', 'ripening_status', 'lodging_yn'] as const
export type MeasureField = (typeof MEASURE_FIELDS)[number]
export const FIELDS = ['growth_stage_detail_id', 'observed_date', ...MEASURE_FIELDS, 'extra_data', 'crop_cycle_id', 'reason'] as const
export type FieldName = 'growth_stage_detail_id' | 'observed_date' | MeasureField

export const FIELD_LABEL: Record<string, string> = {
  growth_stage_detail_id: '생육단계',
  observed_date: '조사일',
  plant_height_cm: '초장(cm)',
  tiller_count: '분얼수',
  leaf_color: '엽색',
  heading_date: '출수일',
  heading_rate_pct: '출수율(%)',
  ripening_status: '등숙상태',
  lodging_yn: '도복여부',
}
export const RIPENING_OPTIONS: ReadonlyArray<{ value: 'MILKY' | 'DOUGH' | 'RIPE'; label: string }> = [
  { value: 'MILKY', label: '유숙(MILKY)' },
  { value: 'DOUGH', label: '호숙(DOUGH)' },
  { value: 'RIPE', label: '완숙(RIPE)' },
]
export const RIPENING_LABEL: Record<string, string> = { MILKY: '유숙', DOUGH: '호숙', RIPE: '완숙' }

export const MEASUREMENT_NEEDED_TEXT = '측정값을 1개 이상 입력하세요'
export const PROVISIONAL_NOTE = '단계별 필수 항목은 잠정 기준입니다(공식 조사 기준서 확인 전, ADR-0078). 최종 판단은 서버가 합니다.'
export const REFERENCE_NOTE = '참고자료이며 예측값이 아닙니다'
export const DEFAULT_PHOTO_DESCRIPTION = '생육조사 현장 사진'

export interface FormValues {
  growth_stage_detail_id: string
  observed_date: string
  plant_height_cm: string
  tiller_count: string
  leaf_color: string
  heading_date: string
  heading_rate_pct: string
  ripening_status: '' | 'MILKY' | 'DOUGH' | 'RIPE'
  lodging_yn: '' | 'Y' | 'N'
  measure_method: string
}
const FORM_KEYS = ['growth_stage_detail_id', 'observed_date', 'plant_height_cm', 'tiller_count', 'leaf_color', 'heading_date', 'heading_rate_pct', 'ripening_status', 'lodging_yn', 'measure_method'] as const
export const blankForm = (today: string): FormValues => ({
  growth_stage_detail_id: '',
  observed_date: today,
  plant_height_cm: '',
  tiller_count: '',
  leaf_color: '',
  heading_date: '',
  heading_rate_pct: '',
  ripening_status: '',
  lodging_yn: '',
  measure_method: '',
})
const numText = (n: number | null): string => (n === null ? '' : String(n))
export const formFromRecord = (r: GrowthObservation): FormValues => ({
  growth_stage_detail_id: r.growth_stage_detail_id,
  observed_date: r.observed_date,
  plant_height_cm: numText(r.plant_height_cm),
  tiller_count: numText(r.tiller_count),
  leaf_color: r.leaf_color ?? '',
  heading_date: r.heading_date ?? '',
  heading_rate_pct: numText(r.heading_rate_pct),
  ripening_status: r.ripening_status ?? '',
  lodging_yn: r.lodging_yn === null ? '' : r.lodging_yn ? 'Y' : 'N',
  measure_method: r.measure_method ?? '',
})

/** Text -> number; null when blank; NaN when it is not a finite number. */
export function parseNumber(text: string): number | null {
  const t = text.replace(/,/g, '').trim()
  if (t === '') return null
  const n = Number(t)
  return Number.isFinite(n) ? n : Number.NaN
}

const realDate = (s: string): boolean => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return false
  const d = new Date(`${s}T00:00:00Z`)
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === s
}

/** ADR-0056: at least one measured value; zero and 'no' count, blank text does not, the measuring method is no measurement. */
export function hasMeasurement(f: FormValues): boolean {
  return f.plant_height_cm.trim() !== '' || f.tiller_count.trim() !== '' || f.leaf_color.trim() !== '' || f.heading_date.trim() !== '' || f.heading_rate_pct.trim() !== '' || f.ripening_status !== '' || f.lodging_yn !== ''
}

export function validateForm(f: FormValues, today: string): Partial<Record<FieldName, string>> {
  const e: Partial<Record<FieldName, string>> = {}
  if (!f.growth_stage_detail_id) e.growth_stage_detail_id = '생육단계를 선택해 주세요.'
  const dateOk = realDate(f.observed_date)
  if (!f.observed_date) e.observed_date = '조사일을 입력해 주세요.'
  else if (!dateOk) e.observed_date = '조사일을 날짜 형식(YYYY-MM-DD)으로 입력해 주세요.'
  else if (f.observed_date > today) e.observed_date = '조사일은 오늘 이후일 수 없습니다.'
  const h = parseNumber(f.plant_height_cm)
  if (h !== null && (Number.isNaN(h) || h < 0)) e.plant_height_cm = '초장은 0 이상의 숫자여야 합니다.'
  const t = parseNumber(f.tiller_count)
  if (t !== null && (Number.isNaN(t) || t < 0 || !Number.isInteger(t))) e.tiller_count = '분얼수는 0 이상의 정수여야 합니다.'
  if (f.heading_date.trim() !== '') {
    if (!realDate(f.heading_date)) e.heading_date = '출수일을 날짜 형식(YYYY-MM-DD)으로 입력해 주세요.'
    else if (dateOk && f.heading_date > f.observed_date) e.heading_date = '출수일은 조사일 이후일 수 없습니다.'
  }
  const r = parseNumber(f.heading_rate_pct)
  if (r !== null && Number.isNaN(r)) e.heading_rate_pct = '출수율은 숫자여야 합니다.'
  return e
}

export function requiredFieldsOf(stages: ReadonlyArray<StageOption>, stageId: string): string[] {
  return stages.find((s) => s.growth_stage_detail_id === stageId)?.required_fields ?? []
}

function numbers(f: FormValues): Record<'plant_height_cm' | 'tiller_count' | 'heading_rate_pct', number | null> {
  const pick = (t: string) => {
    const n = parseNumber(t)
    return n === null || Number.isNaN(n) ? null : n
  }
  return { plant_height_cm: pick(f.plant_height_cm), tiller_count: pick(f.tiller_count), heading_rate_pct: pick(f.heading_rate_pct) }
}

export function toCreateBody(cropCycleId: string, f: FormValues): Record<string, unknown> {
  const body: Record<string, unknown> = { crop_cycle_id: cropCycleId, growth_stage_detail_id: f.growth_stage_detail_id, observed_date: f.observed_date }
  const n = numbers(f)
  if (n.plant_height_cm !== null) body.plant_height_cm = n.plant_height_cm
  if (n.tiller_count !== null) body.tiller_count = n.tiller_count
  if (f.leaf_color.trim() !== '') body.leaf_color = f.leaf_color.trim()
  if (f.heading_date.trim() !== '') body.heading_date = f.heading_date.trim()
  if (n.heading_rate_pct !== null) body.heading_rate_pct = n.heading_rate_pct
  if (f.ripening_status !== '') body.ripening_status = f.ripening_status
  if (f.lodging_yn !== '') body.lodging_yn = f.lodging_yn === 'Y'
  if (f.measure_method.trim() !== '') body.extra_data = { measure_method: f.measure_method.trim() }
  return body
}

/** Correction body: only what changed + the reason + the version read; null when nothing changed. */
export function toPatchBody(rec: GrowthObservation, f: FormValues, reason: string): Record<string, unknown> | null {
  const body: Record<string, unknown> = {}
  if (f.growth_stage_detail_id !== rec.growth_stage_detail_id) body.growth_stage_detail_id = f.growth_stage_detail_id
  if (f.observed_date !== rec.observed_date) body.observed_date = f.observed_date
  const n = numbers(f)
  for (const k of ['plant_height_cm', 'tiller_count', 'heading_rate_pct'] as const) if (n[k] !== rec[k]) body[k] = n[k]
  const leaf = f.leaf_color.trim()
  if (leaf !== (rec.leaf_color ?? '')) body.leaf_color = leaf === '' ? null : leaf
  const hd = f.heading_date.trim()
  if (hd !== (rec.heading_date ?? '')) body.heading_date = hd === '' ? null : hd
  if (f.ripening_status !== (rec.ripening_status ?? '')) body.ripening_status = f.ripening_status === '' ? null : f.ripening_status
  const lodging = formFromRecord(rec).lodging_yn
  if (f.lodging_yn !== lodging) body.lodging_yn = f.lodging_yn === '' ? null : f.lodging_yn === 'Y'
  const method = f.measure_method.trim()
  if (method !== (rec.measure_method ?? '')) {
    const extra: Record<string, unknown> = { ...(rec.extra_data ?? {}) }
    if (method === '') delete extra.measure_method
    else extra.measure_method = method
    body.extra_data = Object.keys(extra).length > 0 ? extra : null
  }
  if (Object.keys(body).length === 0) return null
  body.reason = reason.trim()
  if (rec.updated_at) body.expected_updated_at = rec.updated_at
  return body
}

// ---- photos (ADR-0150: 5 in all, 3 from the PC) -----------------------------------------------------------------------------------------------------
export const MAX_PHOTOS = 5
export const MAX_PC_PHOTOS = 3
export const MAX_PHOTO_BYTES = 10 * 1024 * 1024

export function photoLimits(photos: ReadonlyArray<{ upload_channel: 'MOBILE' | 'PC' }>, channel: 'MOBILE' | 'PC'): { total: number; pc: number; canAdd: boolean; reason: string } {
  const total = photos.length
  const pc = photos.filter((p) => p.upload_channel === 'PC').length
  if (total >= MAX_PHOTOS) return { total, pc, canAdd: false, reason: `사진은 기록당 ${MAX_PHOTOS}장까지 등록할 수 있습니다.` }
  if (channel === 'PC' && pc >= MAX_PC_PHOTOS) return { total, pc, canAdd: false, reason: `PC에서는 ${MAX_PC_PHOTOS}장까지 등록할 수 있습니다. 나머지는 모바일에서 추가해 주세요.` }
  return { total, pc, canAdd: true, reason: '' }
}

const PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/heic', 'image/heif']
export function validatePhotoFile(f: { name: string; size: number; type: string }): string {
  const ext = /\.([a-z0-9]+)$/i.exec(f.name)?.[1]?.toLowerCase() ?? ''
  if (!PHOTO_TYPES.includes(f.type) && !['jpg', 'jpeg', 'png', 'heic', 'heif'].includes(ext)) return '사진은 jpg, png, heic 형식만 올릴 수 있습니다.'
  if (f.type && !PHOTO_TYPES.includes(f.type)) return '사진은 jpg, png, heic 형식만 올릴 수 있습니다.'
  if (f.size <= 0) return '빈 파일은 올릴 수 없습니다.'
  if (f.size > MAX_PHOTO_BYTES) return '사진은 장당 10MB 이하여야 합니다.'
  return ''
}

// ---- unsent-input draft (mobile) -------------------------------------------------------------------------------------------------------------------
interface DraftStore {
  getItem(k: string): string | null
  setItem(k: string, v: string): void
  removeItem(k: string): void
}
export interface Draft {
  crop_cycle_id: string
  form: FormValues
}
const draftKey = (k: string) => `growth-draft:${k}`
export function saveDraft(store: DraftStore | null, key: string, d: Draft): void {
  try {
    store?.setItem(draftKey(key), JSON.stringify(d))
  } catch {
    /* storage full or blocked: the draft is a convenience only */
  }
}
export function loadDraft(store: DraftStore | null, key: string): Draft | null {
  try {
    const raw = store?.getItem(draftKey(key))
    if (!raw) return null
    const v = JSON.parse(raw) as Partial<Draft>
    if (typeof v?.crop_cycle_id !== 'string' || typeof v.form !== 'object' || v.form === null) return null
    const src = v.form as Partial<Record<(typeof FORM_KEYS)[number], unknown>>
    const form = blankForm('')
    for (const k of FORM_KEYS) if (typeof src[k] === 'string') (form as unknown as Record<string, string>)[k] = src[k] as string
    if (!['', 'MILKY', 'DOUGH', 'RIPE'].includes(form.ripening_status)) form.ripening_status = ''
    if (!['', 'Y', 'N'].includes(form.lodging_yn)) form.lodging_yn = ''
    return { crop_cycle_id: v.crop_cycle_id, form }
  } catch {
    return null
  }
}
export function clearDraft(store: DraftStore | null, key: string): void {
  try {
    store?.removeItem(draftKey(key))
  } catch {
    /* ignore */
  }
}

// ---- who may correct (spec SCR-GROW-01: FIELD_WORKER only own records; closed month = disabled) ------------------------------------------------
export const CANCELLED_REASON = '취소된 기록은 정정·취소할 수 없습니다.'
export const CLOSED_REASON = '마감된 월의 기록이라 정정·취소할 수 없습니다. 재오픈 요청 후 다시 시도해 주세요.'
export const OWN_RECORD_REASON = '현장작업자는 본인이 작성한 기록만 정정·취소할 수 있습니다.'
export function correctionAccess(a: { canCreate: boolean; roles: ReadonlyArray<string>; createdBy: string | null; meId: string | null; cancelled: boolean; closed: boolean }): { visible: boolean; enabled: boolean; reason: string } {
  if (!a.canCreate) return { visible: false, enabled: false, reason: '' }
  if (a.cancelled) return { visible: true, enabled: false, reason: CANCELLED_REASON }
  if (a.closed) return { visible: true, enabled: false, reason: CLOSED_REASON }
  const manager = a.roles.some((r) => r === 'FARM_OWNER' || r === 'FARM_MANAGER')
  if (!manager && a.roles.includes('FIELD_WORKER') && (a.createdBy === null || a.createdBy !== a.meId)) return { visible: true, enabled: false, reason: OWN_RECORD_REASON }
  return { visible: true, enabled: true, reason: '' }
}

// ---- display helpers -----------------------------------------------------------------------------------------------------------------------------
/** Short author label: the user himself is '나'; the API gives ids only. */
export const authorLabel = (createdBy: string | null, meId: string | null): string => (!createdBy ? '-' : createdBy === meId ? '나' : '다른 작성자')
export const formatNum = (n: number | null): string => (n === null ? '-' : n.toLocaleString('ko-KR', { maximumFractionDigits: 3 }))
export const lodgingLabel = (v: boolean | null): string => (v === null ? '-' : v ? '예' : '아니오')

/** Chart points of one measure: dated, non-null numbers, oldest first. Nothing is computed or predicted. */
export function chartPoints(obs: ReadonlyArray<Pick<GrowthObservation, 'observed_date' | 'plant_height_cm' | 'tiller_count'>>, field: 'plant_height_cm' | 'tiller_count'): Array<{ date: string; value: number }> {
  return obs
    .filter((o) => o[field] !== null)
    .map((o) => ({ date: o.observed_date, value: o[field] as number }))
    .sort((a, b) => a.date.localeCompare(b.date))
}
