// Network-boundary fake of the work-plan API for the MOCK-mode E2E of WO-222 (SCR-PLAN-01/02, SCR-HOME-M-01).
// It follows API spec Core v1.26 section 4 and the real backend behaviour recorded in RESULT-WO-202/203/209/216:
// list filters (crop_cycle_id, assignee_id, planned_date, from, to, status; cancelled hidden unless status=CANCELLED),
// FIELD_WORKER = own plans only without expected_cost_amount, reassign/cancel 409 for executed plans, 422 UNPROCESSABLE for a
// non-candidate assignee, KPI (denominator = plans without cancelled, delay = late completion + DELAYED + overdue PLANNED),
// GET /work-plans/overdue. GET /auth/me and /nav-menu-items come from the WO-010 fake (DDL 18 role seeds).
// MOCK: nothing here is the real backend; the real-backend run is a separate spec (see RESULT-WO-222).
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

/** The fixed "now" of every spec (Asia/Seoul): plans are dated relative to it. */
export const NOW_ISO = '2027-05-10T10:00:00+09:00'
export const TODAY = '2027-05-10'

export const ME = '00000000-0000-4000-8000-0000000000f1' // app_user_id of the logged-in user in the WO-010 fake
export const W1 = '00000000-0000-4000-8000-0000000000a1'
export const W2 = '00000000-0000-4000-8000-0000000000a2'
export const C1 = '2027-A01-RICE-KOS-TG-0001'
export const C2 = '2027-A02-GARL-SEO-TG-0001'
export const C3 = '2026-A01-RICE-KOS-TG-0001'
export const F1 = '10000000-0000-4000-8000-000000000001'
export const F2 = '10000000-0000-4000-8000-000000000002'
export const WC1 = '40000000-0000-4000-8000-000000000001'
export const WC2 = '40000000-0000-4000-8000-000000000002'
export const WC3 = '40000000-0000-4000-8000-000000000003'

export interface FPlan {
  work_plan_id: string
  crop_cycle_id: string
  work_code_id: string
  work_code: string
  work_name: string
  planned_date: string
  target_quantity: number
  target_unit: string | null
  expected_cost_amount: number | null
  assignee_id: string | null
  status: 'PLANNED' | 'DELAYED' | 'COMPLETED' | 'CANCELLED'
  last_notified_at: string | null
  /** An uncancelled work_log exists (an executed plan: reassign and cancel answer 409). */
  hasLog?: boolean
  /** The date of the last work log of a COMPLETED plan (late completion = after planned_date). */
  completedOn?: string
}
export interface FHistory {
  history_id: string
  work_plan_id: string
  changed_field: string
  before_value: string | null
  after_value: string | null
  reason: string | null
  changed_by: string
  changed_at: string
}
export interface FCycle {
  crop_cycle_id: string
  field_id: string
  status: string
  crop_code: string
  season_year: number
  closed?: boolean
}

const pid = (n: number) => `50000000-0000-4000-8000-${String(n).padStart(12, '0')}`
export const P1 = pid(1) // C1 파종 today PLANNED W1
export const P2 = pid(2) // C1 시비 7 days ago DELAYED W2
export const P3 = pid(3) // C1 방제 in 10 days PLANNED W1
export const P4 = pid(4) // C1 정리 COMPLETED on time W1
export const P5 = pid(5) // C1 CANCELLED
export const P6 = pid(6) // C2 파종 today PLANNED W2
export const P7 = pid(7) // C1 executed (has a work log) PLANNED W1

export function seedPlans(meOwns: boolean): FPlan[] {
  const own = (id: string) => (meOwns ? ME : id)
  const base = { target_unit: 'kg', last_notified_at: null }
  return [
    { ...base, work_plan_id: P1, crop_cycle_id: C1, work_code_id: WC1, work_code: 'W-SEED', work_name: '파종', planned_date: '2027-05-10', target_quantity: 100, expected_cost_amount: 50000, assignee_id: own(W1), status: 'PLANNED' },
    { ...base, work_plan_id: P2, crop_cycle_id: C1, work_code_id: WC2, work_code: 'W-FERT', work_name: '시비', planned_date: '2027-05-03', target_quantity: 200, expected_cost_amount: 80000, assignee_id: own(W2), status: 'DELAYED' },
    { ...base, work_plan_id: P3, crop_cycle_id: C1, work_code_id: WC3, work_code: 'W-PEST', work_name: '방제', planned_date: '2027-05-20', target_quantity: 30, expected_cost_amount: 12000, assignee_id: W1, status: 'PLANNED' },
    { ...base, work_plan_id: P4, crop_cycle_id: C1, work_code_id: WC2, work_code: 'W-FERT', work_name: '밑거름', planned_date: '2027-04-30', target_quantity: 150, expected_cost_amount: 60000, assignee_id: own(W1), status: 'COMPLETED', completedOn: '2027-04-30' },
    { ...base, work_plan_id: P5, crop_cycle_id: C1, work_code_id: WC3, work_code: 'W-PEST', work_name: '병해충 예찰', planned_date: '2027-05-12', target_quantity: 10, expected_cost_amount: null, assignee_id: W2, status: 'CANCELLED' },
    { ...base, work_plan_id: P6, crop_cycle_id: C2, work_code_id: WC1, work_code: 'W-SEED', work_name: '마늘 파종', planned_date: '2027-05-10', target_quantity: 50, expected_cost_amount: 20000, assignee_id: W2, status: 'PLANNED' },
    { ...base, work_plan_id: P7, crop_cycle_id: C1, work_code_id: WC1, work_code: 'W-SEED', work_name: '보식', planned_date: '2027-05-11', target_quantity: 20, expected_cost_amount: 5000, assignee_id: W1, status: 'PLANNED', hasLog: true },
  ]
}

export const WORK_CODES = [
  { work_code_id: WC1, work_code: 'W-SEED', work_name: '파종', is_active: true },
  { work_code_id: WC2, work_code: 'W-FERT', work_name: '시비', is_active: true },
  { work_code_id: WC3, work_code: 'W-PEST', work_name: '방제', is_active: true },
]

export interface FakePlanOptions {
  role: RoleCode
  /** FIELD_WORKER specs: the plans assigned to W1/W2 belong to the logged-in user instead. */
  meOwnsPlans?: boolean
  /** Replaces the permission list of /auth/me for the membership (e.g. a manager without WORK_PLAN_REASSIGN). */
  permissions?: string[]
  memberships?: FakeMembership[]
  /** false = the work-plan API answers 500 (network-ish failure for the offline-cache spec uses page.route abort instead). */
  cyclesApi?: boolean
}

export interface FakePlan {
  plans: FPlan[]
  history: FHistory[]
  cycles: FCycle[]
  /** `METHOD /path` of every plan-related request. */
  calls: string[]
  /** Parsed JSON body of POST/PATCH by `METHOD /path` (last wins). */
  bodies: Record<string, unknown>
  /** Every request URL (path + query), to prove what was (not) requested. */
  urls: string[]
  failNext: { status: number; body: unknown } | null
  /** `abort` = the plan API fails like a dead network until set back to false. */
  offline: boolean
}

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]

export async function installFakePlan(page: Page, opts: FakePlanOptions): Promise<FakePlan> {
  await page.clock.setFixedTime(new Date(NOW_ISO))
  await installFakeBackend(page, { role: opts.role, memberships: opts.memberships })
  const perms = new Set(opts.permissions ?? SEED_PERMISSIONS[opts.role] ?? [])
  if (opts.permissions) {
    // Re-register /auth/me with the narrowed permission list (later routes win in Playwright).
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
  const fake: FakePlan = {
    plans: seedPlans(!!opts.meOwnsPlans),
    history: [
      { history_id: 'h1', work_plan_id: P1, changed_field: 'planned_date', before_value: '2027-05-08', after_value: '2027-05-10', reason: '우천 연기', changed_by: 'owner01', changed_at: '2027-05-05T01:00:00+00:00' },
    ],
    cycles: [
      { crop_cycle_id: C1, field_id: F1, status: 'IN_PROGRESS', crop_code: 'RICE', season_year: 2027 },
      { crop_cycle_id: C2, field_id: F2, status: 'PLANNED', crop_code: 'GARL', season_year: 2027 },
      { crop_cycle_id: C3, field_id: F1, status: 'CLOSED', crop_code: 'RICE', season_year: 2026, closed: true },
    ],
    calls: [],
    bodies: {},
    urls: [],
    failNext: null,
    offline: false,
  }
  const assignments: Record<string, Array<{ app_user_id: string; user_id: string; username: string; cycles: string[] }>> = {
    [F1]: [
      { app_user_id: W1, user_id: 'worker01', username: '이작업', cycles: [C1] },
      { app_user_id: W2, user_id: 'worker02', username: '박작업', cycles: [C1] },
    ],
    [F2]: [{ app_user_id: W2, user_id: 'worker02', username: '박작업', cycles: [C2] }],
  }
  const candidates = (cycleId: string) => Object.values(assignments).flat().filter((a) => a.cycles.includes(cycleId)).map((a) => a.app_user_id)
  let seq = 100
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))
  const blank = (v: unknown) => typeof v !== 'string' || v.trim() === ''
  const visible = (p: FPlan) => !fw || p.assignee_id === ME
  const out = (p: FPlan) => {
    const { hasLog: _h, completedOn: _c, ...rest } = p
    void _h
    void _c
    if (fw) {
      const { expected_cost_amount: _e, ...noCost } = rest
      void _e
      return noCost
    }
    return rest
  }
  const log = (p: FPlan, field: string, before: string | null, after: string | null, reason: string | null) =>
    fake.history.push({ history_id: `h${++seq}`, work_plan_id: p.work_plan_id, changed_field: field, before_value: before, after_value: after, reason, changed_by: 'farmer01', changed_at: '2027-05-10T01:00:00+00:00' })
  const cycleOf = (id: string) => fake.cycles.find((c) => c.crop_cycle_id === id)
  const rate = (n: number, d: number) => (d === 0 ? null : Math.round((n / d) * 1000) / 10)

  await page.route(/\/api\/v1\/(crop-cycles|work-codes|work-plans|fields\/[^/]+\/assignments)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    if (fake.offline) return route.abort('internetdisconnected')
    const write = req.method() !== 'GET'
    const body = (write ? (req.postDataJSON() ?? {}) : {}) as Record<string, unknown>
    if (write) fake.bodies[key] = body
    if (write && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    let m: RegExpExecArray | null

    if (path === '/crop-cycles') {
      if (opts.cyclesApi === false) return fail(route, err(404, 'NOT_FOUND', 'resource not found'))
      if (!has('CROP_CYCLE_VIEW')) return denied(route)
      return json(route, 200, { items: fake.cycles.map(({ closed: _x, ...c }) => c) })
    }
    if (path === '/work-codes') {
      if (!has('CODE_MASTER_VIEW')) return denied(route)
      return json(route, 200, { items: WORK_CODES })
    }
    if ((m = /^\/fields\/([^/]+)\/assignments$/.exec(path))) {
      if (!has('FIELD_ASSIGN')) return denied(route)
      const rows = (assignments[m[1]] ?? []).flatMap((a) =>
        a.cycles.map((c) => ({ field_assignment_id: `fa-${a.app_user_id}-${c}`, field_id: m![1], crop_cycle_id: c, app_user_id: a.app_user_id, user_id: a.user_id, username: a.username, assigned_at: '2027-01-01T00:00:00+00:00', ended_at: null, end_reason: null, is_current: true })),
      )
      return json(route, 200, { items: rows })
    }

    if (path === '/work-plans/kpi') {
      if (!has('WORK_PLAN_VIEW')) return denied(route)
      const c = url.searchParams.get('crop_cycle_id')
      if (!c) return fail(route, err(400, 'VALIDATION_FAILED', 'crop_cycle_id is required', fe('crop_cycle_id', 'required', '작형(crop_cycle_id)을 지정하세요')))
      const all = fake.plans.filter((p) => p.crop_cycle_id === c && visible(p))
      const live = all.filter((p) => p.status !== 'CANCELLED')
      const completed = live.filter((p) => p.status === 'COMPLETED')
      const late = completed.filter((p) => (p.completedOn ?? p.planned_date) > p.planned_date)
      const open = live.filter((p) => p.status === 'DELAYED' || (p.status === 'PLANNED' && p.planned_date < TODAY))
      const delayed = late.length + open.length
      return json(route, 200, {
        crop_cycle_id: c,
        scope: fw ? 'OWN_PLANS' : 'ALL_PLANS',
        total_plans: live.length,
        completed_count: completed.length,
        delayed_count: delayed,
        on_time_count: completed.length - late.length,
        cancelled_excluded: all.length - live.length,
        completion_rate_pct: rate(completed.length, live.length),
        delay_rate_pct: rate(delayed, live.length),
        on_time_rate_pct: rate(completed.length - late.length, live.length),
      })
    }
    if (path === '/work-plans/overdue') {
      if (!has('WORK_PLAN_VIEW')) return denied(route)
      const rows = fake.plans
        .filter((p) => visible(p) && (p.status === 'PLANNED' || p.status === 'DELAYED') && p.planned_date < TODAY && !p.hasLog)
        .map((p) => ({ work_plan_id: p.work_plan_id, crop_cycle_id: p.crop_cycle_id, work_code: p.work_code, work_name: p.work_name, planned_date: p.planned_date, assignee_id: p.assignee_id, status: p.status, overdue_days: Math.round((Date.parse(TODAY) - Date.parse(p.planned_date)) / 86400000), field_id: cycleOf(p.crop_cycle_id)?.field_id }))
      return json(route, 200, { items: rows })
    }

    if (path === '/work-plans' && req.method() === 'GET') {
      if (!has('WORK_PLAN_VIEW')) return denied(route)
      const q = url.searchParams
      const cyc = q.get('crop_cycle_id')
      const assignee = q.get('assignee_id')
      if (fw && assignee && assignee !== ME) return denied(route)
      const st = q.get('status')
      const rows = fake.plans.filter(
        (p) =>
          visible(p) &&
          (!cyc || p.crop_cycle_id === cyc) &&
          (!assignee || p.assignee_id === assignee) &&
          (!q.get('planned_date') || p.planned_date === q.get('planned_date')) &&
          (!q.get('from') || p.planned_date >= q.get('from')!) &&
          (!q.get('to') || p.planned_date <= q.get('to')!) &&
          (st ? p.status === st : p.status !== 'CANCELLED'),
      )
      return json(route, 200, { items: rows.sort((a, b) => a.planned_date.localeCompare(b.planned_date)).map(out) })
    }
    if (path === '/work-plans' && req.method() === 'POST') {
      if (!has('WORK_PLAN_CREATE')) return denied(route)
      const errors: Array<{ field: string; code: string; message: string }> = []
      if (blank(body.crop_cycle_id)) errors.push(...fe('crop_cycle_id', 'required', '작형은 필수입니다'))
      if (blank(body.work_code_id)) errors.push(...fe('work_code_id', 'required', '작업코드는 필수입니다'))
      if (blank(body.planned_date)) errors.push(...fe('planned_date', 'required', '예정일은 필수입니다'))
      if (typeof body.target_quantity !== 'number' || body.target_quantity <= 0) errors.push(...fe('target_quantity', 'gt', '목표작업량은 0보다 커야 합니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      const cyc = cycleOf(String(body.crop_cycle_id))
      if (!cyc) return denied(route)
      if (cyc.closed) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 작형입니다. 재오픈 요청 후 다시 시도해 주세요.'))
      if (body.assignee_id && !candidates(cyc.crop_cycle_id).includes(String(body.assignee_id))) {
        return fail(route, err(422, 'UNPROCESSABLE', '담당자는 이 작형에 배정된 작업자 또는 농장 관리자여야 합니다', fe('assignee_id', 'not_a_candidate', '담당자 후보가 아닙니다')))
      }
      const wc = WORK_CODES.find((w) => w.work_code_id === body.work_code_id)
      const row: FPlan = {
        work_plan_id: pid(++seq),
        crop_cycle_id: cyc.crop_cycle_id,
        work_code_id: String(body.work_code_id),
        work_code: wc?.work_code ?? '',
        work_name: wc?.work_name ?? '',
        planned_date: String(body.planned_date),
        target_quantity: body.target_quantity as number,
        target_unit: (body.target_unit as string | undefined) ?? null,
        expected_cost_amount: (body.expected_cost_amount as number | undefined) ?? null,
        assignee_id: (body.assignee_id as string | undefined) ?? null,
        status: 'PLANNED',
        last_notified_at: null,
      }
      fake.plans.push(row)
      return json(route, 201, out(row))
    }

    if ((m = /^\/work-plans\/([^/]+)\/(history|cancel|reassign)$/.exec(path)) || (m = /^\/work-plans\/([^/]+)$/.exec(path))) {
      const p = fake.plans.find((x) => x.work_plan_id === m![1])
      if (!p || !visible(p)) return denied(route)
      const action = m[2] ?? 'patch'
      if (action === 'history') {
        if (!has('WORK_PLAN_VIEW')) return denied(route)
        const rows = fake.history.filter((h) => h.work_plan_id === p.work_plan_id && !(fw && h.changed_field === 'expected_cost_amount'))
        return json(route, 200, { work_plan_id: p.work_plan_id, items: rows })
      }
      if (cycleOf(p.crop_cycle_id)?.closed) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 작형입니다. 재오픈 요청 후 다시 시도해 주세요.'))
      if (action === 'cancel') {
        if (!has('WORK_PLAN_UPDATE')) return denied(route)
        if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
        if (p.status === 'COMPLETED' || p.status === 'CANCELLED') return fail(route, err(409, 'INVALID_STATE_TRANSITION', '완료되었거나 이미 취소된 계획은 취소할 수 없습니다'))
        log(p, 'status', p.status, 'CANCELLED', String(body.reason))
        p.status = 'CANCELLED'
        return json(route, 200, out(p))
      }
      if (action === 'reassign') {
        if (!has('WORK_PLAN_REASSIGN')) return denied(route)
        const errors: Array<{ field: string; code: string; message: string }> = []
        if (blank(body.new_assignee_id)) errors.push(...fe('new_assignee_id', 'required', '새 담당자는 필수입니다'))
        if (blank(body.reason)) errors.push(...fe('reason', 'required', '사유(reason)는 필수입니다'))
        if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
        if (p.status === 'COMPLETED' || p.status === 'CANCELLED' || p.hasLog) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 실행된 계획은 담당자를 바꿀 수 없습니다. 이미 등록된 작업일지의 작성자는 바뀌지 않습니다.'))
        if (!candidates(p.crop_cycle_id).includes(String(body.new_assignee_id))) {
          return fail(route, err(422, 'UNPROCESSABLE', '담당자는 이 작형에 배정된 작업자 또는 농장 관리자여야 합니다', fe('new_assignee_id', 'not_a_candidate', '담당자 후보가 아닙니다')))
        }
        log(p, 'assignee_id', p.assignee_id, String(body.new_assignee_id), String(body.reason))
        p.assignee_id = String(body.new_assignee_id)
        return json(route, 200, out(p))
      }
      // PATCH
      if (req.method() !== 'PATCH') return fail(route, err(404, 'NOT_FOUND', 'fake: no such endpoint ' + key))
      if (!has('WORK_PLAN_UPDATE')) return denied(route)
      if ('assignee_id' in body) return fail(route, err(400, 'VALIDATION_FAILED', '담당자는 재할당으로만 바꿉니다', fe('assignee_id', 'extra_forbidden', '수정할 수 없습니다')))
      if (p.status === 'COMPLETED' || p.status === 'CANCELLED') return fail(route, err(409, 'INVALID_STATE_TRANSITION', '완료된 계획은 수정 불가'))
      if ('planned_date' in body) {
        log(p, 'planned_date', p.planned_date, String(body.planned_date), (body.reason as string | undefined) ?? null)
        p.planned_date = String(body.planned_date)
        if (p.status === 'DELAYED' && p.planned_date >= TODAY) p.status = 'PLANNED'
      }
      if ('target_quantity' in body) {
        log(p, 'target_quantity', String(p.target_quantity), String(body.target_quantity), (body.reason as string | undefined) ?? null)
        p.target_quantity = body.target_quantity as number
      }
      return json(route, 200, out(p))
    }
    return fail(route, err(404, 'NOT_FOUND', 'fake: no such endpoint ' + key))
  })
  return fake
}
