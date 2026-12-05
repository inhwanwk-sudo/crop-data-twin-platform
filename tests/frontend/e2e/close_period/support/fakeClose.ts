// Network-boundary fake of the close-period API for the MOCK-mode E2E of WO-326 (SCR-CLOSE-01 month/season close, SCR-CLOSE-02 reopen request/approval).
// It follows API spec Core v1.26 section 14 and the REAL backend behaviour recorded in RESULT-WO-310 (qa-checked in WO-316) and ADR-0177 item 2 / ADR-0178:
//   POST /farm-businesses/{id}/close-monthly   201, CLOSE_PERIOD_CLOSE (FARM_OWNER only), 409 CLOSED_PERIOD when the month is already closed,
//                                              409 INVALID_STATE_TRANSITION when an earlier month is closed and the month right before is not (ADR-0178 item 3)
//   POST /crop-cycles/{id}/close-season        201, CLOSE_PERIOD_CLOSE; only a SETTLED cycle (else 409 INVALID_STATE_TRANSITION); already closed = 409 CLOSED_PERIOD
//   POST /close-periods/{id}/reopen-requests   201, CLOSE_PERIOD_REOPEN_REQUEST (FM, FO), reason required, 409 INVALID_STATE_TRANSITION when open / already requested
//   POST /close-periods/{id}/reopen            200, CLOSE_PERIOD_REOPEN (FO, SA), reason required, requester != approver (403), a waiting request is required (409);
//                                              a reopened season gives its cycle the SETTLED status back (ADR-0178 item 2)
//   GET  /close-periods/reopen-requests?farm_business_id&status=REQUESTED   CLOSE_PERIOD_REOPEN_REQUEST only (SYS_ADMIN gets 403, RESULT-WO-310 5-7)
//   GET  /farm-businesses/{id}/close-status?month=YYYY-MM   CROP_CYCLE_VIEW, month required (400)
// The four POSTs need an Idempotency-Key (400 without; same key + same body replays the first answer; same key + other body = 409 IDEMPOTENCY_CONFLICT; a
// 4xx answer is not stored). A preparation account (FARM_STARTUP_PREP) gets 403 on the four POSTs. MOCK: nothing here is the real backend.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }
export const NOW_ISO = '2027-05-10T10:00:00+09:00'
export const FARM = 'farm-1'
export const ME = '00000000-0000-4000-8000-0000000000f1'
export const OTHER_USER = '00000000-0000-4000-8000-0000000000f2'
export const C1 = '2027-A01-RICE-KOS-TG-0001' // SETTLED
export const C2 = '2027-A02-RICE-KOS-TG-0001' // IN_PROGRESS
export const C3 = '2026-A01-RICE-KOS-TG-0001' // CLOSED (season closed, period SP3)
export const C4 = '2026-A02-GARL-SEO-TG-0001' // SETTLED
export const MP_MAR = 'c0000000-0000-4000-8000-000000000001' // 2027-03 closed, no request
export const MP_FEB = 'c0000000-0000-4000-8000-000000000002' // 2027-02 closed, request by someone else (approvable)
export const MP_JAN = 'c0000000-0000-4000-8000-000000000003' // 2027-01 closed, request by ME (own request: approval disabled)
export const SP3 = 'c0000000-0000-4000-8000-000000000004' // season close of C3

export interface FPeriod {
  close_period_id: string
  farm_business_id: string
  crop_cycle_id: string | null
  close_type: 'MONTHLY_CLOSE' | 'SEASON_CLOSE'
  period_year_month: string | null
  is_active: boolean
  closed_at: string
  closed_by: string
  reopened_at: string | null
  reopened_by: string | null
  reopen_reason: string | null
  reopen_requested_at: string | null
  reopen_requested_by: string | null
  reopen_request_reason: string | null
}
export interface FCycle {
  crop_cycle_id: string
  status: string
}

export interface FakeCloseOptions {
  role: RoleCode
  /** Replaces the permission list of /auth/me (and of the fake's own 403 decisions). */
  permissions?: string[]
  memberships?: FakeMembership[]
  /** GET /farm-businesses/{id} answers FARM_STARTUP_PREP and the four POSTs answer 403. */
  prep?: boolean
  /** Do not install /auth/me and /nav-menu-items (another fake already did, e.g. the work-log fake). */
  routesOnly?: boolean
}
export interface FakeClose {
  periods: FPeriod[]
  cycles: FCycle[]
  calls: string[]
  urls: string[]
  /** Parsed JSON body of POST by `METHOD /path` (last wins) and all of them. */
  bodies: Record<string, unknown>
  allBodies: Record<string, unknown[]>
  /** Idempotency-Key header of every POST by `METHOD /path`, in order (undefined = header missing). */
  keys: Record<string, Array<string | undefined>>
  /** The API fails like a dead network until set back to false. */
  offline: boolean
  /** The next write is processed by the "server" but its response is lost: the client sees a network failure. */
  dropResponseNext: boolean
  /** Next write fails with this response (one shot; not stored under its key). */
  failNext: { status: number; body: unknown } | null
  /** Milliseconds every write answers late (in-flight / double-click tests). */
  writeDelayMs: number
  /** Number of POSTs that reached the "server" and were processed (replays and refusals excluded). */
  processed: number
}

export const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]
const REOPEN_GUIDANCE = '마감된 기간입니다. 재오픈 요청 절차를 거쳐 주세요.'

/** A closed (active) month of the seeded farm, for tests that need a specific month closed (e.g. the month of a closed work log). */
export function monthlyPeriod(ym: string, id: string, p: Partial<FPeriod> = {}): FPeriod {
  return period({ close_period_id: id, close_type: 'MONTHLY_CLOSE', period_year_month: ym, closed_at: '2027-05-02T01:00:00+00:00', ...p })
}

function period(p: Partial<FPeriod> & Pick<FPeriod, 'close_period_id' | 'close_type'>): FPeriod {
  return {
    farm_business_id: FARM, crop_cycle_id: null, period_year_month: null, is_active: true, closed_at: '2027-04-03T01:00:00+00:00', closed_by: ME,
    reopened_at: null, reopened_by: null, reopen_reason: null, reopen_requested_at: null, reopen_requested_by: null, reopen_request_reason: null, ...p,
  }
}

export async function installFakeClose(page: Page, opts: FakeCloseOptions): Promise<FakeClose> {
  await page.clock.setFixedTime(new Date(NOW_ISO))
  if (!opts.routesOnly) await installFakeBackend(page, { role: opts.role, memberships: opts.memberships })
  const perms = new Set(opts.permissions ?? SEED_PERMISSIONS[opts.role] ?? [])
  if (opts.permissions && !opts.routesOnly) {
    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user: { app_user_id: ME, user_id: 'farmer01', display_name: '김농부', status: 'ACTIVE', primary_role_code: opts.role },
          global_permissions: [],
          memberships: [{ farm_business_id: FARM, farm_name: '무안 영농조합 1농장', role_code: opts.role, data_scope: 'ALL_FARM', permissions: opts.permissions }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const fake: FakeClose = {
    periods: [
      period({ close_period_id: MP_MAR, close_type: 'MONTHLY_CLOSE', period_year_month: '2027-03', closed_at: '2027-04-03T01:00:00+00:00' }),
      period({
        close_period_id: MP_FEB, close_type: 'MONTHLY_CLOSE', period_year_month: '2027-02', closed_at: '2027-03-03T01:00:00+00:00',
        reopen_requested_at: '2027-04-05T01:00:00+00:00', reopen_requested_by: OTHER_USER, reopen_request_reason: '2월 매출 정정 필요',
      }),
      period({
        close_period_id: MP_JAN, close_type: 'MONTHLY_CLOSE', period_year_month: '2027-01', closed_at: '2027-02-03T01:00:00+00:00',
        reopen_requested_at: '2027-04-06T01:00:00+00:00', reopen_requested_by: ME, reopen_request_reason: '1월 인건비 누락',
      }),
      period({ close_period_id: SP3, close_type: 'SEASON_CLOSE', crop_cycle_id: C3, closed_at: '2027-01-20T01:00:00+00:00' }),
    ],
    cycles: [
      { crop_cycle_id: C1, status: 'SETTLED' },
      { crop_cycle_id: C2, status: 'IN_PROGRESS' },
      { crop_cycle_id: C3, status: 'CLOSED' },
      { crop_cycle_id: C4, status: 'SETTLED' },
    ],
    calls: [],
    urls: [],
    bodies: {},
    allBodies: {},
    keys: {},
    offline: false,
    dropResponseNext: false,
    failNext: null,
    writeDelayMs: 0,
    processed: 0,
  }
  let seq = 100
  let tick = 0
  const stamp = () => `2027-05-10T01:00:${String(10 + ++tick).padStart(2, '0')}+00:00`
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route, message = '권한이 없습니다') => fail(route, err(403, 'PERMISSION_DENIED', message))
  const stored = new Map<string, { fingerprint: string; status: number; body: unknown }>()
  const activeMonth = (m: string) => fake.periods.find((p) => p.close_type === 'MONTHLY_CLOSE' && p.period_year_month === m && p.is_active)
  const prevMonth = (ym: string) => (ym.slice(5) === '01' ? `${Number(ym.slice(0, 4)) - 1}-12` : `${ym.slice(0, 4)}-${String(Number(ym.slice(5)) - 1).padStart(2, '0')}`)

  await page.route(/\/api\/v1\/(close-periods|crop-cycles|farm-businesses)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    // `/farm-businesses/{id}/...` of other fakes (nothing close related) are not ours when routesOnly is set
    const mine = /^\/(close-periods|crop-cycles\/[^/]+\/close-season$|farm-businesses\/[^/]+\/(close-monthly|close-status)$)/.test(path) || path === '/crop-cycles' || /^\/farm-businesses\/[^/]+$/.test(path)
    if (!mine) return route.fallback()
    // routesOnly: the other fake owns the crop-cycle list and the account record; only the close endpoints are ours
    if (opts.routesOnly && (path === '/crop-cycles' || /^\/farm-businesses\/[^/]+$/.test(path))) return route.fallback()
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    if (fake.offline) return route.abort('failed')
    const write = req.method() !== 'GET'
    const body = (write ? (req.postDataJSON() ?? {}) : {}) as Record<string, unknown>
    const idem = req.headers()['idempotency-key']
    if (write) {
      fake.bodies[key] = body
      ;(fake.allBodies[key] ??= []).push(body)
      ;(fake.keys[key] ??= []).push(idem)
      if (fake.writeDelayMs > 0) await new Promise((r) => setTimeout(r, fake.writeDelayMs))
    }
    if (write && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    const finish = (status: number, payload: unknown) => {
      if (write && status < 400 && idem) stored.set(`${key}|${idem}`, { fingerprint: JSON.stringify(body), status, body: payload })
      if (write) fake.processed++
      if (write && fake.dropResponseNext) {
        fake.dropResponseNext = false
        return route.abort('failed')
      }
      return json(route, status, payload)
    }
    if (write) {
      if (!idem) return fail(route, err(400, 'VALIDATION_FAILED', 'Idempotency-Key 헤더가 필요합니다'))
      const hit = stored.get(`${key}|${idem}`)
      if (hit) {
        if (hit.fingerprint !== JSON.stringify(body)) return fail(route, err(409, 'IDEMPOTENCY_CONFLICT', '같은 키로 다른 내용이 전송되었습니다'))
        return json(route, hit.status, hit.body) // replay: nothing is processed again
      }
      if (opts.prep) return denied(route, '준비 계정에서는 마감 업무를 처리할 수 없습니다. 정식 계정으로 전환해 주세요.')
    }

    if (req.method() === 'GET' && path === '/crop-cycles') return has('CROP_CYCLE_VIEW') ? json(route, 200, { items: fake.cycles }) : denied(route)
    const mFarm = /^\/farm-businesses\/([^/]+)$/.exec(path)
    if (req.method() === 'GET' && mFarm) {
      if (!has('ACCOUNT_MANAGE')) return denied(route)
      return json(route, 200, {
        farm_business_id: mFarm[1], business_name: '무안 영농조합 1농장', business_type: opts.prep ? 'FARM_STARTUP_PREP' : 'INDIVIDUAL_FARMER', is_active: true,
        representative: { user_id: null, username: null, phone_number: null }, verification_status: 'APPROVED', created_at: '2027-01-01T00:00:00+00:00', updated_at: '2027-01-01T00:00:00+00:00',
      })
    }

    // ---- reads ----------------------------------------------------------------------------------------------------------
    if (req.method() === 'GET' && /\/close-status$/.test(path)) {
      if (!has('CROP_CYCLE_VIEW')) return denied(route)
      const month = url.searchParams.get('month')
      if (!month || !/^\d{4}-(0[1-9]|1[0-2])$/.test(month)) return fail(route, err(400, 'INVALID_QUERY', 'month는 YYYY-MM 형식이어야 합니다', fe('month', 'invalid_value', 'month는 YYYY-MM 형식이어야 합니다')))
      const cp = activeMonth(month)
      return json(route, 200, {
        farm_business_id: FARM, month, monthly_closed: !!cp, monthly_close_period_id: cp?.close_period_id ?? null, closed_at: cp?.closed_at ?? null,
        season_closed_cycles: fake.periods.filter((p) => p.close_type === 'SEASON_CLOSE' && p.is_active).map((p) => ({ crop_cycle_id: p.crop_cycle_id, close_period_id: p.close_period_id, closed_at: p.closed_at })),
      })
    }
    if (req.method() === 'GET' && path === '/close-periods/reopen-requests') {
      if (!has('CLOSE_PERIOD_REOPEN_REQUEST')) return denied(route)
      if ((url.searchParams.get('status') ?? 'REQUESTED') !== 'REQUESTED') return fail(route, err(400, 'INVALID_QUERY', 'status must be REQUESTED', fe('status', 'invalid_value', 'status must be REQUESTED')))
      const rows = fake.periods.filter((p) => p.is_active && p.reopen_requested_at).sort((a, b) => String(a.reopen_requested_at).localeCompare(String(b.reopen_requested_at)))
      return json(route, 200, {
        items: rows.map((p) => ({ close_period_id: p.close_period_id, close_type: p.close_type, period_year_month: p.period_year_month, crop_cycle_id: p.crop_cycle_id, requested_by: p.reopen_requested_by, request_reason: p.reopen_request_reason, requested_at: p.reopen_requested_at, closed_at: p.closed_at })),
        total: rows.length, limit: 100, offset: 0,
      })
    }

    // ---- writes ---------------------------------------------------------------------------------------------------------
    if (req.method() === 'POST' && /\/close-monthly$/.test(path)) {
      if (!has('CLOSE_PERIOD_CLOSE')) return denied(route)
      const ym = body.period_year_month
      if (typeof ym !== 'string' || !/^\d{4}-(0[1-9]|1[0-2])$/.test(ym)) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('period_year_month', 'invalid_value', 'YYYY-MM 형식이어야 합니다')))
      if (activeMonth(ym)) return fail(route, err(409, 'CLOSED_PERIOD', `${ym} 월은 이미 마감되었습니다. ${REOPEN_GUIDANCE}`))
      const earlier = fake.periods.some((p) => p.close_type === 'MONTHLY_CLOSE' && (p.period_year_month ?? '') < ym)
      if (earlier && !activeMonth(prevMonth(ym))) return fail(route, err(409, 'INVALID_STATE_TRANSITION', `이전 월(${prevMonth(ym)})이 마감되지 않아 ${ym} 월을 마감할 수 없습니다.`))
      const p = period({ close_period_id: `c0000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, close_type: 'MONTHLY_CLOSE', period_year_month: ym, closed_at: stamp() })
      fake.periods.push(p)
      return finish(201, p)
    }
    const mSeason = /^\/crop-cycles\/([^/]+)\/close-season$/.exec(path)
    if (req.method() === 'POST' && mSeason) {
      if (!has('CLOSE_PERIOD_CLOSE')) return denied(route)
      const cycle = fake.cycles.find((c) => c.crop_cycle_id === mSeason[1])
      if (!cycle) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (fake.periods.some((p) => p.close_type === 'SEASON_CLOSE' && p.crop_cycle_id === cycle.crop_cycle_id && p.is_active)) return fail(route, err(409, 'CLOSED_PERIOD', `작형 ${cycle.crop_cycle_id} 은(는) 이미 시즌 마감되었습니다. ${REOPEN_GUIDANCE}`))
      if (cycle.status !== 'SETTLED') return fail(route, err(409, 'INVALID_STATE_TRANSITION', `정산 완료(SETTLED) 상태의 작형만 시즌 마감할 수 있습니다(현재 ${cycle.status}).`))
      cycle.status = 'CLOSED'
      const p = period({ close_period_id: `c0000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, close_type: 'SEASON_CLOSE', crop_cycle_id: cycle.crop_cycle_id, closed_at: stamp() })
      fake.periods.push(p)
      return finish(201, p)
    }
    const mReq = /^\/close-periods\/([^/]+)\/reopen-requests$/.exec(path)
    if (req.method() === 'POST' && mReq) {
      if (!has('CLOSE_PERIOD_REOPEN_REQUEST')) return denied(route)
      const p = fake.periods.find((x) => x.close_period_id === mReq[1])
      if (!p) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (typeof body.reason !== 'string' || body.reason.trim() === '') return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', fe('reason', 'required', '재오픈 사유는 필수입니다')))
      if (!p.is_active) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 재오픈되어 열려 있는 기간입니다.'))
      if (p.reopen_requested_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이 기간에는 이미 승인 대기 중인 재오픈 요청이 있습니다.'))
      p.reopen_requested_at = stamp()
      p.reopen_requested_by = ME
      p.reopen_request_reason = body.reason.trim()
      return finish(201, p)
    }
    const mReopen = /^\/close-periods\/([^/]+)\/reopen$/.exec(path)
    if (req.method() === 'POST' && mReopen) {
      if (!has('CLOSE_PERIOD_REOPEN')) return denied(route)
      const p = fake.periods.find((x) => x.close_period_id === mReopen[1])
      if (!p) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (typeof body.reason !== 'string' || body.reason.trim() === '') return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', fe('reason', 'required', '재오픈 승인 사유는 필수입니다')))
      if (!p.is_active || !p.reopen_requested_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '승인할 재오픈 요청이 없습니다(요청이 없거나 이미 승인되었습니다).'))
      if (p.reopen_requested_by === ME) return denied(route, '재오픈 요청자 본인은 같은 요청을 승인할 수 없습니다.')
      p.is_active = false
      p.reopened_at = stamp()
      p.reopened_by = ME
      p.reopen_reason = body.reason.trim()
      if (p.close_type === 'SEASON_CLOSE') {
        const c = fake.cycles.find((x) => x.crop_cycle_id === p.crop_cycle_id)
        if (c && c.status === 'CLOSED') c.status = 'SETTLED'
      }
      return finish(200, p)
    }
    return json(route, 404, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다').body)
  })
  return fake
}
