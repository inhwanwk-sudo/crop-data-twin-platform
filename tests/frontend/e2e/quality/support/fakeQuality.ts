// Network-boundary fake of the quality API for the MOCK-mode E2E of WO-424 (SCR-QUAL-01 inspection, SCR-QUAL-02 grade-change approval; FR-QUAL-01..06).
// It follows API spec Extended v1.10 section 4 and the REAL backend behaviour recorded in RESULT-WO-405 / RESULT-WO-406 (self-reported, qa-reviewed in QA-WO-416):
//  - POST /quality-tests needs harvest_log_id, crop_cycle_id, test_date, moisture_percent; rates 0..100; a grade of the wrong system 400; extra keys (inspection_org,
//    certificate_no: no DDL column) 400; closed month 409 CLOSED_PERIOD (checked first); crop_cycle_id different from the harvest's 422.
//  - PATCH measured values only (reason required, grade field 422, cancelled 409, closed 409). The server does NOT refuse a PATCH while a grade change is pending.
//  - POST /quality-tests/{id}/cancel {reason}: pending grade change 409 CONFLICT, second cancel 409 INVALID_STATE_TRANSITION.
//  - GET /quality-tests rows carry official_grade / buyer_grade {detail_id, detail_code, detail_name, review_status, is_confirmed}.
//  - GET /crop-cycles/{id}/quality-rates: KPI from the harvests (raw denominator) + sample_rates (is_reference_only).
//  - POST /quality-tests/{id}/grade-changes (201 PENDING; same test + same grade_type pending 409; same grade 422), GET /quality-grade-changes?status=,
//    GET /quality-tests/{id}/history, POST /quality-grade-changes/{id}/approve|reject: IdempotentRoute (key required; same key + same body replays, same key + other body 409
//    IDEMPOTENCY_CONFLICT), close check first (409 CLOSED_PERIOD), then requester == approver 403, then state 409; approve answers affects_existing_sales:false.
//  - Numbers are JSON numbers (the backend turns Decimal into float); the screens also read numeric text.
// MOCK: nothing here is the real backend; the real-backend run is quality/real/*.real.ts.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const C1 = '2027-A01-RICE-KOS-TG-0001'
export const C2 = '2027-A02-GARL-SEO-TG-0001'
export const ME = '00000000-0000-4000-8000-0000000000f1' // the logged-in user of every fake (see menu/support/fakeBackend.ts)
export const OTHER = '00000000-0000-4000-8000-0000000000a2'
export const TODAY = '2027-10-20'

// QUALITY_GRADE_SYSTEM (DDL 18): groups OFFICIAL / BUYER, details PREMIUM GRADE1 GRADE2 SUBSTANDARD (DRAFT: criteria not confirmed) and two buyer grades (APPROVED).
export const CAT = '20000000-0000-4000-8000-000000000001'
export const G_OFFICIAL = '20000000-0000-4000-8000-0000000000a1'
export const G_BUYER = '20000000-0000-4000-8000-0000000000a2'
export const D_PREMIUM = '20000000-0000-4000-8000-0000000000b1'
export const D_GRADE1 = '20000000-0000-4000-8000-0000000000b2'
export const D_GRADE2 = '20000000-0000-4000-8000-0000000000b3'
export const D_SUBSTD = '20000000-0000-4000-8000-0000000000b4'
export const D_LEGACY = '20000000-0000-4000-8000-0000000000b5' // DEPRECATED official grade: never offered for new input
export const D_BUYER_A = '20000000-0000-4000-8000-0000000000c1'
export const D_BUYER_B = '20000000-0000-4000-8000-0000000000c2'

interface Detail {
  category_id: string
  detail_id: string
  parent_detail_id: string | null
  detail_code: string
  detail_name: string
  confidence_level: string | null
  review_status: 'DRAFT' | 'REVIEWED' | 'APPROVED' | 'DEPRECATED'
  is_active: boolean
}
const detail = (id: string, parent: string | null, code: string, name: string, review: Detail['review_status'], active = true): Detail => ({
  category_id: CAT, detail_id: id, parent_detail_id: parent, detail_code: code, detail_name: name, confidence_level: null, review_status: review, is_active: active,
})
export const CODE_DETAILS: Detail[] = [
  detail(G_OFFICIAL, null, 'OFFICIAL', '공식 등급', 'APPROVED'),
  detail(G_BUYER, null, 'BUYER', '거래처 등급', 'APPROVED'),
  detail(D_PREMIUM, G_OFFICIAL, 'PREMIUM', '특', 'DRAFT'),
  detail(D_GRADE1, G_OFFICIAL, 'GRADE1', '상', 'DRAFT'),
  detail(D_GRADE2, G_OFFICIAL, 'GRADE2', '보통', 'DRAFT'),
  detail(D_SUBSTD, G_OFFICIAL, 'SUBSTANDARD', '규격 외', 'DRAFT'),
  detail(D_LEGACY, G_OFFICIAL, 'LEGACY', '구등급', 'DEPRECATED', false),
  detail(D_BUYER_A, G_BUYER, 'BUYER_A', 'A사 특등', 'APPROVED'),
  detail(D_BUYER_B, G_BUYER, 'BUYER_B', 'A사 일반', 'APPROVED'),
]
const BY_ID = new Map(CODE_DETAILS.map((d) => [d.detail_id, d]))

export const H1 = '70000000-0000-4000-8000-000000000001' // C1 2027-09-20 raw 5000 marketable 3800 non 200
export const H2 = '70000000-0000-4000-8000-000000000002' // C1 2027-10-05 raw 2000, marketable not entered
export const H3 = '70000000-0000-4000-8000-000000000003' // C1 2027-06-01 (closed month)
export const Q1 = '80000000-0000-4000-8000-000000000001' // C1/H1 2027-09-25 official GRADE1, no pending request: free for correction, cancel and a new request
export const Q2 = '80000000-0000-4000-8000-000000000002' // C1/H2 2027-10-06 official PREMIUM + buyer A; PENDING buyer change requested by OTHER
export const Q3 = '80000000-0000-4000-8000-000000000003' // C1/H3 2027-06-10 (closed month) official GRADE2; PENDING change requested by OTHER
export const Q4 = '80000000-0000-4000-8000-000000000004' // C1/H2 2027-10-12 official GRADE2; PENDING official change requested by ME
export const P_OTHER = '90000000-0000-4000-8000-000000000001' // Q2 BUYER A -> B by OTHER
export const P_CLOSED = '90000000-0000-4000-8000-000000000002' // Q3 OFFICIAL GRADE2 -> GRADE1 by OTHER (closed month)
export const P_OWN = '90000000-0000-4000-8000-000000000003' // Q4 OFFICIAL GRADE2 -> PREMIUM by ME
export const P_DONE = '90000000-0000-4000-8000-000000000004' // Q1 OFFICIAL GRADE2 -> GRADE1 APPROVED (history only)
export const P_REJ = '90000000-0000-4000-8000-000000000005' // Q1 OFFICIAL GRADE1 -> PREMIUM REJECTED (history only)

export interface FHarvest {
  harvest_log_id: string
  crop_cycle_id: string
  harvest_date: string
  raw_harvest_qty: number
  marketable_qty: number | null
  non_marketable_qty: number | null
}
export interface FTest {
  quality_test_id: string
  harvest_log_id: string
  crop_cycle_id: string
  test_date: string
  official_grade_detail_id: string | null
  buyer_grade_detail_id: string | null
  moisture_percent: number
  defect_rate: number | null
  marketable_rate: number | null
  whole_grain_rate: number | null
  graded_by: string
  created_at: string
  updated_at: string
  cancelled_at: string | null
  cancel_reason: string | null
}
export interface FChange {
  history_id: string
  quality_test_id: string
  grade_type: 'OFFICIAL' | 'BUYER'
  previous_grade_detail_id: string | null
  new_grade_detail_id: string
  reason: string
  approval_status: 'PENDING' | 'APPROVED' | 'REJECTED'
  changed_by: string
  changed_at: string
  approved_by: string | null
  approved_at: string | null
}

export function seedHarvests(): FHarvest[] {
  return [
    { harvest_log_id: H1, crop_cycle_id: C1, harvest_date: '2027-09-20', raw_harvest_qty: 5000, marketable_qty: 3800, non_marketable_qty: 200 },
    { harvest_log_id: H2, crop_cycle_id: C1, harvest_date: '2027-10-05', raw_harvest_qty: 2000, marketable_qty: null, non_marketable_qty: null },
    { harvest_log_id: H3, crop_cycle_id: C1, harvest_date: '2027-06-01', raw_harvest_qty: 100, marketable_qty: 90, non_marketable_qty: 10 },
  ]
}
const test = (p: Partial<FTest> & Pick<FTest, 'quality_test_id' | 'harvest_log_id' | 'test_date'>): FTest => ({
  crop_cycle_id: C1, official_grade_detail_id: null, buyer_grade_detail_id: null, moisture_percent: 14.5, defect_rate: 3, marketable_rate: 95, whole_grain_rate: 70,
  graded_by: ME, created_at: '2027-09-25T01:00:00+00:00', updated_at: '2027-09-25T01:00:00+00:00', cancelled_at: null, cancel_reason: null, ...p,
})
export function seedTests(): FTest[] {
  return [
    test({ quality_test_id: Q1, harvest_log_id: H1, test_date: '2027-09-25', official_grade_detail_id: D_GRADE1 }),
    test({ quality_test_id: Q2, harvest_log_id: H2, test_date: '2027-10-06', official_grade_detail_id: D_PREMIUM, buyer_grade_detail_id: D_BUYER_A, moisture_percent: 15, defect_rate: 2, marketable_rate: 96, whole_grain_rate: 75 }),
    test({ quality_test_id: Q3, harvest_log_id: H3, test_date: '2027-06-10', official_grade_detail_id: D_GRADE2 }),
    test({ quality_test_id: Q4, harvest_log_id: H2, test_date: '2027-10-12', official_grade_detail_id: D_GRADE2, moisture_percent: 16, defect_rate: null, marketable_rate: null, whole_grain_rate: null }),
  ]
}
const change = (p: Partial<FChange> & Pick<FChange, 'history_id' | 'quality_test_id' | 'grade_type' | 'new_grade_detail_id' | 'changed_by'>): FChange => ({
  previous_grade_detail_id: null, reason: '검사 재확인', approval_status: 'PENDING', changed_at: '2027-10-10T01:00:00+00:00', approved_by: null, approved_at: null, ...p,
})
export function seedChanges(): FChange[] {
  return [
    change({ history_id: P_OTHER, quality_test_id: Q2, grade_type: 'BUYER', previous_grade_detail_id: D_BUYER_A, new_grade_detail_id: D_BUYER_B, changed_by: OTHER, reason: '거래처 재판정', changed_at: '2027-10-11T01:00:00+00:00' }),
    change({ history_id: P_CLOSED, quality_test_id: Q3, grade_type: 'OFFICIAL', previous_grade_detail_id: D_GRADE2, new_grade_detail_id: D_GRADE1, changed_by: OTHER, reason: '재검사 결과 상향', changed_at: '2027-10-09T01:00:00+00:00' }),
    change({ history_id: P_OWN, quality_test_id: Q4, grade_type: 'OFFICIAL', previous_grade_detail_id: D_GRADE2, new_grade_detail_id: D_PREMIUM, changed_by: ME, reason: '완전미율 재측정', changed_at: '2027-10-12T05:00:00+00:00' }),
    change({ history_id: P_DONE, quality_test_id: Q1, grade_type: 'OFFICIAL', previous_grade_detail_id: D_GRADE2, new_grade_detail_id: D_GRADE1, changed_by: OTHER, reason: '초기 등급 오류', approval_status: 'APPROVED', changed_at: '2027-09-26T01:00:00+00:00', approved_by: ME, approved_at: '2027-09-27T01:00:00+00:00' }),
    change({ history_id: P_REJ, quality_test_id: Q1, grade_type: 'OFFICIAL', previous_grade_detail_id: D_GRADE1, new_grade_detail_id: D_PREMIUM, changed_by: ME, reason: '특등 신청', approval_status: 'REJECTED', changed_at: '2027-09-28T01:00:00+00:00', approved_by: OTHER, approved_at: '2027-09-29T01:00:00+00:00' }),
  ]
}

export interface WriteRecord {
  key: string
  body: Record<string, unknown>
  headers: Record<string, string>
}
export interface FakeOptions {
  role: RoleCode
  permissions?: string[]
  /** `/auth/me` business_type of the active farm (ADR-0179); FARM_STARTUP_PREP = a preparation account whose approvals are disabled up front. */
  businessType?: string
  memberships?: FakeMembership[]
}
export interface FakeQuality {
  harvests: FHarvest[]
  tests: FTest[]
  changes: FChange[]
  /** `METHOD /path` of every quality-related request. */
  calls: string[]
  /** Every request URL (path + query). */
  urls: string[]
  writes: WriteRecord[]
  /** Every response body (as text) the fake sent, to prove what a role can see on the wire. */
  responses: string[]
  failNext: { status: number; body: unknown } | null
  /** Delay (ms) of every approve / reject answer, to make a double click land while the first request is in flight. */
  decideDelayMs: number
  /** The next approve / reject is applied by the server but its answer never arrives (lost response). */
  loseNextDecision: boolean
  /** Months (YYYY-MM) that are closed. */
  closedMonths: string[]
  /** Idempotency-Key -> {fingerprint, stored answer} of approve / reject. */
  keyed: Map<string, { fingerprint: string; status: number; body: unknown }>
}

export const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => ({ field, code, message })

export async function installFakeQuality(page: Page, opts: FakeOptions): Promise<FakeQuality> {
  await installFakeBackend(page, { role: opts.role, memberships: opts.memberships })
  const perms = new Set(opts.permissions ?? SEED_PERMISSIONS[opts.role] ?? [])
  if (opts.permissions || opts.businessType) {
    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user: { app_user_id: ME, user_id: 'farmer01', display_name: '김농부', status: 'ACTIVE', primary_role_code: opts.role },
          global_permissions: [],
          memberships: [{ farm_business_id: 'farm-1', farm_name: '무안 영농조합 1농장', business_type: opts.businessType ?? 'INDIVIDUAL_FARMER', role_code: opts.role, data_scope: 'ALL_FARM', permissions: opts.permissions ?? [...perms] }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const fake: FakeQuality = {
    harvests: seedHarvests(), tests: seedTests(), changes: seedChanges(), calls: [], urls: [], writes: [], responses: [], failNext: null, decideDelayMs: 0,
    loseNextDecision: false, closedMonths: ['2027-06'], keyed: new Map(),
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

  const grade = (id: string | null) => {
    if (!id) return null
    const d = BY_ID.get(id)!
    return { detail_id: id, detail_code: d.detail_code, detail_name: d.detail_name, review_status: d.review_status, is_confirmed: d.review_status === 'APPROVED' }
  }
  const present = (t: FTest) => ({ ...t, official_grade: grade(t.official_grade_detail_id), buyer_grade: grade(t.buyer_grade_detail_id) })
  const hasPending = (testId: string, type?: string) => fake.changes.some((c) => c.quality_test_id === testId && c.approval_status === 'PENDING' && (!type || c.grade_type === type))
  const histRow = (c: FChange) => ({
    ...c, previous_grade_code: c.previous_grade_detail_id ? BY_ID.get(c.previous_grade_detail_id)!.detail_code : null, new_grade_code: BY_ID.get(c.new_grade_detail_id)!.detail_code,
    requested_by: c.changed_by, requested_at: c.changed_at,
  })
  const testOf = (id: string) => fake.tests.find((t) => t.quality_test_id === id)
  const rate = (v: unknown): number | null => (typeof v === 'number' ? v : null)
  const round1 = (n: number) => Math.round(n * 10) / 10

  const rates = (cycle: string) => {
    const hs = fake.harvests.filter((h) => h.crop_cycle_id === cycle)
    const raw = hs.reduce((a, h) => a + h.raw_harvest_qty, 0)
    const m = hs.reduce((a, h) => a + (h.marketable_qty ?? 0), 0)
    const n = hs.reduce((a, h) => a + (h.non_marketable_qty ?? 0), 0)
    const live = fake.tests.filter((t) => t.crop_cycle_id === cycle && t.cancelled_at === null)
    const avg = (k: 'marketable_rate' | 'defect_rate' | 'whole_grain_rate' | 'moisture_percent') => {
      const v = live.map((t) => t[k]).filter((x): x is number => x !== null)
      return v.length ? round1(v.reduce((a, b) => a + b, 0) / v.length) : null
    }
    return {
      crop_cycle_id: cycle, raw_harvest_qty_total: raw, marketable_qty_total: m, non_marketable_qty_total: n, harvest_count: hs.length,
      marketable_missing_count: hs.filter((h) => h.marketable_qty === null).length, non_marketable_missing_count: hs.filter((h) => h.non_marketable_qty === null).length,
      marketable_rate_pct: hs.length && raw > 0 ? round1((m / raw) * 100) : null, defect_rate_pct: hs.length && raw > 0 ? round1((n / raw) * 100) : null,
      null_reason: hs.length && raw > 0 ? null : 'NO_HARVEST', basis: 'HARVEST_LOG_RAW',
      sample_rates: { test_count: live.length, marketable_rate_avg: avg('marketable_rate'), defect_rate_avg: avg('defect_rate'), whole_grain_rate_avg: avg('whole_grain_rate'), moisture_avg: avg('moisture_percent'), is_reference_only: true },
    }
  }

  const gradeOk = (field: string, id: unknown, systemOf?: 'OFFICIAL' | 'BUYER'): ReturnType<typeof fe> | null => {
    const d = typeof id === 'string' ? BY_ID.get(id) : undefined
    if (!d || d.parent_detail_id === null) return fe(field, 'invalid_reference', '품질등급 체계(QUALITY_GRADE_SYSTEM)의 등급 코드가 아닙니다')
    const system = systemOf ?? (field === 'official_grade_detail_id' ? 'OFFICIAL' : 'BUYER')
    if (BY_ID.get(d.parent_detail_id)!.detail_code !== system) return fe(field, 'wrong_grade_system', `${system} 체계에 속한 등급 코드여야 합니다`)
    if (!d.is_active || d.review_status === 'DEPRECATED') return fe(field, 'inactive_code', '사용 중지된 등급 코드입니다')
    return null
  }
  const rateErrors = (b: Record<string, unknown>) => {
    const out: Array<ReturnType<typeof fe>> = []
    for (const k of ['moisture_percent', 'defect_rate', 'marketable_rate', 'whole_grain_rate']) {
      if (!(k in b) || b[k] === null) continue
      const v = b[k]
      if (typeof v !== 'number' || v < 0 || v > 100) out.push(fe(k, 'out_of_range', `${k} 은(는) 0 이상 100 이하의 숫자여야 합니다`))
    }
    return out
  }

  await page.route(/\/api\/v1\/(crop-cycles|harvest-logs|code-categories|code-details|quality-tests|quality-grade-changes)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    const write = req.method() !== 'GET'
    let body: Record<string, unknown> = {}
    if (write) {
      try {
        body = (req.postDataJSON() ?? {}) as Record<string, unknown>
      } catch {
        body = {}
      }
      fake.writes.push({ key, body, headers: req.headers() })
    }
    if (write && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    let m: RegExpExecArray | null

    if (path === '/crop-cycles') {
      return json(route, 200, { items: [{ crop_cycle_id: C1, field_id: 'f1', status: 'IN_PROGRESS' }, { crop_cycle_id: C2, field_id: 'f2', status: 'IN_PROGRESS' }] })
    }
    if (path === '/harvest-logs') {
      if (!has('HARVEST_VIEW')) return denied(route)
      const cycle = url.searchParams.get('crop_cycle_id')
      const items = fake.harvests.filter((h) => h.crop_cycle_id === cycle).map((h) => ({ ...h, dried_qty: null, processed_qty: null, moisture_percent: null, cancelled_at: null }))
      return json(route, 200, { items, harvest_period: null, totals: {} })
    }
    if (path === '/code-categories') {
      return json(route, 200, { items: [{ category_id: CAT, category_group: 'QUALITY_GRADE_SYSTEM', category_code: 'QUALITY_GRADE_SYSTEM', category_name: '품질등급 체계', description: null, is_active: true }] })
    }
    if (path === '/code-details') {
      const selectable = url.searchParams.get('selectable') === 'true'
      return json(route, 200, { items: CODE_DETAILS.filter((d) => !selectable || (d.is_active && d.review_status !== 'DEPRECATED')) })
    }
    if ((m = /^\/crop-cycles\/([^/]+)\/quality-rates$/.exec(path))) {
      if (!has('QUALITY_VIEW')) return denied(route)
      return json(route, 200, rates(decodeURIComponent(m[1])))
    }

    if (path === '/quality-grade-changes' && req.method() === 'GET') {
      if (!has('QUALITY_VIEW')) return denied(route)
      const status = url.searchParams.get('status') ?? 'PENDING'
      const rows = fake.changes.filter((c) => c.approval_status === status).sort((a, b) => a.changed_at.localeCompare(b.changed_at))
      const items = rows.map((c) => ({ ...histRow(c), crop_cycle_id: testOf(c.quality_test_id)!.crop_cycle_id, test_date: testOf(c.quality_test_id)!.test_date }))
      return json(route, 200, { items, total: items.length, limit: 100, offset: 0 })
    }
    if ((m = /^\/quality-grade-changes\/([^/]+)\/(approve|reject)$/.exec(path)) && req.method() === 'POST') {
      if (!has('QUALITY_APPROVE')) return denied(route)
      const idem = req.headers()['idempotency-key']
      if (!idem) return fail(route, err(400, 'IDEMPOTENCY_KEY_REQUIRED', 'Idempotency-Key 헤더가 필요합니다'))
      const fingerprint = `${path}|${JSON.stringify(body)}`
      const stored = fake.keyed.get(idem)
      if (stored) {
        if (stored.fingerprint !== fingerprint) return fail(route, err(409, 'IDEMPOTENCY_CONFLICT', '같은 Idempotency-Key로 다른 요청이 전송되었습니다'))
        return json(route, stored.status, stored.body) // replay: nothing is applied twice
      }
      if (fake.decideDelayMs > 0) await new Promise((r) => setTimeout(r, fake.decideDelayMs))
      const answer = (status: number, out: unknown) => {
        if (status < 400) fake.keyed.set(idem, { fingerprint, status, body: out }) // a 4xx is not stored (spec 0.5.3)
        return status < 400 ? json(route, status, out) : fail(route, out as { status: number; body: unknown })
      }
      const c = fake.changes.find((x) => x.history_id === m![1])
      if (!c) return fail(route, err(404, 'NOT_FOUND', 'resource not found'))
      const t = testOf(c.quality_test_id)!
      if (isClosed(t.test_date)) return fail(route, closedErr())
      if (c.changed_by === ME) return fail(route, err(403, 'PERMISSION_DENIED', '요청자 본인은 자신이 요청한 등급 변경을 처리할 수 없습니다.'))
      if (c.approval_status !== 'PENDING') return fail(route, err(409, 'INVALID_STATE_TRANSITION', `승인 대기(PENDING) 변경 요청만 처리할 수 있습니다(현재 ${c.approval_status}).`))
      if (m[2] === 'reject') {
        const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
        if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      }
      c.approval_status = m[2] === 'approve' ? 'APPROVED' : 'REJECTED'
      c.approved_by = ME
      c.approved_at = '2027-10-20T03:00:00+00:00'
      if (m[2] === 'approve') {
        if (c.grade_type === 'OFFICIAL') t.official_grade_detail_id = c.new_grade_detail_id
        else t.buyer_grade_detail_id = c.new_grade_detail_id
        t.updated_at = '2027-10-20T03:00:00+00:00'
      }
      const out = { ...histRow(c), affects_existing_sales: false, quality_test: present(t) }
      if (fake.loseNextDecision) {
        fake.loseNextDecision = false
        fake.keyed.set(idem, { fingerprint, status: 200, body: out })
        return route.abort('connectionreset')
      }
      return answer(200, out)
    }

    if (path === '/quality-tests' && req.method() === 'GET') {
      if (!has('QUALITY_VIEW')) return denied(route)
      const cycle = url.searchParams.get('crop_cycle_id')
      const harvest = url.searchParams.get('harvest_log_id')
      const rows = fake.tests.filter((t) => t.cancelled_at === null && (!cycle || t.crop_cycle_id === cycle) && (!harvest || t.harvest_log_id === harvest)).sort((a, b) => a.test_date.localeCompare(b.test_date))
      return json(route, 200, { items: rows.map(present), total: rows.length, limit: 100, offset: 0 })
    }
    if (path === '/quality-tests' && req.method() === 'POST') {
      if (!has('QUALITY_CREATE')) return denied(route)
      const errors: Array<ReturnType<typeof fe>> = []
      const allowed = new Set(['harvest_log_id', 'crop_cycle_id', 'test_date', 'moisture_percent', 'official_grade_detail_id', 'buyer_grade_detail_id', 'defect_rate', 'marketable_rate', 'whole_grain_rate'])
      for (const k of Object.keys(body)) if (!allowed.has(k)) errors.push(fe(k, 'extra_forbidden', `${k}: 허용되지 않는 필드입니다`))
      for (const k of ['harvest_log_id', 'crop_cycle_id', 'test_date', 'moisture_percent']) if (body[k] === undefined || body[k] === null || body[k] === '') errors.push(fe(k, 'required', `${k} 은(는) 필수입니다`))
      errors.push(...rateErrors(body))
      for (const k of ['official_grade_detail_id', 'buyer_grade_detail_id']) if (body[k] !== undefined && body[k] !== null) { const e = gradeOk(k, body[k]); if (e) errors.push(e) }
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      const h = fake.harvests.find((x) => x.harvest_log_id === body.harvest_log_id)
      if (!h) return fail(route, err(400, 'VALIDATION_FAILED', '수확 기록을 찾을 수 없습니다', [fe('harvest_log_id', 'invalid_reference', '수확 기록을 찾을 수 없습니다')]))
      if (isClosed(String(body.test_date))) return fail(route, closedErr())
      if (h.crop_cycle_id !== body.crop_cycle_id) return fail(route, err(422, 'UNPROCESSABLE', 'crop_cycle_id가 수확 기록의 작형과 다릅니다', [fe('crop_cycle_id', 'harvest_cycle_mismatch', '수확 기록의 작형과 같아야 합니다')]))
      const row = test({
        quality_test_id: `80000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, harvest_log_id: h.harvest_log_id, crop_cycle_id: h.crop_cycle_id, test_date: String(body.test_date),
        official_grade_detail_id: (body.official_grade_detail_id as string | undefined) ?? null, buyer_grade_detail_id: (body.buyer_grade_detail_id as string | undefined) ?? null,
        moisture_percent: Number(body.moisture_percent), defect_rate: rate(body.defect_rate), marketable_rate: rate(body.marketable_rate), whole_grain_rate: rate(body.whole_grain_rate),
        graded_by: ME, created_at: '2027-10-20T03:00:00+00:00', updated_at: '2027-10-20T03:00:00+00:00',
      })
      fake.tests.push(row)
      return json(route, 201, present(row))
    }
    if ((m = /^\/quality-tests\/([^/]+)$/.exec(path)) && req.method() === 'GET') {
      if (!has('QUALITY_VIEW')) return denied(route)
      const t = testOf(m[1])
      return t ? json(route, 200, present(t)) : fail(route, err(404, 'NOT_FOUND', 'resource not found'))
    }
    if ((m = /^\/quality-tests\/([^/]+)$/.exec(path)) && req.method() === 'PATCH') {
      if (!has('QUALITY_CREATE')) return denied(route)
      const t = testOf(m[1])
      if (!t) return fail(route, err(404, 'NOT_FOUND', 'resource not found'))
      if (isClosed(t.test_date)) return fail(route, closedErr())
      if (t.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 품질검사는 수정할 수 없습니다.'))
      const named = ['official_grade_detail_id', 'buyer_grade_detail_id'].filter((k) => k in body)
      if (named.length) return fail(route, err(422, 'UNPROCESSABLE', '등급은 이 API로 바꿀 수 없습니다. 등급 변경 요청(승인)으로 처리하세요.', named.map((n) => fe(n, 'grade_change_request_required', '등급 변경 요청으로만 바꿀 수 있습니다'))))
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      const errors = rateErrors(body)
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      if (typeof body.expected_updated_at === 'string' && body.expected_updated_at !== t.updated_at) return fail(route, err(409, 'CONCURRENT_UPDATE', '다른 사용자가 먼저 수정했습니다.'))
      const next: FTest = { ...t }
      let changed = 0
      for (const k of ['test_date', 'moisture_percent', 'defect_rate', 'marketable_rate', 'whole_grain_rate'] as const) {
        if (!(k in body)) continue
        const v = body[k] as never
        if (t[k] !== v) changed += 1
        ;(next as unknown as Record<string, unknown>)[k] = v
      }
      if (changed === 0) return fail(route, err(400, 'VALIDATION_FAILED', '현재 값과 같아 수정할 내용이 없습니다', [fe('moisture_percent', 'no_change', '현재 값과 같아 수정할 내용이 없습니다')]))
      if (typeof body.test_date === 'string' && body.test_date !== t.test_date && isClosed(body.test_date)) return fail(route, closedErr())
      Object.assign(t, next, { updated_at: '2027-10-20T03:00:00+00:00' })
      return json(route, 200, present(t))
    }
    if ((m = /^\/quality-tests\/([^/]+)\/cancel$/.exec(path)) && req.method() === 'POST') {
      if (!has('QUALITY_CREATE')) return denied(route)
      const t = testOf(m[1])
      if (!t) return fail(route, err(404, 'NOT_FOUND', 'resource not found'))
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', [fe('reason', 'required', '사유(reason)는 필수입니다')]))
      if (isClosed(t.test_date)) return fail(route, closedErr())
      if (t.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 품질검사입니다. 취소는 되돌릴 수 없습니다.'))
      if (hasPending(t.quality_test_id)) return fail(route, err(409, 'CONFLICT', '대기 중인 등급 변경 요청이 있어 취소할 수 없습니다. 먼저 승인 또는 반려하세요.'))
      t.cancelled_at = '2027-10-20T03:00:00+00:00'
      t.cancel_reason = reason
      return json(route, 200, present(t))
    }
    if ((m = /^\/quality-tests\/([^/]+)\/history$/.exec(path)) && req.method() === 'GET') {
      if (!has('QUALITY_VIEW')) return denied(route)
      const rows = fake.changes.filter((c) => c.quality_test_id === m![1]).sort((a, b) => a.changed_at.localeCompare(b.changed_at))
      return json(route, 200, { items: rows.map(histRow), total: rows.length, limit: 100, offset: 0 })
    }
    if ((m = /^\/quality-tests\/([^/]+)\/grade-changes$/.exec(path)) && req.method() === 'POST') {
      if (!has('QUALITY_CREATE')) return denied(route)
      const t = testOf(m[1])
      if (!t) return fail(route, err(404, 'NOT_FOUND', 'resource not found'))
      const errors: Array<ReturnType<typeof fe>> = []
      for (const k of Object.keys(body)) if (!['grade_type', 'new_grade_detail_id', 'reason'].includes(k)) errors.push(fe(k, 'extra_forbidden', `${k}: 허용되지 않는 필드입니다`))
      if (body.grade_type !== 'OFFICIAL' && body.grade_type !== 'BUYER') errors.push(fe('grade_type', 'invalid_value', 'grade_type 은(는) OFFICIAL 또는 BUYER 여야 합니다'))
      if (!body.new_grade_detail_id) errors.push(fe('new_grade_detail_id', 'required', '새 등급은 필수입니다'))
      if (typeof body.reason !== 'string' || !body.reason.trim()) errors.push(fe('reason', 'required', '사유(reason)는 필수입니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      const type = body.grade_type as 'OFFICIAL' | 'BUYER'
      const field = type === 'OFFICIAL' ? 'official_grade_detail_id' : 'buyer_grade_detail_id'
      const wrong = gradeOk('new_grade_detail_id', body.new_grade_detail_id, type)
      const d = BY_ID.get(String(body.new_grade_detail_id))
      if (!wrong && d && d.parent_detail_id && BY_ID.get(d.parent_detail_id)!.detail_code !== type) return fail(route, err(400, 'VALIDATION_FAILED', `${type} 체계에 속한 등급 코드여야 합니다`, [fe('new_grade_detail_id', 'wrong_grade_system', `${type} 체계에 속한 등급 코드여야 합니다`)]))
      if (wrong) return fail(route, err(400, 'VALIDATION_FAILED', wrong.message, [wrong]))
      if (isClosed(t.test_date)) return fail(route, closedErr())
      if (t.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 품질검사에는 등급 변경을 요청할 수 없습니다.'))
      if (hasPending(t.quality_test_id, type)) return fail(route, err(409, 'CONFLICT', '같은 검사·같은 등급 구분에 대기 중인 변경 요청이 이미 있습니다.'))
      if (t[field] === body.new_grade_detail_id) return fail(route, err(422, 'UNPROCESSABLE', '현재 등급과 같은 등급으로는 변경을 요청할 수 없습니다.', [fe('new_grade_detail_id', 'same_grade', '현재 등급과 달라야 합니다')]))
      const row = change({
        history_id: `90000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, quality_test_id: t.quality_test_id, grade_type: type, previous_grade_detail_id: t[field],
        new_grade_detail_id: String(body.new_grade_detail_id), reason: String(body.reason).trim(), changed_by: ME, changed_at: '2027-10-20T03:00:00+00:00',
      })
      fake.changes.push(row)
      return json(route, 201, histRow(row))
    }
    return route.continue()
  })
  return fake
}
