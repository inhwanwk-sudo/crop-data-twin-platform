// Network-boundary fake of the market-risk, data-source, crop, cycle and notification APIs for the MOCK-mode E2E of WO-427 (SCR-RISK-01 PC, SCR-RISK-M-01 mobile, SCR-MASTER-04 PC;
// FR-RISK-01, 02, 04, FR-DATASRC-01, 02). It follows API spec Extended v1.10 sections 7 and 8 and the REAL backend behaviour recorded in RESULT-WO-410 / RESULT-WO-411 / RESULT-WO-412
// (self-reported, qa-reviewed in QA-WO-416):
//  - POST /market-risks (MARKET_RISK_CREATE): observed_date, market_price > 0, price_source (text) and price_source_id are required; crop_id unless a crop_cycle_id fixes it; an unknown
//    key is 400; a PROHIBITED source is 400 on price_source_id; a closed month is 409 CLOSED_PERIOD (checked first). Answer: the row + `source` (4 keys) + `reference_gap`.
//  - PATCH /market-risks/{id}: risk_level, decision_action, note, market_price, price_source_id + `reason` (required, 400 otherwise); nothing changed = 400; cancelled = 409
//    INVALID_STATE_TRANSITION; closed month = 409 CLOSED_PERIOD. A record that turns HIGH raises an alert (notification_log) for the account's SALES_MANAGER, FARM_MANAGER, FARM_OWNER.
//  - POST /market-risks/{id}/cancel {reason}; the list leaves cancelled rows out, the detail still answers them.
//  - GET /market-risks: {items, total, limit, offset}, filters crop_id / risk_level / crop_cycle_id. GET /crop-cycles/{id}/unit-cost and GET /crops/{id}/unit-cost (weighted, with
//    included / excluded cycle counts); internal_cost_per_kg is null without a marketable quantity.
//  - /data-sources: GET list, POST (7 required fields, http(s) URL, default PENDING_REVIEW), PATCH (license_type, usage_scope, checked_at, restriction_note, review_status + reason).
//  - A role without MARKET_RISK_VIEW / DATA_SOURCE_VIEW gets 403 on every one of these endpoints (FIELD_WORKER holds neither: the screens must not even ask).
// MOCK: nothing here is the real backend; the real-backend run is market_risk/real/market_risk.real.ts.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const ME = '00000000-0000-4000-8000-0000000000f1' // the logged-in user of every fake (see menu/support/fakeBackend.ts)
export const OTHER = '00000000-0000-4000-8000-0000000000a2'
export const TODAY = '2027-10-20'

export const CROP_RICE = '20000000-0000-4000-8000-000000000001'
export const CROP_ONION = '20000000-0000-4000-8000-000000000002'
export const CY_RICE = '2027-A01-RICE-KOS-TG-0001' // total cost 4,300,000 over 4,000 kg -> 1,075 per kg
export const CY_RICE2 = '2027-A02-RICE-KOS-TG-0002' // no marketable quantity -> no unit cost, excluded from the crop average
export const CY_ONION = '2027-A03-ONIO-SEO-TG-0001' // 900 per kg
export const CY_CANCELLED = '2027-A04-RICE-KOS-TG-0003' // a cancelled cycle is never offered

export const S_OK = '30000000-0000-4000-8000-000000000001' // APPROVED
export const S_PEND = '30000000-0000-4000-8000-000000000002' // PENDING_REVIEW
export const S_RESTRICT = '30000000-0000-4000-8000-000000000003' // RESTRICTED_USE
export const S_BAN = '30000000-0000-4000-8000-000000000004' // PROHIBITED

export const R_HIGH = '90000000-0000-4000-8000-000000000001' // rice cycle, HIGH, no decision yet, source RESTRICTED_USE
export const R_LOW = '90000000-0000-4000-8000-000000000002' // onion cycle, LOW, SELL_NOW, source APPROVED
export const R_MED = '90000000-0000-4000-8000-000000000003' // rice crop level (no cycle), MEDIUM, HOLD_STORAGE, source PENDING_REVIEW
export const R_CLOSED = '90000000-0000-4000-8000-000000000004' // rice cycle, in the closed month 2027-06
export const N_HIGH = '80000000-0000-4000-8000-000000000001' // the unread alert of R_HIGH

export const CLOSED_MONTHS = ['2027-06']
/** The instant of the fixed clock of every case (2027-10-20T03:00+09:00): a record created by the fake carries it, like a server row created "now". */
export const NOW_ISO = '2027-10-19T18:00:00+00:00'

export type Obj = Record<string, unknown>
export interface FSource {
  source_id: string
  source_org: string
  source_name: string
  source_url: string
  license_type: string
  usage_scope: string
  checked_at: string
  restriction_note: string
  review_status: 'PENDING_REVIEW' | 'RESTRICTED_USE' | 'APPROVED' | 'PROHIBITED'
  created_at: string
  updated_at: string
}
export interface FRisk {
  risk_id: string
  crop_cycle_id: string | null
  crop_id: string
  observed_date: string
  market_price: number
  price_source: string
  price_source_id: string
  internal_cost_per_kg: number | null
  target_price: number | null
  risk_type: string | null
  risk_level: string | null
  decision_action: string | null
  note: string | null
  created_by: string
  created_at: string
  updated_at: string
  cancelled_at: string | null
  cancelled_by: string | null
  cancel_reason: string | null
}
export interface FNotification {
  notification_id: string
  trigger_domain: string
  notification_type: string
  related_entity_type: string
  related_entity_id: string
  occurred_at: string
  message: string
  related_data: null
  delivery_status: string
  read_at: string | null
  is_read: boolean
}

const src = (p: Partial<FSource> & Pick<FSource, 'source_id' | 'source_org' | 'source_name' | 'review_status'>): FSource => ({
  source_url: 'https://example.invalid/' + p.source_id.slice(-2),
  license_type: '공공누리 1유형',
  usage_scope: '조회·참고용',
  checked_at: '2027-09-01',
  restriction_note: '출처를 표시한다',
  created_at: '2027-09-01T00:00:00+00:00',
  updated_at: '2027-09-01T00:00:00+00:00',
  ...p,
})
export function seedSources(): FSource[] {
  return [
    src({ source_id: S_OK, source_org: '기상청', source_name: '동네예보', review_status: 'APPROVED' }),
    src({ source_id: S_PEND, source_org: '농촌진흥청', source_name: '병해충 예찰 DB', review_status: 'PENDING_REVIEW', license_type: '조건부', restriction_note: '약관 확인 중' }),
    src({ source_id: S_RESTRICT, source_org: '유통공사', source_name: '도매시세', review_status: 'RESTRICTED_USE', license_type: '이용 허락 필요', restriction_note: '비영리 목적만 사용' }),
    src({ source_id: S_BAN, source_org: '민간 포털', source_name: '시세 크롤링', review_status: 'PROHIBITED', license_type: '이용 불가', restriction_note: '재배포 금지' }),
  ]
}

const risk = (p: Partial<FRisk> & Pick<FRisk, 'risk_id' | 'crop_id' | 'observed_date' | 'market_price' | 'price_source_id'>): FRisk => ({
  crop_cycle_id: null,
  price_source: '직접 확인한 시세',
  internal_cost_per_kg: null,
  target_price: null,
  risk_type: 'PRICE_DROP',
  risk_level: 'MEDIUM',
  decision_action: null,
  note: null,
  created_by: ME,
  created_at: '2027-10-01T01:00:00+00:00',
  updated_at: '2027-10-01T01:00:00+00:00',
  cancelled_at: null,
  cancelled_by: null,
  cancel_reason: null,
  ...p,
})
export function seedRisks(): FRisk[] {
  return [
    risk({ risk_id: R_HIGH, crop_id: CROP_RICE, crop_cycle_id: CY_RICE, observed_date: '2027-10-12', market_price: 1200, internal_cost_per_kg: 1500, target_price: 1800, risk_level: 'HIGH', price_source_id: S_RESTRICT, price_source: '유통공사 10월 둘째 주 시세' }),
    risk({ risk_id: R_LOW, crop_id: CROP_ONION, crop_cycle_id: CY_ONION, observed_date: '2027-10-05', market_price: 1000, internal_cost_per_kg: 900, risk_type: 'PRICE_SURGE', risk_level: 'LOW', decision_action: 'SELL_NOW', price_source_id: S_OK, price_source: '기상청 연계 시세' }),
    risk({ risk_id: R_MED, crop_id: CROP_RICE, observed_date: '2027-09-20', market_price: 1300, internal_cost_per_kg: 1075, risk_type: 'STORAGE_LOSS', risk_level: 'MEDIUM', decision_action: 'HOLD_STORAGE', price_source_id: S_PEND, note: '저장 손실 우려' }),
    risk({ risk_id: R_CLOSED, crop_id: CROP_RICE, crop_cycle_id: CY_RICE, observed_date: '2027-06-10', market_price: 1100, risk_level: 'LOW', price_source_id: S_OK }),
  ]
}
export const seedNotifications = (): FNotification[] => [
  {
    notification_id: N_HIGH,
    trigger_domain: 'DOM-22',
    notification_type: 'MARKET_RISK_ALERT',
    related_entity_type: 'market_risk_log',
    related_entity_id: R_HIGH,
    occurred_at: '2027-10-12T02:00:00+00:00',
    message: '시장위험 등급이 높음(HIGH)으로 기록되었습니다. 상세 내용을 확인하세요.',
    related_data: null,
    delivery_status: 'SENT',
    read_at: null,
    is_read: false,
  },
]

export interface WriteRecord {
  key: string
  body: Obj
  headers: Record<string, string>
}
export interface FakeOptions {
  role: RoleCode
  permissions?: string[]
  memberships?: FakeMembership[]
}
export interface FakeRisk {
  risks: FRisk[]
  sources: FSource[]
  notifications: FNotification[]
  /** `METHOD /path` of every related request. */
  calls: string[]
  /** Every request URL (path + query). */
  urls: string[]
  writes: WriteRecord[]
  /** Every response body (text) the fake sent for the market-risk / unit-cost / data-source endpoints, to prove what a role can see on the wire. */
  responses: string[]
  failNext: { status: number; body: unknown } | null
  /** true = the risk / source API fails like a dead network until set back to false. */
  offline: boolean
  /** The next POST (risk or source) or PATCH is applied by the server but its answer never arrives. */
  loseNextWriteResponse: boolean
  closedMonths: string[]
}

export const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => ({ field, code, message })

const CROPS = [
  { crop_id: CROP_RICE, crop_code: 'RICE', category_detail_id: null, name: '벼', cancelled_at: null, cancel_reason: null },
  { crop_id: CROP_ONION, crop_code: 'ONION', category_detail_id: null, name: '양파', cancelled_at: null, cancel_reason: null },
]
const CYCLES = [
  { crop_cycle_id: CY_RICE, crop_id: CROP_RICE, field_id: 'f1', status: 'IN_PROGRESS' },
  { crop_cycle_id: CY_RICE2, crop_id: CROP_RICE, field_id: 'f2', status: 'IN_PROGRESS' },
  { crop_cycle_id: CY_ONION, crop_id: CROP_ONION, field_id: 'f3', status: 'IN_PROGRESS' },
  { crop_cycle_id: CY_CANCELLED, crop_id: CROP_RICE, field_id: 'f4', status: 'CANCELLED' },
]
const CYCLE_COST: Record<string, { total: number; qty: number }> = {
  [CY_RICE]: { total: 4_300_000, qty: 4000 },
  [CY_RICE2]: { total: 100_000, qty: 0 },
  [CY_ONION]: { total: 900_000, qty: 1000 },
}
export const RISK_TYPES = ['PRICE_DROP', 'PRICE_SURGE', 'STORAGE_LOSS', 'MARKET_SHORTAGE']
export const LEVELS = ['LOW', 'MEDIUM', 'HIGH']
export const DECISIONS = ['SELL_NOW', 'HOLD_STORAGE', 'PARTIAL_SALE', 'REVIEW_CONTRACT']
const BAD_KEYS = (b: Obj, allowed: string[]) => Object.keys(b).filter((k) => !allowed.includes(k))

const q2 = (n: number) => Math.round(n * 100) / 100
const gap = (market: number, ref: number | null) => (ref === null || market <= 0 ? null : q2(((ref - market) / market) * 100))
const isDate = (v: unknown): v is string => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v)
const isUrl = (v: unknown) => typeof v === 'string' && /^https?:\/\/[^\s/]+/.test(v)

export async function installFakeRisk(page: Page, opts: FakeOptions): Promise<FakeRisk> {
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
          memberships: [{ farm_business_id: 'farm-1', farm_name: '무안 영농조합 1농장', business_type: 'INDIVIDUAL_FARMER', role_code: opts.role, data_scope: 'ALL_FARM', permissions: opts.permissions }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const fake: FakeRisk = {
    risks: seedRisks(),
    sources: seedSources(),
    notifications: seedNotifications(),
    calls: [],
    urls: [],
    writes: [],
    responses: [],
    failNext: null,
    offline: false,
    loseNextWriteResponse: false,
    closedMonths: [...CLOSED_MONTHS],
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
  let sseq = 20

  const sourceOf = (id: string) => fake.sources.find((s) => s.source_id === id) ?? null
  const sourceObj = (id: string) => {
    const s = sourceOf(id)
    return s ? { source_id: s.source_id, source_name: s.source_name, license_type: s.license_type, review_status: s.review_status } : null
  }
  const present = (r: FRisk) => ({
    ...r,
    source: sourceObj(r.price_source_id),
    reference_gap: {
      cost_gap_pct: gap(r.market_price, r.internal_cost_per_kg),
      target_gap_pct: gap(r.market_price, r.target_price),
      market_below_cost: r.internal_cost_per_kg === null ? null : r.market_price < r.internal_cost_per_kg,
      market_below_target: r.target_price === null ? null : r.market_price < r.target_price,
    },
  })
  const raise = (r: FRisk) => {
    fake.notifications.unshift({
      notification_id: `80000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`,
      trigger_domain: 'DOM-22',
      notification_type: 'MARKET_RISK_ALERT',
      related_entity_type: 'market_risk_log',
      related_entity_id: r.risk_id,
      occurred_at: '2027-10-20T03:00:00+00:00',
      message: '시장위험 등급이 높음(HIGH)으로 기록되었습니다. 상세 내용을 확인하세요.',
      related_data: null,
      delivery_status: 'PENDING',
      read_at: null,
      is_read: false,
    })
  }
  const nums = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)

  await page.route(/\/api\/v1\/(market-risks|crop-cycles|crops|data-sources|me\/notifications)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    const write = req.method() !== 'GET'
    const body = (write ? (req.postDataJSON() ?? {}) : {}) as Obj
    const isRiskApi = path.startsWith('/market-risks') || path.includes('/unit-cost') || path.startsWith('/data-sources')
    if (fake.offline && isRiskApi) return route.abort('internetdisconnected') // the request never reaches the server: not recorded
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    if (write) fake.writes.push({ key, body, headers: req.headers() })
    if (write && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    let m: RegExpExecArray | null

    // ---- notifications (the user's own)
    if (path === '/me/notifications' && req.method() === 'GET') return json(route, 200, { items: fake.notifications, total: fake.notifications.length })
    if ((m = /^\/me\/notifications\/([^/]+)\/read$/.exec(path)) && req.method() === 'PATCH') {
      const n = fake.notifications.find((x) => x.notification_id === m![1])
      if (!n) return fail(route, err(404, 'NOT_FOUND', '알림을 찾을 수 없습니다'))
      if (!n.is_read) {
        n.is_read = true
        n.read_at = '2027-10-20T03:00:00+00:00'
      }
      return json(route, 200, n)
    }

    // ---- crops and cycles (any logged-in role may read crops: CODE_MASTER_VIEW)
    if (path === '/crops') return json(route, 200, { items: CROPS })
    if (path === '/crop-cycles') {
      if (!has('MARKET_RISK_VIEW') && !has('CROP_CYCLE_VIEW')) return denied(route)
      return json(route, 200, { items: CYCLES })
    }
    if ((m = /^\/crop-cycles\/([^/]+)\/unit-cost$/.exec(path))) {
      if (!has('MARKET_RISK_VIEW')) return denied(route)
      const c = CYCLE_COST[m[1]]
      if (!c) return denied(route)
      return json(route, 200, { crop_cycle_id: m[1], basis: 'MANAGEMENT', total_cost_amount: c.total, marketable_qty: c.qty, internal_cost_per_kg: c.qty > 0 ? q2(c.total / c.qty) : null })
    }
    if ((m = /^\/crops\/([^/]+)\/unit-cost$/.exec(path))) {
      if (!has('MARKET_RISK_VIEW')) return denied(route)
      const cycles = CYCLES.filter((c) => c.crop_id === m![1] && c.status !== 'CANCELLED')
      const used = cycles.filter((c) => (CYCLE_COST[c.crop_cycle_id]?.qty ?? 0) > 0)
      const total = used.reduce((a, c) => a + CYCLE_COST[c.crop_cycle_id].total, 0)
      const qty = used.reduce((a, c) => a + CYCLE_COST[c.crop_cycle_id].qty, 0)
      return json(route, 200, {
        crop_id: m[1],
        farm_business_id: 'farm-1',
        basis: 'MANAGEMENT',
        internal_cost_per_kg: qty > 0 ? q2(total / qty) : null,
        total_cost_amount: total,
        total_marketable_qty: qty,
        included_cycle_count: used.length,
        excluded_cycle_count: cycles.length - used.length,
        cycles: [],
      })
    }

    // ---- data sources (registry)
    if (path === '/data-sources' && req.method() === 'GET') {
      if (!has('DATA_SOURCE_VIEW')) return denied(route)
      return json(route, 200, { items: fake.sources })
    }
    if (path === '/data-sources' && req.method() === 'POST') {
      if (!has('DATA_SOURCE_MANAGE')) return denied(route)
      const errors: Array<{ field: string; code: string; message: string }> = []
      for (const f of ['source_org', 'source_name', 'license_type', 'usage_scope', 'restriction_note'])
        if (typeof body[f] !== 'string' || (body[f] as string).trim() === '') errors.push(fe(f, 'required', '필수 입력입니다'))
      if (!isUrl(body.source_url)) errors.push(fe('source_url', 'invalid', 'source_url must be an http(s) URL'))
      if (!isDate(body.checked_at)) errors.push(fe('checked_at', 'invalid_date', 'checked_at 은(는) YYYY-MM-DD 날짜여야 합니다'))
      if (body.review_status !== undefined && !['PENDING_REVIEW', 'RESTRICTED_USE', 'APPROVED', 'PROHIBITED'].includes(body.review_status as string)) errors.push(fe('review_status', 'invalid', '허용되지 않는 값입니다'))
      const extra = BAD_KEYS(body, ['source_org', 'source_name', 'source_url', 'license_type', 'usage_scope', 'checked_at', 'restriction_note', 'review_status'])
      for (const k of extra) errors.push(fe(k, 'extra_forbidden', '허용되지 않는 필드입니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      const row: FSource = {
        source_id: `30000000-0000-4000-8000-${String(++sseq).padStart(12, '0')}`,
        source_org: body.source_org as string,
        source_name: body.source_name as string,
        source_url: body.source_url as string,
        license_type: body.license_type as string,
        usage_scope: body.usage_scope as string,
        checked_at: body.checked_at as string,
        restriction_note: body.restriction_note as string,
        review_status: (body.review_status as FSource['review_status'] | undefined) ?? 'PENDING_REVIEW',
        created_at: '2027-10-20T03:00:00+00:00',
        updated_at: '2027-10-20T03:00:00+00:00',
      }
      fake.sources.push(row)
      if (fake.loseNextWriteResponse) {
        fake.loseNextWriteResponse = false
        return route.abort('connectionreset')
      }
      return json(route, 201, row)
    }
    if ((m = /^\/data-sources\/([^/]+)$/.exec(path)) && req.method() === 'PATCH') {
      if (!has('DATA_SOURCE_MANAGE')) return denied(route)
      const s = sourceOf(m[1])
      if (!s) return fail(route, err(404, 'NOT_FOUND', '데이터 소스를 찾을 수 없습니다'))
      const errors: Array<{ field: string; code: string; message: string }> = []
      for (const k of BAD_KEYS(body, ['license_type', 'usage_scope', 'checked_at', 'restriction_note', 'review_status', 'reason', 'expected_updated_at'])) errors.push(fe(k, 'extra_forbidden', '허용되지 않는 필드입니다'))
      for (const f of ['license_type', 'usage_scope', 'restriction_note'])
        if (f in body && (typeof body[f] !== 'string' || (body[f] as string).trim() === '')) errors.push(fe(f, 'invalid', '빈 값은 허용되지 않습니다'))
      if ('checked_at' in body && !isDate(body.checked_at)) errors.push(fe('checked_at', 'invalid_date', 'checked_at 은(는) YYYY-MM-DD 날짜여야 합니다'))
      if ('review_status' in body && !['PENDING_REVIEW', 'RESTRICTED_USE', 'APPROVED', 'PROHIBITED'].includes(body.review_status as string)) errors.push(fe('review_status', 'invalid', '허용되지 않는 값입니다'))
      if (typeof body.reason !== 'string' || body.reason.trim() === '') errors.push(fe('reason', 'required', '정정 사유를 입력해 주세요'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      const changed = ['license_type', 'usage_scope', 'checked_at', 'restriction_note', 'review_status'].filter((k) => k in body && body[k] !== (s as unknown as Obj)[k])
      if (changed.length === 0) return fail(route, err(400, 'VALIDATION_FAILED', '변경된 항목이 없습니다', [fe('reason', 'no_change', '변경된 항목이 없습니다')]))
      for (const k of changed) (s as unknown as Obj)[k] = body[k]
      s.updated_at = '2027-10-20T03:00:00+00:00'
      if (fake.loseNextWriteResponse) {
        fake.loseNextWriteResponse = false
        return route.abort('connectionreset')
      }
      return json(route, 200, s)
    }

    // ---- market risks
    if (path === '/market-risks' && req.method() === 'GET') {
      if (!has('MARKET_RISK_VIEW')) return denied(route)
      const q = url.searchParams
      let rows = fake.risks.filter((r) => r.cancelled_at === null)
      if (q.get('crop_id')) rows = rows.filter((r) => r.crop_id === q.get('crop_id'))
      if (q.get('risk_level')) rows = rows.filter((r) => r.risk_level === q.get('risk_level'))
      if (q.get('crop_cycle_id')) rows = rows.filter((r) => r.crop_cycle_id === q.get('crop_cycle_id'))
      rows = [...rows].sort((a, b) => b.observed_date.localeCompare(a.observed_date))
      return json(route, 200, { items: rows.map(present), total: rows.length, limit: 100, offset: 0 })
    }
    if (path === '/market-risks' && req.method() === 'POST') {
      if (!has('MARKET_RISK_CREATE')) return denied(route)
      const errors: Array<{ field: string; code: string; message: string }> = []
      for (const k of BAD_KEYS(body, ['crop_cycle_id', 'crop_id', 'observed_date', 'market_price', 'price_source', 'price_source_id', 'internal_cost_per_kg', 'target_price', 'risk_type', 'risk_level', 'decision_action', 'note']))
        errors.push(fe(k, 'extra_forbidden', '허용되지 않는 필드입니다'))
      if (!isDate(body.observed_date)) errors.push(fe('observed_date', 'invalid_date', 'observed_date 은(는) YYYY-MM-DD 날짜여야 합니다'))
      const price = nums(body.market_price)
      if (price === null || price <= 0) errors.push(fe('market_price', 'invalid', '시장가격은 0보다 커야 합니다'))
      if (typeof body.price_source !== 'string' || body.price_source.trim() === '') errors.push(fe('price_source', 'required', '가격 출처 메모는 필수입니다'))
      if (typeof body.price_source_id !== 'string') errors.push(fe('price_source_id', 'required', '가격 출처(price_source_id)는 필수입니다'))
      if (body.risk_type !== undefined && !RISK_TYPES.includes(body.risk_type as string)) errors.push(fe('risk_type', 'invalid', '허용되지 않는 값입니다'))
      if (body.risk_level !== undefined && !LEVELS.includes(body.risk_level as string)) errors.push(fe('risk_level', 'invalid', '허용되지 않는 값입니다'))
      if (body.decision_action !== undefined && !DECISIONS.includes(body.decision_action as string)) errors.push(fe('decision_action', 'invalid', '허용되지 않는 값입니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      if (isClosed(body.observed_date as string)) return fail(route, closedErr())
      const cycle = body.crop_cycle_id ? CYCLES.find((c) => c.crop_cycle_id === body.crop_cycle_id) : null
      if (body.crop_cycle_id && !cycle) return denied(route)
      const cropId = (cycle ? cycle.crop_id : (body.crop_id as string | undefined)) ?? ''
      if (!cropId) return fail(route, err(400, 'VALIDATION_FAILED', 'crop_id 또는 crop_cycle_id가 필요합니다', [fe('crop_id', 'required', 'crop_id 또는 crop_cycle_id가 필요합니다')]))
      if (cycle && body.crop_id && body.crop_id !== cycle.crop_id) return fail(route, err(400, 'VALIDATION_FAILED', 'crop_id가 작형의 작물과 다릅니다', [fe('crop_id', 'crop_cycle_mismatch', 'crop_id가 작형의 작물과 다릅니다')]))
      const source = sourceOf(body.price_source_id as string)
      if (!source) return fail(route, err(404, 'NOT_FOUND', '가격 출처를 찾을 수 없습니다'))
      if (source.review_status === 'PROHIBITED') return fail(route, err(400, 'VALIDATION_FAILED', '사용 금지된 출처는 선택할 수 없습니다', [fe('price_source_id', 'source_prohibited', '사용 금지된 출처는 선택할 수 없습니다')]))
      const row = risk({
        risk_id: `90000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`,
        crop_id: cropId,
        crop_cycle_id: (body.crop_cycle_id as string | undefined) ?? null,
        observed_date: body.observed_date as string,
        market_price: price ?? 0,
        price_source: (body.price_source as string).trim(),
        price_source_id: body.price_source_id as string,
        internal_cost_per_kg: nums(body.internal_cost_per_kg),
        target_price: nums(body.target_price),
        risk_type: (body.risk_type as string | undefined) ?? null,
        risk_level: (body.risk_level as string | undefined) ?? null,
        decision_action: (body.decision_action as string | undefined) ?? null,
        note: (body.note as string | undefined) ?? null,
        created_by: ME,
        created_at: NOW_ISO,
        updated_at: NOW_ISO,
      })
      fake.risks.push(row)
      if (row.risk_level === 'HIGH') raise(row)
      if (fake.loseNextWriteResponse) {
        fake.loseNextWriteResponse = false
        return route.abort('connectionreset')
      }
      return json(route, 201, present(row))
    }
    if ((m = /^\/market-risks\/([^/]+)$/.exec(path)) && req.method() === 'GET') {
      if (!has('MARKET_RISK_VIEW')) return denied(route)
      const r = fake.risks.find((x) => x.risk_id === m![1])
      if (!r) return denied(route)
      return json(route, 200, present(r))
    }
    if ((m = /^\/market-risks\/([^/]+)$/.exec(path)) && req.method() === 'PATCH') {
      if (!has('MARKET_RISK_CREATE')) return denied(route)
      const r = fake.risks.find((x) => x.risk_id === m![1])
      if (!r) return denied(route)
      const errors: Array<{ field: string; code: string; message: string }> = []
      for (const k of BAD_KEYS(body, ['risk_level', 'decision_action', 'note', 'market_price', 'price_source_id', 'reason'])) errors.push(fe(k, 'extra_forbidden', '허용되지 않는 필드입니다'))
      if (typeof body.reason !== 'string' || body.reason.trim() === '') errors.push(fe('reason', 'required', '정정 사유를 입력해 주세요'))
      if ('risk_level' in body && !LEVELS.includes(body.risk_level as string)) errors.push(fe('risk_level', 'invalid', '허용되지 않는 값입니다'))
      if ('decision_action' in body && body.decision_action !== null && !DECISIONS.includes(body.decision_action as string)) errors.push(fe('decision_action', 'invalid', '허용되지 않는 값입니다'))
      if ('market_price' in body && (nums(body.market_price) === null || (nums(body.market_price) as number) <= 0)) errors.push(fe('market_price', 'invalid', '시장가격은 0보다 커야 합니다'))
      if (errors.length) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors))
      if (isClosed(r.observed_date)) return fail(route, closedErr())
      if (r.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 기록은 수정할 수 없습니다.'))
      if ('price_source_id' in body && body.price_source_id !== r.price_source_id) {
        const s = sourceOf(body.price_source_id as string)
        if (!s) return fail(route, err(404, 'NOT_FOUND', '가격 출처를 찾을 수 없습니다'))
        if (s.review_status === 'PROHIBITED') return fail(route, err(400, 'VALIDATION_FAILED', '사용 금지된 출처는 선택할 수 없습니다', [fe('price_source_id', 'source_prohibited', '사용 금지된 출처는 선택할 수 없습니다')]))
      }
      const cur = r as unknown as Obj
      const changed = ['risk_level', 'decision_action', 'note', 'market_price', 'price_source_id'].filter((k) => k in body && body[k] !== cur[k])
      if (changed.length === 0) return fail(route, err(400, 'VALIDATION_FAILED', '변경된 항목이 없습니다', [fe('reason', 'no_change', '변경된 항목이 없습니다')]))
      const before = r.risk_level
      for (const k of changed) cur[k] = body[k]
      r.updated_at = '2027-10-20T03:00:00+00:00'
      if (before !== 'HIGH' && r.risk_level === 'HIGH') raise(r)
      if (fake.loseNextWriteResponse) {
        fake.loseNextWriteResponse = false
        return route.abort('connectionreset')
      }
      return json(route, 200, present(r))
    }
    if ((m = /^\/market-risks\/([^/]+)\/cancel$/.exec(path)) && req.method() === 'POST') {
      if (!has('MARKET_RISK_CREATE')) return denied(route)
      const r = fake.risks.find((x) => x.risk_id === m![1])
      if (!r) return denied(route)
      if (typeof body.reason !== 'string' || body.reason.trim() === '') return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', [fe('reason', 'required', '취소 사유를 입력해 주세요')]))
      if (isClosed(r.observed_date)) return fail(route, closedErr())
      if (r.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 기록입니다.'))
      r.cancelled_at = '2027-10-20T03:00:00+00:00'
      r.cancelled_by = ME
      r.cancel_reason = body.reason.trim()
      return json(route, 200, present(r))
    }
    return fail(route, err(404, 'NOT_FOUND', 'fake: no such endpoint ' + key))
  })
  return fake
}
