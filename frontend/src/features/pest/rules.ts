// @trace FR-PEST-01 FR-PEST-02 FR-PEST-03
// Pure rules of the pest screens (SCR-PEST-M-01 mobile input, SCR-PEST-01 PC list and correction, SCR-PEST-02 AI advice review): the client check of the form, the
// request bodies, the photo limits (ADR-0150), the review rules (ADR-0056, ADR-0103 #5), the marking of unreviewed agrochemical values (FR-PEST-03) and the
// unsent-input draft. The server judges every rule again (API spec Extended v1.10 section 2); this file only gives the answer the user needs before a request.
import { todayKst } from '@/features/work_plan/rules'
import type { AiTag, Channel, PestRecord, ReviewStatus, Severity } from './types'

export { todayKst }

export const SEVERITIES: readonly Severity[] = ['LOW', 'MEDIUM', 'HIGH']
export const SEVERITY_LABEL: Record<Severity, string> = { LOW: '낮음', MEDIUM: '보통', HIGH: '높음' }
export const FIELDS = ['pest_detail_id', 'occurred_date', 'severity_level', 'damaged_area_m2', 'action_taken'] as const
export type FieldName = (typeof FIELDS)[number]

/** Text of the five inputs as typed. */
export interface FormValues {
  pest_detail_id: string
  occurred_date: string
  severity_level: Severity | ''
  damaged_area_m2: string
  action_taken: string
}
export const blankForm = (today: string): FormValues => ({ pest_detail_id: '', occurred_date: today, severity_level: '', damaged_area_m2: '', action_taken: '' })
export const formFromRecord = (r: Pick<PestRecord, 'pest_detail_id' | 'occurred_date' | 'severity_level' | 'damaged_area_m2' | 'action_taken'>): FormValues => ({
  pest_detail_id: r.pest_detail_id,
  occurred_date: r.occurred_date,
  severity_level: r.severity_level,
  damaged_area_m2: r.damaged_area_m2 === null ? '' : String(r.damaged_area_m2),
  action_taken: r.action_taken ?? '',
})

/** Area text -> number; null when blank; NaN when it is not a finite number >= 0. */
export function parseArea(text: string): number | null {
  const t = text.replace(/,/g, '').trim()
  if (t === '') return null
  const n = Number(t)
  return Number.isFinite(n) && n >= 0 ? n : Number.NaN
}

const realDate = (s: string): boolean => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return false
  const d = new Date(`${s}T00:00:00Z`)
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === s
}

export function validateForm(f: FormValues, today: string): Partial<Record<FieldName, string>> {
  const e: Partial<Record<FieldName, string>> = {}
  if (!f.pest_detail_id) e.pest_detail_id = '병해충을 선택해 주세요.'
  if (!f.occurred_date) e.occurred_date = '발생일을 입력해 주세요.'
  else if (!realDate(f.occurred_date)) e.occurred_date = '발생일을 날짜 형식(YYYY-MM-DD)으로 입력해 주세요.'
  else if (f.occurred_date > today) e.occurred_date = '발생일은 오늘 이후일 수 없습니다.'
  if (!SEVERITIES.includes(f.severity_level as Severity)) e.severity_level = '발생정도를 선택해 주세요.'
  if (Number.isNaN(parseArea(f.damaged_area_m2))) e.damaged_area_m2 = '피해면적은 0 이상이어야 합니다.'
  return e
}

export function toCreateBody(cropCycleId: string, f: FormValues): Record<string, unknown> {
  const body: Record<string, unknown> = { crop_cycle_id: cropCycleId, pest_detail_id: f.pest_detail_id, occurred_date: f.occurred_date, severity_level: f.severity_level }
  const area = parseArea(f.damaged_area_m2)
  if (area !== null && !Number.isNaN(area)) body.damaged_area_m2 = area
  const action = f.action_taken.trim()
  if (action !== '') body.action_taken = action
  return body
}

/** Correction body: only what changed + the reason + the version read; null when nothing changed. */
export function toPatchBody(rec: PestRecord, f: FormValues, reason: string): Record<string, unknown> | null {
  const body: Record<string, unknown> = {}
  if (f.pest_detail_id !== rec.pest_detail_id) body.pest_detail_id = f.pest_detail_id
  if (f.occurred_date !== rec.occurred_date) body.occurred_date = f.occurred_date
  if (f.severity_level !== rec.severity_level) body.severity_level = f.severity_level
  const area = parseArea(f.damaged_area_m2)
  if ((area === null ? null : area) !== rec.damaged_area_m2) body.damaged_area_m2 = area
  const action = f.action_taken.trim()
  if (action !== (rec.action_taken ?? '')) body.action_taken = action === '' ? null : action
  if (Object.keys(body).length === 0) return null
  body.reason = reason.trim()
  if (rec.updated_at) body.expected_updated_at = rec.updated_at
  return body
}

// ---- photos (ADR-0150: 5 in all, 3 from the PC) -----------------------------------------------------------------------------------------------------
export const MAX_PHOTOS = 5
export const MAX_PC_PHOTOS = 3
export const MAX_PHOTO_BYTES = 10 * 1024 * 1024

export function photoLimits(photos: ReadonlyArray<{ upload_channel: Channel }>, channel: Channel): { total: number; pc: number; canAdd: boolean; reason: string } {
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

// ---- AI advice display (NFR-PEST-01, FR-PEST-03) ----------------------------------------------------------------------------------------------------
export const REFERENCE_ONLY_BANNER = '참고용 — 확정 진단·처방이 아닙니다'
export const DISCLAIMER_FALLBACK =
  '이 내용은 AI가 만든 참고용 조언이며 확정 진단이나 방제 지시가 아닙니다. 농약·비료의 제품명·성분·용량·희석배율은 공식 자료 또는 농업기술센터의 확인을 거치기 전에는 확정값으로 사용하지 마세요.'
export const REVIEW_STATUS_LABEL: Record<ReviewStatus, string> = {
  DRAFT: '초안',
  OFFICIAL_SOURCE_REQUIRED: '공식 근거 필요',
  LOCAL_CENTER_REVIEW_REQUIRED: '농업기술센터 검토 필요',
  REVIEWED: '검토 완료',
}
const REVIEW_ICON: Record<ReviewStatus, string> = { DRAFT: 'ⓘ', OFFICIAL_SOURCE_REQUIRED: '⚠', LOCAL_CENTER_REVIEW_REQUIRED: '⚠', REVIEWED: '✔' }
/** Icon + text, never colour alone (spec 0.7). Only REVIEWED is a confirmed state. */
export const reviewBadge = (s: ReviewStatus): { label: string; icon: string; confirmed: boolean } => ({ label: REVIEW_STATUS_LABEL[s], icon: REVIEW_ICON[s], confirmed: s === 'REVIEWED' })

/** Splits the advice text at every tagged value so the screen can mark it ('미검토' until REVIEWED). */
export function segmentAdvice(text: string, tags: ReadonlyArray<Pick<AiTag, 'text'>>): Array<{ text: string; flagged: boolean }> {
  const needles = [...new Set(tags.map((t) => t.text).filter((t) => t !== ''))]
  const out: Array<{ text: string; flagged: boolean }> = []
  let pos = 0
  let plain = ''
  while (pos < text.length) {
    let best = -1
    let len = 0
    for (const n of needles) {
      const i = text.indexOf(n, pos)
      if (i !== -1 && (best === -1 || i < best || (i === best && n.length > len))) {
        best = i
        len = n.length
      }
    }
    if (best === -1) {
      plain += text.slice(pos)
      break
    }
    plain += text.slice(pos, best)
    if (plain !== '') out.push({ text: plain, flagged: false })
    plain = ''
    out.push({ text: text.slice(best, best + len), flagged: true })
    pos = best + len
  }
  if (plain !== '') out.push({ text: plain, flagged: false })
  return out
}

// ---- review (SCR-PEST-02) ------------------------------------------------------------------------------------------------------------------------------
export const REVIEW_TARGETS: readonly ReviewStatus[] = ['OFFICIAL_SOURCE_REQUIRED', 'LOCAL_CENTER_REVIEW_REQUIRED', 'REVIEWED']
export const OWN_REQUEST_REASON = '본인이 요청한 AI 조언은 검토할 수 없습니다. 요청자와 검토자는 달라야 합니다.'
export const CLOSED_REVIEW_REASON = '마감된 기간의 기록이라 검토할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요.'

export function reviewAction(a: { canApprove: boolean; requestedBy: string | null; meId: string | null; closed: boolean; status: string }): { visible: boolean; enabled: boolean; reason: string } {
  if (!a.canApprove) return { visible: false, enabled: false, reason: '' }
  if (a.requestedBy !== null && a.meId !== null && a.requestedBy === a.meId) return { visible: true, enabled: false, reason: OWN_REQUEST_REASON }
  if (a.closed) return { visible: true, enabled: false, reason: CLOSED_REVIEW_REASON }
  return { visible: true, enabled: true, reason: '' }
}

export interface ReviewValues {
  target: ReviewStatus
  reason: string
  institution: string
  document_name: string
  confirmed_date: string
}
export function validateReview(v: ReviewValues, today: string): Partial<Record<'reason' | 'institution' | 'document_name' | 'confirmed_date', string>> {
  const e: Partial<Record<'reason' | 'institution' | 'document_name' | 'confirmed_date', string>> = {}
  if (v.reason.trim() === '') e.reason = '사유를 입력해 주세요.'
  if (v.target === 'REVIEWED') {
    if (v.institution.trim() === '') e.institution = '기관명을 입력해 주세요.'
    if (v.document_name.trim() === '') e.document_name = '자료명을 입력해 주세요.'
    if (v.confirmed_date === '') e.confirmed_date = '확인일을 입력해 주세요.'
    else if (!realDate(v.confirmed_date)) e.confirmed_date = '확인일을 날짜 형식으로 입력해 주세요.'
    else if (v.confirmed_date > today) e.confirmed_date = '확인일은 오늘 이후일 수 없습니다.'
  }
  return e
}
export function buildReviewBody(v: ReviewValues, expectedUpdatedAt: string | null): Record<string, unknown> {
  const body: Record<string, unknown> = { review_status: v.target, reason: v.reason.trim() }
  if (v.target === 'REVIEWED') body.source_ref = { institution: v.institution.trim(), document_name: v.document_name.trim(), confirmed_date: v.confirmed_date }
  if (expectedUpdatedAt) body.expected_updated_at = expectedUpdatedAt
  return body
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
const draftKey = (k: string) => `pest-draft:${k}`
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
    const f = v.form as Partial<FormValues>
    const form: FormValues = {
      pest_detail_id: typeof f.pest_detail_id === 'string' ? f.pest_detail_id : '',
      occurred_date: typeof f.occurred_date === 'string' ? f.occurred_date : '',
      severity_level: SEVERITIES.includes(f.severity_level as Severity) ? (f.severity_level as Severity) : '',
      damaged_area_m2: typeof f.damaged_area_m2 === 'string' ? f.damaged_area_m2 : '',
      action_taken: typeof f.action_taken === 'string' ? f.action_taken : '',
    }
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

/** Short author label: the user himself is '나'; the API gives ids only. */
export const authorLabel = (createdBy: string | null, meId: string | null): string => (!createdBy ? '-' : createdBy === meId ? '나' : '다른 작성자')
export const formatArea = (n: number | null): string => (n === null ? '-' : n.toLocaleString('ko-KR', { maximumFractionDigits: 3 }))
