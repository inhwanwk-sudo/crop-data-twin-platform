// Network-boundary fake of the harvest API for the MOCK-mode E2E of WO-322 (SCR-HARV-01 PC, SCR-HARV-M-01 mobile; FR-HARV-01~05).
// It follows API spec Core v1.26 section 11 and the REAL backend behaviour recorded in RESULT-WO-303: POST /harvest-logs (HARVEST_CREATE; raw qty > 0 else
// 400 field_errors[raw_harvest_qty], moisture 0..100 and required, stage chain dried <= raw, processed <= dried, marketable + non_marketable <= processed),
// GET /harvest-logs?crop_cycle_id= (HARVEST_VIEW; {items (cancelled rows left out), harvest_period{start,end}|null, totals{...}}), PATCH /harvest-logs/{id} and
// POST /harvest-logs/{id}/cancel (HARVEST_CREATE; reason required, closed month 409 CLOSED_PERIOD, marketable floor 409 CONFLICT, re-cancel 409
// INVALID_STATE_TRANSITION). Harvest responses carry no money key for any role. GET /auth/me and /nav-menu-items come from the WO-010 fake (DDL 18 seeds).
// MOCK: nothing here is the real backend; the real-backend run is harvest/real/harvest.real.ts.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const C1 = '2027-A01-RICE-KOS-TG-0001'
export const C2 = '2027-A02-GARL-SEO-TG-0001'
export const C_DONE = '2026-A03-RICE-KOS-TG-0001' // SETTLED: the server refuses new harvests
export const H1 = '90000000-0000-4000-8000-000000000001' // C1 2027-10-15 raw 5000
export const H2 = '90000000-0000-4000-8000-000000000002' // C1 2027-10-18 raw 3000
export const H3 = '90000000-0000-4000-8000-000000000003' // C1 2027-09-20 (closed month)
export const H_SOLD = '90000000-0000-4000-8000-000000000004' // C2: marketable 3800 of which 3000 are sold

export interface FHarvest {
  harvest_log_id: string
  crop_cycle_id: string
  harvest_date: string
  raw_harvest_qty: number
  dried_qty: number | null
  processed_qty: number | null
  marketable_qty: number | null
  non_marketable_qty: number | null
  moisture_percent: number | null
  weighing_slip_photo_url: string | null
  cancelled_at: string | null
  cancel_reason: string | null
}

const blank = (p: Partial<FHarvest> & Pick<FHarvest, 'harvest_log_id' | 'crop_cycle_id' | 'harvest_date' | 'raw_harvest_qty'>): FHarvest => ({
  dried_qty: null,
  processed_qty: null,
  marketable_qty: null,
  non_marketable_qty: null,
  moisture_percent: 21.5,
  weighing_slip_photo_url: null,
  cancelled_at: null,
  cancel_reason: null,
  ...p,
})

export function seedHarvests(): FHarvest[] {
  return [
    blank({ harvest_log_id: H1, crop_cycle_id: C1, harvest_date: '2027-10-15', raw_harvest_qty: 5000, dried_qty: 4200, processed_qty: 4000, marketable_qty: 3800, non_marketable_qty: 200 }),
    blank({ harvest_log_id: H2, crop_cycle_id: C1, harvest_date: '2027-10-18', raw_harvest_qty: 3000, moisture_percent: 20 }),
    blank({ harvest_log_id: H3, crop_cycle_id: C1, harvest_date: '2027-09-20', raw_harvest_qty: 1000, moisture_percent: 19 }),
    blank({ harvest_log_id: H_SOLD, crop_cycle_id: C2, harvest_date: '2027-10-16', raw_harvest_qty: 5000, dried_qty: 4200, processed_qty: 4000, marketable_qty: 3800, non_marketable_qty: 200 }),
  ]
}

export interface FakeHarvestOptions {
  role: RoleCode
  permissions?: string[]
  memberships?: FakeMembership[]
}
export interface FakeHarvest {
  rows: FHarvest[]
  /** `METHOD /path` of every harvest request. */
  calls: string[]
  /** Every request URL (path + query). */
  urls: string[]
  /** Parsed JSON body of every write in order, with its `METHOD /path` key. */
  writes: Array<{ key: string; body: Record<string, unknown>; headers: Record<string, string> }>
  failNext: { status: number; body: unknown } | null
  /** true = the harvest API fails like a dead network until set back to false. */
  offline: boolean
  /** The next POST is stored by the server but its answer never arrives (lost response). */
  loseNextPostResponse: boolean
  /** Sold quantity per cycle (the marketable floor of RESULT-WO-303 A-4). */
  sold: Record<string, number>
  /** Months (YYYY-MM) that are closed. */
  closedMonths: string[]
}

export const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => ({ field, code, message })

const num = (v: unknown): number | null | undefined => (v === null ? null : typeof v === 'number' ? v : undefined)

/** The server's stage rules of RESULT-WO-303 A-2 (kept as small as the screen needs them). */
function stageErrors(r: Pick<FHarvest, 'raw_harvest_qty' | 'dried_qty' | 'processed_qty' | 'marketable_qty' | 'non_marketable_qty' | 'moisture_percent'>) {
  const out: Array<{ field: string; code: string; message: string }> = []
  if (!(r.raw_harvest_qty > 0)) out.push(fe('raw_harvest_qty', 'invalid_value', '원물수확량은 0보다 커야 합니다'))
  if (r.moisture_percent === null || r.moisture_percent < 0 || r.moisture_percent > 100) out.push(fe('moisture_percent', 'invalid_value', '수분율은 0~100 사이여야 합니다'))
  if (r.dried_qty !== null && r.dried_qty > r.raw_harvest_qty) out.push(fe('dried_qty', 'invalid_value', '건조후수량은 원물수확량을 넘을 수 없습니다'))
  const upper = r.processed_qty ?? r.dried_qty ?? r.raw_harvest_qty
  if (r.processed_qty !== null && r.processed_qty > (r.dried_qty ?? r.raw_harvest_qty)) out.push(fe('processed_qty', 'invalid_value', '가공후수량은 건조후수량을 넘을 수 없습니다'))
  if ((r.marketable_qty ?? 0) + (r.non_marketable_qty ?? 0) > upper) {
    out.push(fe('marketable_qty', 'invalid_value', '상품량과 비상품량의 합이 가공후수량을 넘을 수 없습니다'))
    out.push(fe('non_marketable_qty', 'invalid_value', '상품량과 비상품량의 합이 가공후수량을 넘을 수 없습니다'))
  }
  return out
}

export async function installFakeHarvest(page: Page, opts: FakeHarvestOptions): Promise<FakeHarvest> {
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
          memberships: [{ farm_business_id: 'farm-1', farm_name: '무안 영농조합 1농장', role_code: opts.role, data_scope: opts.role === 'FIELD_WORKER' ? 'ASSIGNED_FIELDS' : 'ALL_FARM', permissions: opts.permissions }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const fake: FakeHarvest = {
    rows: seedHarvests(),
    calls: [],
    urls: [],
    writes: [],
    failNext: null,
    offline: false,
    loseNextPostResponse: false,
    sold: { [C2]: 3000 },
    closedMonths: ['2027-09'],
  }
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))
  const closed = () => err(409, 'CLOSED_PERIOD', '마감된 월의 기록입니다. 마감 해제(재오픈) 요청이 필요합니다.')
  const isClosed = (date: string) => fake.closedMonths.includes(date.slice(0, 7))
  let seq = 10

  const live = (cycle: string) => fake.rows.filter((r) => r.crop_cycle_id === cycle && r.cancelled_at === null)
  const out = (r: FHarvest) => ({ ...r, created_at: '2027-10-15T01:00:00+00:00', updated_at: '2027-10-15T01:00:00+00:00' })
  const sum = (rows: FHarvest[], k: keyof FHarvest) => rows.reduce((a, r) => a + ((r[k] as number | null) ?? 0), 0)
  const listBody = (cycle: string) => {
    const rows = live(cycle).sort((a, b) => a.harvest_date.localeCompare(b.harvest_date))
    return {
      items: rows.map(out),
      harvest_period: rows.length ? { start: rows[0].harvest_date, end: rows[rows.length - 1].harvest_date } : null,
      totals: {
        count: rows.length,
        raw_harvest_qty: sum(rows, 'raw_harvest_qty'),
        dried_qty: sum(rows, 'dried_qty'),
        processed_qty: sum(rows, 'processed_qty'),
        marketable_qty: sum(rows, 'marketable_qty'),
        non_marketable_qty: sum(rows, 'non_marketable_qty'),
      },
    }
  }
  /** A-4: after the change the cycle's live marketable total must not fall below the sold quantity. */
  const belowSold = (cycle: string, change: (rows: FHarvest[]) => number) => change(live(cycle)) < (fake.sold[cycle] ?? 0)
  const soldError = () => err(409, 'CONFLICT', '이미 판매된 수량보다 판매가능수량이 작아질 수 없습니다', [fe('marketable_qty', 'conflict', '판매된 수량(3,000) 아래로 줄일 수 없습니다')])

  await page.route(/\/api\/v1\/(crop-cycles|harvest-logs)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    const write = req.method() !== 'GET'
    const body = (write ? (req.postDataJSON() ?? {}) : {}) as Record<string, unknown>
    if (write) fake.writes.push({ key, body, headers: req.headers() })
    if (fake.offline && path.startsWith('/harvest-logs')) return route.abort('internetdisconnected')
    if (write && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    let m: RegExpExecArray | null

    if (path === '/crop-cycles') {
      if (!has('CROP_CYCLE_VIEW') && !has('HARVEST_CREATE') && !has('HARVEST_VIEW')) return denied(route)
      return json(route, 200, {
        items: [
          { crop_cycle_id: C1, field_id: 'f1', status: 'IN_PROGRESS' },
          { crop_cycle_id: C2, field_id: 'f2', status: 'HARVESTED' },
          { crop_cycle_id: C_DONE, field_id: 'f3', status: 'SETTLED' },
        ],
      })
    }
    if (path === '/harvest-logs' && req.method() === 'GET') {
      if (!has('HARVEST_VIEW')) return denied(route)
      const c = url.searchParams.get('crop_cycle_id')
      if (!c) return fail(route, err(400, 'VALIDATION_FAILED', 'farm_business_id or crop_cycle_id is required', [fe('farm_business_id', 'required', '농가 또는 작형을 지정하세요')]))
      return json(route, 200, listBody(c))
    }
    if (path === '/harvest-logs' && req.method() === 'POST') {
      if (!has('HARVEST_CREATE')) return denied(route)
      const cycle = String(body.crop_cycle_id ?? '')
      if (cycle === C_DONE) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '종료된 작형에는 수확을 기록할 수 없습니다'))
      const row = blank({
        harvest_log_id: `90000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`,
        crop_cycle_id: cycle,
        harvest_date: String(body.harvest_date ?? ''),
        raw_harvest_qty: num(body.raw_harvest_qty) ?? 0,
        dried_qty: num(body.dried_qty) ?? null,
        processed_qty: num(body.processed_qty) ?? null,
        marketable_qty: num(body.marketable_qty) ?? null,
        non_marketable_qty: num(body.non_marketable_qty) ?? null,
        moisture_percent: num(body.moisture_percent) ?? null,
      })
      const errors = stageErrors(row)
      if (!row.harvest_date) errors.push(fe('harvest_date', 'required', '수확일은 필수입니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      if (isClosed(row.harvest_date)) return fail(route, closed())
      fake.rows.push(row)
      if (fake.loseNextPostResponse) {
        fake.loseNextPostResponse = false
        return route.abort('connectionreset')
      }
      return json(route, 201, out(row))
    }
    if ((m = /^\/harvest-logs\/([^/]+)$/.exec(path)) && req.method() === 'PATCH') {
      if (!has('HARVEST_CREATE')) return denied(route)
      const r = fake.rows.find((x) => x.harvest_log_id === m![1])
      if (!r) return denied(route)
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      if (r.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 수확 기록은 정정할 수 없습니다'))
      if (isClosed(r.harvest_date)) return fail(route, closed())
      const next = { ...r }
      for (const k of ['raw_harvest_qty', 'dried_qty', 'processed_qty', 'marketable_qty', 'non_marketable_qty', 'moisture_percent'] as const) {
        if (k in body) (next[k] as number | null) = num(body[k]) as number | null
      }
      if (typeof body.harvest_date === 'string') next.harvest_date = body.harvest_date
      const errors = stageErrors(next)
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      if (isClosed(next.harvest_date)) return fail(route, closed())
      if (belowSold(r.crop_cycle_id, (rows) => sum(rows, 'marketable_qty') - (r.marketable_qty ?? 0) + (next.marketable_qty ?? 0))) return fail(route, soldError())
      Object.assign(r, next)
      return json(route, 200, out(r))
    }
    if ((m = /^\/harvest-logs\/([^/]+)\/cancel$/.exec(path)) && req.method() === 'POST') {
      if (!has('HARVEST_CREATE')) return denied(route)
      const r = fake.rows.find((x) => x.harvest_log_id === m![1])
      if (!r) return denied(route)
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      if (r.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 수확 기록입니다'))
      if (isClosed(r.harvest_date)) return fail(route, closed())
      if (belowSold(r.crop_cycle_id, (rows) => sum(rows, 'marketable_qty') - (r.marketable_qty ?? 0))) return fail(route, soldError())
      r.cancelled_at = '2027-10-20T00:00:00+00:00'
      r.cancel_reason = reason
      return json(route, 200, out(r))
    }
    return route.continue()
  })
  return fake
}
