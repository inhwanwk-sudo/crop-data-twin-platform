// Network-boundary fake of the growth-survey API for the MOCK-mode E2E of WO-421 (SCR-GROW-M-01 mobile input, SCR-GROW-01 PC list and correction, SCR-GROW-02
// summary; FR-GROW-01~04). It follows API spec Extended v1.10 section 1 and the REAL backend behaviour recorded in RESULT-WO-401 / QA-WO-416 section 11-10:
//   GET /growth-stages (10 stages, `required_fields` of the PROVISIONAL ADR-0078 table, `is_provisional: true`),
//   POST /growth-observations (400 on format / missing key fields / no measured value [AT_LEAST_ONE_REQUIRED on the 7 fields]; 403 outside the caller's cycles;
//     409 CLOSED_PERIOD; then 422 VALIDATION_FAILED with field_errors REQUIRED_BY_STAGE / OUT_OF_RANGE), GET /growth-observations ({items,total,limit,offset}, oldest
//     first, cancelled rows left out, photos included; farm_business_id or crop_cycle_id needed), GET /growth-observations/{id},
//   PATCH /growth-observations/{id} (reason required; FIELD_WORKER only own records; closed 409 -> optimistic lock 409 -> cancelled 409 -> no change 400 -> one value 400 ->
//     422 on the merged values), POST .../cancel (reason; 409 INVALID_STATE_TRANSITION), POST .../photos (multipart file + channel + description [required]; 5 in all,
//     3 from the PC -> 409; Idempotency-Key replay), GET /files/{file_id}, GET /crop-cycles/{id}/growth-summary (series, latest_by_stage, harvest|null, quality|null),
//   GET /farm-businesses/{id}/close-status?month= (ADR-0177 item 2), crop cycles and fields.
// No money key in any body for any role. GET /auth/me and /nav-menu-items come from the WO-010 fake (DDL 18 seeds).
// MOCK: nothing here is the real backend; the real-backend run is growth/real/*.real.ts.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const ME = '00000000-0000-4000-8000-0000000000f1'
export const OTHER = '00000000-0000-4000-8000-0000000000f2'
export const C1 = '2027-A01-RICE-KOS-TG-0001'
export const C2 = '2027-A02-RICE-KOS-TG-0001'
export const FIELD1 = '70000000-0000-4000-8000-000000000001'

export const ST = {
  PLAN: 'b0000000-0000-4000-8000-000000000001',
  SEED: 'b0000000-0000-4000-8000-000000000002',
  FIELD: 'b0000000-0000-4000-8000-000000000003',
  TRANSPLANT: 'b0000000-0000-4000-8000-000000000004',
  ROOTING: 'b0000000-0000-4000-8000-000000000005',
  TILLERING: 'b0000000-0000-4000-8000-000000000006',
  PANICLE: 'b0000000-0000-4000-8000-000000000007',
  HEADING: 'b0000000-0000-4000-8000-000000000008',
  RIPENING: 'b0000000-0000-4000-8000-000000000009',
  HARVEST: 'b0000000-0000-4000-8000-00000000000a',
}
const STAGES: Array<{ id: string; code: string; name: string; required: string[] }> = [
  { id: ST.PLAN, code: 'RICE-STAGE-PLAN', name: '작형계획기', required: [] },
  { id: ST.SEED, code: 'RICE-STAGE-SEED', name: '종자·육묘기', required: [] },
  { id: ST.FIELD, code: 'RICE-STAGE-FIELD', name: '본답준비기', required: [] },
  { id: ST.TRANSPLANT, code: 'RICE-STAGE-TRANSPLANT', name: '이앙기', required: [] },
  { id: ST.ROOTING, code: 'RICE-STAGE-ROOTING', name: '활착기', required: [] },
  { id: ST.TILLERING, code: 'RICE-STAGE-TILLERING', name: '분얼기', required: ['tiller_count'] },
  { id: ST.PANICLE, code: 'RICE-STAGE-PANICLE', name: '유수형성기', required: ['plant_height_cm', 'leaf_color'] },
  { id: ST.HEADING, code: 'RICE-STAGE-HEADING', name: '출수기', required: ['heading_date', 'heading_rate_pct'] },
  { id: ST.RIPENING, code: 'RICE-STAGE-RIPENING', name: '등숙기', required: ['ripening_status', 'lodging_yn'] },
  { id: ST.HARVEST, code: 'RICE-STAGE-HARVEST', name: '수확기', required: [] },
]
export const MEASURES = ['plant_height_cm', 'tiller_count', 'leaf_color', 'heading_date', 'heading_rate_pct', 'ripening_status', 'lodging_yn'] as const

// Seeded observations of C1 (ascending by date; "today" = 2027-10-20)
export const G1 = '81000000-0000-4000-8000-000000000001' // 2027-07-10 TILLERING tiller 18, height 45, written by ME
export const G2 = '81000000-0000-4000-8000-000000000002' // 2027-08-05 PANICLE height 78 + leaf 진녹색, written by OTHER
export const G3 = '81000000-0000-4000-8000-000000000003' // 2027-09-02 HEADING heading_date + rate 60 (closed month 2027-09), written by ME
export const G4 = '81000000-0000-4000-8000-000000000004' // 2027-10-05 RIPENING DOUGH, lodging false, written by ME
export const G_GONE = '81000000-0000-4000-8000-000000000009' // cancelled

export interface FPhoto {
  file_id: string
  observation_id: string
  upload_channel: 'MOBILE' | 'PC'
  description: string | null
  created_at: string
  created_by: string
}
export interface FObs {
  observation_id: string
  crop_cycle_id: string
  work_log_id: string | null
  growth_stage_detail_id: string
  observed_date: string
  plant_height_cm: number | null
  tiller_count: number | null
  leaf_color: string | null
  heading_date: string | null
  heading_rate_pct: number | null
  ripening_status: string | null
  lodging_yn: boolean | null
  extra_data: Record<string, unknown> | null
  created_at: string
  created_by: string
  updated_at: string
  cancelled_at: string | null
  cancelled_by: string | null
  cancel_reason: string | null
}

export function seedObservations(): FObs[] {
  const mk = (p: Partial<FObs> & Pick<FObs, 'observation_id' | 'growth_stage_detail_id' | 'observed_date' | 'created_by'>): FObs => ({
    crop_cycle_id: C1,
    work_log_id: null,
    plant_height_cm: null,
    tiller_count: null,
    leaf_color: null,
    heading_date: null,
    heading_rate_pct: null,
    ripening_status: null,
    lodging_yn: null,
    extra_data: null,
    created_at: '2027-07-10T01:00:00+00:00',
    updated_at: '2027-07-10T01:00:00+00:00',
    cancelled_at: null,
    cancelled_by: null,
    cancel_reason: null,
    ...p,
  })
  return [
    mk({ observation_id: G1, growth_stage_detail_id: ST.TILLERING, observed_date: '2027-07-10', tiller_count: 18, plant_height_cm: 45, created_by: ME, extra_data: { measure_method: '10포기 평균' } }),
    mk({ observation_id: G2, growth_stage_detail_id: ST.PANICLE, observed_date: '2027-08-05', plant_height_cm: 78, leaf_color: '진녹색', created_by: OTHER }),
    mk({ observation_id: G3, growth_stage_detail_id: ST.HEADING, observed_date: '2027-09-02', heading_date: '2027-08-30', heading_rate_pct: 60, created_by: ME }),
    mk({ observation_id: G4, growth_stage_detail_id: ST.RIPENING, observed_date: '2027-10-05', ripening_status: 'DOUGH', lodging_yn: false, created_by: ME }),
    mk({ observation_id: G_GONE, growth_stage_detail_id: ST.ROOTING, observed_date: '2027-06-20', plant_height_cm: 20, created_by: ME, cancelled_at: '2027-06-21T00:00:00+00:00', cancelled_by: ME, cancel_reason: '중복' }),
  ]
}

export interface FakeGrowthOptions {
  role: RoleCode
  permissions?: string[]
  memberships?: FakeMembership[]
}
export interface FakeGrowth {
  rows: FObs[]
  photos: FPhoto[]
  /** `METHOD /path` of every growth-related request. */
  calls: string[]
  /** Every growth-related request URL (path + query). */
  urls: string[]
  writes: Array<{ key: string; body: Record<string, unknown>; headers: Record<string, string>; raw: string | null }>
  failNext: { status: number; body: unknown } | null
  /** true = the growth API fails like a dead network until set back to false. */
  offline: boolean
  loseNextPostResponse: boolean
  closedMonths: string[]
  /** true = close-status answers "open" for every month (a month closed meanwhile is only known to the 409 of the write). */
  closeStatusBlind: boolean
  /** C1 has harvest + quality by default; set to null to see the NULL-safe summary. */
  harvest: Record<string, unknown> | null
  quality: Record<string, unknown> | null
  fileCalls: string[]
  closeStatusCalls: string[]
}

export const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => ({ field, code, message })

declare const Buffer: { from(data: string, encoding: string): never }
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')

const isBlank = (v: unknown) => v === null || v === undefined || (typeof v === 'string' && v.trim() === '')

export async function installFakeGrowth(page: Page, opts: FakeGrowthOptions): Promise<FakeGrowth> {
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
  const fake: FakeGrowth = {
    rows: seedObservations(),
    photos: [],
    calls: [],
    urls: [],
    writes: [],
    failNext: null,
    offline: false,
    loseNextPostResponse: false,
    closedMonths: ['2027-09'],
    closeStatusBlind: false,
    harvest: {
      harvest_count: 2,
      period: { start: '2027-10-10', end: '2027-10-18' },
      raw_harvest_qty_total: 5200.5,
      dried_qty_total: 4100,
      processed_qty_total: 3900,
      marketable_qty_total: 3700,
      non_marketable_qty_total: 200,
    },
    quality: {
      test_count: 2,
      latest: { quality_test_id: 'q1', harvest_log_id: 'h1', test_date: '2027-10-19', moisture_percent: 15.2, defect_rate: null, marketable_rate: 92.5, whole_grain_rate: 88, official_grade: '1등', buyer_grade: null },
    },
    fileCalls: [],
    closeStatusCalls: [],
  }
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
  const closedErr = () => err(409, 'CLOSED_PERIOD', '마감된 월의 기록입니다. 마감 해제(재오픈) 요청이 필요합니다.')
  const isClosed = (date: string) => fake.closedMonths.includes(date.slice(0, 7))
  let seq = 20
  const nowIso = () => '2027-10-20T03:00:00+00:00'

  const stageOf = (id: string) => STAGES.find((s) => s.id === id)
  const present = (r: FObs) => {
    const s = stageOf(r.growth_stage_detail_id)
    const photos = fake.photos
      .filter((p) => p.observation_id === r.observation_id)
      .map(({ file_id, upload_channel, description, created_at, created_by }) => ({ file_id, upload_channel, description, created_at, created_by }))
    return {
      observation_id: r.observation_id,
      crop_cycle_id: r.crop_cycle_id,
      work_log_id: r.work_log_id,
      growth_stage_detail_id: r.growth_stage_detail_id,
      growth_stage_code: s?.code ?? null,
      growth_stage_name: s?.name ?? null,
      observed_date: r.observed_date,
      plant_height_cm: r.plant_height_cm,
      tiller_count: r.tiller_count,
      leaf_color: r.leaf_color,
      heading_date: r.heading_date,
      heading_rate_pct: r.heading_rate_pct,
      ripening_status: r.ripening_status,
      lodging_yn: r.lodging_yn,
      extra_data: r.extra_data,
      photos,
      photo_count: photos.length,
      created_at: r.created_at,
      created_by: r.created_by,
      updated_at: r.updated_at,
      cancelled_at: r.cancelled_at,
      cancelled_by: r.cancelled_by,
      cancel_reason: r.cancel_reason,
    }
  }
  const mayWrite = (r: FObs) => !isFw || r.created_by === ME
  const find = (id: string) => fake.rows.find((x) => x.observation_id === id)
  const photoKeys = new Map<string, unknown>()

  /** Format / type checks of the values (400) and the 400 "one value"; returns the parsed values or an error. */
  const parse = (body: Record<string, unknown>, only?: string[]) => {
    const out: Record<string, unknown> = {}
    const errors: Array<{ field: string; code: string; message: string }> = []
    const want = (k: string) => (only ? only.includes(k) : true)
    const num = (k: string, integer = false) => {
      if (!(k in body) || !want(k)) return
      const v = body[k]
      if (v === null) {
        out[k] = null
        return
      }
      if (typeof v !== 'number' || !Number.isFinite(v) || (integer && !Number.isInteger(v))) errors.push(fe(k, 'invalid_number', `${k} 은(는) 숫자여야 합니다`))
      else out[k] = v
    }
    const date = (k: string) => {
      if (!(k in body) || !want(k)) return
      const v = body[k]
      if (v === null) {
        out[k] = null
        return
      }
      if (typeof v !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(v)) errors.push(fe(k, 'invalid_date', `${k} 은(는) YYYY-MM-DD 날짜여야 합니다`))
      else out[k] = v
    }
    num('plant_height_cm')
    num('tiller_count', true)
    num('heading_rate_pct')
    date('heading_date')
    date('observed_date')
    if ('leaf_color' in body) out.leaf_color = typeof body.leaf_color === 'string' && body.leaf_color.trim() !== '' ? body.leaf_color.trim() : null
    if ('ripening_status' in body) {
      const v = body.ripening_status
      if (v === null) out.ripening_status = null
      else if (typeof v !== 'string' || !['MILKY', 'DOUGH', 'RIPE'].includes(v)) errors.push(fe('ripening_status', 'invalid_choice', '등숙상태(ripening_status)는 MILKY, DOUGH, RIPE 중 하나여야 합니다'))
      else out.ripening_status = v
    }
    if ('lodging_yn' in body) {
      const v = body.lodging_yn
      if (v === null) out.lodging_yn = null
      else if (typeof v !== 'boolean') errors.push(fe('lodging_yn', 'invalid_type', '도복여부(lodging_yn)는 true/false 여야 합니다'))
      else out.lodging_yn = v
    }
    if ('growth_stage_detail_id' in body) out.growth_stage_detail_id = body.growth_stage_detail_id
    if ('extra_data' in body) out.extra_data = body.extra_data
    return { out, errors }
  }
  const hasMeasurement = (v: Record<string, unknown>) => MEASURES.some((k) => !isBlank(v[k]))
  const oneValueError = () => {
    const msg = '측정값(초장·분얼수·엽색·출수일·출수율·등숙상태·도복여부)을 1개 이상 입력해야 합니다'
    return err(400, 'VALIDATION_FAILED', msg, MEASURES.map((f) => fe(f, 'AT_LEAST_ONE_REQUIRED', msg)))
  }
  const issues = (stageId: string, v: Record<string, unknown>) => {
    const out: Array<{ field: string; code: string; message: string }> = []
    for (const k of ['plant_height_cm', 'tiller_count'] as const) if (typeof v[k] === 'number' && ((v[k] as number) < 0 || (v[k] as number) >= 1_000_000)) out.push(fe(k, 'OUT_OF_RANGE', `${k} 은(는) 0 이상 1000000 미만이어야 합니다`))
    if (typeof v.heading_rate_pct === 'number' && (v.heading_rate_pct < 0 || v.heading_rate_pct > 100)) out.push(fe('heading_rate_pct', 'OUT_OF_RANGE', '출수율은 0~100 범위여야 합니다'))
    for (const f of stageOf(stageId)?.required ?? []) if (isBlank(v[f])) out.push(fe(f, 'REQUIRED_BY_STAGE', `이 생육단계에서는 ${f} 이(가) 필수입니다`))
    return out
  }
  const unprocessable = (list: Array<{ field: string; code: string; message: string }>) => err(422, 'VALIDATION_FAILED', '생육조사 값이 규칙에 맞지 않습니다', list)

  await page.route(/\/api\/v1\/(crop-cycles|fields|growth-stages|growth-observations|files|farm-businesses)(\/|\?|$)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    const isGrowth = /^\/(growth-stages|growth-observations|files)/.test(path) || /^\/crop-cycles\/[^/]+\/growth-summary$/.test(path)
    const isClose = /^\/farm-businesses\/[^/]+\/close-status$/.test(path)
    if (!isGrowth && !isClose && path !== '/crop-cycles' && path !== '/fields') return route.fallback()
    if (isGrowth) {
      fake.urls.push(url.pathname + url.search)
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
    if (write && isGrowth) fake.writes.push({ key, body, headers: req.headers(), raw: multipart ? null : rawText })
    if (fake.offline && isGrowth) return route.abort('internetdisconnected')
    if (write && fake.failNext && isGrowth) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    let m: RegExpExecArray | null

    if (path === '/crop-cycles') return json(route, 200, { items: [{ crop_cycle_id: C1, field_id: FIELD1, status: 'IN_PROGRESS' }, { crop_cycle_id: C2, field_id: 'f2', status: 'IN_PROGRESS' }] })
    if (path === '/fields') return json(route, 200, { items: [{ field_id: FIELD1, field_code: 'A01', name: '무안 1번 논', farm_business_id: 'farm-1' }] })
    if (isClose) {
      const month = url.searchParams.get('month') ?? ''
      fake.closeStatusCalls.push(month)
      return json(route, 200, { farm_business_id: 'farm-1', month, monthly_closed: !fake.closeStatusBlind && fake.closedMonths.includes(month), monthly_close_period_id: null, closed_at: null, season_closed_cycles: [] })
    }

    if (path === '/growth-stages') {
      if (!has('GROWTH_VIEW')) return denied(route)
      return json(route, 200, {
        items: STAGES.map((s) => ({ growth_stage_detail_id: s.id, code: s.code, name: s.name, review_status: 'APPROVED', required_fields: s.required })),
        is_provisional: true,
        basis: 'ADR-0078',
        note: '단계별 필수 조사 항목은 공식 기준서 검증 전 잠정 기준입니다.',
        measurement_fields: [...MEASURES],
      })
    }
    if (path === '/growth-observations' && req.method() === 'GET') {
      if (!has('GROWTH_VIEW')) return denied(route)
      const cycle = url.searchParams.get('crop_cycle_id')
      if (!cycle && !url.searchParams.get('farm_business_id')) return fail(route, err(400, 'VALIDATION_FAILED', 'farm_business_id or crop_cycle_id is required', [fe('farm_business_id', 'required', '농가(영농경영계정) 또는 작형을 지정하세요')]))
      const from = url.searchParams.get('from')
      const to = url.searchParams.get('to')
      const limit = Number(url.searchParams.get('limit') ?? 100)
      const offset = Number(url.searchParams.get('offset') ?? 0)
      const all = fake.rows
        .filter((r) => r.cancelled_at === null && (!cycle || r.crop_cycle_id === cycle) && (!from || r.observed_date >= from) && (!to || r.observed_date <= to))
        .sort((a, b) => a.observed_date.localeCompare(b.observed_date) || a.created_at.localeCompare(b.created_at))
      return json(route, 200, { items: all.slice(offset, offset + limit).map(present), total: all.length, limit, offset })
    }
    if (path === '/growth-observations' && req.method() === 'POST') {
      if (!has('GROWTH_CREATE')) return denied(route)
      const errors: Array<{ field: string; code: string; message: string }> = []
      if (typeof body.crop_cycle_id !== 'string') errors.push(fe('crop_cycle_id', 'required', '작형(crop_cycle_id)은(는) 필수입니다'))
      if (typeof body.growth_stage_detail_id !== 'string') errors.push(fe('growth_stage_detail_id', 'required', '생육단계(growth_stage_detail_id)은(는) 필수입니다'))
      if (typeof body.observed_date !== 'string') errors.push(fe('observed_date', 'required', '조사일(observed_date)은(는) 필수입니다'))
      const { out, errors: fmt } = parse(body)
      errors.push(...fmt)
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      if (!hasMeasurement(out)) return fail(route, oneValueError())
      if (isClosed(String(body.observed_date))) return fail(route, closedErr())
      const stage = stageOf(String(body.growth_stage_detail_id))
      if (!stage) return fail(route, err(400, 'VALIDATION_FAILED', '존재하지 않는 생육단계 코드입니다', [fe('growth_stage_detail_id', 'invalid_reference', '존재하지 않는 생육단계 코드입니다')]))
      const list = issues(stage.id, out)
      if (list.length) return fail(route, unprocessable(list))
      const row: FObs = {
        observation_id: `81000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`,
        crop_cycle_id: String(body.crop_cycle_id),
        work_log_id: null,
        growth_stage_detail_id: stage.id,
        observed_date: String(body.observed_date),
        plant_height_cm: (out.plant_height_cm as number | null | undefined) ?? null,
        tiller_count: (out.tiller_count as number | null | undefined) ?? null,
        leaf_color: (out.leaf_color as string | null | undefined) ?? null,
        heading_date: (out.heading_date as string | null | undefined) ?? null,
        heading_rate_pct: (out.heading_rate_pct as number | null | undefined) ?? null,
        ripening_status: (out.ripening_status as string | null | undefined) ?? null,
        lodging_yn: (out.lodging_yn as boolean | null | undefined) ?? null,
        extra_data: (out.extra_data as Record<string, unknown> | null | undefined) ?? null,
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
    if ((m = /^\/growth-observations\/([^/]+)$/.exec(path)) && req.method() === 'GET') {
      if (!has('GROWTH_VIEW')) return denied(route)
      const r = find(m[1])
      return r ? json(route, 200, present(r)) : denied(route)
    }
    if ((m = /^\/growth-observations\/([^/]+)$/.exec(path)) && req.method() === 'PATCH') {
      if (!has('GROWTH_CREATE')) return denied(route)
      const r = find(m[1])
      if (!r || !mayWrite(r)) return denied(route)
      const { out, errors } = parse(body)
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      if (isClosed(r.observed_date)) return fail(route, closedErr())
      if (typeof out.observed_date === 'string' && out.observed_date !== r.observed_date && isClosed(out.observed_date)) return fail(route, closedErr())
      if (typeof body.expected_updated_at === 'string' && body.expected_updated_at !== r.updated_at) return fail(route, err(409, 'CONCURRENT_UPDATE', '다른 사용자가 먼저 수정했습니다'))
      if (r.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 생육조사는 수정할 수 없습니다.'))
      const changes: Record<string, unknown> = {}
      for (const [k, v] of Object.entries(out)) if (JSON.stringify((r as unknown as Record<string, unknown>)[k] ?? null) !== JSON.stringify(v ?? null)) changes[k] = v
      if (Object.keys(changes).length === 0) return fail(route, err(400, 'VALIDATION_FAILED', '수정할 내용이 없습니다', [fe(Object.keys(out)[0] ?? 'reason', 'no_change', '수정할 내용이 없습니다')]))
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      const merged = { ...r, ...changes } as unknown as FObs
      if (!hasMeasurement(merged as unknown as Record<string, unknown>)) return fail(route, oneValueError())
      const list = issues(merged.growth_stage_detail_id, merged as unknown as Record<string, unknown>)
      if (list.length) return fail(route, unprocessable(list))
      Object.assign(r, changes)
      r.updated_at = '2027-10-20T03:00:01+00:00'
      return json(route, 200, present(r))
    }
    if ((m = /^\/growth-observations\/([^/]+)\/cancel$/.exec(path)) && req.method() === 'POST') {
      if (!has('GROWTH_CREATE')) return denied(route)
      const r = find(m[1])
      if (!r || !mayWrite(r)) return denied(route)
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      if (isClosed(r.observed_date)) return fail(route, closedErr())
      if (r.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 생육조사입니다. 취소는 되돌릴 수 없습니다.'))
      r.cancelled_at = nowIso()
      r.cancelled_by = ME
      r.cancel_reason = reason
      return json(route, 200, present(r))
    }
    if ((m = /^\/growth-observations\/([^/]+)\/photos$/.exec(path)) && req.method() === 'POST') {
      if (!has('GROWTH_CREATE')) return denied(route)
      const r = find(m[1])
      if (!r || !mayWrite(r)) return denied(route)
      const idem = req.headers()['idempotency-key']
      const buf = req.postDataBuffer()?.toString('latin1') ?? ''
      const channel = /name="channel"\r\n\r\n([A-Z]+)/.exec(buf)?.[1] ?? ''
      const rawDescription = /name="description"\r\n\r\n([^\r]*)/.exec(buf)?.[1] ?? ''
      const description = new TextDecoder().decode(Uint8Array.from(rawDescription, (c) => c.charCodeAt(0))) // the body was read as latin1: decode its UTF-8 bytes
      const hasFile = /name="file"; filename="[^"]+"/.test(buf)
      if (!hasFile) return fail(route, err(400, 'VALIDATION_FAILED', '파일이 필요합니다', [fe('file', 'required', '사진 파일을 선택해 주세요')]))
      if (!description) return fail(route, err(400, 'VALIDATION_FAILED', '설명은 필수입니다', [fe('description', 'required', '설명(description)은(는) 필수입니다')])) // the real backend requires it (RESULT-WO-401 §5-5)
      if (!['MOBILE', 'PC'].includes(channel)) return fail(route, err(400, 'VALIDATION_FAILED', 'channel', [fe('channel', 'required', 'channel은 MOBILE 또는 PC입니다')]))
      const k = idem ? `${idem}` : ''
      if (k && photoKeys.has(k)) return json(route, 201, photoKeys.get(k))
      const live = fake.photos.filter((p) => p.observation_id === r.observation_id)
      if (channel === 'PC' && live.filter((p) => p.upload_channel === 'PC').length >= 3) return fail(route, err(409, 'CONFLICT', 'PC에서는 생육조사당 사진을 3장까지 등록할 수 있습니다.', [fe('channel', 'PC_PHOTO_LIMIT', 'PC 채널 사진은 3장까지입니다')]))
      if (live.length >= 5) return fail(route, err(409, 'CONFLICT', '생육조사당 사진은 5장까지 등록할 수 있습니다.', [fe('file', 'PHOTO_LIMIT', '사진은 최대 5장입니다')]))
      const photo: FPhoto = { file_id: `91000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, observation_id: r.observation_id, upload_channel: channel as 'MOBILE' | 'PC', description: description || null, created_at: nowIso(), created_by: ME }
      fake.photos.push(photo)
      if (k) photoKeys.set(k, photo)
      const { file_id, upload_channel, description: d, created_at, created_by } = photo
      return json(route, 201, { file_id, upload_channel, description: d, created_at, created_by })
    }
    if ((m = /^\/files\/([^/]+)$/.exec(path)) && req.method() === 'GET') {
      fake.fileCalls.push(m[1])
      return route.fulfill({ status: 200, contentType: 'image/png', body: PNG })
    }
    if ((m = /^\/crop-cycles\/([^/]+)\/growth-summary$/.exec(path)) && req.method() === 'GET') {
      if (!has('GROWTH_VIEW')) return denied(route)
      const cycle = decodeURIComponent(m[1])
      const live = fake.rows.filter((r) => r.cancelled_at === null && r.crop_cycle_id === cycle).sort((a, b) => a.observed_date.localeCompare(b.observed_date))
      const series = live.map((r) => {
        const { photos: _p, photo_count: _c, ...rest } = present(r)
        void _p
        void _c
        return rest
      })
      const latest = new Map<string, Record<string, unknown>>()
      for (const o of live) {
        const s = stageOf(o.growth_stage_detail_id)!
        latest.set(s.code, { growth_stage_detail_id: s.id, code: s.code, name: s.name, observation_id: o.observation_id, observed_date: o.observed_date, ...Object.fromEntries(MEASURES.map((k) => [k, (o as unknown as Record<string, unknown>)[k]])) })
      }
      const order = STAGES.map((s) => s.code)
      const by = [...latest.values()].sort((a, b) => order.indexOf(String(a.code)) - order.indexOf(String(b.code)))
      return json(route, 200, {
        crop_cycle_id: cycle,
        is_reference_only: true,
        note: '수확·품질 예측의 참고자료입니다. 예측 확정값이 아닙니다.',
        observation_count: series.length,
        observations: series,
        latest_by_stage: by,
        harvest: cycle === C1 ? fake.harvest : null,
        quality: cycle === C1 ? fake.quality : null,
      })
    }
    return route.continue()
  })
  return fake
}
