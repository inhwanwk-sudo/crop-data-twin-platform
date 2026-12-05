// @trace FR-MASTER-01 FR-MASTER-02 FR-MASTER-03 FR-MASTER-04 FR-MASTER-05 FR-MASTER-06 FR-MASTER-07 FR-MASTER-09 FR-MASTER-10
// Pure rules of the master-data screens SCR-MASTER-01..04: labels, provisional marker (PD-15), hyphen rule (ADR-0159),
// tree order, form validation and PATCH bodies. Logic lives here (type-checked `.ts`), the `.vue` files stay thin.
import type { ApiError } from '@/api/errors'
import type { AuditEntry, CodeCategory, CodeDetail, Confidence, Crop, DataSource, ReviewStatus, SourceStatus, Variety, WorkCode } from './types'

export type FormErrors = Record<string, string>

// ---- labels ---------------------------------------------------------------------------------------------------------

export const REVIEW_STATUSES: ReviewStatus[] = ['DRAFT', 'REVIEWED', 'APPROVED', 'DEPRECATED']
/** DEPRECATED is reached only through the "사용 종료" action (POST /varieties/{id}/cancel), never picked in a form. */
export const OPEN_REVIEW_STATUSES: ReviewStatus[] = ['DRAFT', 'REVIEWED', 'APPROVED']
export const REVIEW_LABEL: Record<ReviewStatus, string> = {
  DRAFT: '잠정',
  REVIEWED: '검토됨',
  APPROVED: '승인',
  DEPRECATED: '사용 종료',
}
export const CONFIDENCE_LEVELS: Confidence[] = ['A', 'B', 'C']
export const SOURCE_STATUS_LABEL: Record<SourceStatus, string> = {
  PENDING_REVIEW: '검토 대기',
  // screen design Core v1.33 / Extended v1.15 section 0.7 (검토 대기 / 제한 사용 / 사용 가능 / 사용 금지); WO-427 aligned the W1 labels '제한 활용' / '승인' with it.
  RESTRICTED_USE: '제한 사용',
  APPROVED: '사용 가능',
  PROHIBITED: '사용 금지',
}
export const SOURCE_STATUSES: SourceStatus[] = ['PENDING_REVIEW', 'RESTRICTED_USE', 'APPROVED', 'PROHIBITED']

/** PD-15: DRAFT values are provisional and must never look confirmed. */
export const isProvisional = (s: ReviewStatus): boolean => s === 'DRAFT'
export const reviewLabel = (s: ReviewStatus): string => REVIEW_LABEL[s] ?? s
export const confidenceLabel = (c: Confidence | null): string => (c === null ? '미확인' : `${c}등급${c === 'C' ? '(낮음)' : ''}`)
/** An unverified variety is shown with a low-grade marker (SCR-MASTER-02 rule). */
export const isLowConfidence = (c: Confidence | null): boolean => c === null || c === 'C'

export const CULTIVATION_GROUP = 'CULTIVATION_TYPE'
/** Groups whose seed values are provisional until a field check (TODO: FIELD_VALIDATION_REQUIRED, PD-15). */
export const PROVISIONAL_GROUPS = new Set([CULTIVATION_GROUP, 'QUALITY_GRADE_SYSTEM'])

// ---- hyphen rule (ADR-0159) ---------------------------------------------------------------------------------------------

export const HYPHEN_HELP = '하이픈(-)은 사용할 수 없습니다(작형 ID의 구분자, ADR-0159).'
export const hasHyphen = (v: string): boolean => v.includes('-')

export const CROP_CODES = ['RICE', 'ONION', 'GARLIC', 'SWEETPOTATO', 'PEPPER'] as const

// ---- tree ------------------------------------------------------------------------------------------------------------

export interface DetailRow extends CodeDetail {
  depth: number
}

/** Parents first, children indented under them (parent_detail_id, FR-MASTER-06); a missing parent shows at the top level. */
export function detailRows(details: CodeDetail[]): DetailRow[] {
  const ids = new Set(details.map((d) => d.detail_id))
  const kids = new Map<string | null, CodeDetail[]>()
  for (const d of details) {
    const key = d.parent_detail_id && ids.has(d.parent_detail_id) ? d.parent_detail_id : null
    kids.set(key, [...(kids.get(key) ?? []), d])
  }
  const out: DetailRow[] = []
  const seen = new Set<string>()
  const walk = (parent: string | null, depth: number) => {
    for (const d of kids.get(parent) ?? []) {
      if (seen.has(d.detail_id)) continue
      seen.add(d.detail_id)
      out.push({ ...d, depth })
      walk(d.detail_id, depth + 1)
    }
  }
  walk(null, 0)
  return out
}

/** Usable for NEW input (same meaning as the API's ?selectable=true). */
export const isSelectable = (d: Pick<CodeDetail, 'is_active' | 'review_status'>): boolean => d.is_active && d.review_status !== 'DEPRECATED'

// ---- server errors ---------------------------------------------------------------------------------------------------------

export interface ServerError {
  fields: FormErrors
  message: string
}

/** Standard error model (spec 0.5.2): field_errors go under their field, the rest becomes one alert message. */
export function serverError(e: ApiError | null, known: string[]): ServerError {
  if (e === null) return { fields: {}, message: '요청을 처리하지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요.' }
  const fields: FormErrors = {}
  for (const f of e.fieldErrors) if (known.includes(f.field)) fields[f.field] = f.message
  if (Object.keys(fields).length > 0 && e.status < 409) return { fields, message: '' }
  if (e.status === 403) return { fields, message: '이 작업을 할 권한이 없습니다.' }
  return { fields, message: e.message || '요청을 처리하지 못했습니다.' }
}

// ---- forms -----------------------------------------------------------------------------------------------------------------

const blank = (v: string) => v.trim() === ''
const opt = (v: string) => (blank(v) ? undefined : v.trim())

export interface CategoryForm {
  category_group: string
  category_name: string
  description: string
  is_active: boolean
  reason: string
}
export const emptyCategory = (): CategoryForm => ({ category_group: '', category_name: '', description: '', is_active: true, reason: '' })

export function validateCategory(f: CategoryForm, mode: 'create' | 'edit', wasActive = true): FormErrors {
  const e: FormErrors = {}
  if (mode === 'create' && blank(f.category_group)) e.category_group = '대분류 코드를 입력해 주세요.'
  if (blank(f.category_name)) e.category_name = '대분류 명칭을 입력해 주세요.'
  // The screen spec says "no reason" for the in-use flag, but PATCH is_active=false needs one (API wins, recorded in RESULT).
  if (mode === 'edit' && wasActive && !f.is_active && blank(f.reason)) e.reason = '사용여부를 미사용으로 바꾸려면 사유를 입력해 주세요.'
  return e
}
/** `category_code` is not on the screen: by seed convention it equals `category_group` (DDL 18), so one code field serves both. */
export function categoryCreateBody(f: CategoryForm) {
  const code = f.category_group.trim()
  const description = opt(f.description)
  return { category_group: code, category_code: code, category_name: f.category_name.trim(), ...(description ? { description } : {}) }
}
export function categoryPatch(before: CodeCategory, f: CategoryForm): Record<string, unknown> {
  const p: Record<string, unknown> = {}
  if (f.category_name.trim() !== before.category_name) p.category_name = f.category_name.trim()
  if (f.description.trim() !== (before.description ?? '')) p.description = f.description.trim()
  if (f.is_active !== before.is_active) {
    p.is_active = f.is_active
    if (!f.is_active) p.reason = f.reason.trim()
  }
  return p
}

export interface DetailForm {
  detail_code: string
  detail_name: string
  parent_detail_id: string
  review_status: ReviewStatus
}
export const emptyDetail = (): DetailForm => ({ detail_code: '', detail_name: '', parent_detail_id: '', review_status: 'DRAFT' })

export function validateDetail(f: DetailForm, mode: 'create' | 'edit', group: string): FormErrors {
  const e: FormErrors = {}
  if (mode === 'create') {
    if (blank(f.detail_code)) e.detail_code = '상세코드를 입력해 주세요.'
    else if (group === CULTIVATION_GROUP && hasHyphen(f.detail_code)) e.detail_code = HYPHEN_HELP
  }
  if (blank(f.detail_name)) e.detail_name = '상세코드명을 입력해 주세요.'
  return e
}
export function detailCreateBody(f: DetailForm, categoryId: string) {
  return {
    category_id: categoryId,
    ...(f.parent_detail_id ? { parent_detail_id: f.parent_detail_id } : {}),
    detail_code: f.detail_code.trim(),
    detail_name: f.detail_name.trim(),
  }
}
/** detail_code is immutable (FR-MASTER-05) and never part of a PATCH. */
export function detailPatch(before: CodeDetail, f: DetailForm): Record<string, unknown> {
  const p: Record<string, unknown> = {}
  if (f.detail_name.trim() !== before.detail_name) p.detail_name = f.detail_name.trim()
  if (f.review_status !== before.review_status) p.review_status = f.review_status
  return p
}

export interface CropForm {
  crop_code: string
  name: string
  category_detail_id: string
}
export const emptyCrop = (): CropForm => ({ crop_code: '', name: '', category_detail_id: '' })

export function validateCrop(f: CropForm, mode: 'create' | 'edit'): FormErrors {
  const e: FormErrors = {}
  if (mode === 'create') {
    const c = f.crop_code.trim()
    if (c === '') e.crop_code = '작물코드를 입력해 주세요.'
    else if (hasHyphen(c)) e.crop_code = HYPHEN_HELP
    else if (!(CROP_CODES as readonly string[]).includes(c)) e.crop_code = `작물코드는 ${CROP_CODES.join(' / ')} 중 하나여야 합니다.`
  }
  if (blank(f.name)) e.name = '작물명을 입력해 주세요.'
  if (blank(f.category_detail_id)) e.category_detail_id = '작물 대분류를 선택해 주세요.'
  return e
}
export const cropCreateBody = (f: CropForm) => ({ crop_code: f.crop_code.trim(), name: f.name.trim(), category_detail_id: f.category_detail_id })
export function cropPatch(before: Crop, f: CropForm): Record<string, unknown> {
  const p: Record<string, unknown> = {}
  if (f.name.trim() !== before.name) p.name = f.name.trim()
  if (f.category_detail_id !== (before.category_detail_id ?? '')) p.category_detail_id = f.category_detail_id
  return p
}

export interface VarietyForm {
  variety_code: string
  variety_name: string
  confidence_level: Confidence | ''
  review_status: ReviewStatus
}
export const emptyVariety = (): VarietyForm => ({ variety_code: '', variety_name: '', confidence_level: 'C', review_status: 'DRAFT' })

export function validateVariety(f: VarietyForm, mode: 'create' | 'edit'): FormErrors {
  const e: FormErrors = {}
  if (mode === 'create') {
    if (blank(f.variety_code)) e.variety_code = '품종코드를 입력해 주세요.'
    else if (hasHyphen(f.variety_code)) e.variety_code = HYPHEN_HELP
  }
  if (blank(f.variety_name)) e.variety_name = '품종명을 입력해 주세요.'
  if (f.confidence_level === '') e.confidence_level = '신뢰등급을 선택해 주세요.'
  return e
}
/** `attributes` is required by the API but is not a screen field: an empty object is sent (documented gap). */
export const varietyCreateBody = (f: VarietyForm) => ({
  variety_code: f.variety_code.trim(),
  variety_name: f.variety_name.trim(),
  confidence_level: f.confidence_level,
  review_status: f.review_status,
  attributes: {},
})
export function varietyPatch(before: Variety, f: VarietyForm): Record<string, unknown> {
  const p: Record<string, unknown> = {}
  if (f.variety_name.trim() !== before.variety_name) p.variety_name = f.variety_name.trim()
  if (f.confidence_level !== (before.confidence_level ?? '')) p.confidence_level = f.confidence_level
  if (f.review_status !== before.review_status) p.review_status = f.review_status
  return p
}

export interface WorkCodeForm {
  work_code: string
  work_name: string
  work_area_detail_id: string
  growth_stage_detail_id: string
}
export const emptyWorkCode = (): WorkCodeForm => ({ work_code: '', work_name: '', work_area_detail_id: '', growth_stage_detail_id: '' })

export function validateWorkCode(f: WorkCodeForm): FormErrors {
  const e: FormErrors = {}
  if (blank(f.work_code)) e.work_code = '작업코드를 입력해 주세요.'
  if (blank(f.work_name)) e.work_name = '작업명을 입력해 주세요.'
  if (blank(f.work_area_detail_id)) e.work_area_detail_id = '작업영역을 선택해 주세요.'
  // The spec calls the growth stage optional, but POST /work-codes requires it (WO-101): required here, recorded in RESULT.
  if (blank(f.growth_stage_detail_id)) e.growth_stage_detail_id = '생육단계를 선택해 주세요.'
  return e
}
export const workCodeCreateBody = (f: WorkCodeForm) => ({
  work_code: f.work_code.trim(),
  work_name: f.work_name.trim(),
  work_area_detail_id: f.work_area_detail_id,
  growth_stage_detail_id: f.growth_stage_detail_id,
})
export function workCodePatch(before: WorkCode, f: WorkCodeForm): Record<string, unknown> {
  const p: Record<string, unknown> = {}
  if (f.work_code.trim() !== before.work_code) p.work_code = f.work_code.trim()
  if (f.work_name.trim() !== before.work_name) p.work_name = f.work_name.trim()
  if (f.work_area_detail_id !== (before.work_area_detail_id ?? '')) p.work_area_detail_id = f.work_area_detail_id
  if (f.growth_stage_detail_id !== (before.growth_stage_detail_id ?? '')) p.growth_stage_detail_id = f.growth_stage_detail_id
  return p
}

export interface SourceForm {
  source_org: string
  source_name: string
  source_url: string
  license_type: string
  review_status: SourceStatus
}
export const emptySource = (): SourceForm => ({ source_org: '', source_name: '', source_url: '', license_type: '', review_status: 'PENDING_REVIEW' })

export function validateSource(f: SourceForm): FormErrors {
  const e: FormErrors = {}
  if (blank(f.source_org)) e.source_org = '제공기관을 입력해 주세요.'
  if (blank(f.source_name)) e.source_name = '데이터명을 입력해 주세요.'
  // POST /data-sources requires both (WO-102 B7) although the screen table has no source_url and calls license_type optional.
  if (blank(f.source_url)) e.source_url = '출처 URL을 입력해 주세요.'
  if (blank(f.license_type)) e.license_type = '라이선스 유형을 입력해 주세요.'
  return e
}
/** Core subset (kept as it was): the Extended fields are handled by the *Ext functions below since WO-427 (FR-DATASRC-01). */
export const sourceCreateBody = (f: SourceForm) => ({
  source_org: f.source_org.trim(),
  source_name: f.source_name.trim(),
  source_url: f.source_url.trim(),
  license_type: f.license_type.trim(),
  review_status: f.review_status,
})

// ---- data source, Extended (FR-DATASRC-01, WO-427; API spec Extended v1.10 section 7, RESULT-WO-410) -----------------------------------------------------
/** The Extended registration form: usage scope, checked date and restriction are required from Extended on (the API answers 400 without them). */
export interface SourceFormExt extends SourceForm {
  usage_scope: string
  checked_at: string
  restriction_note: string
}
export const emptySourceExt = (): SourceFormExt => ({ ...emptySource(), usage_scope: '', checked_at: '', restriction_note: '' })
const isDate = (v: string) => /^\d{4}-\d{2}-\d{2}$/.test(v) && !Number.isNaN(Date.parse(v))
const isHttpUrl = (v: string) => /^https?:\/\/[^\s/]+\S*$/.test(v.trim())

/** `today` = YYYY-MM-DD in Asia/Seoul: a checked date (확인일) is PastOnly. */
export function validateSourceExt(f: SourceFormExt, today: string): FormErrors {
  const e = validateSource(f)
  if (!e.source_url && !isHttpUrl(f.source_url)) e.source_url = '출처 URL은 http:// 또는 https://로 시작하는 주소여야 합니다.'
  if (blank(f.usage_scope)) e.usage_scope = '이용범위를 입력해 주세요.'
  if (blank(f.checked_at)) e.checked_at = '확인일을 입력해 주세요.'
  else if (!isDate(f.checked_at)) e.checked_at = '확인일은 YYYY-MM-DD 날짜로 입력해 주세요.'
  else if (f.checked_at > today) e.checked_at = '확인일은 오늘 이후로 정할 수 없습니다.'
  if (blank(f.restriction_note)) e.restriction_note = '제한사항을 입력해 주세요.'
  return e
}
export const sourceCreateBodyExt = (f: SourceFormExt) => ({
  ...sourceCreateBody(f),
  usage_scope: f.usage_scope.trim(),
  checked_at: f.checked_at,
  restriction_note: f.restriction_note.trim(),
})

/** What a re-check edits: the license, the three Extended fields and the review status (the organisation, the name and the URL are not changeable). */
export interface SourceEditForm {
  license_type: string
  usage_scope: string
  checked_at: string
  restriction_note: string
  review_status: SourceStatus
}
export const sourceEditFormOf = (s: DataSource): SourceEditForm => ({ license_type: s.license_type ?? '', usage_scope: s.usage_scope ?? '', checked_at: s.checked_at?.slice(0, 10) ?? '', restriction_note: s.restriction_note ?? '', review_status: s.review_status })
export function validateSourceEdit(f: SourceEditForm, today: string): FormErrors {
  const e: FormErrors = {}
  if (blank(f.license_type)) e.license_type = '라이선스 유형을 입력해 주세요.'
  if (blank(f.usage_scope)) e.usage_scope = '이용범위를 입력해 주세요.'
  if (blank(f.checked_at)) e.checked_at = '확인일을 입력해 주세요.'
  else if (!isDate(f.checked_at)) e.checked_at = '확인일은 YYYY-MM-DD 날짜로 입력해 주세요.'
  else if (f.checked_at > today) e.checked_at = '확인일은 오늘 이후로 정할 수 없습니다.'
  if (blank(f.restriction_note)) e.restriction_note = '제한사항을 입력해 주세요.'
  return e
}
/** Only the fields that changed (an omitted field stays as it is on the server; an empty one would be a 400). */
export function sourcePatchOf(before: DataSource, f: SourceEditForm): Record<string, unknown> {
  const p: Record<string, unknown> = {}
  if (f.license_type.trim() !== (before.license_type ?? '')) p.license_type = f.license_type.trim()
  if (f.usage_scope.trim() !== (before.usage_scope ?? '')) p.usage_scope = f.usage_scope.trim()
  if (f.checked_at !== (before.checked_at?.slice(0, 10) ?? '')) p.checked_at = f.checked_at
  if (f.restriction_note.trim() !== (before.restriction_note ?? '')) p.restriction_note = f.restriction_note.trim()
  if (f.review_status !== before.review_status) p.review_status = f.review_status
  return p
}
const SOURCE_FIELD_LABEL: Record<string, string> = { license_type: '라이선스 유형', usage_scope: '이용범위', checked_at: '확인일', restriction_note: '제한사항', review_status: '검토상태' }
/** Before/after rows of the re-check dialog (정정 사유 모달). */
export function sourceChangeRows(before: DataSource, patch: Record<string, unknown>): Array<{ field: string; label: string; before: string; after: string }> {
  const cur = before as unknown as Record<string, unknown>
  const show = (k: string, v: unknown): string => {
    if (v === null || v === undefined || v === '') return '없음'
    if (k === 'review_status') return SOURCE_STATUS_LABEL[v as SourceStatus] ?? String(v)
    if (k === 'checked_at') return String(v).slice(0, 10)
    return String(v)
  }
  return Object.keys(SOURCE_FIELD_LABEL)
    .filter((k) => k in patch)
    .map((k) => ({ field: k, label: SOURCE_FIELD_LABEL[k], before: show(k, cur[k]), after: show(k, patch[k]) }))
}

// ---- history ---------------------------------------------------------------------------------------------------------------

const ACTION_LABEL: Record<string, string> = { CREATE: '등록', UPDATE: '수정', CANCEL: '사용 중지', DEACTIVATE: '사용 중지' }
export const actionLabel = (a: string): string => ACTION_LABEL[a] ?? a

const FIELD_LABEL: Record<string, string> = {
  detail_name: '상세코드명',
  review_status: '검토상태',
  is_active: '사용여부',
  confidence_level: '신뢰등급',
}
const fmt = (k: string, v: unknown): string => {
  if (v === null || v === undefined) return '없음'
  if (k === 'is_active') return v ? '사용' : '사용 중지'
  if (k === 'review_status' && typeof v === 'string') return reviewLabel(v as ReviewStatus)
  return String(v)
}
/** "상세코드명: 일반 → 일반이앙" lines for the fields that differ (display-name history, FR-MASTER-04/05). */
export function historyChanges(e: AuditEntry): string[] {
  const after = e.after_value ?? {}
  const before = e.before_value ?? {}
  if (e.action_type === 'CREATE') return [`상세코드명: ${fmt('detail_name', after.detail_name)}`]
  return Object.keys(FIELD_LABEL)
    .filter((k) => k in after && before[k] !== after[k])
    .map((k) => `${FIELD_LABEL[k]}: ${fmt(k, before[k])} → ${fmt(k, after[k])}`)
}
