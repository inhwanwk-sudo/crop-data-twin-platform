// @trace FR-PEST-01 FR-PEST-02 FR-PEST-03 FR-PEST-04
// Response shapes of the pest-log and AI-advice API (API spec Extended v1.10 section 2; backend WO-402 / WO-403, qa-checked in WO-416). Parsed strictly at the
// boundary: an unknown review status is refused instead of being shown as a confirmed advice. There is no money key in any of these bodies (FR-AUTH-04).
type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export type Severity = 'LOW' | 'MEDIUM' | 'HIGH'
export type ReviewStatus = 'DRAFT' | 'OFFICIAL_SOURCE_REQUIRED' | 'LOCAL_CENTER_REVIEW_REQUIRED' | 'REVIEWED'
export type Confidence = 'A' | 'B' | 'C'
export type Channel = 'MOBILE' | 'PC'

export interface PestPhoto {
  file_id: string
  upload_channel: Channel
  description: string | null
  created_at: string | null
  created_by: string | null
}
export interface SourceRef {
  institution: string
  document_name: string
  confirmed_date: string
}
export interface AiTag {
  code: string
  path: string | null
  kind: string | null
  text: string
  is_confirmed_value: boolean
  label: string
}
/** One AI advice as every AI surface shows it (full advice, or the summary of a pest-log detail). */
export interface AiView {
  response_id: string
  summary: string
  causes: string[]
  checks: string[]
  confidence_level: Confidence | null
  review_status: ReviewStatus
  tags: AiTag[]
  review_source: SourceRef | null
  disclaimer: string
  is_reference_only: boolean
  has_unreviewed_values: boolean
  requested_by: string | null
  created_at: string | null
  updated_at: string | null
  reused: boolean
  pest_log_id?: string | null
}
export interface PestRecord {
  pest_log_id: string
  crop_cycle_id: string
  field_id: string | null
  pest_detail_id: string
  pest_detail_name: string
  pest_category_name: string | null
  occurred_date: string
  severity_level: Severity
  damaged_area_m2: number | null
  action_taken: string | null
  ai_response_id: string | null
  has_ai: boolean
  photo_count: number
  photos: PestPhoto[]
  ai_advice: AiView | null
  created_by: string | null
  updated_at: string | null
  cancelled: boolean
}
export interface PestList {
  items: PestRecord[]
  total: number
  limit: number
  offset: number
}
export interface HistoryItem {
  previous_status: string | null
  new_status: string | null
  reviewer_role: string | null
  reason: string | null
  source_ref: SourceRef | null
  changed_at: string | null
}
export interface PendingItem {
  target_id: string
  title: string
  crop_cycle_id: string
  requested_at: string | null
  requested_by: string | null
}
export interface CycleOption {
  crop_cycle_id: string
  status: string
}
export interface PestTypeOption {
  detail_id: string
  detail_code: string
  detail_name: string
  parent_id: string | null
}
export interface PestTypeGroup {
  group_id: string
  group_name: string
  options: PestTypeOption[]
}

const str = (o: Obj, k: string, what: string): string => {
  const v = o[k]
  if (typeof v !== 'string' || v === '') throw new Error(`${what}: ${k} is missing`)
  return v
}
const optStr = (v: unknown): string | null => (typeof v === 'string' && v !== '' ? v : null)
const optNum = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const SEVERITIES = ['LOW', 'MEDIUM', 'HIGH']
const STATUSES = ['DRAFT', 'OFFICIAL_SOURCE_REQUIRED', 'LOCAL_CENTER_REVIEW_REQUIRED', 'REVIEWED']

function parseStatus(v: unknown, what: string): ReviewStatus {
  if (typeof v !== 'string' || !STATUSES.includes(v)) throw new Error(`${what}: unexpected review_status`)
  return v as ReviewStatus
}
const parseConfidence = (v: unknown): Confidence | null => (v === 'A' || v === 'B' || v === 'C' ? v : null)
const strList = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : [])

function parseSource(v: unknown): SourceRef | null {
  if (!isObj(v)) return null
  const i = optStr(v.institution)
  const d = optStr(v.document_name)
  const c = optStr(v.confirmed_date)
  return i && d && c ? { institution: i, document_name: d, confirmed_date: c } : null
}

function parseTag(v: unknown): AiTag | null {
  if (!isObj(v) || typeof v.text !== 'string' || v.text === '') return null
  return { code: typeof v.code === 'string' ? v.code : '', path: optStr(v.path), kind: optStr(v.kind), text: v.text, is_confirmed_value: v.is_confirmed_value === true, label: typeof v.label === 'string' ? v.label : '' }
}

/** Full advice: GET /ai-responses/{id} and the POST .../ai-advice answer. */
export function parseAdvice(v: unknown): AiView {
  if (!isObj(v)) throw new Error('ai-response: unexpected response body')
  const w = 'ai-response'
  const a = isObj(v.advice) ? v.advice : {}
  const tags = (Array.isArray(v.status_tags) ? v.status_tags : []).map(parseTag).filter((t): t is AiTag => t !== null)
  const status = parseStatus(v.review_status, w)
  return {
    response_id: str(v, 'response_id', w),
    summary: typeof a.summary === 'string' ? a.summary : '',
    causes: strList(a.probable_causes),
    checks: strList(a.checks),
    confidence_level: parseConfidence(v.confidence_level),
    review_status: status,
    tags,
    review_source: status === 'REVIEWED' ? parseSource(v.review_source) : null,
    disclaimer: typeof v.disclaimer === 'string' ? v.disclaimer : '',
    is_reference_only: true,
    has_unreviewed_values: status !== 'REVIEWED' && tags.some((t) => !t.is_confirmed_value),
    requested_by: optStr(v.requested_by),
    created_at: optStr(v.created_at),
    updated_at: optStr(v.updated_at),
    reused: v.reused === true,
    pest_log_id: optStr(v.pest_log_id),
  }
}

/** The `ai_advice` summary of GET /pest-logs/{id}: the same view without the detail lists. */
export function parseAdviceSummary(v: unknown): AiView {
  if (!isObj(v)) throw new Error('ai_advice: unexpected body')
  const w = 'ai_advice'
  return {
    response_id: str(v, 'response_id', w),
    summary: typeof v.summary === 'string' ? v.summary : '',
    causes: [],
    checks: [],
    confidence_level: parseConfidence(v.confidence_level),
    review_status: parseStatus(v.review_status, w),
    tags: [],
    review_source: null,
    disclaimer: typeof v.disclaimer === 'string' ? v.disclaimer : '',
    is_reference_only: true,
    has_unreviewed_values: v.has_unreviewed_values === true,
    requested_by: null,
    created_at: optStr(v.created_at),
    updated_at: null,
    reused: false,
  }
}

function parsePhoto(v: unknown): PestPhoto | null {
  if (!isObj(v) || typeof v.file_id !== 'string') return null
  return { file_id: v.file_id, upload_channel: v.upload_channel === 'PC' ? 'PC' : 'MOBILE', description: optStr(v.description), created_at: optStr(v.created_at), created_by: optStr(v.created_by) }
}

export function parsePestRecord(v: unknown): PestRecord {
  if (!isObj(v)) throw new Error('pest-log: unexpected response body')
  const w = 'pest-log'
  const sev = v.severity_level
  if (typeof sev !== 'string' || !SEVERITIES.includes(sev)) throw new Error(`${w}: unexpected severity_level`)
  const photos = (Array.isArray(v.photos) ? v.photos : []).map(parsePhoto).filter((p): p is PestPhoto => p !== null)
  return {
    pest_log_id: str(v, 'pest_log_id', w),
    crop_cycle_id: str(v, 'crop_cycle_id', w),
    field_id: optStr(v.field_id),
    pest_detail_id: str(v, 'pest_detail_id', w),
    pest_detail_name: typeof v.pest_detail_name === 'string' ? v.pest_detail_name : '',
    pest_category_name: optStr(v.pest_category_name),
    occurred_date: str(v, 'occurred_date', w),
    severity_level: sev as Severity,
    damaged_area_m2: optNum(v.damaged_area_m2),
    action_taken: optStr(v.action_taken),
    ai_response_id: optStr(v.ai_response_id),
    has_ai: optStr(v.ai_response_id) !== null,
    photo_count: typeof v.photo_count === 'number' ? v.photo_count : photos.length,
    photos,
    ai_advice: isObj(v.ai_advice) ? parseAdviceSummary(v.ai_advice) : null,
    created_by: optStr(v.created_by),
    updated_at: optStr(v.updated_at),
    cancelled: typeof v.cancelled_at === 'string' && v.cancelled_at !== '',
  }
}

export function parsePestList(body: unknown): PestList {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('pest-logs: unexpected response body')
  const items = body.items.map(parsePestRecord)
  const n = (k: string, d: number) => (typeof body[k] === 'number' ? (body[k] as number) : d)
  return { items, total: n('total', items.length), limit: n('limit', items.length), offset: n('offset', 0) }
}

export function parsePhoto1(v: unknown): PestPhoto {
  const p = parsePhoto(v)
  if (!p) throw new Error('photo: unexpected response body')
  return p
}

export function parseHistory(body: unknown): HistoryItem[] {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('review-history: unexpected response body')
  return body.items.filter(isObj).map((i) => ({ previous_status: optStr(i.previous_status), new_status: optStr(i.new_status), reviewer_role: optStr(i.reviewer_role), reason: optStr(i.reason), source_ref: parseSource(i.source_ref), changed_at: optStr(i.changed_at) }))
}

export function parsePending(body: unknown): PendingItem[] {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('approvals/pending: unexpected response body')
  return body.items
    .filter(isObj)
    .filter((i) => i.type === 'PEST_DISEASE_APPROVE')
    .map((i) => ({ target_id: str(i, 'target_id', 'approval item'), title: typeof i.title === 'string' ? i.title : 'AI 병해충 조언', crop_cycle_id: typeof i.crop_cycle_id === 'string' ? i.crop_cycle_id : '', requested_at: optStr(i.requested_at), requested_by: optStr(i.requested_by) }))
}

export function parseCycles(body: unknown): CycleOption[] {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('crop-cycles: unexpected response body')
  return body.items.filter(isObj).map((o) => ({ crop_cycle_id: str(o, 'crop_cycle_id', 'crop cycle'), status: typeof o.status === 'string' ? o.status : '' }))
}

/** `PEST_TYPE` details -> groups by the parent (병/충); only details that have a parent are options. */
export function groupPestTypes(details: Array<{ detail_id: string; parent_detail_id: string | null; detail_code: string; detail_name: string }>): PestTypeGroup[] {
  const parents = details.filter((d) => d.parent_detail_id === null)
  const groups: PestTypeGroup[] = []
  for (const p of parents) {
    const options = details.filter((d) => d.parent_detail_id === p.detail_id).map((d) => ({ detail_id: d.detail_id, detail_code: d.detail_code, detail_name: d.detail_name, parent_id: p.detail_id }))
    if (options.length > 0) groups.push({ group_id: p.detail_id, group_name: p.detail_name, options })
  }
  return groups
}
