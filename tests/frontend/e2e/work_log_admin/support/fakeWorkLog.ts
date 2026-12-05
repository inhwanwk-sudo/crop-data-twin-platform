// Network-boundary fake of the work-log admin API for the MOCK-mode E2E of WO-224 (SCR-WORK-01/02, FR-WORK-06/07/08/10).
// It follows API spec Core v1.26 section 5 and the real backend behaviour recorded in RESULT-WO-203/209/209b/210/216:
//   GET /work-logs (live logs only, filters), GET /work-logs/{id} (cancelled included, plan_comparison), PATCH /work-logs/{id}
//   (reason required, no_change 400, closed month 409 CLOSED_PERIOD, conflict field 409, expected_updated_at lock 409 CONCURRENT_UPDATE),
//   POST .../cancel (reason, cascade counts), POST .../resolve-conflict (KEEP_LOCAL|KEEP_SERVER, reason optional, FO/FM only),
//   GET .../history, GET/POST .../photos (PC 3, total 5, 409 CONFLICT + field code), POST .../photos/{id}/cancel (author or uploader only),
//   GET /files/{file_id} (cancelled 404), usage lists and corrections of material/labor/equipment.
// MOCK: nothing here is the real backend; the real-backend run is a separate step (see RESULT-WO-224).
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const ME = '00000000-0000-4000-8000-0000000000f1'
export const OTHER = '00000000-0000-4000-8000-0000000000f2'
export const C1 = '2027-A01-RICE-KOS-TG-0001'
export const C2 = '2027-A02-GARL-SEO-TG-0001'
export const L1 = '60000000-0000-4000-8000-000000000001' // C1, 2027-05-09 파종, mine, plan 20kg, actual 10kg
export const L2 = '60000000-0000-4000-8000-000000000002' // C1, 2027-04-20 시비, closed month, other author
export const L3 = '60000000-0000-4000-8000-000000000003' // C1, 2027-05-12 방제, SYNC_FAILED with conflict, other author
export const L4 = '60000000-0000-4000-8000-000000000004' // C2, 2027-05-01 마늘 파종, mine
export const P1 = '61000000-0000-4000-8000-000000000001'

export interface FLog {
  work_log_id: string
  crop_cycle_id: string
  work_plan_id: string | null
  work_name: string
  work_code: string
  user_id: string
  log_date: string
  category: string | null
  details: string | null
  actual_qty: number | null
  actual_unit: string | null
  sync_status: 'SYNCED' | 'SYNC_FAILED'
  sync_conflict_data: Record<string, { local: unknown; server: unknown }> | null
  updated_at: string
  cancelled_at: string | null
  cancel_reason: string | null
  closed?: boolean
}
export interface FHistory {
  history_id: string
  work_log_id: string
  changed_field: string
  before_value: string | null
  after_value: string | null
  change_reason: string
  changed_by: string | null
  changed_at: string
}
export interface FPhoto {
  file_id: string
  work_log_id: string
  description: string | null
  upload_channel: 'MOBILE' | 'PC'
  created_at: string
  created_by: string
  cancelled_at: string | null
  cancel_reason: string | null
}
export interface FMaterial { input_usage_id: string; work_log_id: string; material_type: string; material_name: string; quantity: number; unit: string; unit_price_amount: number; updated_at: string }
export interface FLabor { labor_usage_id: string; work_log_id: string; labor_type: string; paid_yn: boolean; work_hours: number | null; work_days: number; unit_rate_amount: number; updated_at: string }
export interface FEquip { equipment_usage_id: string; work_log_id: string; equipment_name: string; ownership_type: 'OWNED' | 'RENTED'; usage_hours: number | null; usage_area_m2: number | null; rate_basis: string; unit_rate_amount: number; updated_at: string }

const T0 = '2027-05-09T01:00:00+00:00'
export function seedLogs(): FLog[] {
  const base = { work_plan_id: null, category: null, details: null, actual_qty: null, actual_unit: null, sync_status: 'SYNCED' as const, sync_conflict_data: null, updated_at: T0, cancelled_at: null, cancel_reason: null }
  return [
    { ...base, work_log_id: L1, crop_cycle_id: C1, work_plan_id: P1, work_name: '파종', work_code: 'W-SEED', user_id: ME, log_date: '2027-05-09', category: '정상', details: '못자리 파종', actual_qty: 10, actual_unit: 'kg' },
    { ...base, work_log_id: L2, crop_cycle_id: C1, work_name: '시비', work_code: 'W-FERT', user_id: OTHER, log_date: '2027-04-20', details: '밑거름', closed: true },
    {
      ...base, work_log_id: L3, crop_cycle_id: C1, work_name: '방제', work_code: 'W-PEST', user_id: OTHER, log_date: '2027-05-12', details: '서버 쪽 내용', actual_qty: 10, actual_unit: 'kg', sync_status: 'SYNC_FAILED',
      sync_conflict_data: { details: { local: '로컬 쪽 내용', server: '서버 쪽 내용' }, actual_qty: { local: 12, server: 10 } },
    },
    { ...base, work_log_id: L4, crop_cycle_id: C2, work_name: '마늘 파종', work_code: 'W-SEED', user_id: ME, log_date: '2027-05-01', details: '마늘' },
  ]
}
export function seedUsages() {
  return {
    materials: [
      { input_usage_id: 'a0000000-0000-4000-8000-000000000001', work_log_id: L1, material_type: 'SEED', material_name: '신동진 종자', quantity: 20, unit: 'kg', unit_price_amount: 3000, updated_at: T0 },
      { input_usage_id: 'a0000000-0000-4000-8000-000000000002', work_log_id: L2, material_type: 'FERTILIZER', material_name: '복합비료', quantity: 5, unit: 'kg', unit_price_amount: 1000, updated_at: T0 },
    ] as FMaterial[],
    labor: [
      { labor_usage_id: 'b0000000-0000-4000-8000-000000000001', work_log_id: L1, labor_type: 'FAMILY', paid_yn: false, work_hours: 8, work_days: 1, unit_rate_amount: 120000, updated_at: T0 },
      { labor_usage_id: 'b0000000-0000-4000-8000-000000000002', work_log_id: L2, labor_type: 'HIRED', paid_yn: true, work_hours: 8, work_days: 1, unit_rate_amount: 120000, updated_at: T0 },
    ] as FLabor[],
    equipment: [
      { equipment_usage_id: 'c0000000-0000-4000-8000-000000000001', work_log_id: L1, equipment_name: '트랙터', ownership_type: 'OWNED', usage_hours: 3, usage_area_m2: null, rate_basis: 'HOUR', unit_rate_amount: 10000, updated_at: T0 },
      { equipment_usage_id: 'c0000000-0000-4000-8000-000000000002', work_log_id: L2, equipment_name: '드론', ownership_type: 'RENTED', usage_hours: 1, usage_area_m2: null, rate_basis: 'FLAT', unit_rate_amount: 80000, updated_at: T0 },
    ] as FEquip[],
  }
}

export interface FakeOptions {
  role: RoleCode
  /** Replaces the permission list of /auth/me for the membership. */
  permissions?: string[]
  memberships?: FakeMembership[]
  photos?: FPhoto[]
}
export interface FakeWorkLog {
  logs: FLog[]
  history: FHistory[]
  photos: FPhoto[]
  usages: ReturnType<typeof seedUsages>
  /** `METHOD /path` of every request of this feature. */
  calls: string[]
  /** Every request URL (path + query). */
  urls: string[]
  /** Parsed JSON bodies of writes by `METHOD /path` (last wins) and every write body in order. */
  bodies: Record<string, Record<string, unknown>>
  writes: Array<{ key: string; body: Record<string, unknown> }>
  /** Requests that reached the server and changed something. */
  applied: string[]
  failNext: { status: number; body: unknown } | null
  /** true = the feature API fails like a dead network until set back to false. */
  offline: boolean
}

export const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]

// @types/node is not installed (unapproved package): Buffer is only needed to hand bytes to Playwright, so it is declared here.
declare const Buffer: { from(data: string, encoding: string): any } // eslint-disable-line @typescript-eslint/no-explicit-any
export const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64')
export const photo = (n: number, o: Partial<FPhoto> = {}): FPhoto => ({
  file_id: `d0000000-0000-4000-8000-${String(n).padStart(12, '0')}`,
  work_log_id: L1,
  description: `사진 ${n}`,
  upload_channel: 'MOBILE',
  created_at: '2027-05-09T02:00:00+00:00',
  created_by: ME,
  cancelled_at: null,
  cancel_reason: null,
  ...o,
})

export async function installFakeWorkLog(page: Page, opts: FakeOptions): Promise<FakeWorkLog> {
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
  const fw = opts.role === 'FIELD_WORKER'
  const fake: FakeWorkLog = { logs: seedLogs(), history: [], photos: opts.photos ?? [photo(1, { upload_channel: 'MOBILE' }), photo(2, { upload_channel: 'PC', created_by: OTHER })], usages: seedUsages(), calls: [], urls: [], bodies: {}, writes: [], applied: [], failNext: null, offline: false }
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
  let tick = 0
  const stamp = () => `2027-05-10T0${Math.min(9, ++tick)}:00:00+00:00`
  const closedGuide = () => err(409, 'CLOSED_PERIOD', '마감된 월의 기록입니다. 마감 해제(재오픈) 요청이 필요합니다.')

  const present = (l: FLog) => {
    const plan = l.work_plan_id
      ? { work_plan_id: l.work_plan_id, plan_status: 'COMPLETED', planned_date: l.log_date, target_quantity: 20, target_unit: 'kg', actual_log_count: 1, comparable_log_count: 1, actual_total_qty: l.actual_qty, diff_qty: (l.actual_qty ?? 0) - 20, achievement_pct: Math.round(((l.actual_qty ?? 0) / 20) * 1000) / 10 }
      : null
    return {
      work_log_id: l.work_log_id, crop_cycle_id: l.crop_cycle_id, work_plan_id: l.work_plan_id, work_code_id: 'wc-' + l.work_code, work_code: l.work_code, work_name: l.work_name,
      user_id: l.user_id, log_date: l.log_date, is_exception_work: l.work_plan_id === null, category: l.category, details: l.details, actual_qty: l.actual_qty, actual_unit: l.actual_unit,
      sync_status: l.sync_status, sync_conflict_data: l.sync_conflict_data, client_temp_id: null, created_at: T0, created_by: l.user_id, updated_at: l.updated_at, updated_by: l.user_id,
      cancelled_at: l.cancelled_at, cancelled_by: l.cancelled_at ? ME : null, cancel_reason: l.cancel_reason, out_of_plan: l.work_plan_id === null, plan_comparison: plan,
    }
  }
  const addHistory = (l: FLog, field: string, before: unknown, after: unknown, reason: string) =>
    fake.history.push({ history_id: `e0000000-0000-4000-8000-${String(fake.history.length + 1).padStart(12, '0')}`, work_log_id: l.work_log_id, changed_field: field, before_value: before === null || before === undefined ? null : String(before), after_value: after === null || after === undefined ? null : String(after), change_reason: reason, changed_by: ME, changed_at: stamp() })
  const livePhotos = (id: string) => fake.photos.filter((p) => p.work_log_id === id && !p.cancelled_at)

  const matOut = (u: FMaterial) => {
    const cancelled = u.quantity === 0
    const base = { input_usage_id: u.input_usage_id, work_log_id: u.work_log_id, material_type: u.material_type, material_name: u.material_name, quantity: u.quantity, unit: u.unit, unit_price_type: 'ACTUAL', is_cancelled: cancelled, fertilizer_detail: null, pesticide_detail: null, stock_qty: 100, updated_at: u.updated_at, warnings: [] as unknown[] }
    return fw ? base : { ...base, unit_price_amount: u.unit_price_amount, total_cost_amount: cancelled ? 0 : u.quantity * u.unit_price_amount }
  }
  const labOut = (u: FLabor) => {
    const cancelled = u.work_days === 0
    const base = { labor_usage_id: u.labor_usage_id, work_log_id: u.work_log_id, worker_id: null, labor_type: u.labor_type, pay_basis: 'DAY', paid_yn: u.paid_yn, work_hours: u.work_hours, work_days: u.work_days, is_cancelled: cancelled, warnings: [] as unknown[], updated_at: u.updated_at }
    const mgmt = u.work_days * u.unit_rate_amount
    return fw ? base : { ...base, unit_rate_amount: u.unit_rate_amount, cash_cost_amount: u.paid_yn ? mgmt : 0, management_cost_amount: mgmt }
  }
  const eqOut = (u: FEquip) => {
    const cancelled = (u.usage_hours ?? null) === 0 && (u.usage_area_m2 ?? null) === 0
    const base = { equipment_usage_id: u.equipment_usage_id, work_log_id: u.work_log_id, equipment_code_id: null, equipment_code: null, equipment_class: null, equipment_name: u.equipment_name, ownership_type: u.ownership_type, usage_hours: u.usage_hours, usage_area_m2: u.usage_area_m2, rate_basis: u.rate_basis, is_cancelled: cancelled, updated_at: u.updated_at, warnings: [] as unknown[] }
    return fw ? base : { ...base, unit_rate_amount: u.unit_rate_amount, total_cost_amount: cancelled ? 0 : (u.usage_hours ?? 0) * u.unit_rate_amount }
  }
  const logOf = (workLogId: string) => fake.logs.find((l) => l.work_log_id === workLogId)

  await page.route(/\/api\/v1\/(crop-cycles|work-logs|material-usages|labor-usages|equipment-usages|files|fields|farm-businesses)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    if (fake.offline) return route.abort('internetdisconnected')
    const write = req.method() !== 'GET'
    const isMultipart = (req.headers()['content-type'] ?? '').startsWith('multipart/')
    const body = (write && !isMultipart ? (req.postDataJSON() ?? {}) : {}) as Record<string, unknown>
    if (write) {
      fake.bodies[key] = body
      fake.writes.push({ key, body })
    }
    if (write && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    let m: RegExpExecArray | null

    if (path === '/crop-cycles') {
      if (!has('CROP_CYCLE_VIEW')) return denied(route)
      return json(route, 200, { items: [{ crop_cycle_id: C1, field_id: 'f1', status: 'IN_PROGRESS' }, { crop_cycle_id: C2, field_id: 'f2', status: 'PLANNED' }] })
    }
    if ((m = /^\/fields\/([^/]+)\/assignments$/.exec(path))) {
      if (!has('FIELD_ASSIGN')) return denied(route)
      const cycle = m[1] === 'f1' ? C1 : C2
      return json(route, 200, { items: [{ app_user_id: ME, user_id: 'farmer01', username: '김농부', crop_cycle_id: cycle, is_current: true }, { app_user_id: OTHER, user_id: 'worker02', username: '박일꾼', crop_cycle_id: cycle, is_current: true }] })
    }
    if (/^\/farm-businesses\/[^/]+\/labor-settings$/.test(path)) {
      // QA-D-064 / ADR-0177 #5: LABOR_MANAGE holders (FO, FM) read the hours per day here; ACCOUNT_MANAGER alone is refused.
      if (!has('LABOR_MANAGE')) return denied(route)
      return json(route, 200, { farm_business_id: 'farm-1', labor_hours_per_day: 8, updated_at: T0 })
    }
    if (/^\/farm-businesses\/[^/]+$/.test(path)) {
      if (!has('ACCOUNT_MANAGE')) return denied(route)
      return json(route, 200, { farm_business_id: 'farm-1', labor_hours_per_day: 8 })
    }

    if (path === '/work-logs' && req.method() === 'GET') {
      if (!has('WORK_LOG_VIEW')) return denied(route)
      const c = url.searchParams.get('crop_cycle_id')
      const d = url.searchParams.get('log_date')
      const s = url.searchParams.get('sync_status')
      // QA-D-057: include_cancelled=true is for WORK_PLAN_UPDATE holders only (ADR-0177 #3/#6), others get 403.
      const withCancelled = url.searchParams.get('include_cancelled') === 'true'
      if (withCancelled && !has('WORK_PLAN_UPDATE')) return denied(route)
      const rows = fake.logs.filter((l) => (withCancelled || !l.cancelled_at) && (!c || l.crop_cycle_id === c) && (!d || l.log_date === d) && (!s || l.sync_status === s))
      rows.sort((a, b) => b.log_date.localeCompare(a.log_date))
      return json(route, 200, { items: rows.map(present) })
    }
    if ((m = /^\/work-logs\/([^/]+)$/.exec(path))) {
      const l = logOf(m[1])
      if (!has('WORK_LOG_VIEW') || !l) return denied(route)
      if (req.method() === 'GET') return json(route, 200, present(l))
      if (req.method() === 'PATCH') {
        if (!has('WORK_LOG_UPDATE')) return denied(route)
        if (fw && l.user_id !== ME) return denied(route)
        const reason = typeof body.reason === 'string' ? body.reason.trim() : typeof body.change_reason === 'string' ? body.change_reason.trim() : ''
        if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유(reason)는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
        if (l.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 작업일지는 수정할 수 없습니다'))
        if (l.closed) return fail(route, closedGuide())
        const touched = (['details', 'category'] as const).filter((k) => k in body)
        if (touched.length === 0) return fail(route, err(400, 'VALIDATION_FAILED', '수정할 값이 없습니다', fe('details', 'nothing_to_change', '수정할 값(details, category, extra_data)이 없습니다')))
        const heldByConflict = touched.filter((k) => l.sync_conflict_data && k in l.sync_conflict_data)
        if (heldByConflict.length) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '동기화 충돌이 남은 필드입니다. 충돌을 먼저 해결하세요'))
        if (typeof body.expected_updated_at === 'string' && body.expected_updated_at !== l.updated_at) return fail(route, err(409, 'CONCURRENT_UPDATE', '다른 곳에서 먼저 수정되었습니다. 새로고침 후 다시 시도하세요.'))
        const changed = touched.filter((k) => body[k] !== l[k])
        if (changed.length === 0) return fail(route, err(400, 'VALIDATION_FAILED', '현재 값과 같아 수정할 내용이 없습니다', fe('details', 'no_change', '현재 값과 같아 수정할 내용이 없습니다')))
        for (const k of changed) {
          addHistory(l, k, l[k], body[k], reason)
          l[k] = body[k] as string
        }
        l.updated_at = stamp()
        fake.applied.push(key)
        return json(route, 200, present(l))
      }
    }
    if ((m = /^\/work-logs\/([^/]+)\/cancel$/.exec(path)) && req.method() === 'POST') {
      const l = logOf(m[1])
      if (!has('WORK_LOG_UPDATE') || !l) return denied(route)
      if (fw && l.user_id !== ME) return denied(route)
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유(reason)는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
      if (l.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 작업일지입니다'))
      if (l.closed) return fail(route, closedGuide())
      const mats = fake.usages.materials.filter((u) => u.work_log_id === l.work_log_id && u.quantity > 0)
      const labs = fake.usages.labor.filter((u) => u.work_log_id === l.work_log_id && u.work_days > 0)
      const eqs = fake.usages.equipment.filter((u) => u.work_log_id === l.work_log_id && !((u.usage_hours ?? 0) === 0 && (u.usage_area_m2 ?? 0) === 0))
      mats.forEach((u) => (u.quantity = 0))
      labs.forEach((u) => (u.work_days = 0))
      eqs.forEach((u) => ((u.usage_hours = 0), (u.usage_area_m2 = 0)))
      const pics = livePhotos(l.work_log_id)
      pics.forEach((p) => ((p.cancelled_at = stamp()), (p.cancel_reason = reason)))
      l.cancelled_at = stamp()
      l.cancel_reason = reason
      fake.applied.push(key)
      return json(route, 200, { ...present(l), cascade: { materials: mats.length, labor: labs.length, equipment: eqs.length, photos: pics.length, plan_reverted: l.work_plan_id !== null } })
    }
    if ((m = /^\/work-logs\/([^/]+)\/resolve-conflict$/.exec(path)) && req.method() === 'POST') {
      const l = logOf(m[1])
      if (!l) return denied(route)
      if (!has('WORK_LOG_UPDATE') || fw) return denied(route)
      const res = body.resolution
      if (res !== 'KEEP_LOCAL' && res !== 'KEEP_SERVER') return fail(route, err(400, 'VALIDATION_FAILED', 'resolution 값이 올바르지 않습니다', fe('resolution', 'invalid', 'KEEP_LOCAL 또는 KEEP_SERVER')))
      if ('reason' in body && (typeof body.reason !== 'string' || body.reason.trim() === '')) return fail(route, err(400, 'VALIDATION_FAILED', '사유가 비어 있습니다', fe('reason', 'blank', '사유는 비울 수 없습니다')))
      if (l.cancelled_at || !l.sync_conflict_data) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '해결할 충돌이 없습니다'))
      if (l.closed) return fail(route, closedGuide())
      const why = (body.reason as string | undefined)?.trim()
      for (const [field, v] of Object.entries(l.sync_conflict_data)) {
        const keepLocal = res === 'KEEP_LOCAL'
        const before = (l as unknown as Record<string, unknown>)[field]
        if (keepLocal) (l as unknown as Record<string, unknown>)[field] = v.local
        addHistory(l, field, before, keepLocal ? v.local : before, `동기화 충돌 해결: ${keepLocal ? '로컬' : '서버'} 값 유지 (${keepLocal ? '서버' : '로컬'} 값: ${JSON.stringify(keepLocal ? v.server : v.local)})${why ? ' — ' + why : ''}`)
      }
      l.sync_conflict_data = null
      l.sync_status = 'SYNCED'
      l.updated_at = stamp()
      fake.applied.push(key)
      return json(route, 200, present(l))
    }
    if ((m = /^\/work-logs\/([^/]+)\/history$/.exec(path)) && req.method() === 'GET') {
      const l = logOf(m[1])
      if (!has('WORK_LOG_VIEW') || !l) return denied(route)
      return json(route, 200, { items: fake.history.filter((h) => h.work_log_id === l.work_log_id) })
    }
    if ((m = /^\/work-logs\/([^/]+)\/photos$/.exec(path))) {
      const l = logOf(m[1])
      if (!has('WORK_LOG_VIEW') || !l) return denied(route)
      if (req.method() === 'GET') return json(route, 200, { items: livePhotos(l.work_log_id).map(({ cancelled_at: _a, cancel_reason: _b, ...p }) => p) })
      if (!has('WORK_LOG_CREATE')) return denied(route)
      const raw = req.postDataBuffer()?.toString('latin1') ?? ''
      const channel = /name="channel"\r\n\r\n([A-Z]+)/.exec(raw)?.[1]
      const desc = /name="description"\r\n\r\n([^\r]*)/.exec(raw)?.[1]
      if (!/name="file"/.test(raw)) return fail(route, err(400, 'VALIDATION_FAILED', '파일이 필요합니다', fe('file', 'required', '파일을 선택하세요')))
      if (channel !== 'MOBILE' && channel !== 'PC') return fail(route, err(400, 'VALIDATION_FAILED', 'channel 이 올바르지 않습니다', fe('channel', 'invalid', 'MOBILE 또는 PC')))
      if (l.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 작업일지에는 사진을 등록할 수 없습니다.'))
      if (l.closed) return fail(route, closedGuide())
      const live = livePhotos(l.work_log_id)
      if (live.length >= 5) return fail(route, err(409, 'CONFLICT', '사진은 작업일지당 최대 5장입니다', fe('file', 'PHOTO_LIMIT', '사진은 작업일지당 최대 5장입니다')))
      if (channel === 'PC' && live.filter((p) => p.upload_channel === 'PC').length >= 3) return fail(route, err(409, 'CONFLICT', 'PC에서는 최대 3장까지 등록할 수 있습니다', fe('file', 'PC_PHOTO_LIMIT', 'PC에서는 최대 3장까지 등록할 수 있습니다')))
      const p = photo(10 + fake.photos.length, { work_log_id: l.work_log_id, upload_channel: channel, description: desc || null, created_by: ME, created_at: stamp() })
      fake.photos.push(p)
      fake.applied.push(key)
      return json(route, 201, { file_id: p.file_id, work_log_id: p.work_log_id, description: p.description, upload_channel: p.upload_channel, created_at: p.created_at, created_by: p.created_by })
    }
    if ((m = /^\/work-logs\/([^/]+)\/photos\/([^/]+)\/cancel$/.exec(path)) && req.method() === 'POST') {
      const l = logOf(m[1])
      const p = fake.photos.find((x) => x.file_id === m![2] && x.work_log_id === m![1])
      if (!has('WORK_LOG_CREATE') || !l || !p) return denied(route)
      if (l.user_id !== ME && p.created_by !== ME) return denied(route)
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유(reason)는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
      if (l.closed) return fail(route, closedGuide())
      if (p.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 사진입니다'))
      p.cancelled_at = stamp()
      p.cancel_reason = reason
      fake.applied.push(key)
      return json(route, 200, { file_id: p.file_id, work_log_id: p.work_log_id, upload_channel: p.upload_channel, cancelled_at: p.cancelled_at, cancel_reason: reason })
    }
    if ((m = /^\/files\/([^/]+)$/.exec(path)) && req.method() === 'GET') {
      const p = fake.photos.find((x) => x.file_id === m![1])
      if (!p || p.cancelled_at) return fail(route, err(404, 'NOT_FOUND', '파일을 찾을 수 없습니다'))
      if (!(req.headers().authorization ?? '').startsWith('Bearer ')) return fail(route, err(401, 'AUTH_REQUIRED', '로그인이 필요합니다'))
      return route.fulfill({ status: 200, contentType: 'image/png', body: PNG })
    }

    // usage lists (read: *_VIEW) and corrections (write: *_CREATE), one transaction in the real backend
    if ((m = /^\/work-logs\/([^/]+)\/(materials|labor|equipment)$/.exec(path)) && req.method() === 'GET') {
      const need = { materials: 'MATERIAL_VIEW', labor: 'LABOR_VIEW', equipment: 'EQUIPMENT_VIEW' }[m[2] as 'materials']
      if (!has(need)) return denied(route)
      if (m[2] === 'materials') return json(route, 200, { items: fake.usages.materials.filter((u) => u.work_log_id === m![1]).map(matOut) })
      if (m[2] === 'labor') return json(route, 200, { items: fake.usages.labor.filter((u) => u.work_log_id === m![1]).map(labOut) })
      return json(route, 200, { items: fake.usages.equipment.filter((u) => u.work_log_id === m![1]).map(eqOut) })
    }
    if ((m = /^\/(material|labor|equipment)-usages\/([^/]+)$/.exec(path)) && req.method() === 'PATCH') {
      const kind = m[1]
      const need = { material: 'MATERIAL_CREATE', labor: 'LABOR_CREATE', equipment: 'EQUIPMENT_CREATE' }[kind as 'material']
      if (!has(need)) return denied(route)
      if (fw && Object.keys(body).some((k) => /unit_price|unit_rate|rate_basis|_amount/.test(k))) return fail(route, err(403, 'PERMISSION_DENIED', '현장 작업자는 단가·금액을 입력할 수 없습니다'))
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유(reason)는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
      const find = <T extends { work_log_id: string; updated_at: string }>(arr: T[], idKey: keyof T) => arr.find((u) => u[idKey] === m![2])
      const guard = (u: { work_log_id: string } | undefined) => {
        if (!u) return err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다')
        const l = logOf(u.work_log_id)
        return l?.closed ? closedGuide() : null
      }
      if (kind === 'material') {
        const u = find(fake.usages.materials, 'input_usage_id')
        const g = guard(u)
        if (g || !u) return fail(route, g!)
        if ('quantity' in body) u.quantity = Number(body.quantity)
        if ('unit' in body) u.unit = String(body.unit)
        if ('unit_price_amount' in body) u.unit_price_amount = Number(body.unit_price_amount)
        u.updated_at = stamp()
        fake.applied.push(key)
        return json(route, 200, matOut(u))
      }
      if (kind === 'labor') {
        const u = find(fake.usages.labor, 'labor_usage_id')
        const g = guard(u)
        if (g || !u) return fail(route, g!)
        if ('work_days' in body) u.work_days = Number(body.work_days)
        if ('work_hours' in body) u.work_hours = Number(body.work_hours)
        if ('paid_yn' in body) u.paid_yn = body.paid_yn === true
        if ('labor_type' in body) u.labor_type = String(body.labor_type)
        if ('unit_rate_amount' in body) u.unit_rate_amount = Number(body.unit_rate_amount)
        u.updated_at = stamp()
        fake.applied.push(key)
        return json(route, 200, labOut(u))
      }
      const u = find(fake.usages.equipment, 'equipment_usage_id')
      const g = guard(u)
      if (g || !u) return fail(route, g!)
      if ('usage_hours' in body) u.usage_hours = Number(body.usage_hours)
      if ('usage_area_m2' in body) u.usage_area_m2 = Number(body.usage_area_m2)
      if ('ownership_type' in body) u.ownership_type = body.ownership_type as 'OWNED' | 'RENTED'
      if ('unit_rate_amount' in body) u.unit_rate_amount = Number(body.unit_rate_amount)
      u.updated_at = stamp()
      fake.applied.push(key)
      return json(route, 200, eqOut(u))
    }
    return route.continue()
  })
  return fake
}
