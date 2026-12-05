// Network-boundary fake of the labor standard-rate API for the MOCK-mode E2E of WO-226 (SCR-LABOR-01).
// It follows API spec Core v1.26 section 7 and the real backend behaviour recorded in RESULT-WO-207: GET needs farm_business_id,
// POST creates a new effective-date version and closes the previous one (previous end = new start - 1, a later version bounds the
// new one), the same start date is 409 CONFLICT, an ended row cannot be ended again (409), POST /end needs a reason. The
// hours-per-day setting is `GET/PATCH /farm-businesses/{id}` (ACCOUNT_MANAGE, PATCH needs a reason, 1..24).
// GET /auth/me and /nav-menu-items come from the WO-010 fake (DDL 18 role seeds).
// MOCK: nothing here is the real backend; the real-backend run is a separate spec (see RESULT-WO-226).
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const NOW_ISO = '2027-05-10T10:00:00+09:00'
export const TODAY = '2027-05-10'
export const FARM = 'farm-1'

export interface FRate {
  labor_rate_id: string
  farm_business_id: string
  labor_type: string
  standard_daily_rate: number
  effective_start_date: string
  effective_end_date: string | null
  created_at: string
  created_by: string
}

const rid = (n: number) => `60000000-0000-4000-8000-${String(n).padStart(12, '0')}`
export const R_SELF_OLD = rid(1) // SELF 2026 (ended)
export const R_SELF = rid(2) // SELF 2027-01-01 open (current)
export const R_FAMILY = rid(3) // FAMILY 2027-01-01 open (current)
export const R_HIRED = rid(4) // HIRED 2027-03-01 -> 2027-08-31 (ending)
export const R_HIRED_NEXT = rid(5) // HIRED 2027-09-01 open (scheduled)

export function seedRates(): FRate[] {
  const base = { farm_business_id: FARM, created_at: '2027-01-01T00:00:00+00:00', created_by: 'owner01' }
  return [
    { ...base, labor_rate_id: R_SELF_OLD, labor_type: 'SELF', standard_daily_rate: 90000, effective_start_date: '2026-01-01', effective_end_date: '2026-12-31' },
    { ...base, labor_rate_id: R_SELF, labor_type: 'SELF', standard_daily_rate: 100000, effective_start_date: '2027-01-01', effective_end_date: null },
    { ...base, labor_rate_id: R_FAMILY, labor_type: 'FAMILY', standard_daily_rate: 80000, effective_start_date: '2027-01-01', effective_end_date: null },
    { ...base, labor_rate_id: R_HIRED, labor_type: 'HIRED', standard_daily_rate: 120000, effective_start_date: '2027-03-01', effective_end_date: '2027-08-31' },
    { ...base, labor_rate_id: R_HIRED_NEXT, labor_type: 'HIRED', standard_daily_rate: 130000, effective_start_date: '2027-09-01', effective_end_date: null },
  ]
}

export interface FakeLaborOptions {
  role: RoleCode
  /** Replaces the permission list of /auth/me (e.g. a manager without LABOR_MANAGE). */
  permissions?: string[]
  memberships?: FakeMembership[]
  rates?: FRate[]
  /** Stored hours per day of the farm (null = not set). */
  hours?: number | null
}

export interface FakeLabor {
  rates: FRate[]
  hours: number | null
  settingsUpdatedAt: string
  /** `METHOD /path` of every labor / farm-business request. */
  calls: string[]
  /** Parsed JSON body by `METHOD /path` (last wins). */
  bodies: Record<string, unknown>
  /** Every request URL (path + query). */
  urls: string[]
  /** Next write fails with this answer (one shot). */
  failNext: { status: number; body: unknown } | null
  /** true = every labor / farm-business request fails like a dead network. */
  offline: boolean
}

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]

const prevDay = (d: string) => new Date(Date.parse(`${d}T00:00:00Z`) - 86_400_000).toISOString().slice(0, 10)

export async function installFakeLabor(page: Page, opts: FakeLaborOptions): Promise<FakeLabor> {
  await page.clock.setFixedTime(new Date(NOW_ISO))
  await installFakeBackend(page, { role: opts.role, memberships: opts.memberships })
  const perms = new Set(opts.permissions ?? SEED_PERMISSIONS[opts.role] ?? [])
  if (opts.permissions) {
    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user: { app_user_id: '00000000-0000-4000-8000-0000000000f1', user_id: 'farmer01', display_name: '김농부', status: 'ACTIVE', primary_role_code: opts.role },
          global_permissions: [],
          memberships: [{ farm_business_id: FARM, farm_name: '무안 영농조합 1농장', role_code: opts.role, data_scope: 'ALL_FARM', permissions: opts.permissions }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const fake: FakeLabor = { rates: opts.rates ?? seedRates(), hours: opts.hours === undefined ? 8 : opts.hours, settingsUpdatedAt: '2027-01-01T00:00:00+00:00', calls: [], bodies: {}, urls: [], failNext: null, offline: false }
  let seq = 100
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))

  await page.route(/\/api\/v1\/(labor\/|farm-businesses\/farm-1)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    if (fake.offline) return route.abort('failed')
    const body = (req.method() === 'GET' ? {} : (req.postDataJSON() ?? {})) as Record<string, unknown>
    if (req.method() !== 'GET') fake.bodies[key] = body

    // ---- hours per day: GET/PATCH /farm-businesses/{id} (ACCOUNT_MANAGE) -------------------------------------------
    // QA-D-064 / ADR-0177 #5 (WO-230): LABOR_MANAGE readers use GET /farm-businesses/{id}/labor-settings (no ACCOUNT_MANAGE needed; ACCOUNT_MANAGER-only is refused),
    // and may PATCH labor_hours_per_day alone (+ reason, expected_updated_at); any other field still needs ACCOUNT_MANAGE.
    if (path === `/farm-businesses/${FARM}/labor-settings` && req.method() === 'GET') {
      if (!has('LABOR_MANAGE')) return denied(route)
      return json(route, 200, { farm_business_id: FARM, labor_hours_per_day: fake.hours, updated_at: fake.settingsUpdatedAt })
    }
    if (path === `/farm-businesses/${FARM}`) {
      const hoursOnly = req.method() === 'PATCH' && Object.keys(body).every((k) => ['labor_hours_per_day', 'reason', 'expected_updated_at'].includes(k))
      if (!has('ACCOUNT_MANAGE') && !(hoursOnly && has('LABOR_MANAGE'))) return denied(route)
      if (req.method() === 'GET') {
        return json(route, 200, { farm_business_id: FARM, business_name: '무안 영농조합 1농장', business_type: 'INDIVIDUAL_FARMER', is_active: true, labor_hours_per_day: fake.hours, representative: { user_id: 'farmer01', username: '김농부', phone_number: null }, verification_status: 'APPROVED', created_at: '2027-01-01T00:00:00+00:00', updated_at: '2027-01-01T00:00:00+00:00' })
      }
      if (req.method() === 'PATCH') {
        if (fake.failNext) {
          const f = fake.failNext
          fake.failNext = null
          return fail(route, f)
        }
        if (typeof body.reason !== 'string' || body.reason.trim() === '') return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('reason', 'required', '사유는 필수입니다')))
        const h = body.labor_hours_per_day
        if (typeof h !== 'number' || h < 1 || h > 24) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('labor_hours_per_day', 'out_of_range', '1~24 사이로 입력하세요')))
        if (typeof body.expected_updated_at === 'string' && body.expected_updated_at !== fake.settingsUpdatedAt) return fail(route, err(409, 'CONFLICT', '다른 곳에서 먼저 변경되었습니다'))
        fake.hours = h
        fake.settingsUpdatedAt = '2027-05-10T01:00:00+00:00'
        return json(route, 200, { farm_business_id: FARM, business_name: '무안 영농조합 1농장', business_type: 'INDIVIDUAL_FARMER', is_active: true, labor_hours_per_day: fake.hours, representative: { user_id: 'farmer01', username: '김농부', phone_number: null }, verification_status: 'APPROVED', created_at: '2027-01-01T00:00:00+00:00', updated_at: fake.settingsUpdatedAt })
      }
    }

    // ---- standard rates (LABOR_MANAGE) ----------------------------------------------------------------------------
    if (!has('LABOR_MANAGE') && path.startsWith('/labor/standard-rates')) return denied(route)

    if (req.method() === 'GET' && path === '/labor/standard-rates') {
      if (!url.searchParams.get('farm_business_id')) return fail(route, err(400, 'VALIDATION_FAILED', '영농경영계정을 지정하세요', fe('farm_business_id', 'required', '필수입니다')))
      const t = url.searchParams.get('labor_type')
      const items = fake.rates
        .filter((r) => !t || r.labor_type === t)
        .sort((a, b) => a.labor_type.localeCompare(b.labor_type) || a.effective_start_date.localeCompare(b.effective_start_date))
      return json(route, 200, { items })
    }

    if (req.method() === 'POST' && path === '/labor/standard-rates') {
      if (fake.failNext) {
        const f = fake.failNext
        fake.failNext = null
        return fail(route, f)
      }
      if (!['SELF', 'FAMILY', 'HIRED'].includes(String(body.labor_type))) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('labor_type', 'not_allowed', '표준일당은 SELF·FAMILY·HIRED만 등록할 수 있습니다(도급은 대상 아님)')))
      if (typeof body.standard_daily_rate !== 'number' || body.standard_daily_rate <= 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('standard_daily_rate', 'out_of_range', '0보다 커야 합니다')))
      const start = String(body.effective_start_date ?? '')
      if (!/^\d{4}-\d{2}-\d{2}$/.test(start)) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('effective_start_date', 'invalid', '날짜 형식이 올바르지 않습니다')))
      const same = fake.rates.filter((r) => r.labor_type === body.labor_type)
      if (same.some((r) => r.effective_start_date === start)) return fail(route, err(409, 'CONFLICT', '같은 적용시작일의 표준일당이 이미 있습니다. 다른 적용시작일로 새 단가를 등록하세요.'))
      const before = same.filter((r) => r.effective_start_date < start).sort((a, b) => b.effective_start_date.localeCompare(a.effective_start_date))[0]
      const after = same.filter((r) => r.effective_start_date > start).sort((a, b) => a.effective_start_date.localeCompare(b.effective_start_date))[0]
      if (before && (before.effective_end_date === null || before.effective_end_date >= start)) before.effective_end_date = prevDay(start)
      const created: FRate = {
        labor_rate_id: rid(++seq),
        farm_business_id: FARM,
        labor_type: String(body.labor_type),
        standard_daily_rate: body.standard_daily_rate,
        effective_start_date: start,
        effective_end_date: after ? prevDay(after.effective_start_date) : null,
        created_at: '2027-05-10T01:00:00+00:00',
        created_by: 'farmer01',
      }
      fake.rates.push(created)
      return json(route, 201, created)
    }

    const end = /^\/labor\/standard-rates\/([^/]+)\/end$/.exec(path)
    if (req.method() === 'POST' && end) {
      if (fake.failNext) {
        const f = fake.failNext
        fake.failNext = null
        return fail(route, f)
      }
      const row = fake.rates.find((r) => r.labor_rate_id === end[1])
      if (!row) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (typeof body.reason !== 'string' || body.reason.trim() === '') return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('reason', 'required', '사유는 필수입니다')))
      if (row.effective_end_date !== null) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 종료된 표준일당입니다'))
      const to = typeof body.end_date === 'string' ? body.end_date : TODAY
      if (to < row.effective_start_date) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('end_date', 'before_start', '종료일은 적용시작일 이후여야 합니다')))
      row.effective_end_date = to
      return json(route, 200, row)
    }
    return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
  })
  return fake
}
