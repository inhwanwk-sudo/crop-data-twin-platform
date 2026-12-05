// Network-boundary fake of the field API for the MOCK-mode E2E of WO-114 (SCR-FIELD-01/02).
// It follows API spec Core v1.26 section 2 (fields, plots, lease contracts, assignments) and the behaviour of the real
// backend recorded in RESULT-WO-107 (server numbering A01..Z99, 400 for field_code in the body, 403 per permission,
// 409/422 rules). GET /auth/me and /nav-menu-items come from the WO-010 fake (role seeds of DDL 18).
// MOCK: GET /crop-cycles?field_id= is NOT served by the real backend yet (W2); the UI treats a failure there as
// "running cycles unknown". TODO: replace this part once the crop-cycle API is final and implemented.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export interface FFieldRow {
  field_id: string
  farm_business_id: string
  field_code: string
  name: string
  location: { type: 'Polygon'; coordinates: number[][][] } | null
  address: string | null
  lot_number: string | null
  area_m2: number
  soil_type: string
  irrigation_type: string | null
  drainage_type: string | null
  ownership_type: 'OWNED' | 'LEASED'
  owner_id: string
  cancelled_at: string | null
  cancel_reason: string | null
}
export interface FPlot {
  plot_id: string
  field_id: string
  plot_code: string
  plot_name: string | null
  area_m2: number
  cancelled_at: string | null
  cancel_reason: string | null
}
export interface FLease {
  lease_contract_id: string
  field_id: string
  lessor_name: string
  contract_start_date: string
  contract_end_date: string
  rent_amount: number
  is_renewed: boolean
  cancelled_at: string | null
  cancel_reason: string | null
}
export interface FAssignment {
  field_assignment_id: string
  field_id: string
  crop_cycle_id: string
  app_user_id: string
  user_id: string
  username: string
  assigned_at: string
  ended_at: string | null
  end_reason: string | null
  is_current: boolean
}
export interface FCycle {
  crop_cycle_id: string
  field_id: string
  field_plot_id: string | null
  status: string
}

export const FARM = 'farm-1'
export const F_A01 = '10000000-0000-4000-8000-000000000001'
export const F_A02 = '10000000-0000-4000-8000-000000000002'
export const F_A03 = '10000000-0000-4000-8000-000000000003'
export const P_A = '20000000-0000-4000-8000-000000000001'
export const P_B = '20000000-0000-4000-8000-000000000002'
export const MEMBERS = ['owner01', 'manager01', 'worker01']
const NOW = '2026-11-19T00:00:00+00:00'

const ring = (x: number) => [[126.4 + x, 34.9], [126.41 + x, 34.9], [126.41 + x, 34.91], [126.4 + x, 34.9]]

export function seedFields(): FFieldRow[] {
  const base = { farm_business_id: FARM, address: null, lot_number: null, irrigation_type: null, cancelled_at: null, cancel_reason: null }
  return [
    { ...base, field_id: F_A01, field_code: 'A01', name: '앞논', location: { type: 'Polygon', coordinates: [ring(0)] }, area_m2: 12345, soil_type: '식양토', drainage_type: 'GOOD', ownership_type: 'OWNED', owner_id: 'owner01', address: '전남 무안군 일로읍', lot_number: '123-4' },
    { ...base, field_id: F_A02, field_code: 'A02', name: '뒷밭', location: { type: 'Polygon', coordinates: [ring(0.1)] }, area_m2: 3300, soil_type: '사양토', drainage_type: null, ownership_type: 'LEASED', owner_id: 'owner01' },
    { ...base, field_id: F_A03, field_code: 'A03', name: '옛논', location: { type: 'Polygon', coordinates: [ring(0.2)] }, area_m2: 1000, soil_type: '식양토', drainage_type: 'FAIR', ownership_type: 'OWNED', owner_id: 'owner01', cancelled_at: NOW, cancel_reason: '매각' },
  ]
}

export interface FakeFieldOptions {
  role: RoleCode
  /** FIELD_WORKER: field ids the user is assigned to (ASSIGNED_FIELDS). */
  assignedFieldIds?: string[]
  /** false = GET /crop-cycles answers 404 (backend without the crop-cycle API). */
  cyclesApi?: boolean
  memberships?: FakeMembership[]
}

export interface FakeField {
  fields: FFieldRow[]
  plots: FPlot[]
  leases: FLease[]
  assignments: FAssignment[]
  cycles: FCycle[]
  /** `METHOD /path` of every field-API request. */
  calls: string[]
  /** Parsed JSON bodies of POST/PATCH calls by `METHOD /path` (last wins). */
  bodies: Record<string, unknown>
  /** Every request URL, to prove that nothing price-like is ever requested. */
  urls: string[]
  failNext: { status: number; body: unknown } | null
}

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]

export function seedState(): Omit<FakeField, 'calls' | 'bodies' | 'urls' | 'failNext'> {
  const plot = (id: string, code: string, area: number, name: string | null): FPlot => ({ plot_id: id, field_id: F_A01, plot_code: code, plot_name: name, area_m2: area, cancelled_at: null, cancel_reason: null })
  return {
    fields: seedFields(),
    plots: [plot(P_A, 'A', 6000, '동쪽'), plot(P_B, 'B', 6345, null)],
    leases: [
      { lease_contract_id: '30000000-0000-4000-8000-000000000001', field_id: F_A02, lessor_name: '김임대', contract_start_date: '2025-04-01', contract_end_date: '2026-03-31', rent_amount: 900000, is_renewed: false, cancelled_at: null, cancel_reason: null },
      { lease_contract_id: '30000000-0000-4000-8000-000000000002', field_id: F_A02, lessor_name: '김임대', contract_start_date: '2026-04-01', contract_end_date: '2028-03-31', rent_amount: 1000000, is_renewed: true, cancelled_at: null, cancel_reason: null },
    ],
    assignments: [],
    cycles: [
      { crop_cycle_id: '2027A01RICE0001', field_id: F_A01, field_plot_id: P_A, status: 'IN_PROGRESS' },
      { crop_cycle_id: '2025A01RICE0001', field_id: F_A01, field_plot_id: null, status: 'COMPLETED' },
      { crop_cycle_id: '2027A02GARL0001', field_id: F_A02, field_plot_id: null, status: 'COMPLETED' },
    ],
  }
}

export async function installFakeField(page: Page, opts: FakeFieldOptions): Promise<FakeField> {
  await installFakeBackend(page, { role: opts.role, memberships: opts.memberships })
  const perms = new Set(SEED_PERMISSIONS[opts.role] ?? [])
  const has = (code: string) => perms.has(code)
  const fake: FakeField = { ...seedState(), calls: [], bodies: {}, urls: [], failNext: null }
  let seq = 100
  const id = (p: string) => `${p}0000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))
  const visible = (fid: string) => opts.role !== 'FIELD_WORKER' || (opts.assignedFieldIds ?? []).includes(fid)
  const findField = (fid: string) => fake.fields.find((f) => f.field_id === fid)
  const hasRunning = (fid: string, plotId?: string) =>
    fake.cycles.some((c) => c.field_id === fid && ['PLANNED', 'IN_PROGRESS', 'HARVESTED'].includes(c.status) && (plotId === undefined || c.field_plot_id === plotId))
  const blank = (v: unknown) => typeof v !== 'string' || v.trim() === ''

  await page.route(/\/api\/v1\/(fields|plots|lease-contracts|field-assignments|crop-cycles)/, async (route) => {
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

    if (path === '/crop-cycles') {
      if (opts.cyclesApi === false) return fail(route, err(404, 'NOT_FOUND', 'resource not found'))
      if (!has('CROP_CYCLE_VIEW')) return denied(route)
      const fid = url.searchParams.get('field_id')
      return json(route, 200, { items: fake.cycles.filter((c) => !fid || c.field_id === fid) })
    }

    if (path === '/fields' && req.method() === 'GET') {
      if (!has('FIELD_VIEW')) return denied(route)
      const inc = url.searchParams.get('include_cancelled') === 'true'
      const rows = fake.fields.filter((f) => (inc || !f.cancelled_at) && visible(f.field_id)).sort((a, b) => a.field_code.localeCompare(b.field_code))
      return json(route, 200, { items: rows })
    }
    if (path === '/fields' && req.method() === 'POST') {
      if (!has('FIELD_CREATE')) return denied(route)
      if ('field_code' in body) return fail(route, err(400, 'VALIDATION_FAILED', '필지코드는 서버가 부여합니다', fe('field_code', 'extra_forbidden', '입력할 수 없습니다')))
      const errors: Array<{ field: string; code: string; message: string }> = []
      if (blank(body.name)) errors.push(...fe('name', 'required', '필지명은 필수입니다'))
      if (!body.location) errors.push(...fe('location', 'required', '위치는 필수입니다'))
      if (typeof body.area_m2 !== 'number' || body.area_m2 <= 0) errors.push(...fe('area_m2', 'gt', '면적은 0보다 커야 합니다'))
      if (blank(body.soil_type)) errors.push(...fe('soil_type', 'required', '토양유형은 필수입니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      const nums = fake.fields.map((f) => /^A(\d\d)$/.exec(f.field_code)).filter(Boolean).map((r) => Number(r![1]))
      const code = `A${String(Math.max(0, ...nums) + 1).padStart(2, '0')}`
      const row: FFieldRow = {
        field_id: id('1'),
        farm_business_id: FARM,
        field_code: code,
        name: String(body.name),
        location: body.location as FFieldRow['location'],
        address: (body.address as string | undefined) ?? null,
        lot_number: (body.lot_number as string | undefined) ?? null,
        area_m2: body.area_m2 as number,
        soil_type: String(body.soil_type),
        irrigation_type: (body.irrigation_type as string | undefined) ?? null,
        drainage_type: (body.drainage_type as string | undefined) ?? null,
        ownership_type: (body.ownership_type as 'OWNED' | 'LEASED' | undefined) ?? 'OWNED',
        owner_id: 'owner01',
        cancelled_at: null,
        cancel_reason: null,
      }
      fake.fields.push(row)
      return json(route, 201, row)
    }
    if ((m = /^\/fields\/([^/]+)$/.exec(path)) && req.method() === 'PATCH') {
      if (!has('FIELD_UPDATE')) return denied(route)
      const f = findField(m[1])
      if (!f || !visible(f.field_id)) return denied(route)
      if ('owner_id' in body && body.owner_id !== f.owner_id) {
        if (opts.role !== 'FARM_OWNER' && opts.role !== 'SYS_ADMIN') return denied(route)
        if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
        if (!MEMBERS.includes(String(body.owner_id))) return fail(route, err(422, 'UNPROCESSABLE', '같은 계정의 활성 구성원이 아닙니다', fe('owner_id', 'not_member', '같은 계정의 활성 구성원이 아닙니다')))
      }
      // ADR-0182 decision 1 (WO-436): every correction PATCH carries a reason (400 VALIDATION_FAILED otherwise).
      if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
      for (const k of ['area_m2', 'soil_type', 'irrigation_type', 'field_code', 'farm_business_id']) {
        if (k in body) return fail(route, err(400, 'VALIDATION_FAILED', '수정할 수 없는 항목입니다', fe(k, 'extra_forbidden', '수정할 수 없습니다')))
      }
      if ('name' in body && blank(body.name)) return fail(route, err(400, 'VALIDATION_FAILED', '필지명은 필수입니다', fe('name', 'required', '필지명은 필수입니다')))
      const { reason: _reason, ...rest } = body
      void _reason
      Object.assign(f, rest)
      return json(route, 200, f)
    }
    if ((m = /^\/fields\/([^/]+)\/cancel$/.exec(path)) && req.method() === 'POST') {
      if (!has('FIELD_UPDATE')) return denied(route)
      const f = findField(m[1])
      if (!f || !visible(f.field_id)) return denied(route)
      if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
      if (f.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 필지입니다'))
      if (hasRunning(f.field_id)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '진행 중인 작형이 있는 필지는 사용 종료할 수 없습니다.'))
      f.cancelled_at = NOW
      f.cancel_reason = String(body.reason)
      return json(route, 200, f)
    }

    // ---- plots
    if ((m = /^\/fields\/([^/]+)\/plots$/.exec(path))) {
      const f = findField(m[1])
      if (!f || !visible(f.field_id)) return denied(route)
      if (req.method() === 'GET') {
        if (!has('FIELD_VIEW')) return denied(route)
        const inc = url.searchParams.get('include_cancelled') === 'true'
        return json(route, 200, { items: fake.plots.filter((p) => p.field_id === f.field_id && (inc || !p.cancelled_at)) })
      }
      if (!has('FIELD_CREATE')) return denied(route)
      if (blank(body.plot_code)) return fail(route, err(400, 'VALIDATION_FAILED', '구획 코드는 필수입니다', fe('plot_code', 'required', '구획 코드는 필수입니다')))
      if (typeof body.area_m2 !== 'number' || body.area_m2 <= 0) return fail(route, err(400, 'VALIDATION_FAILED', '면적은 0보다 커야 합니다', fe('area_m2', 'gt', '면적은 0보다 커야 합니다')))
      const live = fake.plots.filter((p) => p.field_id === f.field_id && !p.cancelled_at)
      if (live.some((p) => p.plot_code === body.plot_code)) return fail(route, err(409, 'CONFLICT', '이 필지에 이미 있는 구획 코드입니다', fe('plot_code', 'duplicate', '이미 있는 구획 코드입니다')))
      if (live.reduce((s, p) => s + p.area_m2, 0) + body.area_m2 > f.area_m2) return fail(route, err(422, 'UNPROCESSABLE', '구획 면적 합이 필지 면적을 넘을 수 없습니다', fe('area_m2', 'exceeds_field_area', '구획 면적 합이 필지 면적을 넘을 수 없습니다')))
      const p: FPlot = { plot_id: id('2'), field_id: f.field_id, plot_code: String(body.plot_code), plot_name: (body.plot_name as string | undefined) ?? null, area_m2: body.area_m2, cancelled_at: null, cancel_reason: null }
      fake.plots.push(p)
      return json(route, 201, p)
    }
    if ((m = /^\/plots\/([^/]+)(\/cancel)?$/.exec(path)) && req.method() !== 'GET') {
      if (!has('FIELD_UPDATE')) return denied(route)
      const p = fake.plots.find((x) => x.plot_id === m![1])
      if (!p) return fail(route, err(404, 'NOT_FOUND', 'resource not found'))
      if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
      if (p.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 구획입니다'))
      if (m[2]) {
        if (hasRunning(p.field_id, p.plot_id)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '진행 중인 작형(계획·진행·수확)이 있는 구획은 취소할 수 없습니다.'))
        p.cancelled_at = NOW
        p.cancel_reason = String(body.reason)
        return json(route, 200, p)
      }
      if ('plot_code' in body) return fail(route, err(400, 'VALIDATION_FAILED', '구획 코드는 수정할 수 없습니다', fe('plot_code', 'extra_forbidden', '수정할 수 없습니다')))
      if (typeof body.area_m2 === 'number') {
        const f = findField(p.field_id)!
        const others = fake.plots.filter((x) => x.field_id === p.field_id && !x.cancelled_at && x !== p).reduce((s, x) => s + x.area_m2, 0)
        if (others + body.area_m2 > f.area_m2) return fail(route, err(422, 'UNPROCESSABLE', '구획 면적 합이 필지 면적을 넘을 수 없습니다', fe('area_m2', 'exceeds_field_area', '구획 면적 합이 필지 면적을 넘을 수 없습니다')))
        p.area_m2 = body.area_m2
      }
      if ('plot_name' in body) p.plot_name = (body.plot_name as string | null) ?? null
      return json(route, 200, p)
    }

    // ---- lease contracts
    if ((m = /^\/fields\/([^/]+)\/lease-contracts$/.exec(path))) {
      if (!has('FIELD_LEASE_MANAGE')) return denied(route)
      const f = findField(m[1])
      if (!f || !visible(f.field_id)) return denied(route)
      if (req.method() === 'GET') {
        const inc = url.searchParams.get('include_cancelled') === 'true'
        return json(route, 200, { items: fake.leases.filter((l) => l.field_id === f.field_id && (inc || !l.cancelled_at)) })
      }
      if (f.ownership_type !== 'LEASED') return fail(route, err(422, 'UNPROCESSABLE', '임대 필지(소유형태 LEASED)에만 임대차 계약을 등록할 수 있습니다.'))
      const errors: Array<{ field: string; code: string; message: string }> = []
      if (blank(body.lessor_name)) errors.push(...fe('lessor_name', 'required', '임대인은 필수입니다'))
      if (blank(body.contract_start_date)) errors.push(...fe('contract_start_date', 'required', '계약시작일은 필수입니다'))
      if (blank(body.contract_end_date)) errors.push(...fe('contract_end_date', 'required', '계약종료일은 필수입니다'))
      else if (!blank(body.contract_start_date) && String(body.contract_end_date) < String(body.contract_start_date)) errors.push(...fe('contract_end_date', 'before_start', '계약 종료일은 시작일보다 빠를 수 없습니다'))
      if (typeof body.rent_amount !== 'number' || body.rent_amount < 0) errors.push(...fe('rent_amount', 'ge', '임차료는 0 이상이어야 합니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      const l: FLease = { lease_contract_id: id('3'), field_id: f.field_id, lessor_name: String(body.lessor_name), contract_start_date: String(body.contract_start_date), contract_end_date: String(body.contract_end_date), rent_amount: body.rent_amount as number, is_renewed: body.is_renewed === true, cancelled_at: null, cancel_reason: null }
      fake.leases.push(l)
      return json(route, 201, l)
    }
    if ((m = /^\/lease-contracts\/([^/]+)(\/cancel)?$/.exec(path)) && req.method() !== 'GET') {
      if (!has('FIELD_LEASE_MANAGE')) return denied(route)
      const l = fake.leases.find((x) => x.lease_contract_id === m![1])
      if (!l) return fail(route, err(404, 'NOT_FOUND', 'resource not found'))
      if (l.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 계약은 수정할 수 없습니다.'))
      if (m[2]) {
        if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
        l.cancelled_at = NOW
        l.cancel_reason = String(body.reason)
        return json(route, 200, l)
      }
      if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
      if ('contract_end_date' in body) {
        if (String(body.contract_end_date) < l.contract_start_date) return fail(route, err(400, 'VALIDATION_FAILED', '계약 종료일은 시작일보다 빠를 수 없습니다', fe('contract_end_date', 'before_start', '계약 종료일은 시작일보다 빠를 수 없습니다')))
        l.contract_end_date = String(body.contract_end_date)
      }
      if ('is_renewed' in body) l.is_renewed = body.is_renewed === true
      return json(route, 200, l)
    }

    // ---- assignments (ADR-0108/0168: crop cycle + user)
    if ((m = /^\/fields\/([^/]+)\/assignments$/.exec(path))) {
      if (!has('FIELD_ASSIGN')) return denied(route)
      const f = findField(m[1])
      if (!f) return denied(route)
      if (req.method() === 'GET') return json(route, 200, { items: fake.assignments.filter((a) => a.field_id === f.field_id) })
      const cycle = fake.cycles.find((c) => c.crop_cycle_id === body.crop_cycle_id && c.field_id === f.field_id)
      if (!cycle) return fail(route, err(422, 'UNPROCESSABLE', '이 필지의 작형이 아닙니다', fe('crop_cycle_id', 'not_of_field', '이 필지의 작형이 아닙니다')))
      if (!MEMBERS.includes(String(body.user_id))) return fail(route, err(422, 'UNPROCESSABLE', '배정 대상은 같은 계정의 활성 구성원이어야 합니다', fe('user_id', 'not_member', '같은 계정의 활성 구성원이 아닙니다')))
      if (fake.assignments.some((a) => a.field_id === f.field_id && a.user_id === body.user_id && a.is_current)) return fail(route, err(409, 'CONFLICT', '이미 이 필지에 배정된 사용자입니다'))
      const a: FAssignment = { field_assignment_id: id('4'), field_id: f.field_id, crop_cycle_id: cycle.crop_cycle_id, app_user_id: id('5'), user_id: String(body.user_id), username: String(body.user_id), assigned_at: NOW, ended_at: null, end_reason: null, is_current: true }
      fake.assignments.push(a)
      return json(route, 201, a)
    }
    if ((m = /^\/field-assignments\/([^/]+)\/end$/.exec(path)) && req.method() === 'POST') {
      if (!has('FIELD_ASSIGN')) return denied(route)
      const a = fake.assignments.find((x) => x.field_assignment_id === m![1])
      if (!a) return fail(route, err(404, 'NOT_FOUND', 'resource not found'))
      if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
      if (!a.is_current) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 종료된 배정입니다'))
      a.is_current = false
      a.ended_at = NOW
      a.end_reason = String(body.reason)
      return json(route, 200, a)
    }
    return fail(route, err(404, 'NOT_FOUND', 'fake: no such endpoint ' + key))
  })
  return fake
}
