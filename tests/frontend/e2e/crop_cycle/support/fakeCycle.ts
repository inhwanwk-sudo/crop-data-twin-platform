// Network-boundary fake of the crop-cycle API (and the master/field reads the screens use) for the MOCK-mode E2E of
// WO-221 (SCR-CYCLE-01/02). It follows API spec Core v1.26 section 3 and the behaviour of the REAL backend recorded in
// RESULT-WO-201 / QA-WO-216: the server composes crop_cycle_id (`year-fieldcode-crop-variety-cultivation-seq4`, the
// sequence is global per id prefix), 409 for a period+area overlap, 422 for an area above the field/plot, transitions
// PLANNED->IN_PROGRESS/CANCELLED/FAILED, IN_PROGRESS->HARVESTED/CANCELLED/FAILED, HARVESTED->SETTLED, SETTLED->CLOSED,
// PATCH of the targets only in PLANNED, FIELD_WORKER sees assigned cycles only and never target_revenue_amount.
// MOCK: not the real server. The real-backend smoke is tests/frontend/e2e/crop_cycle/real/cycle_real.real.ts.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'
import { F_A01, F_A02, F_A03, P_A, P_B, seedFields, type FFieldRow, type FPlot } from '../../field/support/fakeField'

export type { RoleCode }
export { F_A01, F_A02, F_A03, P_A, P_B }

export const CROP_RICE = '40000000-0000-4000-8000-000000000001'
export const CROP_ONION = '40000000-0000-4000-8000-000000000002'
export const V_SINDONGJIN = '50000000-0000-4000-8000-000000000001'
export const V_HIPUM = '50000000-0000-4000-8000-000000000002'
export const V_OLD = '50000000-0000-4000-8000-000000000003'
export const V_ONION = '50000000-0000-4000-8000-000000000004'
const NOW = '2026-11-20T00:00:00+00:00'

export type Status = 'PLANNED' | 'IN_PROGRESS' | 'HARVESTED' | 'SETTLED' | 'CLOSED' | 'CANCELLED' | 'FAILED'
export interface FCycleRow {
  crop_cycle_id: string
  farm_business_id: string
  field_id: string
  field_plot_id: string | null
  plot_code: string | null
  season_year: number
  crop_id: string
  variety_id: string
  cultivation_type: string
  cycle_seq: number
  cultivation_area_m2: number | null
  status: Status
  planned_start_date: string | null
  actual_start_date: string | null
  end_date: string | null
  target_harvest_qty: number | null
  target_revenue_amount: number | null
  crop_code: string
  variety_code: string
  variety_review_status: string
  cultivation_type_review_status: string
  created_at: string
}
export interface FHistory {
  history_id: string
  crop_cycle_id: string
  previous_status: string | null
  new_status: string
  reason: string | null
  changed_by: string
  changed_at: string
}

const CROPS = [
  { crop_id: CROP_RICE, crop_code: 'RICE', name: '벼' },
  { crop_id: CROP_ONION, crop_code: 'ONION', name: '양파' },
]
const VARIETIES = [
  { variety_id: V_SINDONGJIN, crop_id: CROP_RICE, variety_code: 'SINDONGJIN', variety_name: '신동진', review_status: 'APPROVED' },
  { variety_id: V_HIPUM, crop_id: CROP_RICE, variety_code: 'HIPUM', variety_name: '히토메보레', review_status: 'DRAFT' },
  { variety_id: V_OLD, crop_id: CROP_RICE, variety_code: 'OLDVAR', variety_name: '퇴출품종', review_status: 'DEPRECATED' },
  { variety_id: V_ONION, crop_id: CROP_ONION, variety_code: 'CHANGNYEONG', variety_name: '창녕대서', review_status: 'APPROVED' },
]
const CULTIVATION = [
  { detail_code: 'TRANSPLANT_GENERAL', detail_name: '일반이앙', review_status: 'DRAFT' },
  { detail_code: 'TRANSPLANT_ECO', detail_name: '친환경이앙', review_status: 'DRAFT' },
  { detail_code: 'DIRECT_DRY', detail_name: '건답직파', review_status: 'APPROVED' },
]

export const C_RICE_RUN = '2026-A01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0001'
export const C_ONION_HARV = '2026-A02-ONION-CHANGNYEONG-DIRECT_DRY-0001'
export const C_FAILED = '2025-A01-RICE-HIPUM-TRANSPLANT_ECO-0001'
export const C_CANCELLED = '2025-A02-ONION-CHANGNYEONG-DIRECT_DRY-0001'

function base(p: Partial<FCycleRow> & { crop_cycle_id: string; field_id: string; season_year: number; status: Status }): FCycleRow {
  return {
    farm_business_id: 'farm-1',
    field_plot_id: null,
    plot_code: null,
    crop_id: CROP_RICE,
    variety_id: V_SINDONGJIN,
    cultivation_type: 'TRANSPLANT_GENERAL',
    cycle_seq: 1,
    cultivation_area_m2: null,
    planned_start_date: null,
    actual_start_date: null,
    end_date: null,
    target_harvest_qty: null,
    target_revenue_amount: null,
    crop_code: 'RICE',
    variety_code: 'SINDONGJIN',
    variety_review_status: 'APPROVED',
    cultivation_type_review_status: 'DRAFT',
    created_at: NOW,
    ...p,
  }
}

export function seedCycles(): FCycleRow[] {
  return [
    base({ crop_cycle_id: C_RICE_RUN, field_id: F_A01, season_year: 2026, status: 'IN_PROGRESS', planned_start_date: '2026-04-01', end_date: '2026-11-30', target_harvest_qty: 6000, target_revenue_amount: 12000000 }),
    base({ crop_cycle_id: C_ONION_HARV, field_id: F_A02, season_year: 2026, status: 'HARVESTED', crop_id: CROP_ONION, variety_id: V_ONION, crop_code: 'ONION', variety_code: 'CHANGNYEONG', cultivation_type: 'DIRECT_DRY', cultivation_type_review_status: 'APPROVED', target_harvest_qty: 3000, target_revenue_amount: 5000000 }),
    base({ crop_cycle_id: C_FAILED, field_id: F_A01, season_year: 2025, status: 'FAILED', variety_id: V_HIPUM, variety_code: 'HIPUM', variety_review_status: 'DRAFT', cultivation_type: 'TRANSPLANT_ECO' }),
    base({ crop_cycle_id: C_CANCELLED, field_id: F_A02, season_year: 2025, status: 'CANCELLED', crop_id: CROP_ONION, variety_id: V_ONION, crop_code: 'ONION', variety_code: 'CHANGNYEONG', cultivation_type: 'DIRECT_DRY', cultivation_type_review_status: 'APPROVED' }),
  ]
}
export function seedHistory(): FHistory[] {
  return [
    { history_id: 'h-1', crop_cycle_id: C_RICE_RUN, previous_status: 'PLANNED', new_status: 'IN_PROGRESS', reason: '모내기 시작', changed_by: 'u-1', changed_at: '2026-04-01T09:00:00+00:00' },
    { history_id: 'h-2', crop_cycle_id: C_FAILED, previous_status: 'PLANNED', new_status: 'IN_PROGRESS', reason: '이앙 시작', changed_by: 'u-1', changed_at: '2025-05-01T09:00:00+00:00' },
    { history_id: 'h-3', crop_cycle_id: C_FAILED, previous_status: 'IN_PROGRESS', new_status: 'FAILED', reason: '냉해로 전량 폐작', changed_by: 'u-1', changed_at: '2025-07-01T09:00:00+00:00' },
    { history_id: 'h-4', crop_cycle_id: C_CANCELLED, previous_status: 'PLANNED', new_status: 'CANCELLED', reason: '종자 확보 실패로 중단', changed_by: 'u-1', changed_at: '2025-03-01T09:00:00+00:00' },
  ]
}

export interface FakeCycleOptions {
  role: RoleCode
  /** FIELD_WORKER: crop_cycle_ids the user is assigned to (ASSIGNED_FIELDS). */
  assignedCycleIds?: string[]
  /** Cycles whose season is closed: every write answers 409 CLOSED_PERIOD. */
  closedCycleIds?: string[]
  memberships?: FakeMembership[]
  /** Replace the seed cycles (e.g. [] for the empty state). */
  cycles?: FCycleRow[]
  /** Give a cultivation-type code with a hyphen (the server refuses it with 400 hyphen_not_allowed). */
  hyphenCultivationType?: boolean
}

export interface FakeCycle {
  cycles: FCycleRow[]
  history: FHistory[]
  fields: FFieldRow[]
  plots: FPlot[]
  /** `METHOD /path` of every request of this fake. */
  calls: string[]
  /** Parsed JSON bodies of POST/PATCH calls by `METHOD /path` (last wins). */
  bodies: Record<string, unknown>
  /** Every request URL (to prove that nothing price-like is requested by a role that must not see it). */
  urls: string[]
  /** Next write fails with this answer (one shot). */
  failNext: { status: number; body: unknown } | null
}

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]
const blank = (v: unknown) => typeof v !== 'string' || v.trim() === ''
const REOPEN = '마감 해제는 재오픈 요청을 통해서만 가능합니다.'

const NEXT: Record<Status, Status[]> = {
  PLANNED: ['IN_PROGRESS', 'CANCELLED', 'FAILED'],
  IN_PROGRESS: ['HARVESTED', 'CANCELLED', 'FAILED'],
  HARVESTED: ['SETTLED'],
  SETTLED: ['CLOSED'],
  CLOSED: [],
  CANCELLED: [],
  FAILED: [],
}

export async function installFakeCycle(page: Page, opts: FakeCycleOptions): Promise<FakeCycle> {
  await installFakeBackend(page, { role: opts.role, memberships: opts.memberships })
  const perms = new Set(SEED_PERMISSIONS[opts.role] ?? [])
  const has = (code: string) => perms.has(code)
  const worker = opts.role === 'FIELD_WORKER'
  const fake: FakeCycle = {
    cycles: opts.cycles ?? seedCycles(),
    history: opts.cycles ? [] : seedHistory(),
    fields: seedFields(),
    plots: [
      { plot_id: P_A, field_id: F_A01, plot_code: 'A', plot_name: '동쪽', area_m2: 6000, cancelled_at: null, cancel_reason: null },
      { plot_id: P_B, field_id: F_A01, plot_code: 'B', plot_name: null, area_m2: 6345, cancelled_at: null, cancel_reason: null },
    ],
    calls: [],
    bodies: {},
    urls: [],
    failNext: null,
  }
  const closed = new Set(opts.closedCycleIds ?? [])
  let hseq = 100
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
  const assigned = (c: FCycleRow) => !worker || (opts.assignedCycleIds ?? []).includes(c.crop_cycle_id)
  const out = (c: FCycleRow) => {
    if (!worker) return c
    const { target_revenue_amount: _t, ...rest } = c
    void _t
    return rest
  }
  const fieldOf = (id: string) => fake.fields.find((f) => f.field_id === id)
  const visibleField = (id: string) => !worker || fake.cycles.some((c) => c.field_id === id && assigned(c))
  const cts = () => CULTIVATION.map((c) => (opts.hyphenCultivationType && c.detail_code === 'DIRECT_DRY' ? { ...c, detail_code: 'DIRECT-DRY' } : c))

  function overlap(body: Record<string, unknown>, cap: number | null, plotId: string | null, fieldId: string) {
    const start = typeof body.planned_start_date === 'string' ? body.planned_start_date : null
    const end = typeof body.end_date === 'string' ? body.end_date : null
    if (!start || !end) return null
    const mine = typeof body.cultivation_area_m2 === 'number' ? body.cultivation_area_m2 : cap
    let total = mine ?? 0
    let hit = false
    for (const c of fake.cycles) {
      if (c.field_id !== fieldId || c.status === 'CANCELLED' || c.status === 'FAILED') continue
      if (plotId && c.field_plot_id !== plotId) continue
      const s = c.actual_start_date ?? c.planned_start_date
      const e = c.end_date
      if (!s || !e) continue
      if (start < e && s < end) {
        hit = true
        total += c.cultivation_area_m2 ?? cap ?? 0
      }
    }
    if (!hit) return null
    if (cap === null) return err(409, 'CONFLICT', '같은 필지(구획)의 다른 작형과 재배 기간이 겹치고 면적을 확인할 수 없어 등록할 수 없습니다.', [...fe('planned_start_date', 'period_overlap', '다른 작형과 기간이 겹칩니다')])
    if (total > cap) {
      return err(409, 'CONFLICT', `같은 필지(구획)의 다른 작형과 재배 기간이 겹치고 면적 합(${total}㎡)이 가능 면적(${cap}㎡)을 넘습니다.`, [
        ...fe('planned_start_date', 'period_overlap', '다른 작형과 기간이 겹칩니다'),
        ...fe('cultivation_area_m2', 'area_exceeds_capacity', '겹치는 작형의 면적 합이 필지·구획 면적을 넘습니다'),
      ])
    }
    return null
  }

  await page.route(/\/api\/v1\/(crop-cycles|crops|code-categories|code-details|fields)(\/|\?|$)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    const write = req.method() !== 'GET'
    const body = (write ? (req.postDataJSON() ?? {}) : {}) as Record<string, unknown>
    if (write) fake.bodies[key] = body
    if (write && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    let m: RegExpExecArray | null

    // ---- master reads (CODE_MASTER_VIEW)
    if (path === '/code-categories') {
      if (!has('CODE_MASTER_VIEW')) return denied(route)
      return json(route, 200, { items: [{ category_id: 'cat-ct', category_group: 'CULTIVATION_TYPE', category_code: 'CULTIVATION_TYPE', category_name: '재배방식', description: null, is_active: true }] })
    }
    if (path === '/code-details') {
      if (!has('CODE_MASTER_VIEW')) return denied(route)
      return json(route, 200, { items: cts().map((c, i) => ({ category_id: 'cat-ct', detail_id: `d-${i}`, parent_detail_id: null, ...c, confidence_level: null, is_active: true })) })
    }
    if (path === '/crops') {
      if (!has('CODE_MASTER_VIEW')) return denied(route)
      return json(route, 200, { items: CROPS.map((c) => ({ ...c, category_detail_id: null, cancelled_at: null, cancel_reason: null })) })
    }
    if ((m = /^\/crops\/([^/]+)\/varieties$/.exec(path))) {
      if (!has('CODE_MASTER_VIEW')) return denied(route)
      return json(route, 200, { items: VARIETIES.filter((v) => v.crop_id === m![1]).map((v) => ({ ...v, confidence_level: null })) })
    }

    // ---- field reads (FIELD_VIEW)
    if (path === '/fields') {
      if (!has('FIELD_VIEW')) return denied(route)
      return json(route, 200, { items: fake.fields.filter((f) => !f.cancelled_at && visibleField(f.field_id)) })
    }
    if ((m = /^\/fields\/([^/]+)\/plots$/.exec(path))) {
      if (!has('FIELD_VIEW')) return denied(route)
      return json(route, 200, { items: fake.plots.filter((p) => p.field_id === m![1] && !p.cancelled_at) })
    }
    if (/^\/fields\/[^/]+\/assignments$/.test(path)) {
      if (!has('FIELD_ASSIGN')) return denied(route)
      return json(route, 200, { items: [] })
    }

    // ---- crop cycles
    if (path === '/crop-cycles' && req.method() === 'GET') {
      if (!has('CROP_CYCLE_VIEW')) return denied(route)
      const st = url.searchParams.get('status')
      if (st && !Object.keys(NEXT).includes(st)) return fail(route, err(400, 'INVALID_QUERY', 'status must be one of PLANNED, ...', fe('status', 'invalid_value', '허용되지 않은 상태 값입니다')))
      const fid = url.searchParams.get('field_id')
      const crop = url.searchParams.get('crop_id')
      const rows = fake.cycles.filter((c) => (!fid || c.field_id === fid) && (!st || c.status === st) && (!crop || c.crop_id === crop) && assigned(c)).sort((a, b) => a.crop_cycle_id.localeCompare(b.crop_cycle_id))
      return json(route, 200, { items: rows.map(out) })
    }
    if (path === '/crop-cycles' && req.method() === 'POST') {
      if (!has('CROP_CYCLE_CREATE')) return denied(route)
      if (!url.searchParams.get('farm_business_id')) return fail(route, err(400, 'VALIDATION_FAILED', 'farm_business_id가 필요합니다', fe('farm_business_id', 'required', '필수입니다')))
      for (const k of ['crop_cycle_id', 'cycle_seq', 'status', 'plot_code', 'farm_business_id']) {
        if (k in body) return fail(route, err(400, 'VALIDATION_FAILED', '서버가 부여하는 항목입니다', fe(k, 'extra_forbidden', '입력할 수 없습니다')))
      }
      const errors: Array<{ field: string; code: string; message: string }> = []
      if (typeof body.field_id !== 'string') errors.push(...fe('field_id', 'required', '필지는 필수입니다'))
      if (typeof body.season_year !== 'number') errors.push(...fe('season_year', 'required', '재배연도는 필수입니다'))
      else if (body.season_year < 2000 || body.season_year > 2100) errors.push(...fe('season_year', 'range', '재배연도는 2000~2100이어야 합니다'))
      if (typeof body.crop_id !== 'string') errors.push(...fe('crop_id', 'required', '작물은 필수입니다'))
      if (typeof body.variety_id !== 'string') errors.push(...fe('variety_id', 'required', '품종은 필수입니다'))
      if (blank(body.cultivation_type)) errors.push(...fe('cultivation_type', 'required', '재배방식은 필수입니다'))
      if (typeof body.target_harvest_qty === 'number' && body.target_harvest_qty <= 0) errors.push(...fe('target_harvest_qty', 'gt', '목표수확량은 0보다 커야 합니다'))
      if (typeof body.target_revenue_amount === 'number' && body.target_revenue_amount < 0) errors.push(...fe('target_revenue_amount', 'ge', '목표수익은 0 이상이어야 합니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      if (String(body.cultivation_type).includes('-')) return fail(route, err(400, 'VALIDATION_FAILED', '재배방식 코드에는 하이픈(-)을 쓸 수 없습니다', fe('cultivation_type', 'hyphen_not_allowed', '재배방식 코드에는 하이픈(-)을 쓸 수 없습니다')))
      const field = fieldOf(String(body.field_id))
      if (!field) return denied(route)
      if (field.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 필지에는 작형을 등록할 수 없습니다.'))
      const crop = CROPS.find((c) => c.crop_id === body.crop_id)
      const variety = VARIETIES.find((v) => v.variety_id === body.variety_id)
      if (!crop) return fail(route, err(400, 'VALIDATION_FAILED', '존재하지 않거나 사용할 수 없는 작물입니다', fe('crop_id', 'invalid_reference', '존재하지 않거나 사용할 수 없는 작물입니다')))
      if (!variety || variety.review_status === 'DEPRECATED') return fail(route, err(400, 'VALIDATION_FAILED', '존재하지 않거나 사용할 수 없는 품종입니다', fe('variety_id', 'invalid_reference', '존재하지 않거나 사용할 수 없는 품종입니다')))
      if (variety.crop_id !== crop.crop_id) return fail(route, err(400, 'VALIDATION_FAILED', '선택한 작물의 품종이 아닙니다', fe('variety_id', 'variety_not_of_crop', '선택한 작물의 품종이 아닙니다')))
      const ct = cts().find((c) => c.detail_code === body.cultivation_type)
      if (!ct) return fail(route, err(400, 'VALIDATION_FAILED', '등록된 재배방식 코드가 아닙니다', fe('cultivation_type', 'invalid_reference', '등록된 재배방식 코드가 아닙니다')))
      let cap: number | null = field.area_m2
      let plotCode: string | null = null
      const plotId = typeof body.field_plot_id === 'string' ? body.field_plot_id : null
      if (plotId) {
        const plot = fake.plots.find((p) => p.plot_id === plotId)
        if (!plot || plot.field_id !== field.field_id) return fail(route, err(422, 'UNPROCESSABLE', '이 필지의 구획이 아닙니다.', fe('field_plot_id', 'not_in_field', '이 필지의 구획이 아닙니다')))
        cap = plot.area_m2
        plotCode = plot.plot_code
      }
      if (typeof body.cultivation_area_m2 === 'number' && cap !== null && body.cultivation_area_m2 > cap) {
        return fail(route, err(422, 'UNPROCESSABLE', `재배면적(${body.cultivation_area_m2}㎡)이 ${plotId ? '구획' : '필지'} 면적(${cap}㎡)을 넘을 수 없습니다.`, fe('cultivation_area_m2', 'exceeds_scope_area', '재배면적이 필지·구획 면적을 넘습니다')))
      }
      const clash = overlap(body, cap, plotId, field.field_id)
      if (clash) return fail(route, clash)
      const prefix = `${body.season_year}-${field.field_code}-${crop.crop_code}-${variety.variety_code}-${ct.detail_code}`
      const seq = Math.max(0, ...fake.cycles.filter((c) => c.crop_cycle_id.startsWith(prefix + '-')).map((c) => c.cycle_seq)) + 1
      const row: FCycleRow = {
        crop_cycle_id: `${prefix}-${String(seq).padStart(4, '0')}`,
        farm_business_id: 'farm-1',
        field_id: field.field_id,
        field_plot_id: plotId,
        plot_code: plotCode,
        season_year: body.season_year as number,
        crop_id: crop.crop_id,
        variety_id: variety.variety_id,
        cultivation_type: ct.detail_code,
        cycle_seq: seq,
        cultivation_area_m2: typeof body.cultivation_area_m2 === 'number' ? body.cultivation_area_m2 : null,
        status: 'PLANNED',
        planned_start_date: (body.planned_start_date as string | undefined) ?? null,
        actual_start_date: null,
        end_date: (body.end_date as string | undefined) ?? null,
        target_harvest_qty: typeof body.target_harvest_qty === 'number' ? body.target_harvest_qty : null,
        target_revenue_amount: typeof body.target_revenue_amount === 'number' ? body.target_revenue_amount : null,
        crop_code: crop.crop_code,
        variety_code: variety.variety_code,
        variety_review_status: variety.review_status,
        cultivation_type_review_status: ct.review_status,
        created_at: NOW,
      }
      fake.cycles.push(row)
      return json(route, 201, row)
    }

    if ((m = /^\/crop-cycles\/([^/]+)(?:\/(transitions|history))?$/.exec(path))) {
      const cycle = fake.cycles.find((c) => c.crop_cycle_id === decodeURIComponent(m![1]))
      const sub = m[2]
      if (!cycle || !assigned(cycle)) return denied(route) // unknown id = other account's id = 403 (existence is not revealed)
      if (req.method() === 'GET' && !sub) return has('CROP_CYCLE_VIEW') ? json(route, 200, out(cycle)) : denied(route)
      if (req.method() === 'GET' && sub === 'history') {
        if (!has('CROP_CYCLE_VIEW')) return denied(route)
        return json(route, 200, { crop_cycle_id: cycle.crop_cycle_id, items: fake.history.filter((h) => h.crop_cycle_id === cycle.crop_cycle_id) })
      }
      if (!has('CROP_CYCLE_UPDATE')) return denied(route)
      if (closed.has(cycle.crop_cycle_id)) return fail(route, err(409, 'CLOSED_PERIOD', `작형 ${cycle.crop_cycle_id} 은(는) 시즌 마감되어 변경할 수 없습니다. ${REOPEN}`))
      if (req.method() === 'PATCH' && !sub) {
        for (const k of Object.keys(body)) {
          if (!['target_harvest_qty', 'target_revenue_amount', 'reason'].includes(k)) return fail(route, err(400, 'VALIDATION_FAILED', '수정할 수 없는 항목입니다', fe(k, 'extra_forbidden', '등록 후에는 수정할 수 없습니다')))
        }
        if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
        if (cycle.status !== 'PLANNED') return fail(route, err(409, 'INVALID_STATE_TRANSITION', '계획 확정(진행) 이후에는 목표수확량·목표수익을 수정할 수 없습니다.'))
        if (typeof body.target_harvest_qty === 'number' && body.target_harvest_qty <= 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('target_harvest_qty', 'gt', '목표수확량은 0보다 커야 합니다')))
        if (typeof body.target_revenue_amount === 'number' && body.target_revenue_amount < 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('target_revenue_amount', 'ge', '목표수익은 0 이상이어야 합니다')))
        if ('target_harvest_qty' in body) cycle.target_harvest_qty = (body.target_harvest_qty as number | null) ?? null
        if ('target_revenue_amount' in body) cycle.target_revenue_amount = (body.target_revenue_amount as number | null) ?? null
        return json(route, 200, cycle)
      }
      if (req.method() === 'POST' && sub === 'transitions') {
        if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
        const to = body.new_status as Status
        if (!Object.keys(NEXT).includes(to)) return fail(route, err(400, 'VALIDATION_FAILED', '허용되지 않은 상태 값입니다', fe('new_status', 'invalid_value', '허용되지 않은 상태 값입니다')))
        if (!NEXT[cycle.status].includes(to)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', `작형 상태를 ${cycle.status}에서 ${to}(으)로 바꿀 수 없습니다.`))
        const prev = cycle.status
        cycle.status = to
        fake.history.push({ history_id: `h-${++hseq}`, crop_cycle_id: cycle.crop_cycle_id, previous_status: prev, new_status: to, reason: String(body.reason).trim(), changed_by: 'u-1', changed_at: '2026-11-20T10:00:00+00:00' })
        return json(route, 200, cycle)
      }
    }
    return fail(route, err(404, 'NOT_FOUND', 'fake: no such endpoint ' + key))
  })
  return fake
}
