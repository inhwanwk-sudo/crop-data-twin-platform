// @trace FR-DISASTER-01 FR-DISASTER-04 FR-DISASTER-05 FR-AUTH-04
// Pure rules of SCR-DISASTER-M-01 / SCR-DISASTER-01: the client check of a registration (required fields, period, 1..5 photos), the multipart body, the correction body
// (changed fields + reason; the loss estimate only for a money role), the photo limits (5 in total, PC 3, ADR-0104/0150) and the cause / symptom choices from the DISASTER_TYPE
// codes (ADR-0038, ADR-0156 #7). Same rules as the server (RESULT-WO-404); the server stays the judge.
import type { Channel, DisasterLog, Photo } from './types'

export const MAX_PHOTOS = 5
export const MAX_PC_PHOTOS = 3
export const MAX_FILE_BYTES = 10 * 1024 * 1024
const SYMPTOM_GROUP = 'GROWTH_DAMAGE'

/** Today in Korea (UTC+9), as YYYY-MM-DD. */
export function todayKst(now: Date = new Date()): string {
  return new Date(now.getTime() + 9 * 3600_000).toISOString().slice(0, 10)
}

const isDate = (s: string): boolean => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return false
  const d = new Date(`${s}T00:00:00Z`)
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === s
}

/** A plain decimal (thousands separators allowed), or null. */
export function parseNumber(text: string): number | null {
  const t = text.replace(/,/g, '').trim()
  if (!/^-?\d+(\.\d+)?$/.test(t)) return null
  const n = Number(t)
  return Number.isFinite(n) ? n : null
}
export const parseAmount = parseNumber

export function validateAmount(text: string): string {
  if (text.trim() === '') return '손실추정액을 입력해 주세요.'
  const n = parseNumber(text)
  if (n === null) return '손실추정액은 숫자로 입력해 주세요.'
  if (n < 0) return '손실추정액은 0 이상이어야 합니다.'
  return ''
}

// ---- registration (SCR-DISASTER-M-01) ----------------------------------------------------------------------------------
export interface CreateForm {
  crop_cycle_id: string
  disaster_detail_id: string
  symptom_detail_id: string
  start_date: string
  end_date: string
  damaged_area_m2: string
}
export const CREATE_FIELDS = ['crop_cycle_id', 'disaster_detail_id', 'symptom_detail_id', 'start_date', 'end_date', 'damaged_area_m2'] as const

export function blankCreateForm(today: string): CreateForm {
  return { crop_cycle_id: '', disaster_detail_id: '', symptom_detail_id: '', start_date: today, end_date: '', damaged_area_m2: '' }
}

export function validateCreate(f: CreateForm, photoCount: number, today: string): Record<string, string> {
  const e: Record<string, string> = {}
  if (!f.crop_cycle_id) e.crop_cycle_id = '작형을 선택해 주세요.'
  if (!f.disaster_detail_id) e.disaster_detail_id = '재해 유형을 선택해 주세요.'
  if (!f.start_date) e.start_date = '시작일을 입력해 주세요.'
  else if (!isDate(f.start_date)) e.start_date = '시작일은 YYYY-MM-DD 날짜여야 합니다.'
  else if (f.start_date > today) e.start_date = '시작일은 오늘 이후일 수 없습니다.'
  if (f.end_date) {
    if (!isDate(f.end_date)) e.end_date = '종료일은 YYYY-MM-DD 날짜여야 합니다.'
    else if (!e.start_date && f.end_date < f.start_date) e.end_date = '종료일은 시작일 이후여야 합니다.'
  }
  if (f.damaged_area_m2.trim() === '') e.damaged_area_m2 = '피해면적을 입력해 주세요.'
  else {
    const n = parseNumber(f.damaged_area_m2)
    if (n === null) e.damaged_area_m2 = '피해면적은 숫자로 입력해 주세요.'
    else if (n < 0) e.damaged_area_m2 = '피해면적은 0 이상이어야 합니다.'
  }
  if (photoCount < 1) e.evidence_photos = '증빙사진을 1장 이상 첨부해 주세요.'
  else if (photoCount > MAX_PHOTOS) e.evidence_photos = `증빙사진은 최대 ${MAX_PHOTOS}장까지 첨부할 수 있습니다.`
  return e
}

/** POST /disaster-logs is multipart (API Extended 3, RESULT-WO-404): texts + `evidence_photos` parts + channel. No money key exists in this body. */
export function toCreateFormData(f: CreateForm, files: File[], channel: Channel): FormData {
  const fd = new FormData()
  fd.append('crop_cycle_id', f.crop_cycle_id)
  fd.append('disaster_detail_id', f.disaster_detail_id)
  if (f.symptom_detail_id) fd.append('symptom_detail_id', f.symptom_detail_id)
  fd.append('start_date', f.start_date)
  if (f.end_date) fd.append('end_date', f.end_date)
  fd.append('damaged_area_m2', String(parseNumber(f.damaged_area_m2) ?? f.damaged_area_m2))
  fd.append('channel', channel)
  for (const file of files) fd.append('evidence_photos', file, file.name)
  return fd
}

// ---- correction (SCR-DISASTER-01) --------------------------------------------------------------------------------------
export interface FixForm {
  disaster_detail_id: string
  symptom_detail_id: string
  start_date: string
  damaged_area_m2: string
  estimated_loss_amount: string
}

export function fixFormFromLog(l: DisasterLog, showMoney: boolean): FixForm {
  return {
    disaster_detail_id: l.disaster_detail_id,
    symptom_detail_id: l.symptom_detail_id ?? '',
    start_date: l.start_date,
    damaged_area_m2: String(l.damaged_area_m2),
    estimated_loss_amount: showMoney && l.estimated_loss_amount != null ? String(l.estimated_loss_amount) : '',
  }
}

/** Client check of a correction form (the amount only for a money role). */
export function validateFix(f: FixForm, today: string, showMoney: boolean): Record<string, string> {
  const e: Record<string, string> = {}
  if (!f.disaster_detail_id) e.disaster_detail_id = '재해 유형을 선택해 주세요.'
  if (!f.start_date) e.start_date = '시작일을 입력해 주세요.'
  else if (!isDate(f.start_date)) e.start_date = '시작일은 YYYY-MM-DD 날짜여야 합니다.'
  else if (f.start_date > today) e.start_date = '시작일은 오늘 이후일 수 없습니다.'
  if (f.damaged_area_m2.trim() === '') e.damaged_area_m2 = '피해면적을 입력해 주세요.'
  else {
    const n = parseNumber(f.damaged_area_m2)
    if (n === null) e.damaged_area_m2 = '피해면적은 숫자로 입력해 주세요.'
    else if (n < 0) e.damaged_area_m2 = '피해면적은 0 이상이어야 합니다.'
  }
  if (showMoney && f.estimated_loss_amount.trim() !== '') {
    const m = validateAmount(f.estimated_loss_amount)
    if (m) e.estimated_loss_amount = m
  }
  return e
}

/** Changed fields only (+ the trimmed reason when given); null = nothing changed. The loss estimate is never put in a body of a role without the money right. */
export function toPatchBody(l: DisasterLog, f: FixForm, reason: string, showMoney: boolean): Record<string, unknown> | null {
  const body: Record<string, unknown> = {}
  if (f.disaster_detail_id !== l.disaster_detail_id) body.disaster_detail_id = f.disaster_detail_id
  if (f.symptom_detail_id !== (l.symptom_detail_id ?? '')) body.symptom_detail_id = f.symptom_detail_id === '' ? null : f.symptom_detail_id
  if (f.start_date !== l.start_date) body.start_date = f.start_date
  const area = parseNumber(f.damaged_area_m2)
  if (area !== null && area !== l.damaged_area_m2) body.damaged_area_m2 = area
  if (showMoney && f.estimated_loss_amount.trim() !== '') {
    const amount = parseAmount(f.estimated_loss_amount)
    if (amount !== null && amount !== (l.estimated_loss_amount ?? null)) body.estimated_loss_amount = amount
  }
  if (Object.keys(body).length === 0) return null
  if (reason.trim() !== '') body.reason = reason.trim()
  return body
}

// ---- photos ------------------------------------------------------------------------------------------------------------
export interface PhotoLimits {
  total: number
  pc: number
  canAdd: boolean
  reason: string
}
export function photoLimits(photos: Photo[]): PhotoLimits {
  const total = photos.length
  const pc = photos.filter((p) => p.upload_channel === 'PC').length
  if (total >= MAX_PHOTOS) return { total, pc, canAdd: false, reason: `이 기록의 증빙사진은 ${MAX_PHOTOS}장이라 더 추가할 수 없습니다.` }
  if (pc >= MAX_PC_PHOTOS) return { total, pc, canAdd: false, reason: `PC에서는 기록당 ${MAX_PC_PHOTOS}장까지 추가할 수 있습니다.` }
  return { total, pc, canAdd: true, reason: '' }
}

const TYPES = ['image/jpeg', 'image/png', 'image/heic', 'image/heif']
const EXT = /\.(jpe?g|png|heic|heif)$/i
export function validatePhotoFile(f: File): string {
  if (f.size === 0) return '빈 파일은 추가할 수 없습니다.'
  if (!TYPES.includes(f.type) && !(f.type === '' && EXT.test(f.name))) return 'JPEG, PNG, HEIC 사진만 추가할 수 있습니다.'
  if (f.size > MAX_FILE_BYTES) return '사진은 10MB 이하여야 합니다.'
  return ''
}

// ---- codes -------------------------------------------------------------------------------------------------------------
export interface CodeLike {
  detail_id: string
  parent_detail_id: string | null
  detail_code: string
  detail_name: string
}
export interface CodeOption {
  id: string
  code: string
  name: string
  group_code: string
}
export interface CodeGroup {
  id: string
  code: string
  name: string
  causes: CodeOption[]
}
/** Cause = a detail under a group (never a group); symptom = a detail under GROWTH_DAMAGE only (ADR-0156 #7). */
export function optionsOf(codes: CodeLike[]): { causes: CodeOption[]; symptoms: CodeOption[]; groups: CodeGroup[] } {
  const groups = codes.filter((c) => c.parent_detail_id === null)
  const byId = new Map(groups.map((g) => [g.detail_id, g]))
  const causes: CodeOption[] = []
  for (const c of codes) {
    const g = c.parent_detail_id === null ? undefined : byId.get(c.parent_detail_id)
    if (g) causes.push({ id: c.detail_id, code: c.detail_code, name: c.detail_name, group_code: g.detail_code })
  }
  return {
    causes,
    symptoms: causes.filter((c) => c.group_code === SYMPTOM_GROUP),
    groups: groups
      .map((g) => ({ id: g.detail_id, code: g.detail_code, name: g.detail_name, causes: causes.filter((c) => c.group_code === g.detail_code) }))
      .filter((g) => g.causes.length > 0),
  }
}

export const formatNumber = (n: number): string => new Intl.NumberFormat('ko-KR').format(n)
