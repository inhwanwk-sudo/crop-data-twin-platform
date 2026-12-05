// Network-boundary fake of the disaster API for the MOCK-mode E2E of WO-423 (SCR-DISASTER-01 PC, SCR-DISASTER-M-01 mobile; FR-DISASTER-01, 02, 04, 05).
// It follows API spec Extended v1.10 section 3 and the REAL backend behaviour recorded in RESULT-WO-404 (self-reported, qa-reviewed in QA-WO-416):
//  - POST /disaster-logs is multipart (evidence_photos[] 1..5, channel, texts); PATCH is JSON with `reason` (the manager's FIRST loss estimate needs none);
//    POST /disaster-logs/{id}/cancel {reason}; POST /disaster-logs/{id}/evidence-photos is multipart (file, description, channel, Idempotency-Key).
//  - Photo limits: 5 in total (6th = 409 PHOTO_LIMIT), PC channel 3 (409 PC_PHOTO_LIMIT). Closed month = 409 CLOSED_PERIOD (checked first).
//  - A FIELD_WORKER never gets a money key (estimated_loss_amount, total_estimated_loss_amount) in a response; sending one is 403 money_not_allowed;
//    a FIELD_WORKER corrects / cancels / adds photos only to the records they wrote (403 otherwise); GET /disaster-logs lists only assigned cycles.
//  - GET /disaster-logs: {items, total, limit, offset}; cancelled rows are left out. GET /crop-cycles/{id}/disaster-loss: total + by_disaster_type + is_estimate.
// MOCK: nothing here is the real backend; the real-backend run is disaster/real/disaster.real.ts.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const C1 = '2027-A01-RICE-KOS-TG-0001'
export const C2 = '2027-A02-GARL-SEO-TG-0001'
export const ME = '00000000-0000-4000-8000-0000000000f1' // the logged-in user of every fake (see menu/support/fakeBackend.ts)
export const OTHER = '00000000-0000-4000-8000-0000000000a2'
export const TODAY = '2027-10-20'

// DISASTER_TYPE codes (DDL 18): groups WEATHER / GROWTH_DAMAGE, details FLOOD DROUGHT TYPHOON HEAT (WEATHER) and LODGING (GROWTH_DAMAGE).
export const CAT = '10000000-0000-4000-8000-000000000001'
export const G_WEATHER = '10000000-0000-4000-8000-0000000000a1'
export const G_GROWTH = '10000000-0000-4000-8000-0000000000a2'
export const D_FLOOD = '10000000-0000-4000-8000-0000000000b1'
export const D_DROUGHT = '10000000-0000-4000-8000-0000000000b2'
export const D_TYPHOON = '10000000-0000-4000-8000-0000000000b3'
export const D_HEAT = '10000000-0000-4000-8000-0000000000b4'
export const D_LODGING = '10000000-0000-4000-8000-0000000000b5'

const detail = (id: string, parent: string | null, code: string, name: string) => ({
  category_id: CAT,
  detail_id: id,
  parent_detail_id: parent,
  detail_code: code,
  detail_name: name,
  confidence_level: null,
  review_status: 'APPROVED',
  is_active: true,
})
export const CODE_DETAILS = [
  detail(G_WEATHER, null, 'WEATHER', '기상재해'),
  detail(G_GROWTH, null, 'GROWTH_DAMAGE', '생육장해'),
  detail(D_FLOOD, G_WEATHER, 'FLOOD', '침수'),
  detail(D_DROUGHT, G_WEATHER, 'DROUGHT', '가뭄'),
  detail(D_TYPHOON, G_WEATHER, 'TYPHOON', '태풍'),
  detail(D_HEAT, G_WEATHER, 'HEAT', '폭염'),
  detail(D_LODGING, G_GROWTH, 'LODGING', '도복'),
]
const NAME: Record<string, [string, string]> = Object.fromEntries(CODE_DETAILS.map((d) => [d.detail_id, [d.detail_code, d.detail_name]]))

export const L_OPEN = '90000000-0000-4000-8000-000000000001' // C1 typhoon + lodging, ongoing, no loss yet, by OTHER, 2 MOBILE photos
export const L_FLOOD = '90000000-0000-4000-8000-000000000002' // C1 flood, ended, loss 3,000,000, by ME, 3 photos (1 PC)
export const L_DROUGHT = '90000000-0000-4000-8000-000000000003' // C2 drought, ended, loss 1,500,000, by OTHER, 1 photo
export const L_CLOSED = '90000000-0000-4000-8000-000000000004' // C1 heat in the closed month 2027-06, by ME
export const L_MINE_OPEN = '90000000-0000-4000-8000-000000000005' // C1 heat, ongoing, no loss, by ME, 4 photos (2 PC)
export const L_FULL = '90000000-0000-4000-8000-000000000006' // C1 flood, ongoing, by ME, 5 photos (all MOBILE): no more can be added

export interface FPhoto {
  file_id: string
  disaster_log_id: string
  upload_channel: 'MOBILE' | 'PC'
  created_at: string
  created_by: string
}
export interface FLog {
  disaster_log_id: string
  crop_cycle_id: string
  field_id: string
  disaster_detail_id: string
  symptom_detail_id: string | null
  start_date: string
  end_date: string | null
  damaged_area_m2: number
  estimated_loss_amount: number | null
  created_at: string
  created_by: string
  updated_at: string
  cancelled_at: string | null
  cancel_reason: string | null
}

let photoSeq = 0
const photo = (log: string, ch: 'MOBILE' | 'PC', by: string): FPhoto => ({
  file_id: `a0000000-0000-4000-8000-${String(++photoSeq).padStart(12, '0')}`,
  disaster_log_id: log,
  upload_channel: ch,
  created_at: '2027-10-01T01:00:00+00:00',
  created_by: by,
})
const log = (p: Partial<FLog> & Pick<FLog, 'disaster_log_id' | 'crop_cycle_id' | 'disaster_detail_id' | 'start_date' | 'created_by'>): FLog => ({
  field_id: 'f1',
  symptom_detail_id: null,
  end_date: null,
  damaged_area_m2: 100,
  estimated_loss_amount: null,
  created_at: '2027-10-01T01:00:00+00:00',
  updated_at: '2027-10-01T01:00:00+00:00',
  cancelled_at: null,
  cancel_reason: null,
  ...p,
})

export function seedLogs(): { rows: FLog[]; photos: FPhoto[] } {
  const rows = [
    log({ disaster_log_id: L_OPEN, crop_cycle_id: C1, disaster_detail_id: D_TYPHOON, symptom_detail_id: D_LODGING, start_date: '2027-09-10', damaged_area_m2: 1200, created_by: OTHER }),
    log({ disaster_log_id: L_FLOOD, crop_cycle_id: C1, disaster_detail_id: D_FLOOD, start_date: '2027-08-01', end_date: '2027-08-03', damaged_area_m2: 500, estimated_loss_amount: 3_000_000, created_by: ME }),
    log({ disaster_log_id: L_DROUGHT, crop_cycle_id: C2, disaster_detail_id: D_DROUGHT, start_date: '2027-07-15', end_date: '2027-07-20', damaged_area_m2: 800, estimated_loss_amount: 1_500_000, created_by: OTHER }),
    log({ disaster_log_id: L_CLOSED, crop_cycle_id: C1, disaster_detail_id: D_HEAT, start_date: '2027-06-05', end_date: '2027-06-06', damaged_area_m2: 100, estimated_loss_amount: 100_000, created_by: ME }),
    log({ disaster_log_id: L_MINE_OPEN, crop_cycle_id: C1, disaster_detail_id: D_HEAT, start_date: '2027-10-01', damaged_area_m2: 300, created_by: ME }),
    log({ disaster_log_id: L_FULL, crop_cycle_id: C1, disaster_detail_id: D_FLOOD, start_date: '2027-10-05', damaged_area_m2: 250, created_by: ME }),
  ]
  const photos = [
    photo(L_OPEN, 'MOBILE', OTHER),
    photo(L_OPEN, 'MOBILE', OTHER),
    photo(L_FLOOD, 'MOBILE', ME),
    photo(L_FLOOD, 'MOBILE', ME),
    photo(L_FLOOD, 'PC', ME),
    photo(L_DROUGHT, 'MOBILE', OTHER),
    photo(L_CLOSED, 'MOBILE', ME),
    photo(L_MINE_OPEN, 'MOBILE', ME),
    photo(L_MINE_OPEN, 'MOBILE', ME),
    photo(L_MINE_OPEN, 'PC', ME),
    photo(L_MINE_OPEN, 'PC', ME),
    ...Array.from({ length: 5 }, () => photo(L_FULL, 'MOBILE', ME)),
  ]
  return { rows, photos }
}

export interface WriteRecord {
  key: string
  /** JSON body (PATCH, cancel) or the text fields of a multipart body. */
  body: Record<string, unknown>
  /** Number of file parts of a multipart body, with the part name. */
  files: Array<{ name: string; filename: string; bytes: number }>
  headers: Record<string, string>
}

export interface FakeOptions {
  role: RoleCode
  permissions?: string[]
  memberships?: FakeMembership[]
}
export interface FakeDisaster {
  rows: FLog[]
  photos: FPhoto[]
  /** `METHOD /path` of every disaster-related request (code, cycle, log, file calls included). */
  calls: string[]
  /** Every request URL (path + query). */
  urls: string[]
  writes: WriteRecord[]
  /** Every response body (as text) the fake sent for the disaster / loss endpoints, to prove what a role can see on the wire. */
  responses: string[]
  failNext: { status: number; body: unknown } | null
  /** true = the disaster API fails like a dead network until set back to false. */
  offline: boolean
  /** The next POST /disaster-logs or evidence photo is stored by the server but its answer never arrives (lost response). */
  loseNextPostResponse: boolean
  /** Months (YYYY-MM) that are closed. */
  closedMonths: string[]
  /** A misbehaving server that sends money keys to a FIELD_WORKER anyway (proves the screen never shows them). */
  leakMoney: boolean
  /** Idempotency-Key -> stored photo response of that call. */
  keyed: Map<string, { status: number; body: unknown }>
}

export const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => ({ field, code, message })

// @types/node is not installed (unapproved package): Buffer is only needed to hand bytes to Playwright, so it is declared here.
declare const Buffer: { from(data: string, encoding: string): any } // eslint-disable-line @typescript-eslint/no-explicit-any

/** Minimal multipart reader over the latin1 text of the body: text fields and file parts (name, filename, size in bytes). */
export function parseMultipart(raw: string, contentType: string): { fields: Record<string, string>; files: WriteRecord['files'] } {
  const out = { fields: {} as Record<string, string>, files: [] as WriteRecord['files'] }
  const m = /boundary=(?:"([^"]+)"|([^;]+))/.exec(contentType)
  if (!raw || !m) return out
  const boundary = `--${m[1] ?? m[2]}`
  for (const part of raw.split(boundary).slice(1)) {
    if (part.startsWith('--')) break // the closing boundary
    const split = part.indexOf('\r\n\r\n')
    if (split < 0) continue
    const head = part.slice(0, split)
    const body = part.slice(split + 4, part.length - 2) // the CRLF before the next boundary is not part of the value
    const name = /name="([^"]*)"/.exec(head)?.[1] ?? ''
    const filename = /filename="([^"]*)"/.exec(head)?.[1]
    if (filename !== undefined) out.files.push({ name, filename, bytes: body.length })
    else out.fields[name] = decodeURIComponent(escape(body)) // latin1 text of an UTF-8 value back to the characters
  }
  return out
}

// A valid 1x1 PNG (the same bytes the real-backend photo specs of earlier WOs upload), used for every file the fake serves.
export const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64')

export async function installFakeDisaster(page: Page, opts: FakeOptions): Promise<FakeDisaster> {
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
          memberships: [{ farm_business_id: 'farm-1', farm_name: '무안 영농조합 1농장', business_type: 'INDIVIDUAL_FARMER', role_code: opts.role, data_scope: opts.role === 'FIELD_WORKER' ? 'ASSIGNED_FIELDS' : 'ALL_FARM', permissions: opts.permissions }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const worker = opts.role === 'FIELD_WORKER' // the only role that never sees or sends money (ADR-0176 #2)
  const seed = seedLogs()
  const fake: FakeDisaster = {
    rows: seed.rows,
    photos: seed.photos,
    calls: [],
    urls: [],
    writes: [],
    responses: [],
    failNext: null,
    offline: false,
    loseNextPostResponse: false,
    closedMonths: ['2027-06'],
    leakMoney: false,
    keyed: new Map(),
  }
  const json = (route: Route, status: number, body: unknown) => {
    fake.responses.push(JSON.stringify(body))
    return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  }
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
  const closedErr = () => err(409, 'CLOSED_PERIOD', '마감된 월의 기록입니다. 마감 해제(재오픈) 요청이 필요합니다.')
  const isClosed = (d: string) => fake.closedMonths.includes(d.slice(0, 7))
  let seq = 20
  const hideMoney = (o: Record<string, unknown>) => {
    if (!worker || fake.leakMoney) return o
    const { estimated_loss_amount: _a, total_estimated_loss_amount: _b, ...rest } = o
    return rest
  }
  const livePhotos = (id: string) => fake.photos.filter((p) => p.disaster_log_id === id)
  const present = (r: FLog) =>
    hideMoney({
      disaster_log_id: r.disaster_log_id,
      crop_cycle_id: r.crop_cycle_id,
      field_id: r.field_id,
      disaster_detail_id: r.disaster_detail_id,
      disaster_detail_code: NAME[r.disaster_detail_id][0],
      disaster_detail_name: NAME[r.disaster_detail_id][1],
      symptom_detail_id: r.symptom_detail_id,
      symptom_detail_code: r.symptom_detail_id ? NAME[r.symptom_detail_id][0] : null,
      symptom_detail_name: r.symptom_detail_id ? NAME[r.symptom_detail_id][1] : null,
      start_date: r.start_date,
      end_date: r.end_date,
      is_ongoing: r.end_date === null,
      damaged_area_m2: r.damaged_area_m2,
      estimated_loss_amount: r.estimated_loss_amount,
      is_estimate: true,
      evidence_photo_count: livePhotos(r.disaster_log_id).length,
      created_at: r.created_at,
      created_by: r.created_by,
      updated_at: r.updated_at,
      cancelled_at: r.cancelled_at,
      cancelled_by: r.cancelled_at ? ME : null,
      cancel_reason: r.cancel_reason,
    })
  const withPhotos = (r: FLog) => ({ ...present(r), evidence_photos: livePhotos(r.disaster_log_id) })
  const assigned = (cycle: string) => !worker || cycle === C1 // FIELD_WORKER: ASSIGNED_FIELDS = cycle 1 only
  const lossOf = (cycle: string) => {
    const rows = fake.rows.filter((r) => r.crop_cycle_id === cycle && r.cancelled_at === null)
    const by = new Map<string, { n: number; amount: number }>()
    for (const r of rows) {
      const e = by.get(r.disaster_detail_id) ?? { n: 0, amount: 0 }
      e.n += 1
      e.amount += r.estimated_loss_amount ?? 0
      by.set(r.disaster_detail_id, e)
    }
    return {
      crop_cycle_id: cycle,
      total_estimated_loss_amount: String(rows.reduce((a, r) => a + (r.estimated_loss_amount ?? 0), 0)), // the real backend sends Decimal sums as JSON text
      is_estimate: true,
      record_count: rows.length,
      unestimated_count: rows.filter((r) => r.estimated_loss_amount === null).length,
      by_disaster_type: [...by].map(([id, v]) => ({ disaster_detail_id: id, disaster_code: NAME[id][0], disaster_name: NAME[id][1], category_code: id === D_LODGING ? 'GROWTH_DAMAGE' : 'WEATHER', record_count: v.n, estimated_loss_amount: String(v.amount) })),
    }
  }
  const photoCounts = (id: string) => {
    const live = livePhotos(id)
    return { total: live.length, pc: live.filter((p) => p.upload_channel === 'PC').length }
  }
  const nums = (v: unknown): number | null => {
    if (typeof v === 'number') return v
    if (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v))) return Number(v)
    return null
  }
  const isDate = (v: unknown): v is string => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v)
  const symptomOk = (id: string) => NAME[id] !== undefined && CODE_DETAILS.find((d) => d.detail_id === id)?.parent_detail_id === G_GROWTH
  const causeOk = (id: string) => CODE_DETAILS.find((d) => d.detail_id === id)?.parent_detail_id != null

  await page.route(/\/api\/v1\/(crop-cycles|disaster-logs|code-categories|code-details|files)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    const write = req.method() !== 'GET'
    const ct = req.headers()['content-type'] ?? ''
    let body: Record<string, unknown> = {}
    let files: WriteRecord['files'] = []
    if (write && ct.startsWith('multipart/form-data')) {
      const mp = parseMultipart(req.postDataBuffer()?.toString('latin1') ?? '', ct)
      body = mp.fields
      files = mp.files
    } else if (write) {
      body = (req.postDataJSON() ?? {}) as Record<string, unknown>
    }
    if (write) fake.writes.push({ key, body, files, headers: req.headers() })
    if (fake.offline && (path.startsWith('/disaster-logs') || path.includes('/disaster-loss'))) return route.abort('internetdisconnected')
    if (write && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    let m: RegExpExecArray | null

    if (path === '/crop-cycles') {
      return json(route, 200, {
        items: [
          { crop_cycle_id: C1, field_id: 'f1', status: 'IN_PROGRESS' },
          { crop_cycle_id: C2, field_id: 'f2', status: 'IN_PROGRESS' },
        ].filter((c) => assigned(c.crop_cycle_id)),
      })
    }
    if (path === '/code-categories') return json(route, 200, { items: [{ category_id: CAT, category_group: 'DISASTER_TYPE', category_code: 'DISASTER_TYPE', category_name: '재해 유형', description: null, is_active: true }] })
    if (path === '/code-details') return json(route, 200, { items: CODE_DETAILS })
    if ((m = /^\/files\/([^/]+)$/.exec(path))) {
      if (!has('DISASTER_VIEW')) return denied(route)
      return route.fulfill({ status: 200, contentType: 'image/png', body: PNG })
    }
    if ((m = /^\/crop-cycles\/([^/]+)\/disaster-loss$/.exec(path))) {
      if (!has('DISASTER_VIEW')) return denied(route)
      return json(route, 200, hideMoney(lossOf(m[1])))
    }
    if (path === '/disaster-logs' && req.method() === 'GET') {
      if (!has('DISASTER_VIEW')) return denied(route)
      const q = url.searchParams
      if (worker && q.get('loss_missing') !== null) return fail(route, err(403, 'PERMISSION_DENIED', '현장 작업자는 금액 조건으로 조회할 수 없습니다.', [fe('loss_missing', 'money_not_allowed', '금액 입력 권한이 없습니다')]))
      let rows = fake.rows.filter((r) => r.cancelled_at === null && assigned(r.crop_cycle_id))
      const cycle = q.get('crop_cycle_id')
      if (cycle) rows = rows.filter((r) => r.crop_cycle_id === cycle)
      if (q.get('ongoing') !== null) rows = rows.filter((r) => (r.end_date === null) === (q.get('ongoing') === 'true'))
      if (q.get('loss_missing') !== null) rows = rows.filter((r) => (r.estimated_loss_amount === null) === (q.get('loss_missing') === 'true'))
      if (q.get('disaster_detail_id')) rows = rows.filter((r) => r.disaster_detail_id === q.get('disaster_detail_id'))
      const from = q.get('date_from')
      const to = q.get('date_to')
      if (from) rows = rows.filter((r) => r.end_date === null || r.end_date >= from)
      if (to) rows = rows.filter((r) => r.start_date <= to)
      rows.sort((a, b) => b.start_date.localeCompare(a.start_date))
      return json(route, 200, { items: rows.map(present), total: rows.length, limit: 100, offset: 0 })
    }
    if (path === '/disaster-logs' && req.method() === 'POST') {
      if (!has('DISASTER_CREATE')) return denied(route)
      const b = body as Record<string, string>
      const errors: Array<{ field: string; code: string; message: string }> = []
      if (!b.crop_cycle_id) errors.push(fe('crop_cycle_id', 'required', '작형(crop_cycle_id)은(는) 필수입니다'))
      if (!b.disaster_detail_id) errors.push(fe('disaster_detail_id', 'required', '재해유형(disaster_detail_id)은(는) 필수입니다'))
      if (!isDate(b.start_date)) errors.push(fe('start_date', 'invalid_date', 'start_date 은(는) YYYY-MM-DD 날짜여야 합니다'))
      if (nums(b.damaged_area_m2) === null) errors.push(fe('damaged_area_m2', 'required', '피해면적(damaged_area_m2)은(는) 필수입니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      if (files.length < 1) return fail(route, err(400, 'VALIDATION_FAILED', '증빙사진을 1장 이상 첨부해야 합니다(최대 5장)', [fe('evidence_photos', 'required', '증빙사진을 1장 이상 첨부해야 합니다(최대 5장)')]))
      if (files.length > 5) return fail(route, err(400, 'VALIDATION_FAILED', '증빙사진은 최대 5장입니다', [fe('evidence_photos', 'PHOTO_LIMIT', '증빙사진은 최대 5장입니다')]))
      if (worker && b.estimated_loss_amount !== undefined) return fail(route, err(403, 'PERMISSION_DENIED', '현장 작업자는 손실추정액을 입력할 수 없습니다.', [fe('estimated_loss_amount', 'money_not_allowed', '금액 입력 권한이 없습니다')]))
      if (!assigned(b.crop_cycle_id)) return denied(route)
      if (isClosed(b.start_date)) return fail(route, closedErr())
      if (!causeOk(b.disaster_detail_id)) return fail(route, err(422, 'UNPROCESSABLE', '대분류가 아니라 상세코드를 골라야 합니다', [fe('disaster_detail_id', 'group_not_allowed', '대분류가 아니라 상세코드를 골라야 합니다')]))
      if (b.symptom_detail_id && !symptomOk(b.symptom_detail_id)) return fail(route, err(422, 'UNPROCESSABLE', '피해증상은 생육장해(GROWTH_DAMAGE) 소속 코드여야 합니다', [fe('symptom_detail_id', 'not_growth_damage', '피해증상은 생육장해(GROWTH_DAMAGE) 소속 코드여야 합니다')]))
      if (b.end_date && b.end_date < b.start_date) return fail(route, err(422, 'UNPROCESSABLE', '종료일은 시작일 이후여야 합니다', [fe('end_date', 'invalid_period', '종료일은 시작일 이후여야 합니다')]))
      const row = log({
        disaster_log_id: `90000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`,
        crop_cycle_id: b.crop_cycle_id,
        disaster_detail_id: b.disaster_detail_id,
        symptom_detail_id: b.symptom_detail_id || null,
        start_date: b.start_date,
        end_date: b.end_date || null,
        damaged_area_m2: nums(b.damaged_area_m2) ?? 0,
        estimated_loss_amount: b.estimated_loss_amount === undefined ? null : nums(b.estimated_loss_amount),
        created_by: ME,
      })
      fake.rows.push(row)
      for (let i = 0; i < files.length; i++) fake.photos.push(photo(row.disaster_log_id, b.channel === 'PC' ? 'PC' : 'MOBILE', ME))
      if (fake.loseNextPostResponse) {
        fake.loseNextPostResponse = false
        return route.abort('connectionreset')
      }
      return json(route, 201, withPhotos(row))
    }
    if ((m = /^\/disaster-logs\/([^/]+)$/.exec(path)) && req.method() === 'GET') {
      if (!has('DISASTER_VIEW')) return denied(route)
      const r = fake.rows.find((x) => x.disaster_log_id === m![1])
      if (!r || !assigned(r.crop_cycle_id)) return denied(route)
      return json(route, 200, withPhotos(r))
    }
    if ((m = /^\/disaster-logs\/([^/]+)$/.exec(path)) && req.method() === 'PATCH') {
      if (!has('DISASTER_CREATE')) return denied(route)
      if (worker && 'estimated_loss_amount' in body) return fail(route, err(403, 'PERMISSION_DENIED', '현장 작업자는 손실추정액을 입력할 수 없습니다.', [fe('estimated_loss_amount', 'money_not_allowed', '금액 입력 권한이 없습니다')]))
      const r = fake.rows.find((x) => x.disaster_log_id === m![1])
      if (!r || !assigned(r.crop_cycle_id)) return denied(route)
      if (worker && r.created_by !== ME) return denied(route)
      if (isClosed(r.start_date)) return fail(route, closedErr())
      if (r.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 재해 기록은 수정할 수 없습니다.'))
      const next = { ...r }
      const changed: string[] = []
      for (const k of ['disaster_detail_id', 'symptom_detail_id', 'start_date', 'end_date', 'damaged_area_m2', 'estimated_loss_amount'] as const) {
        if (!(k in body)) continue
        const v = body[k]
        const before = r[k]
        const parsed = k === 'damaged_area_m2' || k === 'estimated_loss_amount' ? (v === null ? null : nums(v)) : (v as string | null)
        if (parsed !== before) changed.push(k)
        ;(next as Record<string, unknown>)[k] = parsed
      }
      if (changed.length === 0) return fail(route, err(400, 'VALIDATION_FAILED', '수정할 내용이 없습니다', [fe('reason', 'nothing_to_change', '수정할 내용이 없습니다')]))
      const firstEstimate = changed.length === 1 && changed[0] === 'estimated_loss_amount' && r.estimated_loss_amount === null && next.estimated_loss_amount !== null
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason && !firstEstimate) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      if (next.symptom_detail_id && !symptomOk(next.symptom_detail_id)) return fail(route, err(422, 'UNPROCESSABLE', '피해증상은 생육장해(GROWTH_DAMAGE) 소속 코드여야 합니다', [fe('symptom_detail_id', 'not_growth_damage', '피해증상은 생육장해(GROWTH_DAMAGE) 소속 코드여야 합니다')]))
      if (next.end_date && next.end_date < next.start_date) return fail(route, err(422, 'UNPROCESSABLE', '종료일은 시작일 이후여야 합니다', [fe('end_date', 'invalid_period', '종료일은 시작일 이후여야 합니다')]))
      Object.assign(r, next, { updated_at: '2027-10-20T03:00:00+00:00' })
      return json(route, 200, withPhotos(r))
    }
    if ((m = /^\/disaster-logs\/([^/]+)\/cancel$/.exec(path)) && req.method() === 'POST') {
      if (!has('DISASTER_CREATE')) return denied(route)
      const r = fake.rows.find((x) => x.disaster_log_id === m![1])
      if (!r || !assigned(r.crop_cycle_id)) return denied(route)
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      if (worker && r.created_by !== ME) return denied(route)
      if (isClosed(r.start_date)) return fail(route, closedErr())
      if (r.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 재해 기록입니다. 취소는 되돌릴 수 없습니다.'))
      r.cancelled_at = '2027-10-20T03:00:00+00:00'
      r.cancel_reason = reason
      return json(route, 200, withPhotos(r))
    }
    if ((m = /^\/disaster-logs\/([^/]+)\/evidence-photos$/.exec(path)) && req.method() === 'POST') {
      if (!has('DISASTER_CREATE')) return denied(route)
      const r = fake.rows.find((x) => x.disaster_log_id === m![1])
      if (!r || !assigned(r.crop_cycle_id)) return denied(route)
      if (worker && r.created_by !== ME) return denied(route)
      const idem = req.headers()['idempotency-key']
      if (idem && fake.keyed.has(idem)) {
        const s = fake.keyed.get(idem)!
        return json(route, s.status, s.body) // replay: no new photo
      }
      const b = body as Record<string, string>
      if (!b.channel) return fail(route, err(400, 'VALIDATION_FAILED', '채널(channel)은(는) 필수입니다', [fe('channel', 'required', '채널(channel)은(는) 필수입니다')]))
      if (!b.description || !b.description.trim()) return fail(route, err(400, 'VALIDATION_FAILED', '설명(description)은(는) 필수입니다', [fe('description', 'required', '설명(description)은(는) 필수입니다')]))
      if (files.length !== 1) return fail(route, err(400, 'VALIDATION_FAILED', '파일(file)은(는) 필수입니다', [fe('file', 'required', '파일(file)은(는) 필수입니다')]))
      if (isClosed(r.start_date)) return fail(route, closedErr())
      if (r.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 재해 기록에는 사진을 등록할 수 없습니다.'))
      const c = photoCounts(r.disaster_log_id)
      if (b.channel === 'PC' && c.pc >= 3) return fail(route, err(409, 'CONFLICT', 'PC에서는 재해 기록당 사진을 3장까지 등록할 수 있습니다.', [fe('channel', 'PC_PHOTO_LIMIT', 'PC 채널 사진은 3장까지입니다')]))
      if (c.total >= 5) return fail(route, err(409, 'CONFLICT', '재해 기록당 증빙사진은 5장까지 등록할 수 있습니다.', [fe('file', 'PHOTO_LIMIT', '사진은 최대 5장입니다')]))
      const p = photo(r.disaster_log_id, b.channel === 'PC' ? 'PC' : 'MOBILE', ME)
      fake.photos.push(p)
      const out = { ...p, description: b.description.trim() }
      if (idem) fake.keyed.set(idem, { status: 201, body: out })
      if (fake.loseNextPostResponse) {
        fake.loseNextPostResponse = false
        return route.abort('connectionreset')
      }
      return json(route, 201, out)
    }
    return route.continue()
  })
  return fake
}
