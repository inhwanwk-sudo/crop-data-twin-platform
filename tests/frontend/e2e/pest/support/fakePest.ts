// Network-boundary fake of the pest / AI-advice API for the MOCK-mode E2E of WO-422 (SCR-PEST-M-01 mobile, SCR-PEST-01 and SCR-PEST-02 PC; FR-PEST-01~04).
// It follows API spec Extended v1.10 section 2 and the REAL backend behaviour recorded in RESULT-WO-402 / RESULT-WO-403 / QA-WO-416 section 11-10:
//   POST /pest-logs (PEST_DISEASE_CREATE; 400 field_errors; closed month 409 CLOSED_PERIOD), GET /pest-logs ({items,total,limit,offset}; cancelled rows left out),
//   GET /pest-logs/{id} (photos + ai_advice summary), PATCH /pest-logs/{id} and POST .../cancel (reason required; FIELD_WORKER only own records; 409 states),
//   POST .../photos (multipart channel MOBILE|PC, 5 in all, 3 from the PC -> 409; Idempotency-Key replay), GET /files/{file_id},
//   POST .../ai-advice (no body; 201, 200 reused=true within a minute, 503 + field_errors[AI_UNAVAILABLE] in stub mode, 429 RATE_LIMITED, 409 in flight / CLOSED_PERIOD),
//   GET /ai-responses/{id} (advice, confidence_level, review_status, status_tags, review_source, disclaimer, is_reference_only, requested_by),
//   PATCH .../review (PEST_DISEASE_APPROVE; the requester gets 403; REVIEWED needs source_ref; same status 409), GET .../review-history, POST .../feedback,
//   GET /approvals/pending?type=PEST_DISEASE_APPROVE (own requests and REVIEWED left out), PEST_TYPE code lists, crop cycles and fields.
// A pest log or an advice carries no money key for any role. GET /auth/me and /nav-menu-items come from the WO-010 fake (DDL 18 seeds).
// MOCK: nothing here is the real backend; the real-backend run is pest/real/pest.real.ts.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const ME = '00000000-0000-4000-8000-0000000000f1'
export const OTHER = '00000000-0000-4000-8000-0000000000f2'
export const C1 = '2027-A01-RICE-KOS-TG-0001'
export const C2 = '2027-A02-RICE-KOS-TG-0001'
export const FIELD1 = '70000000-0000-4000-8000-000000000001'

export const T_CAT_DISEASE = '60000000-0000-4000-8000-000000000001'
export const T_CAT_PEST = '60000000-0000-4000-8000-000000000002'
export const T_BLAST = '60000000-0000-4000-8000-000000000011'
export const T_SHEATH = '60000000-0000-4000-8000-000000000012'
export const T_ETC_DISEASE = '60000000-0000-4000-8000-000000000013'
export const T_BPH = '60000000-0000-4000-8000-000000000021'
export const T_ETC_PEST = '60000000-0000-4000-8000-000000000022'
export const T_OLD = '60000000-0000-4000-8000-000000000099' // DEPRECATED: only in /code-details without selectable=true

export const P1 = '80000000-0000-4000-8000-000000000001' // C1 2027-10-10 BLAST MEDIUM, written by ME, no advice
export const P2 = '80000000-0000-4000-8000-000000000002' // C1 2027-10-12 ETC_PEST HIGH, written by OTHER, advice R1 (DRAFT, asked by OTHER)
export const P3 = '80000000-0000-4000-8000-000000000003' // C1 2027-09-05 SHEATH (closed month 2027-09), written by ME
export const P4 = '80000000-0000-4000-8000-000000000004' // C1 2027-10-14 BPH LOW, written by ME, advice R_OWN (asked by ME)
export const P5 = '80000000-0000-4000-8000-000000000005' // C1 2027-10-15 ETC_DISEASE, written by ME, advice R2 (REVIEWED)
export const P_GONE = '80000000-0000-4000-8000-000000000009' // cancelled
export const R1 = 'a0000000-0000-4000-8000-000000000001'
export const R2 = 'a0000000-0000-4000-8000-000000000002'
export const R_OWN = 'a0000000-0000-4000-8000-000000000003'

export const DISCLAIMER = '이 내용은 AI가 만든 참고용 조언이며 확정 진단이나 방제 지시가 아닙니다. 농약·비료의 제품명·성분·용량·희석배율은 공식 자료 또는 농업기술센터의 확인을 거치기 전에는 확정값으로 사용하지 마세요.'
export const UNREVIEWED_LABEL = '미검토 - 공식 자료 또는 농업기술센터 확인 전이라 확정값이 아닙니다'

export interface FPhoto {
  file_id: string
  pest_log_id: string
  upload_channel: 'MOBILE' | 'PC'
  description: string | null
  created_at: string
  created_by: string
}
export interface FPest {
  pest_log_id: string
  crop_cycle_id: string
  field_id: string
  work_log_id: string | null
  pest_detail_id: string
  occurred_date: string
  severity_level: 'LOW' | 'MEDIUM' | 'HIGH'
  damaged_area_m2: number | null
  action_taken: string | null
  ai_response_id: string | null
  created_at: string
  created_by: string
  updated_at: string
  cancelled_at: string | null
  cancelled_by: string | null
  cancel_reason: string | null
}
export interface FTag {
  code: string
  path: string
  kind: string
  text: string
}
export interface FAdvice {
  response_id: string
  pest_log_id: string
  crop_cycle_id: string
  advice: { summary: string; probable_causes: string[]; checks: string[] }
  confidence_level: 'A' | 'B' | 'C'
  review_status: 'DRAFT' | 'OFFICIAL_SOURCE_REQUIRED' | 'LOCAL_CENTER_REVIEW_REQUIRED' | 'REVIEWED'
  tags: FTag[]
  review_source: { institution: string; document_name: string; confirmed_date: string } | null
  requested_by: string
  created_at: string
  updated_at: string
}
export interface FHistory {
  response_id: string
  previous_status: string
  new_status: string
  reviewer_user_id: string
  reviewer_role: string
  reason: string
  source_ref: FAdvice['review_source']
  changed_at: string
}

export type AiMode = 'ok' | 'unavailable' | 'budget' | 'rate' | 'rate_daily' | 'inflight' | 'closed' | 'network' | 'slow'

const TAGS = (path: string): FTag[] => [
  { code: 'UNREVIEWED_AGROCHEMICAL_VALUE', path, kind: 'FORMULATION', text: '수화제' },
  { code: 'UNREVIEWED_AGROCHEMICAL_VALUE', path, kind: 'DOSE', text: '1000배' },
]

export function seedPests(): FPest[] {
  const mk = (p: Partial<FPest> & Pick<FPest, 'pest_log_id' | 'pest_detail_id' | 'occurred_date' | 'severity_level' | 'created_by'>): FPest => ({
    crop_cycle_id: C1,
    field_id: FIELD1,
    work_log_id: null,
    damaged_area_m2: null,
    action_taken: null,
    ai_response_id: null,
    created_at: '2027-10-10T01:00:00+00:00',
    updated_at: '2027-10-10T01:00:00+00:00',
    cancelled_at: null,
    cancelled_by: null,
    cancel_reason: null,
    ...p,
  })
  return [
    mk({ pest_log_id: P1, pest_detail_id: T_BLAST, occurred_date: '2027-10-10', severity_level: 'MEDIUM', damaged_area_m2: 120, action_taken: '약제 방제 준비', created_by: ME }),
    mk({ pest_log_id: P2, pest_detail_id: T_ETC_PEST, occurred_date: '2027-10-12', severity_level: 'HIGH', damaged_area_m2: 800, created_by: OTHER, ai_response_id: R1 }),
    mk({ pest_log_id: P3, pest_detail_id: T_SHEATH, occurred_date: '2027-09-05', severity_level: 'LOW', created_by: ME }),
    mk({ pest_log_id: P4, pest_detail_id: T_BPH, occurred_date: '2027-10-14', severity_level: 'LOW', created_by: ME, ai_response_id: R_OWN }),
    mk({ pest_log_id: P5, pest_detail_id: T_ETC_DISEASE, occurred_date: '2027-10-15', severity_level: 'MEDIUM', created_by: ME, ai_response_id: R2 }),
    mk({ pest_log_id: P_GONE, pest_detail_id: T_BLAST, occurred_date: '2027-10-01', severity_level: 'LOW', created_by: ME, cancelled_at: '2027-10-02T00:00:00+00:00', cancelled_by: ME, cancel_reason: '중복' }),
  ]
}
export function seedAdvices(): FAdvice[] {
  const base = { crop_cycle_id: C1, created_at: '2027-10-12T02:00:00+00:00', updated_at: '2027-10-12T02:00:00+00:00' }
  return [
    { ...base, response_id: R1, pest_log_id: P2, advice: { summary: '수화제를 1000배로 희석해 살포하라는 내용이 포함된 초안입니다. 해충 종류를 먼저 확인하세요.', probable_causes: ['고온 다습한 날씨'], checks: ['논둑 주변 개체 수 확인'] }, confidence_level: 'B', review_status: 'DRAFT', tags: TAGS('summary'), review_source: null, requested_by: OTHER },
    { ...base, response_id: R2, pest_log_id: P5, advice: { summary: '기타 병 증상입니다. 병반 사진을 보관하세요.', probable_causes: ['과습'], checks: ['배수 상태 확인'] }, confidence_level: 'A', review_status: 'REVIEWED', tags: [], review_source: { institution: '무안 농업기술센터', document_name: '벼 병해충 방제 지침', confirmed_date: '2027-10-14' }, requested_by: OTHER },
    { ...base, response_id: R_OWN, pest_log_id: P4, advice: { summary: '벼멸구 밀도를 확인하세요.', probable_causes: ['이앙 시기'], checks: ['포기 밑동 확인'] }, confidence_level: 'C', review_status: 'DRAFT', tags: [], review_source: null, requested_by: ME },
  ]
}

export interface FakePestOptions {
  role: RoleCode
  permissions?: string[]
  memberships?: FakeMembership[]
  /** Role of the account in the fake /auth/me when it is not the single `role` (a user with two roles). */
  extraRoles?: RoleCode[]
}
export interface FakePest {
  rows: FPest[]
  advices: FAdvice[]
  history: FHistory[]
  photos: FPhoto[]
  feedback: Array<{ response_id: string; rating: string; comment: string | null }>
  /** `METHOD /path` of every pest-related request (incl. query-less path). */
  calls: string[]
  /** Every request URL (path + query). */
  urls: string[]
  writes: Array<{ key: string; body: Record<string, unknown>; headers: Record<string, string>; raw: string | null }>
  /** Raw bodies of POST .../ai-advice (must be empty) with their URLs. */
  adviceRequests: Array<{ url: string; body: string | null; contentType: string | null }>
  failNext: { status: number; body: unknown } | null
  /** true = the pest API fails like a dead network until set back to false. */
  offline: boolean
  loseNextPostResponse: boolean
  /** GET /fields answers 403 (a role that may not read fields): the list still opens, the field column shows '-'. */
  fieldsDenied: boolean
  closedMonths: string[]
  ai: { mode: AiMode; delayMs: number; text: string; confidence: 'A' | 'B' | 'C'; tags: boolean }
  /** PEST_TYPE details answered by GET /code-details (the selectable ones only when ?selectable=true). */
  types: Array<{ detail_id: string; parent_detail_id: string | null; detail_code: string; detail_name: string; review_status: string; is_active: boolean }>
  /** Image bytes requests of GET /files/{id}. */
  fileCalls: string[]
}

export const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => ({ field, code, message })

declare const Buffer: { from(data: string, encoding: string): never }
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')

export async function installFakePest(page: Page, opts: FakePestOptions): Promise<FakePest> {
  await installFakeBackend(page, { role: opts.role, memberships: opts.memberships })
  const perms = new Set(opts.permissions ?? SEED_PERMISSIONS[opts.role] ?? [])
  if (opts.permissions) {
    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user: { app_user_id: ME, user_id: 'farmer01', display_name: '김농부', status: 'ACTIVE', primary_role_code: opts.role },
          global_permissions: [],
          memberships: [{ farm_business_id: 'farm-1', farm_name: '무안 영농조합 1농장', role_code: opts.role, data_scope: opts.role === 'FIELD_WORKER' ? 'ASSIGNED_FIELDS' : 'ALL_FARM', permissions: opts.permissions }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const isFw = opts.role === 'FIELD_WORKER'
  const fake: FakePest = {
    rows: seedPests(),
    advices: seedAdvices(),
    history: [],
    photos: [],
    feedback: [],
    calls: [],
    urls: [],
    writes: [],
    adviceRequests: [],
    failNext: null,
    offline: false,
    loseNextPostResponse: false,
    fieldsDenied: false,
    closedMonths: ['2027-09'],
    ai: { mode: 'ok', delayMs: 0, text: '도열병이 의심됩니다. 잎 병반을 확인하고 포기 간격을 점검하세요.', confidence: 'B', tags: false },
    types: [
      { detail_id: T_CAT_DISEASE, parent_detail_id: null, detail_code: 'DISEASE', detail_name: '병', review_status: 'APPROVED', is_active: true },
      { detail_id: T_CAT_PEST, parent_detail_id: null, detail_code: 'PEST', detail_name: '충', review_status: 'APPROVED', is_active: true },
      { detail_id: T_BLAST, parent_detail_id: T_CAT_DISEASE, detail_code: 'BLAST', detail_name: '도열병', review_status: 'APPROVED', is_active: true },
      { detail_id: T_SHEATH, parent_detail_id: T_CAT_DISEASE, detail_code: 'SHEATH_BLIGHT', detail_name: '잎집무늬마름병', review_status: 'APPROVED', is_active: true },
      { detail_id: T_ETC_DISEASE, parent_detail_id: T_CAT_DISEASE, detail_code: 'ETC_DISEASE', detail_name: '기타 병', review_status: 'APPROVED', is_active: true },
      { detail_id: T_BPH, parent_detail_id: T_CAT_PEST, detail_code: 'BROWN_PLANTHOPPER', detail_name: '벼멸구', review_status: 'APPROVED', is_active: true },
      { detail_id: T_ETC_PEST, parent_detail_id: T_CAT_PEST, detail_code: 'ETC_PEST', detail_name: '기타 해충', review_status: 'APPROVED', is_active: true },
      { detail_id: T_OLD, parent_detail_id: T_CAT_DISEASE, detail_code: 'OLD_DISEASE', detail_name: '폐기된 병명', review_status: 'DEPRECATED', is_active: false },
    ],
    fileCalls: [],
  }
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
  const closedErr = () => err(409, 'CLOSED_PERIOD', '마감된 월의 기록입니다. 마감 해제(재오픈) 요청이 필요합니다.')
  const isClosed = (date: string) => fake.closedMonths.includes(date.slice(0, 7))
  let seq = 20
  const nowIso = () => '2027-10-20T03:00:00+00:00'

  const typeOf = (id: string) => fake.types.find((t) => t.detail_id === id)
  const present = (r: FPest) => {
    const t = typeOf(r.pest_detail_id)
    const cat = t?.parent_detail_id ? typeOf(t.parent_detail_id) : undefined
    return {
      pest_log_id: r.pest_log_id,
      crop_cycle_id: r.crop_cycle_id,
      field_id: r.field_id,
      work_log_id: r.work_log_id,
      pest_detail_id: r.pest_detail_id,
      pest_detail_code: t?.detail_code ?? null,
      pest_detail_name: t?.detail_name ?? null,
      pest_category_code: cat?.detail_code ?? null,
      pest_category_name: cat?.detail_name ?? null,
      occurred_date: r.occurred_date,
      severity_level: r.severity_level,
      damaged_area_m2: r.damaged_area_m2,
      action_taken: r.action_taken,
      ai_response_id: r.ai_response_id,
      ai_advice: null as unknown,
      photo_count: fake.photos.filter((p) => p.pest_log_id === r.pest_log_id).length,
      photos: [] as unknown[],
      created_at: r.created_at,
      created_by: r.created_by,
      updated_at: r.updated_at,
      cancelled_at: r.cancelled_at,
      cancelled_by: r.cancelled_by,
      cancel_reason: r.cancel_reason,
    }
  }
  const adviceView = (a: FAdvice, reused = false) => {
    const confirmed = a.review_status === 'REVIEWED'
    return {
      response_id: a.response_id,
      pest_log_id: a.pest_log_id,
      crop_cycle_id: a.crop_cycle_id,
      feature_code: 'PEST_ADVICE',
      response_text: JSON.stringify(a.advice),
      advice: a.advice,
      confidence_level: a.confidence_level,
      review_status: a.review_status,
      status_tags: a.tags.map((t) => ({ ...t, is_confirmed_value: confirmed, label: confirmed ? '검토 완료' : UNREVIEWED_LABEL })),
      review_source: confirmed ? a.review_source : null,
      disclaimer: DISCLAIMER,
      is_reference_only: true,
      reused,
      requested_by: a.requested_by,
      created_at: a.created_at,
      updated_at: a.updated_at,
    }
  }
  const summaryOf = (a: FAdvice) => ({
    response_id: a.response_id,
    summary: a.advice.summary,
    confidence_level: a.confidence_level,
    review_status: a.review_status,
    has_unreviewed_values: a.tags.length > 0 && a.review_status !== 'REVIEWED',
    disclaimer: DISCLAIMER,
    is_reference_only: true,
    created_at: a.created_at,
  })
  const detail = (r: FPest) => {
    const out = present(r)
    out.photos = fake.photos.filter((p) => p.pest_log_id === r.pest_log_id).map(({ file_id, pest_log_id, upload_channel, description, created_at, created_by }) => ({ file_id, pest_log_id, upload_channel, description, created_at, created_by }))
    const a = r.ai_response_id ? fake.advices.find((x) => x.response_id === r.ai_response_id) : undefined
    out.ai_advice = a ? summaryOf(a) : null
    return out
  }
  const mayWrite = (r: FPest) => !isFw || r.created_by === ME
  const findPest = (id: string) => fake.rows.find((x) => x.pest_log_id === id)
  const photoKeys = new Map<string, unknown>()

  await page.route(/\/api\/v1\/(crop-cycles|fields|code-categories|code-details|pest-logs|ai-responses|approvals|files)(\/|\?|$)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    const isPest = /^\/(pest-logs|ai-responses|approvals|files)/.test(path)
    if (isPest || path === '/code-details') fake.urls.push(url.pathname + url.search)
    if (isPest) {
      fake.calls.push(key)
    }
    const write = req.method() !== 'GET'
    const ctype = req.headers()['content-type'] ?? ''
    const multipart = ctype.startsWith('multipart/')
    const rawText = write ? (req.postData() ?? null) : null
    let body: Record<string, unknown> = {}
    if (write && !multipart && rawText) {
      try {
        body = JSON.parse(rawText) as Record<string, unknown>
      } catch {
        body = {}
      }
    }
    if (write && isPest) fake.writes.push({ key, body, headers: req.headers(), raw: multipart ? null : rawText })
    if (fake.offline && isPest) return route.abort('internetdisconnected')
    if (write && fake.failNext && isPest) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    let m: RegExpExecArray | null

    if (path === '/crop-cycles') {
      return json(route, 200, { items: [{ crop_cycle_id: C1, field_id: FIELD1, status: 'IN_PROGRESS' }, { crop_cycle_id: C2, field_id: 'f2', status: 'IN_PROGRESS' }] })
    }
    if (path === '/fields') {
      if (fake.fieldsDenied) return denied(route)
      return json(route, 200, { items: [{ field_id: FIELD1, field_code: 'A01', name: '무안 1번 논', farm_business_id: 'farm-1' }] })
    }
    if (path === '/code-categories') {
      return json(route, 200, { items: [{ category_id: 'cat-pest-type', category_group: 'PEST_TYPE', category_code: 'PEST_TYPE', category_name: '병해충 유형', description: null, is_active: true }] })
    }
    if (path === '/code-details') {
      if (!has('CODE_MASTER_VIEW')) return denied(route)
      const selectable = url.searchParams.get('selectable') === 'true'
      const items = fake.types.filter((t) => (selectable ? t.is_active && t.review_status !== 'DEPRECATED' : true)).map((t) => ({ category_id: 'cat-pest-type', confidence_level: null, ...t }))
      return json(route, 200, { items })
    }

    if (path === '/pest-logs' && req.method() === 'GET') {
      if (!has('PEST_DISEASE_VIEW')) return denied(route)
      const cycle = url.searchParams.get('crop_cycle_id')
      const detailId = url.searchParams.get('pest_detail_id')
      const inc = url.searchParams.get('include_cancelled') === 'true'
      const limit = Number(url.searchParams.get('limit') ?? 100)
      const offset = Number(url.searchParams.get('offset') ?? 0)
      const all = fake.rows
        .filter((r) => (!cycle || r.crop_cycle_id === cycle) && (!detailId || r.pest_detail_id === detailId) && (inc || r.cancelled_at === null))
        .sort((a, b) => b.occurred_date.localeCompare(a.occurred_date))
      return json(route, 200, { items: all.slice(offset, offset + limit).map(present), total: all.length, limit, offset })
    }
    if (path === '/pest-logs' && req.method() === 'POST') {
      if (!has('PEST_DISEASE_CREATE')) return denied(route)
      const errors: Array<{ field: string; code: string; message: string }> = []
      if (typeof body.pest_detail_id !== 'string' || !typeOf(body.pest_detail_id)) errors.push(fe('pest_detail_id', 'required', '병해충 코드를 선택하세요'))
      if (typeof body.occurred_date !== 'string') errors.push(fe('occurred_date', 'required', '발생일은 필수입니다'))
      if (!['LOW', 'MEDIUM', 'HIGH'].includes(String(body.severity_level))) errors.push(fe('severity_level', 'invalid_value', '발생정도는 LOW/MEDIUM/HIGH 중 하나입니다'))
      if (typeof body.damaged_area_m2 === 'number' && body.damaged_area_m2 < 0) errors.push(fe('damaged_area_m2', 'invalid_value', '피해면적은 0 이상이어야 합니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      if (isClosed(String(body.occurred_date))) return fail(route, closedErr())
      const row: FPest = {
        pest_log_id: `80000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`,
        crop_cycle_id: String(body.crop_cycle_id ?? C1),
        field_id: FIELD1,
        work_log_id: null,
        pest_detail_id: String(body.pest_detail_id),
        occurred_date: String(body.occurred_date),
        severity_level: body.severity_level as FPest['severity_level'],
        damaged_area_m2: typeof body.damaged_area_m2 === 'number' ? body.damaged_area_m2 : null,
        action_taken: typeof body.action_taken === 'string' ? body.action_taken : null,
        ai_response_id: null,
        created_at: nowIso(),
        created_by: ME,
        updated_at: nowIso(),
        cancelled_at: null,
        cancelled_by: null,
        cancel_reason: null,
      }
      fake.rows.push(row)
      if (fake.loseNextPostResponse) {
        fake.loseNextPostResponse = false
        return route.abort('connectionreset')
      }
      return json(route, 201, present(row))
    }
    if ((m = /^\/pest-logs\/([^/]+)$/.exec(path)) && req.method() === 'GET') {
      if (!has('PEST_DISEASE_VIEW')) return denied(route)
      const r = findPest(m[1])
      return r ? json(route, 200, detail(r)) : denied(route)
    }
    if ((m = /^\/pest-logs\/([^/]+)$/.exec(path)) && req.method() === 'PATCH') {
      if (!has('PEST_DISEASE_CREATE')) return denied(route)
      const r = findPest(m[1])
      if (!r || !mayWrite(r)) return denied(route)
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      if (isClosed(r.occurred_date)) return fail(route, closedErr())
      if (r.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 병해충 기록은 정정할 수 없습니다'))
      if (typeof body.expected_updated_at === 'string' && body.expected_updated_at !== r.updated_at) return fail(route, err(409, 'CONCURRENT_UPDATE', '다른 사용자가 먼저 수정했습니다'))
      const next = { ...r }
      if (typeof body.pest_detail_id === 'string') next.pest_detail_id = body.pest_detail_id
      if (typeof body.occurred_date === 'string') next.occurred_date = body.occurred_date
      if (typeof body.severity_level === 'string') next.severity_level = body.severity_level as FPest['severity_level']
      if ('damaged_area_m2' in body) next.damaged_area_m2 = typeof body.damaged_area_m2 === 'number' ? body.damaged_area_m2 : null
      if ('action_taken' in body) next.action_taken = typeof body.action_taken === 'string' ? body.action_taken : null
      if (isClosed(next.occurred_date)) return fail(route, closedErr())
      next.updated_at = '2027-10-20T03:00:01+00:00'
      Object.assign(r, next)
      return json(route, 200, present(r))
    }
    if ((m = /^\/pest-logs\/([^/]+)\/cancel$/.exec(path)) && req.method() === 'POST') {
      if (!has('PEST_DISEASE_CREATE')) return denied(route)
      const r = findPest(m[1])
      if (!r || !mayWrite(r)) return denied(route)
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      if (isClosed(r.occurred_date)) return fail(route, closedErr())
      if (r.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 병해충 기록입니다'))
      r.cancelled_at = nowIso()
      r.cancelled_by = ME
      r.cancel_reason = reason
      return json(route, 200, present(r))
    }
    if ((m = /^\/pest-logs\/([^/]+)\/photos$/.exec(path)) && req.method() === 'POST') {
      if (!has('PEST_DISEASE_CREATE')) return denied(route)
      const r = findPest(m[1])
      if (!r || !mayWrite(r)) return denied(route)
      const idem = req.headers()['idempotency-key']
      const buf = req.postDataBuffer()?.toString('latin1') ?? ''
      const channel = /name="channel"\r\n\r\n([A-Z]+)/.exec(buf)?.[1] ?? ''
      const description = /name="description"\r\n\r\n([^\r]*)/.exec(buf)?.[1] ?? ''
      const hasFile = /name="file"; filename="[^"]+"/.test(buf)
      if (!hasFile) return fail(route, err(400, 'VALIDATION_FAILED', '파일이 필요합니다', [fe('file', 'required', '사진 파일을 선택해 주세요')]))
      if (!description) return fail(route, err(400, 'VALIDATION_FAILED', '설명은 필수입니다', [fe('description', 'required', '설명(description)은(는) 필수입니다')])) // the real backend requires it (RESULT-WO-402 PEST-01-08)
      if (!['MOBILE', 'PC'].includes(channel)) return fail(route, err(400, 'VALIDATION_FAILED', 'channel', [fe('channel', 'required', 'channel은 MOBILE 또는 PC입니다')]))
      const k = idem ? `${idem}` : ''
      if (k && photoKeys.has(k)) return json(route, 201, photoKeys.get(k))
      const live = fake.photos.filter((p) => p.pest_log_id === r.pest_log_id)
      if (channel === 'PC' && live.filter((p) => p.upload_channel === 'PC').length >= 3) return fail(route, err(409, 'CONFLICT', 'PC에서는 병해충 기록당 사진을 3장까지 등록할 수 있습니다.', [fe('channel', 'PC_PHOTO_LIMIT', 'PC 채널 사진은 3장까지입니다')]))
      if (live.length >= 5) return fail(route, err(409, 'CONFLICT', '병해충 기록당 사진은 5장까지 등록할 수 있습니다.', [fe('file', 'PHOTO_LIMIT', '사진은 최대 5장입니다')]))
      const photo: FPhoto = { file_id: `90000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, pest_log_id: r.pest_log_id, upload_channel: channel as 'MOBILE' | 'PC', description: description || null, created_at: nowIso(), created_by: ME }
      fake.photos.push(photo)
      if (k) photoKeys.set(k, photo)
      return json(route, 201, photo)
    }
    if ((m = /^\/files\/([^/]+)$/.exec(path)) && req.method() === 'GET') {
      fake.fileCalls.push(m[1])
      return route.fulfill({ status: 200, contentType: 'image/png', body: PNG })
    }

    if ((m = /^\/pest-logs\/([^/]+)\/ai-advice$/.exec(path)) && req.method() === 'POST') {
      fake.adviceRequests.push({ url: url.pathname + url.search, body: req.postData(), contentType: req.headers()['content-type'] ?? null })
      if (!has('PEST_DISEASE_CREATE')) return denied(route)
      const r = findPest(m[1])
      if (!r || !mayWrite(r)) return denied(route)
      if (fake.ai.mode === 'network') return route.abort('internetdisconnected')
      if (fake.ai.delayMs > 0) await new Promise((res) => setTimeout(res, fake.ai.delayMs))
      if (isClosed(r.occurred_date) || fake.ai.mode === 'closed') return fail(route, closedErr())
      if (fake.ai.mode === 'unavailable') return fail(route, err(503, 'HTTP_ERROR', '지금은 AI 조언을 받을 수 없습니다. 병해충 기록은 그대로 저장되어 있습니다. 잠시 후 다시 시도해 주세요.', [fe('ai', 'AI_UNAVAILABLE', '지금은 AI 조언을 받을 수 없습니다. 병해충 기록은 그대로 저장되어 있습니다. 잠시 후 다시 시도해 주세요.')]))
      if (fake.ai.mode === 'budget') return fail(route, err(503, 'HTTP_ERROR', 'AI 조언을 받을 수 없습니다.', [fe('ai', 'AI_BUDGET_REACHED', 'AI 조언을 받을 수 없습니다.')]))
      if (fake.ai.mode === 'rate') return fail(route, err(429, 'RATE_LIMITED', 'AI 조언 요청이 너무 잦습니다. 잠시 후 다시 시도해 주세요.'))
      if (fake.ai.mode === 'rate_daily') return fail(route, err(429, 'RATE_LIMITED', '오늘 AI 조언 요청 가능 횟수를 모두 사용했습니다. 내일 다시 시도해 주세요.'))
      if (fake.ai.mode === 'inflight') return fail(route, err(409, 'CONFLICT', '이 병해충 기록의 AI 조언을 이미 요청하는 중입니다. 잠시 후 다시 확인해 주세요.'))
      const earlier = r.ai_response_id ? fake.advices.find((a) => a.response_id === r.ai_response_id) : undefined
      if (earlier && earlier.requested_by === ME && earlier.created_at.startsWith('2027-10-20')) return json(route, 200, adviceView(earlier, true))
      const a: FAdvice = {
        response_id: `a0000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`,
        pest_log_id: r.pest_log_id,
        crop_cycle_id: r.crop_cycle_id,
        advice: { summary: fake.ai.text, probable_causes: ['이슬이 오래 마르지 않음'], checks: ['잎 병반 확인'] },
        confidence_level: fake.ai.tags ? 'C' : fake.ai.confidence, // the server never reports more certainty than an unreviewed claim allows (A-6)
        review_status: fake.ai.tags ? 'OFFICIAL_SOURCE_REQUIRED' : 'DRAFT',
        tags: fake.ai.tags ? TAGS('summary') : [],
        review_source: null,
        requested_by: ME,
        created_at: nowIso(),
        updated_at: nowIso(),
      }
      fake.advices.push(a)
      r.ai_response_id = a.response_id
      return json(route, 201, adviceView(a))
    }
    if ((m = /^\/ai-responses\/([^/]+)$/.exec(path)) && req.method() === 'GET') {
      if (!has('PEST_DISEASE_VIEW')) return denied(route)
      const a = fake.advices.find((x) => x.response_id === m![1])
      return a ? json(route, 200, adviceView(a)) : denied(route)
    }
    if ((m = /^\/ai-responses\/([^/]+)\/review$/.exec(path)) && req.method() === 'PATCH') {
      if (!has('PEST_DISEASE_APPROVE')) return denied(route)
      const a = fake.advices.find((x) => x.response_id === m![1])
      if (!a) return denied(route)
      const target = String(body.review_status ?? '')
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      const sref = body.source_ref as Record<string, unknown> | undefined
      if (!['OFFICIAL_SOURCE_REQUIRED', 'LOCAL_CENTER_REVIEW_REQUIRED', 'REVIEWED'].includes(target)) return fail(route, err(400, 'VALIDATION_FAILED', 'review_status', [fe('review_status', 'invalid_value', '허용되지 않는 검토 상태입니다')]))
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      if (target === 'REVIEWED' && !sref) return fail(route, err(400, 'VALIDATION_FAILED', 'source_ref', [fe('source_ref', 'required', '검토 확정에는 기관명·자료명·확인일(source_ref)이 필요합니다')]))
      const logRow = findPest(a.pest_log_id)
      if (logRow && isClosed(logRow.occurred_date)) return fail(route, closedErr())
      if (a.requested_by === ME) return fail(route, err(403, 'PERMISSION_DENIED', '본인이 요청한 AI 조언은 검토할 수 없습니다.'))
      if (a.review_status === target) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 같은 검토 상태입니다.'))
      if (typeof body.expected_updated_at === 'string' && body.expected_updated_at !== a.updated_at) return fail(route, err(409, 'CONCURRENT_UPDATE', '다른 사용자가 먼저 수정했습니다'))
      fake.history.push({ response_id: a.response_id, previous_status: a.review_status, new_status: target, reviewer_user_id: ME, reviewer_role: opts.role, reason, source_ref: target === 'REVIEWED' ? (sref as FAdvice['review_source']) : null, changed_at: nowIso() })
      a.review_status = target as FAdvice['review_status']
      a.review_source = target === 'REVIEWED' ? (sref as FAdvice['review_source']) : null
      a.updated_at = '2027-10-20T03:00:02+00:00'
      return json(route, 200, adviceView(a))
    }
    if ((m = /^\/ai-responses\/([^/]+)\/review-history$/.exec(path)) && req.method() === 'GET') {
      if (!has('PEST_DISEASE_VIEW')) return denied(route)
      const items = fake.history.filter((h) => h.response_id === m![1])
      return json(route, 200, { items: items.map((h) => ({ previous_status: h.previous_status, new_status: h.new_status, reviewer_user_id: h.reviewer_user_id, reviewer_role: h.reviewer_role, reason: h.reason, source_ref: h.source_ref, changed_at: h.changed_at })), total: items.length, limit: 100, offset: 0 })
    }
    if ((m = /^\/ai-responses\/([^/]+)\/feedback$/.exec(path)) && req.method() === 'POST') {
      if (!has('PEST_DISEASE_VIEW')) return denied(route)
      const a = fake.advices.find((x) => x.response_id === m![1])
      if (!a) return denied(route)
      const rating = typeof body.rating === 'string' ? body.rating : ''
      if (!rating) return fail(route, err(400, 'VALIDATION_FAILED', 'rating', [fe('rating', 'required', '평가를 선택해 주세요')]))
      fake.feedback.push({ response_id: a.response_id, rating, comment: typeof body.comment === 'string' ? body.comment : null })
      return json(route, 201, { feedback_id: `f${fake.feedback.length}`, response_id: a.response_id, rating, comment: body.comment ?? null, submitted_at: nowIso() })
    }
    if (path === '/approvals/pending' && req.method() === 'GET') {
      const type = url.searchParams.get('type')
      if (type !== 'PEST_DISEASE_APPROVE') return json(route, 200, { items: [], total: 0, limit: 100, offset: 0 })
      if (!has('PEST_DISEASE_APPROVE')) return json(route, 200, { items: [], total: 0, limit: 100, offset: 0 }) // ADR-0063 item 4: empty list, not 403
      const items = fake.advices
        .filter((a) => a.review_status !== 'REVIEWED' && a.requested_by !== ME)
        .map((a) => ({ type: 'PEST_DISEASE_APPROVE', target_id: a.response_id, title: 'AI 병해충 조언 검토 대기', crop_cycle_id: a.crop_cycle_id, requested_at: a.created_at, requested_by: a.requested_by, farm_business_id: 'farm-1' }))
      return json(route, 200, { items, total: items.length, limit: 100, offset: 0 })
    }
    return route.continue()
  })
  return fake
}
