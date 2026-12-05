// Network-boundary fake of the equipment API for the MOCK-mode E2E of WO-228 (SCR-EQUIP-01, FR-EQUIP-01/02/05/06/07).
// It follows API spec Core v1.26 section 8 and the real backend behaviour recorded in RESULT-WO-208/216:
// GET /equipment/cost-summary (EQUIPMENT_VIEW; totals / by_ownership / by_rate_basis / by_equipment, cancelled rows excluded),
// GET /work-logs/{id}/equipment (EQUIPMENT_VIEW only: FIELD_WORKER 403), PATCH /equipment-usages/{id} (EQUIPMENT_CREATE; reason
// required, 0 correction = cancelled row and final, no rate -> UNIT_RATE_MISSING warning, closed month 409 CLOSED_PERIOD, FIELD_WORKER
// sending a rate/amount 403 and receiving no amounts). GET /auth/me and /nav-menu-items come from the WO-010 fake (DDL 18 seeds).
// MOCK: nothing here is the real backend; the real-backend run is a separate step (see RESULT-WO-228).
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const C1 = '2027-A01-RICE-KOS-TG-0001'
export const C2 = '2027-A02-GARL-SEO-TG-0001'
export const L1 = '60000000-0000-4000-8000-000000000001' // C1, 2027-05-09 파종
export const L2 = '60000000-0000-4000-8000-000000000002' // C1, 2027-04-20 시비 (closed month)
export const L3 = '60000000-0000-4000-8000-000000000003' // C2
export const U1 = '70000000-0000-4000-8000-000000000001'
export const U2 = '70000000-0000-4000-8000-000000000002'
export const U3 = '70000000-0000-4000-8000-000000000003'
export const U4 = '70000000-0000-4000-8000-000000000004'
export const U5 = '70000000-0000-4000-8000-000000000005'

const CAT = '80000000-0000-4000-8000-000000000001'
export const CLASS_COMMON = '81000000-0000-4000-8000-000000000001'
export const CLASS_RICE = '81000000-0000-4000-8000-000000000002'
const TYPES: Array<[string, string, string, string | null]> = [
  [CLASS_COMMON, 'COMMON', '공통 장비', null],
  [CLASS_RICE, 'RICE_SPECIFIC', '벼 전용 장비', null],
  ['82000000-0000-4000-8000-000000000001', 'TRACTOR', '트랙터', CLASS_COMMON],
  ['82000000-0000-4000-8000-000000000002', 'DRONE', '드론', CLASS_COMMON],
  ['82000000-0000-4000-8000-000000000003', 'CULTIVATOR', '경운기', CLASS_COMMON],
  ['82000000-0000-4000-8000-000000000004', 'TRUCK', '화물차', CLASS_COMMON],
  ['82000000-0000-4000-8000-000000000005', 'TRANSPLANTER', '이앙기', CLASS_RICE],
  ['82000000-0000-4000-8000-000000000006', 'COMBINE', '콤바인', CLASS_RICE],
  ['82000000-0000-4000-8000-000000000007', 'DRYER', '건조기', CLASS_RICE],
]
export const TYPE_ID = (code: string) => TYPES.find((t) => t[1] === code)![0]
export const SEVEN_CODES = ['TRACTOR', 'DRONE', 'CULTIVATOR', 'TRUCK', 'TRANSPLANTER', 'COMBINE', 'DRYER']

export interface FUsage {
  equipment_usage_id: string
  work_log_id: string
  equipment_code: string
  equipment_name: string
  ownership_type: 'OWNED' | 'RENTED'
  usage_hours: number | null
  usage_area_m2: number | null
  rate_basis: 'HOUR' | 'AREA' | 'FLAT' | null
  unit_rate_amount: number | null
  total_cost_amount: number | null
  updated_at: string
}
export interface FLog {
  work_log_id: string
  crop_cycle_id: string
  log_date: string
  work_code: string
  work_name: string
  closed?: boolean
  author: 'me' | 'other'
}

export function seedUsages(): FUsage[] {
  const t = '2027-05-09T01:00:00+00:00'
  return [
    { equipment_usage_id: U1, work_log_id: L1, equipment_code: 'TRACTOR', equipment_name: '트랙터', ownership_type: 'OWNED', usage_hours: 3, usage_area_m2: null, rate_basis: 'HOUR', unit_rate_amount: 10000, total_cost_amount: 30000, updated_at: t },
    { equipment_usage_id: U2, work_log_id: L1, equipment_code: 'COMBINE', equipment_name: '콤바인', ownership_type: 'RENTED', usage_hours: null, usage_area_m2: 1000, rate_basis: 'AREA', unit_rate_amount: 50, total_cost_amount: 50000, updated_at: t },
    { equipment_usage_id: U3, work_log_id: L2, equipment_code: 'DRONE', equipment_name: '드론', ownership_type: 'RENTED', usage_hours: 1, usage_area_m2: null, rate_basis: 'FLAT', unit_rate_amount: 80000, total_cost_amount: 80000, updated_at: t },
    { equipment_usage_id: U4, work_log_id: L1, equipment_code: 'TRACTOR', equipment_name: '트랙터', ownership_type: 'OWNED', usage_hours: 0, usage_area_m2: 0, rate_basis: 'HOUR', unit_rate_amount: 10000, total_cost_amount: 0, updated_at: t },
    { equipment_usage_id: U5, work_log_id: L1, equipment_code: 'TRACTOR', equipment_name: '트랙터', ownership_type: 'OWNED', usage_hours: 2, usage_area_m2: null, rate_basis: null, unit_rate_amount: null, total_cost_amount: null, updated_at: t },
  ]
}
export function seedLogs(): FLog[] {
  return [
    { work_log_id: L1, crop_cycle_id: C1, log_date: '2027-05-09', work_code: 'W-SEED', work_name: '파종', author: 'me' },
    { work_log_id: L2, crop_cycle_id: C1, log_date: '2027-04-20', work_code: 'W-FERT', work_name: '시비', closed: true, author: 'me' },
    { work_log_id: L3, crop_cycle_id: C2, log_date: '2027-05-01', work_code: 'W-SEED', work_name: '마늘 파종', author: 'me' },
  ]
}

export interface FakeEquipmentOptions {
  role: RoleCode
  /** Replaces the permission list of /auth/me for the membership. */
  permissions?: string[]
  memberships?: FakeMembership[]
}
export interface FakeEquipment {
  usages: FUsage[]
  logs: FLog[]
  /** `METHOD /path` of every request of this feature. */
  calls: string[]
  /** Every request URL (path + query). */
  urls: string[]
  /** Parsed JSON body of PATCH by `METHOD /path` (last wins). */
  bodies: Record<string, Record<string, unknown>>
  /** Every PATCH body in order. */
  patches: Array<Record<string, unknown>>
  failNext: { status: number; body: unknown } | null
  /** true = the equipment API fails like a dead network until set back to false. */
  offline: boolean
}

export const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]

const isCancelled = (u: FUsage) => (u.usage_hours ?? null) === 0 && (u.usage_area_m2 ?? null) === 0
const r2 = (n: number) => Math.round(n * 100) / 100

export function totalOf(basis: string | null, rate: number | null, hours: number | null, area: number | null): number | null {
  if (rate === null || basis === null) return null
  if (basis === 'HOUR') return r2((hours ?? 0) * rate)
  if (basis === 'AREA') return r2((area ?? 0) * rate)
  return r2(rate)
}

export async function installFakeEquipment(page: Page, opts: FakeEquipmentOptions): Promise<FakeEquipment> {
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
  const fw = opts.role === 'FIELD_WORKER'
  const fake: FakeEquipment = { usages: seedUsages(), logs: seedLogs(), calls: [], urls: [], bodies: {}, patches: [], failNext: null, offline: false }
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))
  const out = (u: FUsage, warnings: unknown[] = []) => {
    const base = {
      equipment_usage_id: u.equipment_usage_id,
      work_log_id: u.work_log_id,
      equipment_code_id: TYPE_ID(u.equipment_code),
      equipment_code: u.equipment_code,
      equipment_class: TYPES.find((t) => t[1] === u.equipment_code)![3] === CLASS_RICE ? 'RICE_SPECIFIC' : 'COMMON',
      equipment_name: u.equipment_name,
      ownership_type: u.ownership_type,
      usage_hours: u.usage_hours,
      usage_area_m2: u.usage_area_m2,
      rate_basis: u.rate_basis,
      is_cancelled: isCancelled(u),
      updated_at: u.updated_at,
      warnings,
    }
    return fw ? base : { ...base, unit_rate_amount: u.unit_rate_amount, total_cost_amount: u.total_cost_amount, cost_amount: u.total_cost_amount ?? 0 }
  }
  const group = (rows: FUsage[]) => ({
    usage_count: rows.length,
    usage_hours: rows.reduce((a, u) => a + (u.usage_hours ?? 0), 0),
    usage_area_m2: rows.reduce((a, u) => a + (u.usage_area_m2 ?? 0), 0),
    total_cost_amount: r2(rows.reduce((a, u) => a + (u.total_cost_amount ?? 0), 0)),
  })
  let ticks = 0

  await page.route(/\/api\/v1\/(crop-cycles|code-categories|code-details|work-logs|equipment-usages|equipment\/)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    if (fake.offline) return route.abort('internetdisconnected')
    const write = req.method() !== 'GET'
    const body = (write ? (req.postDataJSON() ?? {}) : {}) as Record<string, unknown>
    if (write) {
      fake.bodies[key] = body
      fake.patches.push(body)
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
    if (path === '/code-categories') {
      if (!has('CODE_MASTER_VIEW')) return denied(route)
      return json(route, 200, { items: [{ category_id: CAT, category_group: 'EQUIPMENT_TYPE', category_code: 'EQUIPMENT_TYPE', category_name: '장비 분류', description: null, is_active: true }] })
    }
    if (path === '/code-details') {
      if (!has('CODE_MASTER_VIEW')) return denied(route)
      return json(route, 200, { items: TYPES.map(([id, code, name, parent]) => ({ category_id: CAT, detail_id: id, parent_detail_id: parent, detail_code: code, detail_name: name, confidence_level: 'A', review_status: 'APPROVED', is_active: true })) })
    }
    if (path === '/work-logs' && req.method() === 'GET') {
      if (!has('WORK_LOG_VIEW')) return denied(route)
      const c = url.searchParams.get('crop_cycle_id')
      const rows = fake.logs.filter((l) => !c || l.crop_cycle_id === c).sort((a, b) => b.log_date.localeCompare(a.log_date))
      return json(route, 200, { items: rows.map((l) => ({ work_log_id: l.work_log_id, crop_cycle_id: l.crop_cycle_id, log_date: l.log_date, work_code: l.work_code, work_name: l.work_name, cancelled_at: null })) })
    }
    if ((m = /^\/work-logs\/([^/]+)\/equipment$/.exec(path)) && req.method() === 'GET') {
      if (!has('EQUIPMENT_VIEW')) return denied(route)
      return json(route, 200, { items: fake.usages.filter((u) => u.work_log_id === m![1]).map((u) => out(u)) })
    }
    if (path === '/equipment/cost-summary') {
      if (!has('EQUIPMENT_VIEW')) return denied(route)
      const c = url.searchParams.get('crop_cycle_id')
      if (!c) return fail(route, err(400, 'VALIDATION_FAILED', 'crop_cycle_id is required', fe('crop_cycle_id', 'required', '작형(crop_cycle_id)을 지정하세요')))
      const ids = new Set(fake.logs.filter((l) => l.crop_cycle_id === c).map((l) => l.work_log_id))
      const live = fake.usages.filter((u) => ids.has(u.work_log_id) && !isCancelled(u))
      const by = <K extends keyof FUsage>(k: K, order: string[]) =>
        order.filter((v) => live.some((u) => u[k] === v)).map((v) => ({ [k]: v, ...group(live.filter((u) => u[k] === v)) }))
      const codes = [...new Set(live.map((u) => u.equipment_code))].sort()
      return json(route, 200, {
        crop_cycle_id: c,
        totals: group(live),
        by_ownership: by('ownership_type', ['OWNED', 'RENTED']),
        by_rate_basis: by('rate_basis', ['HOUR', 'AREA', 'FLAT']),
        by_equipment: codes.map((code) => {
          const sub = live.filter((u) => u.equipment_code === code)
          return { equipment_code_id: TYPE_ID(code), equipment_code: code, equipment_name: sub[0].equipment_name, ...group(sub) }
        }),
      })
    }
    if ((m = /^\/equipment-usages\/([^/]+)$/.exec(path)) && req.method() === 'PATCH') {
      if (!has('EQUIPMENT_CREATE')) return denied(route)
      const u = fake.usages.find((x) => x.equipment_usage_id === m![1])
      if (!u) return denied(route)
      if (fw && ('unit_rate_amount' in body || 'rate_basis' in body || 'total_cost_amount' in body)) return fail(route, err(403, 'PERMISSION_DENIED', '단가·금액은 입력할 수 없습니다'))
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다')))
      const log = fake.logs.find((l) => l.work_log_id === u.work_log_id)!
      if (log.closed) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 월의 기록입니다. 마감 해제(재오픈) 요청이 필요합니다.'))
      if (isCancelled(u)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된(0으로 정정된) 사용은 다시 정정할 수 없습니다'))
      if (typeof body.expected_updated_at === 'string' && body.expected_updated_at !== u.updated_at) return fail(route, err(409, 'CONCURRENT_UPDATE', '다른 곳에서 먼저 수정되었습니다. 새로고침 후 다시 시도하세요.'))
      const next = { ...u }
      if (typeof body.ownership_type === 'string') next.ownership_type = body.ownership_type as 'OWNED' | 'RENTED'
      if ('usage_hours' in body) next.usage_hours = body.usage_hours as number | null
      if ('usage_area_m2' in body) next.usage_area_m2 = body.usage_area_m2 as number | null
      if ('rate_basis' in body) next.rate_basis = body.rate_basis as FUsage['rate_basis']
      if ('unit_rate_amount' in body) next.unit_rate_amount = body.unit_rate_amount as number | null
      const errors: Array<{ field: string; code: string; message: string }> = []
      if ((next.usage_hours ?? null) === null && (next.usage_area_m2 ?? null) === null) errors.push(...fe('usage_hours', 'required', '사용시간 또는 사용면적이 필요합니다'))
      if (next.unit_rate_amount !== null && next.rate_basis === null) errors.push(...fe('rate_basis', 'required', '단가가 있으면 단가 기준이 필요합니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      next.total_cost_amount = isCancelled(next) ? 0 : totalOf(next.rate_basis, next.unit_rate_amount, next.usage_hours, next.usage_area_m2)
      next.updated_at = `2027-05-10T0${Math.min(9, ++ticks)}:00:00+00:00`
      Object.assign(u, next)
      const warnings = !isCancelled(u) && u.unit_rate_amount === null ? [{ code: 'UNIT_RATE_MISSING', message: '단가가 없어 장비비가 0으로 기록되었습니다.' }] : []
      return json(route, 200, out(u, warnings))
    }
    return route.continue()
  })
  return fake
}
