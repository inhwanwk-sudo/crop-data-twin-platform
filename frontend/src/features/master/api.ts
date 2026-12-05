// @trace FR-MASTER-01 FR-MASTER-02 FR-MASTER-03 FR-MASTER-04 FR-MASTER-05 FR-MASTER-06 FR-MASTER-07 FR-MASTER-09
// Master-data API calls (API spec Core v1.26 section 1; backend WO-101/102 passed qa in WO-116). Rows are validated at the
// boundary: an unexpected shape throws instead of rendering half-filled screens.
import { useAuthStore } from '@/stores/auth'
import type { AuditEntry, CodeCategory, CodeDetail, Crop, DataSource, Variety, WorkCode } from './types'

const client = () => useAuthStore().api()
const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

function rec(v: unknown, what: string): Record<string, unknown> {
  if (!isRecord(v)) throw new Error(`Unexpected ${what}`)
  return v
}
function str(r: Record<string, unknown>, k: string, what: string): string {
  const v = r[k]
  if (typeof v !== 'string') throw new Error(`Unexpected ${what}.${k}`)
  return v
}
const strOrNull = (r: Record<string, unknown>, k: string): string | null => (typeof r[k] === 'string' ? (r[k] as string) : null)
const bool = (r: Record<string, unknown>, k: string): boolean => r[k] !== false

function items<T>(body: unknown, what: string, map: (r: Record<string, unknown>) => T): T[] {
  const b = rec(body, what)
  if (!Array.isArray(b.items)) throw new Error(`Unexpected ${what} list`)
  return b.items.map((x) => map(rec(x, what)))
}

const conf = (r: Record<string, unknown>): CodeDetail['confidence_level'] => (r.confidence_level === 'A' || r.confidence_level === 'B' || r.confidence_level === 'C' ? r.confidence_level : null)
const review = (r: Record<string, unknown>, what: string): CodeDetail['review_status'] => {
  const v = str(r, 'review_status', what)
  if (v !== 'DRAFT' && v !== 'REVIEWED' && v !== 'APPROVED' && v !== 'DEPRECATED') throw new Error(`Unexpected ${what}.review_status`)
  return v
}

export const asCategory = (r: Record<string, unknown>): CodeCategory => ({
  category_id: str(r, 'category_id', 'category'),
  category_group: str(r, 'category_group', 'category'),
  category_code: str(r, 'category_code', 'category'),
  category_name: str(r, 'category_name', 'category'),
  description: strOrNull(r, 'description'),
  is_active: bool(r, 'is_active'),
})
export const asDetail = (r: Record<string, unknown>): CodeDetail => ({
  category_id: str(r, 'category_id', 'detail'),
  detail_id: str(r, 'detail_id', 'detail'),
  parent_detail_id: strOrNull(r, 'parent_detail_id'),
  detail_code: str(r, 'detail_code', 'detail'),
  detail_name: str(r, 'detail_name', 'detail'),
  confidence_level: conf(r),
  review_status: review(r, 'detail'),
  is_active: bool(r, 'is_active'),
})
export const asCrop = (r: Record<string, unknown>): Crop => ({
  crop_id: str(r, 'crop_id', 'crop'),
  crop_code: str(r, 'crop_code', 'crop'),
  category_detail_id: strOrNull(r, 'category_detail_id'),
  name: str(r, 'name', 'crop'),
  cancelled_at: strOrNull(r, 'cancelled_at'),
  cancel_reason: strOrNull(r, 'cancel_reason'),
})
export const asVariety = (r: Record<string, unknown>): Variety => ({
  variety_id: str(r, 'variety_id', 'variety'),
  crop_id: str(r, 'crop_id', 'variety'),
  variety_code: str(r, 'variety_code', 'variety'),
  variety_name: str(r, 'variety_name', 'variety'),
  confidence_level: conf(r),
  review_status: review(r, 'variety'),
})
export const asWorkCode = (r: Record<string, unknown>): WorkCode => ({
  work_code_id: str(r, 'work_code_id', 'work code'),
  work_code: str(r, 'work_code', 'work code'),
  work_area_detail_id: strOrNull(r, 'work_area_detail_id'),
  growth_stage_detail_id: strOrNull(r, 'growth_stage_detail_id'),
  work_name: str(r, 'work_name', 'work code'),
  is_active: bool(r, 'is_active'),
})
export const asSource = (r: Record<string, unknown>): DataSource => {
  const s = str(r, 'review_status', 'data source')
  if (s !== 'PENDING_REVIEW' && s !== 'RESTRICTED_USE' && s !== 'APPROVED' && s !== 'PROHIBITED') throw new Error('Unexpected data source.review_status')
  return {
    source_id: str(r, 'source_id', 'data source'),
    source_org: str(r, 'source_org', 'data source'),
    source_name: str(r, 'source_name', 'data source'),
    source_url: strOrNull(r, 'source_url'),
    license_type: strOrNull(r, 'license_type'),
    usage_scope: strOrNull(r, 'usage_scope'),
    checked_at: strOrNull(r, 'checked_at'),
    restriction_note: strOrNull(r, 'restriction_note'),
    review_status: s,
  }
}
const asAudit = (r: Record<string, unknown>): AuditEntry => ({
  audit_log_id: str(r, 'audit_log_id', 'history'),
  action_type: str(r, 'action_type', 'history'),
  before_value: isRecord(r.before_value) ? r.before_value : null,
  after_value: isRecord(r.after_value) ? r.after_value : null,
  reason: strOrNull(r, 'reason'),
  performed_at: str(r, 'performed_at', 'history'),
  actor_role: strOrNull(r, 'actor_role'),
})

// ---- code categories / details (SCR-MASTER-01) ----------------------------------------------------------------------
export async function listCategories(group?: string): Promise<CodeCategory[]> {
  return items(await client().get('/code-categories', { query: { group } }), 'categories', asCategory)
}
export const createCategory = (body: Record<string, unknown>): Promise<unknown> => client().post('/code-categories', body)
export const updateCategory = (id: string, body: Record<string, unknown>): Promise<unknown> => client().patch(`/code-categories/${id}`, body)

export async function listDetails(categoryId: string): Promise<CodeDetail[]> {
  return items(await client().get('/code-details', { query: { category_id: categoryId } }), 'details', asDetail)
}
/** The pick list of a classification for NEW input (active, not DEPRECATED): `?selectable=true`. */
export async function listSelectableByGroup(group: string): Promise<CodeDetail[]> {
  const cats = await listCategories(group)
  const cat = cats.find((c) => c.category_group === group)
  if (!cat) return []
  return items(await client().get('/code-details', { query: { category_id: cat.category_id, selectable: true } }), 'details', asDetail)
}
/** All details of a classification (also the stopped ones, to show the names of old references). */
export async function listAllByGroup(group: string): Promise<CodeDetail[]> {
  const cat = (await listCategories(group)).find((c) => c.category_group === group)
  return cat ? listDetails(cat.category_id) : []
}
export const createDetail = (body: Record<string, unknown>): Promise<unknown> => client().post('/code-details', body)
export const updateDetail = (id: string, body: Record<string, unknown>): Promise<unknown> => client().patch(`/code-details/${id}`, body)
export async function detailHistory(id: string): Promise<AuditEntry[]> {
  return items(await client().get(`/code-details/${id}/history`), 'history', asAudit)
}

// ---- crops / varieties (SCR-MASTER-02) ------------------------------------------------------------------------------
export async function listCrops(): Promise<Crop[]> {
  return items(await client().get('/crops'), 'crops', asCrop)
}
export const createCrop = (body: Record<string, unknown>): Promise<unknown> => client().post('/crops', body)
export const updateCrop = (id: string, body: Record<string, unknown>): Promise<unknown> => client().patch(`/crops/${id}`, body)
export const cancelCrop = (id: string, reason: string): Promise<unknown> => client().post(`/crops/${id}/cancel`, { reason })
export async function listVarieties(cropId: string): Promise<Variety[]> {
  return items(await client().get(`/crops/${cropId}/varieties`, { query: { include_cancelled: true } }), 'varieties', asVariety)
}
export const createVariety = (cropId: string, body: Record<string, unknown>): Promise<unknown> => client().post(`/crops/${cropId}/varieties`, body)
export const updateVariety = (id: string, body: Record<string, unknown>): Promise<unknown> => client().patch(`/varieties/${id}`, body)
export const cancelVariety = (id: string, reason: string): Promise<unknown> => client().post(`/varieties/${id}/cancel`, { reason })

// ---- work codes (SCR-MASTER-03) ---------------------------------------------------------------------------------------
export async function listWorkCodes(): Promise<WorkCode[]> {
  return items(await client().get('/work-codes'), 'work codes', asWorkCode)
}
export const createWorkCode = (body: Record<string, unknown>): Promise<unknown> => client().post('/work-codes', body)
export const updateWorkCode = (id: string, body: Record<string, unknown>): Promise<unknown> => client().patch(`/work-codes/${id}`, body)

// ---- external data sources (SCR-MASTER-04) -----------------------------------------------------------------------------
export async function listSources(): Promise<DataSource[]> {
  return items(await client().get('/data-sources'), 'data sources', asSource)
}
export const createSource = (body: Record<string, unknown>): Promise<unknown> => client().post('/data-sources', body)
/** FR-DATASRC-01: a re-check = the changed fields (license_type, usage_scope, checked_at, restriction_note, review_status) + the mandatory reason (API spec Extended v1.10 section 7). */
export async function patchSource(id: string, body: Record<string, unknown>, reason: string): Promise<DataSource> {
  return asSource(rec(await client().patch(`/data-sources/${encodeURIComponent(id)}`, { ...body, reason }, { timeoutMs: 60_000 }), 'data source'))
}
