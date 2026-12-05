// @trace FR-WORK-05 FR-WORK-06 FR-WORK-07 FR-WORK-08 FR-WORK-10
// Pure rules of SCR-WORK-01/02 (screen design Core v1.33 + API Core v1.26 section 5): labels, which actions are visible/enabled
// (ADR-0057/0061: no permission = hidden, impossible now = visible but disabled with the reason), the correction form -> PATCH body,
// the sync-conflict rows (ADR-0148), photo limits and file checks (ADR-0150, ADR-0087). The server stays the final judge of every rule.
import type { Cascade, ConflictEntry, Photo, PlanComparison, WorkLog } from './types'

export const MAX_PHOTOS = 5
export const MAX_PC_PHOTOS = 3
export const MAX_PHOTO_BYTES = 10 * 1024 * 1024
export const MAX_DETAILS = 2000
export const MAX_CATEGORY = 100
export const MAX_REASON = 500

export const CLOSED_REASON = '마감된 기간의 기록이라 정정·취소할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도해 주세요(재오픈 요청 절차).'
export const CANCELLED_REASON = '취소된 기록은 정정·취소할 수 없습니다.'

// ---- labels -------------------------------------------------------------------------------------------------------
export const SYNC_LABEL: Record<string, string> = { SYNCED: '동기화 완료', SYNC_PENDING: '동기화 대기', LOCAL_SAVED: '로컬 저장', SYNC_FAILED: '충돌 검토 대기' }
export const syncLabel = (s: string): string => SYNC_LABEL[s] ?? s
export const SYNC_FILTER: Array<[string, string]> = [
  ['', '전체'],
  ['SYNC_FAILED', '충돌 검토 대기(동기화 실패)'],
  ['SYNC_PENDING', '동기화 대기'],
  ['LOCAL_SAVED', '로컬 저장'],
  ['SYNCED', '동기화 완료'],
]

const FIELD_LABEL: Record<string, string> = {
  details: '작업내용',
  category: '분류',
  extra_data: '추가 정보',
  work_plan_id: '작업계획',
  actual_qty: '실적 작업량',
  actual_unit: '실적 단위',
  is_exception_work: '계획 외 작업',
}
export const fieldLabel = (name: string): string => FIELD_LABEL[name] ?? name

const num = (n: number): string => n.toLocaleString('ko-KR', { maximumFractionDigits: 3 })
export function quantityText(qty: number | null | undefined, unit: string | null | undefined): string {
  if (qty === null || qty === undefined) return '-'
  return `${num(qty)}${unit ? ` ${unit}` : ''}`
}
export function achievementText(c: PlanComparison | null): string {
  if (c === null) return '계획 외 작업'
  if (c.achievement_pct === null) return '비교할 실적이 없습니다(단위가 다르거나 실적 없음)'
  return `${num(c.achievement_pct)}% (실적 ${num(c.actual_total_qty ?? 0)} / 계획 ${quantityText(c.target_quantity, c.target_unit)})`
}

/** `YYYY-MM-DD HH:mm` in Korea time (the farm's clock). */
export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const parts = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(d)
  const g = (t: string) => parts.find((p) => p.type === t)?.value ?? ''
  return `${g('year')}-${g('month')}-${g('day')} ${g('hour')}:${g('minute')}`
}

// ---- actions ------------------------------------------------------------------------------------------------------
export interface ActionState {
  visible: boolean
  enabled: boolean
  reason: string
}
const HIDDEN: ActionState = { visible: false, enabled: false, reason: '' }
const ON: ActionState = { visible: true, enabled: true, reason: '' }
const off = (reason: string): ActionState => ({ visible: true, enabled: false, reason })

export function logActions(log: Pick<WorkLog, 'cancelled_at' | 'sync_conflict_data'>, o: { canUpdate: boolean; closed: boolean }): { edit: ActionState; cancel: ActionState; resolve: ActionState } {
  if (!o.canUpdate) return { edit: HIDDEN, cancel: HIDDEN, resolve: HIDDEN }
  const blocked = log.cancelled_at ? CANCELLED_REASON : o.closed ? CLOSED_REASON : ''
  const state = (): ActionState => (blocked ? off(blocked) : ON)
  return { edit: state(), cancel: log.cancelled_at ? off('이미 취소된 기록입니다.') : state(), resolve: log.sync_conflict_data ? state() : HIDDEN }
}

// ---- correction form (SCR-WORK-01 field table: details, category, change_reason) -------------------------------------
export interface EditForm {
  details: string
  category: string
  reason: string
}
export const editFormOf = (log: Pick<WorkLog, 'details' | 'category'>): EditForm => ({ details: log.details ?? '', category: log.category ?? '', reason: '' })

export interface Change {
  field: 'details' | 'category'
  label: string
  before: string
  after: string
}
export function changedFields(f: EditForm, log: Pick<WorkLog, 'details' | 'category'>): Change[] {
  const out: Change[] = []
  for (const field of ['details', 'category'] as const) {
    const before = log[field] ?? ''
    const after = f[field].trim()
    if (after !== before.trim()) out.push({ field, label: fieldLabel(field), before, after })
  }
  return out
}
export function validateEdit(f: EditForm, log: Pick<WorkLog, 'details' | 'category'>, conflictFields: readonly string[]): Record<string, string> {
  const e: Record<string, string> = {}
  const changes = changedFields(f, log)
  for (const c of changes) {
    if (c.after === '') e[c.field] = `${c.label}을(를) 비울 수 없습니다. 내용을 지우는 정정은 지원하지 않습니다.`
    else if (c.field === 'details' && c.after.length > MAX_DETAILS) e.details = `작업내용은 ${MAX_DETAILS}자 이내로 입력해 주세요.`
    else if (c.field === 'category' && c.after.length > MAX_CATEGORY) e.category = `분류는 ${MAX_CATEGORY}자 이내로 입력해 주세요.`
    else if (conflictFields.includes(c.field)) e[c.field] = '동기화 충돌 해결 후 정정할 수 있습니다. 먼저 충돌을 해결해 주세요.'
  }
  const reason = f.reason.trim()
  if (reason === '') e.reason = '정정 사유를 입력해 주세요.'
  else if (reason.length > MAX_REASON) e.reason = `정정 사유는 ${MAX_REASON}자 이내로 입력해 주세요.`
  if (changes.length === 0) e._form = '바꾼 값이 없습니다. 작업내용이나 분류를 고쳐 주세요.'
  return e
}
/** PATCH /work-logs/{id}: only what changed (partial update) + the mandatory reason + the optimistic-lock stamp. */
export function buildPatch(f: EditForm, log: Pick<WorkLog, 'details' | 'category' | 'updated_at'>): Record<string, unknown> {
  const body: Record<string, unknown> = {}
  for (const c of changedFields(f, log)) body[c.field] = c.after
  body.reason = f.reason.trim()
  if (log.updated_at) body.expected_updated_at = log.updated_at
  return body
}

// ---- sync conflict (ADR-0148) -----------------------------------------------------------------------------------
export interface ConflictRow {
  field: string
  label: string
  local: string
  server: string
}
function shown(v: unknown): string {
  if (v === null || v === undefined) return '(없음)'
  if (typeof v === 'string') return v === '' ? '(빈 값)' : v
  if (typeof v === 'number' || typeof v === 'boolean') return String(v)
  return JSON.stringify(v)
}
export function conflictRows(data: Record<string, ConflictEntry> | null): ConflictRow[] {
  if (!data) return []
  return Object.entries(data).map(([field, e]) => ({ field, label: fieldLabel(field), local: shown(e.local), server: shown(e.server) }))
}
export const conflictFieldNames = (data: Record<string, ConflictEntry> | null): string[] => (data ? Object.keys(data) : [])

// ---- cancel cascade ---------------------------------------------------------------------------------------------
export function cascadeText(c: Cascade): string {
  const parts: string[] = []
  if (c.materials > 0) parts.push(`자재 투입 ${c.materials}건`)
  if (c.labor > 0) parts.push(`인력 투입 ${c.labor}건`)
  if (c.equipment > 0) parts.push(`장비 사용 ${c.equipment}건`)
  if (c.photos > 0) parts.push(`사진 ${c.photos}장`)
  const back = '완료 처리된 작업계획을 예정으로 되돌렸습니다.'
  if (parts.length === 0) return c.plan_reverted ? back : '함께 취소할 투입·사진이 없었습니다.'
  return `${parts.join(', ')}도 함께 취소했${c.plan_reverted ? `고, ${back}` : '습니다.'}`
}

// ---- photos (ADR-0150: PC 3, total 5; ADR-0087: jpeg/png/heic, 10MB) --------------------------------------------------
export interface PhotoLimits {
  total: number
  pc: number
  canAdd: boolean
  reason: string
}
export function photoLimits(photos: Pick<Photo, 'upload_channel'>[]): PhotoLimits {
  const total = photos.length
  const pc = photos.filter((p) => p.upload_channel === 'PC').length
  if (total >= MAX_PHOTOS) return { total, pc, canAdd: false, reason: `사진은 작업일지당 모바일·PC 합산 최대 ${MAX_PHOTOS}장입니다. 기존 사진을 취소하면 추가할 수 있습니다.` }
  if (pc >= MAX_PC_PHOTOS) return { total, pc, canAdd: false, reason: `PC에서는 최대 ${MAX_PC_PHOTOS}장까지 등록할 수 있습니다. 더 올리려면 기존 PC 사진을 취소하거나 모바일에서 등록해 주세요.` }
  return { total, pc, canAdd: true, reason: '' }
}
const EXT = /\.(jpe?g|png|heic|heif)$/i
const TYPE = /^image\/(jpeg|png|heic|heif)$/i
export function validatePhotoFile(f: { name: string; type: string; size: number }): string {
  if (!EXT.test(f.name) && !TYPE.test(f.type)) return 'jpeg·png·heic 형식의 사진만 등록할 수 있습니다.'
  if (f.size <= 0) return '비어 있는 파일입니다. 다른 사진을 선택해 주세요.'
  if (f.size > MAX_PHOTO_BYTES) return '사진은 장당 10MB 이하여야 합니다.'
  return ''
}
export function photoCancelAction(p: Pick<Photo, 'created_by'>, o: { meId: string | null; logUserId: string | null; closed: boolean; logCancelled: boolean }): ActionState {
  const mine = o.meId !== null && (p.created_by === o.meId || o.logUserId === o.meId)
  if (!mine) return off('일지 작성자 또는 사진 등록자만 사진을 취소할 수 있습니다.')
  if (o.logCancelled) return off('취소된 작업일지의 사진은 따로 취소할 수 없습니다.')
  if (o.closed) return off(CLOSED_REASON)
  return ON
}
