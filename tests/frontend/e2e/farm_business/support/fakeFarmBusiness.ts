// Network-boundary fake of the farm-business API for the MOCK-mode E2E of WO-112 (SCR-ACCOUNT-01).
// It follows the real backend as recorded in RESULT-WO-104/104b/105 (API spec Core v1.26 section 14):
//   * GET /farm-businesses: ACCOUNT_MANAGE in some account; a platform SYS_ADMIN (primary_role_code) sees every account (PD-31),
//     everybody else the accounts they belong to. GET/PATCH /farm-businesses/{id}: ACCOUNT_MANAGE in THAT account (a platform
//     SYS_ADMIN without membership gets 403: the SYS_ADMIN role holds no ACCOUNT_MANAGE seed).
//   * POST /farm-businesses: first-time users (no role) and every role except READ_ONLY (CONSULTANT, PD-26) may create; the creator
//     becomes representative + FARM_OWNER. PATCH needs a reason (400), `expected_updated_at` is the optional lock (409), a new
//     representative must be an active FARM_OWNER member and only the current representative hands over; leaving the prep type by
//     PATCH is a 409.
//   * POST .../verifications (ACCOUNT_VERIFY): SELF_DECLARATION only for a joint farming org, a joint org only CORP_REG_NO or
//     SELF_DECLARATION (400); the value is masked at once and never returned. approve/reject: not the requester (403), a self
//     declaration only by the platform SYS_ADMIN (403), PENDING only (409), reject needs a reason (400).
//   * GET /users/{id}/external-id (ACCOUNT_VERIFY): masked rows of the callers' accounts, one audit record per lookup (counted).
//     (The screen no longer calls it: WO-112c uses the lists below.)
//   * GET /farm-businesses/{id}/members (ADR-0170 #1, backend WO-112b): AUTH_ROLE_GRANT in that account, a platform SYS_ADMIN reads any account;
//     items {app_user_id, user_id, display_name, phone_number (masked), status, roles:[{user_farm_role_id, role_code, status, granted_at}]}.
//   * GET /farm-businesses/{id}/verifications (ACCOUNT_VERIFY of that account) and GET /verifications?status=PENDING (platform SYS_ADMIN only,
//     SELF_DECLARATION rows with business_name): masked value, requested_by / requested_by_user_id / requested_at, processed_*.
//   * POST /users/{id}/roles + .../revoke (AUTH_ROLE_GRANT: FARM_OWNER, SYS_ADMIN): target must be an active member (400), same
//     active role twice 409, SYS_ADMIN role only by the platform SYS_ADMIN (403), revoke needs a reason (400), twice 409.
//   * POST /farm-businesses/{id}/convert (ACCOUNT_CONVERT): body.business_type is one of the four formal types, prep accounts only.
//   * POST /users/{id}/password-reset (ACCOUNT_PASSWORD_RESET; ADR-0091 #3, ADR-0169 #1, ADR-0171 #2, ADR-0172 #1): the representative (FARM_OWNER) issues it to
//     an ACTIVE ordinary member of the SAME farm: 403 for an owner (FARM_OWNER) or SYS_ADMIN member, for a user who also belongs to another farm
//     (option `otherFarmUsers`) or who is not a member of the caller's farm; 409 for an inactive account. Response {temporary_password}, shown once.
// GET /auth/me and /nav-menu-items are served here too (memberships grow when the viewer creates an account).
import type { Page, Route } from '@playwright/test'
import { seedItems, type FakeItem, type RoleCode } from '../../menu/support/fakeBackend'
import { meContract } from '../../menu/support/meContract'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const FARM_1 = 'farm-1'
export const FARM_2 = 'farm-2'
export const FARM_3 = 'farm-3'
export const VIEWER_ID = '00000000-0000-4000-8000-0000000000f1'
export const VIEWER_LOGIN = 'farmer01'
export const MEMBER_ID = '00000000-0000-4000-8000-0000000000f2'
export const OWNER2_ID = '00000000-0000-4000-8000-0000000000f4'
export const OUTSIDER_ID = '00000000-0000-4000-8000-0000000000f9'
const NOW = '2026-11-19T09:00:00+00:00'
/** The temporary password every fake issues (tests assert it is shown once and nowhere else). */
export const TEMP_PASSWORD = 'Tmp-Zx81-Qw7e'

const DATA_SCOPE: Record<string, string> = {
  FARM_OWNER: 'ALL_FARM',
  FARM_MANAGER: 'ALL_FARM',
  FIELD_WORKER: 'ASSIGNED_FIELDS',
  SALES_MANAGER: 'SALES_DATA',
  ACCOUNT_MANAGER: 'FINANCIAL_DATA',
  CONSULTANT: 'READ_ONLY',
  SYS_ADMIN: 'ALL_FARM',
}
const FORMAL = ['INDIVIDUAL_FARMER', 'INDIVIDUAL_BUSINESS_FARMER', 'CORPORATE_FARM', 'JOINT_FARMING_ORG']
const ALL_TYPES = [...FORMAL, 'FARM_STARTUP_PREP']
const VTYPES = ['FARM_BUSINESS_REG_NO', 'BUSINESS_REG_NO', 'CORP_REG_NO', 'RESIDENT_ID', 'SELF_DECLARATION']

export interface Farm {
  farm_business_id: string
  business_name: string
  business_type: string
  is_active: boolean
  location: null
  labor_hours_per_day: number
  representative: { user_id: string | null; username: string | null; phone_number: string | null }
  verification_status: string | null
  created_at: string
  updated_at: string
}
export interface Verification {
  verification_id: string
  farm_business_id: string
  verification_type: string
  external_id_value_masked: string | null
  verification_status: 'PENDING' | 'APPROVED' | 'REJECTED'
  verified_by: string | null
  verified_at: string | null
  created_at: string
  /** Who requested it (the audit CREATE actor of the real backend). */
  requester: string
}
export interface RoleRow {
  user_farm_role_id: string
  farm_business_id: string
  app_user_id: string
  role_code: string
  granted_at: string
  granted_by: string
  revoked_at: string | null
  revoked_by: string | null
}

export interface FakeMembership {
  farm_business_id: string
  role_code: RoleCode
}

export interface FakeOptions {
  role?: RoleCode
  /** Overrides the single default membership (FARM_1, `role`); [] = no affiliation. */
  memberships?: FakeMembership[]
  /** The viewer is the platform SYS_ADMIN (primary_role_code): the API shows every account. */
  platformAdmin?: boolean
  farms?: Farm[]
  verifications?: Verification[]
  /** Login ids that are active FARM_OWNER members (valid new representatives). Default ['owner02']. */
  owners?: string[]
  displayName?: string
  /** app_user_ids of members who ALSO belong to another farm (a temporary password is refused for them, ADR-0169 #1). */
  otherFarmUsers?: string[]
}

export interface FakeMember {
  farm_business_id: string
  app_user_id: string
  user_id: string
  display_name: string
  phone_number: string
  status: 'ACTIVE' | 'INVITED' | 'REMOVED' | 'INACTIVE'
  roles: Array<{ user_farm_role_id: string; role_code: string; status: 'ACTIVE' | 'REVOKED'; granted_at: string }>
}

export interface Fake {
  /** Members per account (created on first use from the viewer's memberships + two colleagues); tests may edit it. */
  membersOf: (farmId: string) => FakeMember[]
  /** Next GET of a list endpoint fails with this answer (one shot). */
  failList: { status: number; body: unknown } | null
  farms: Farm[]
  verifications: Verification[]
  roleRows: RoleRow[]
  memberships: FakeMembership[]
  /** Every request the fake saw: `METHOD path` (query string omitted). */
  calls: string[]
  /** Full URLs (path + query) of every request. */
  urls: string[]
  /** Bodies of every write: `METHOD path`. */
  writes: Array<{ call: string; body: Record<string, unknown> }>
  /** Audit records of external-id lookups (one per permitted call). */
  lookups: number
  /** Temporary passwords issued so far: target app_user_id (the password itself is not recorded). */
  issued: string[]
  /** Next write fails with this answer (one shot). */
  failNext: { status: number; body: unknown } | null
}

let seq = 0
const uid = (p: string) => `${p}-0000-4000-8000-${String(++seq).padStart(12, '0')}`

export function farm(p: Partial<Farm> & { farm_business_id: string; business_name: string }): Farm {
  return {
    business_type: 'INDIVIDUAL_FARMER',
    is_active: true,
    location: null,
    labor_hours_per_day: 8,
    representative: { user_id: VIEWER_LOGIN, username: '김농부', phone_number: '010-****-5678' },
    verification_status: null,
    created_at: NOW,
    updated_at: NOW,
    ...p,
  }
}
export function verification(p: Partial<Verification> & { verification_id: string; farm_business_id: string }): Verification {
  return {
    verification_type: 'FARM_BUSINESS_REG_NO',
    external_id_value_masked: '***-**-*7890',
    verification_status: 'PENDING',
    verified_by: null,
    verified_at: null,
    created_at: NOW,
    requester: OWNER2_ID,
    ...p,
  }
}

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const bad = (field: string, code: string, message: string) => err(400, 'VALIDATION_FAILED', message, [{ field, code, message }])

/** DDL 12 seed tree; the screen is linked from the group row SCR-ACCOUNT (계정/권한 관리). */
function navTree() {
  const items: FakeItem[] = seedItems()
  const sort = (a: FakeItem, b: FakeItem) => a.sort_order - b.sort_order
  const groups = items.filter((i) => i.parent_id === null).sort(sort)
  return { items: groups.map((g) => ({ ...g, children: items.filter((c) => c.parent_id === g.nav_menu_id).sort(sort) })) }
}

export const maskOf = (v: string, type: string): string => {
  if (type === 'RESIDENT_ID') return '*'.repeat(v.length)
  const keep = v.length < 8 ? Math.floor(v.length / 2) : 4
  return v.slice(0, v.length - keep).replace(/[0-9A-Za-z]/g, '*') + v.slice(v.length - keep)
}

export async function installFakeFarmBusiness(page: Page, opts: FakeOptions = {}): Promise<Fake> {
  const role = opts.role ?? 'FARM_OWNER'
  const fake: Fake = {
    farms: opts.farms ?? [farm({ farm_business_id: FARM_1, business_name: '무안 영농조합 1농장' })],
    verifications: opts.verifications ?? [],
    roleRows: [],
    memberships: (opts.memberships ?? [{ farm_business_id: FARM_1, role_code: role }]).map((m) => ({ ...m })),
    calls: [],
    urls: [],
    writes: [],
    lookups: 0,
    issued: [],
    failNext: null,
    failList: null,
    membersOf: () => [],
  }
  const memberStore = new Map<string, FakeMember[]>()
  const LOGIN_OF: Record<string, string> = { [VIEWER_ID]: VIEWER_LOGIN, [MEMBER_ID]: 'member02', [OWNER2_ID]: 'owner02' }
  fake.membersOf = (farmId: string) => {
    let list = memberStore.get(farmId)
    if (!list) {
      const mine = fake.memberships.filter((m) => m.farm_business_id === farmId)
      const role = (code: string) => ({ user_farm_role_id: uid('r'), role_code: code, status: 'ACTIVE' as const, granted_at: NOW })
      list = [
        { farm_business_id: farmId, app_user_id: VIEWER_ID, user_id: VIEWER_LOGIN, display_name: '김농부', phone_number: '010-****-5678', status: 'ACTIVE', roles: mine.map((m) => role(m.role_code)) },
        { farm_business_id: farmId, app_user_id: MEMBER_ID, user_id: 'member02', display_name: '이구성', phone_number: '010-****-1234', status: 'ACTIVE', roles: [role('FIELD_WORKER')] },
        { farm_business_id: farmId, app_user_id: OWNER2_ID, user_id: 'owner02', display_name: '이대표', phone_number: '010-****-0000', status: 'ACTIVE', roles: [role('FARM_OWNER')] },
      ]
      memberStore.set(farmId, list)
    }
    return list
  }
  const owners = new Set(opts.owners ?? ['owner02'])
  const platformAdmin = opts.platformAdmin === true
  const requestedByViewer = new Set<string>()

  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const send = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)

  const roleCodesIn = (farmId: string | null) => fake.memberships.filter((m) => farmId === null || m.farm_business_id === farmId).map((m) => m.role_code)
  /** Permission codes the viewer holds in an account (any of the roles there, like /auth/me). */
  const holds = (code: string, farmId: string | null) => roleCodesIn(farmId).some((r) => (SEED_PERMISSIONS[r] ?? []).includes(code) && !(r === 'CONSULTANT' && /_(CREATE|MANAGE|VERIFY|CONVERT)$/.test(code)))
  const farmById = (id: string) => fake.farms.find((f) => f.farm_business_id === id)
  const withStatus = (f: Farm): Farm => {
    const latest = [...fake.verifications].filter((v) => v.farm_business_id === f.farm_business_id).sort((a, b) => a.created_at.localeCompare(b.created_at)).pop()
    return { ...f, verification_status: latest ? latest.verification_status : null }
  }
  const publicVerification = ({ requester: _r, ...rest }: Verification) => rest

  await page.route('**/api/v1/auth/me', async (route) => {
    fake.calls.push('GET /auth/me')
    fake.urls.push('GET /auth/me')
    return json(route, 200, {
      user: { app_user_id: VIEWER_ID, user_id: VIEWER_LOGIN, display_name: opts.displayName ?? '김농부', status: 'ACTIVE', primary_role_code: meContract(fake.memberships.map((m) => m.role_code), platformAdmin ? true : undefined).primary_role_code },
      global_permissions: meContract(fake.memberships.map((m) => m.role_code), platformAdmin ? true : undefined).global_permissions,
      memberships: fake.memberships.map((m) => ({
        farm_business_id: m.farm_business_id,
        farm_name: farmById(m.farm_business_id)?.business_name ?? m.farm_business_id,
        role_code: m.role_code,
        data_scope: DATA_SCOPE[m.role_code],
        permissions: (SEED_PERMISSIONS[m.role_code] ?? []).filter((c) => !(m.role_code === 'CONSULTANT' && /_(CREATE|MANAGE|VERIFY|CONVERT)$/.test(c))),
      })),
    })
  })
  await page.route('**/api/v1/nav-menu-items**', (route) => json(route, 200, navTree()))

  await page.route(/\/api\/v1\/(farm-businesses|users|verifications)(\/.*)?(\?.*)?$/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const method = req.method()
    fake.calls.push(`${method} ${path}`)
    fake.urls.push(`${method} ${path}${url.search}`)
    const body = (method === 'GET' ? {} : (req.postDataJSON() ?? {})) as Record<string, unknown>
    if (method !== 'GET') {
      fake.writes.push({ call: `${method} ${path}`, body })
      if (fake.failNext) {
        const f = fake.failNext
        fake.failNext = null
        return send(route, f)
      }
    }
    const denied = () => send(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
    let m: RegExpExecArray | null

    // ---- list / create
    if (path === '/farm-businesses' && method === 'GET') {
      if (!platformAdmin && !holds('ACCOUNT_MANAGE', null)) return denied()
      const q = url.searchParams.get('q')
      const bt = url.searchParams.get('business_type')
      const vs = url.searchParams.get('verification_status')
      const mine = new Set(fake.memberships.map((x) => x.farm_business_id))
      const rows = fake.farms
        .filter((f) => platformAdmin || mine.has(f.farm_business_id))
        .map(withStatus)
        .filter((f) => (!q || f.business_name.includes(q)) && (!bt || f.business_type === bt) && (!vs || f.verification_status === vs))
      return json(route, 200, { items: rows })
    }
    if (path === '/farm-businesses' && method === 'POST') {
      if (fake.memberships.length > 0 && !holds('ACCOUNT_CREATE', null)) return denied()
      const name = typeof body.business_name === 'string' ? body.business_name.trim() : ''
      if (!name) return send(route, bad('business_name', 'required', '영농경영체명을 입력해 주세요'))
      if (!ALL_TYPES.includes(String(body.business_type))) return send(route, bad('business_type', 'invalid', '허용되지 않는 유형입니다'))
      for (const k of Object.keys(body)) if (!['business_name', 'business_type', 'location', 'labor_hours_per_day', 'representative_user_id'].includes(k)) return send(route, bad(k, 'extra_forbidden', 'unknown field'))
      const created = farm({ farm_business_id: uid('f'), business_name: name, business_type: String(body.business_type), representative: { user_id: VIEWER_LOGIN, username: '김농부', phone_number: '010-****-5678' } })
      fake.farms.push(created)
      fake.memberships.push({ farm_business_id: created.farm_business_id, role_code: 'FARM_OWNER' })
      owners.add(VIEWER_LOGIN)
      return json(route, 201, withStatus(created))
    }

    // ---- lists of ADR-0170
    const failListNow = () => {
      if (!fake.failList) return null
      const f = fake.failList
      fake.failList = null
      return send(route, f)
    }
    const listItem = (v: Verification, withName: boolean) => ({
      ...publicVerification(v),
      requested_by: v.requester,
      requested_by_user_id: LOGIN_OF[v.requester] ?? 'member02',
      requested_at: v.created_at,
      processed_by: v.verified_by,
      processed_by_user_id: v.verified_by ? (LOGIN_OF[v.verified_by] ?? 'admin01') : null,
      processed_at: v.verified_at,
      ...(withName ? { business_name: farmById(v.farm_business_id)?.business_name ?? null } : {}),
    })
    if ((m = /^\/farm-businesses\/([^/]+)\/members$/.exec(path)) && method === 'GET') {
      if (!platformAdmin && !holds('AUTH_ROLE_GRANT', m[1])) return denied()
      const failed = failListNow()
      if (failed) return failed
      if (!farmById(m[1])) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      return json(route, 200, { items: fake.membersOf(m[1]).map(({ farm_business_id: _f, ...rest }) => rest) })
    }
    if ((m = /^\/farm-businesses\/([^/]+)\/verifications$/.exec(path)) && method === 'GET') {
      if (!holds('ACCOUNT_VERIFY', m[1])) return denied()
      const failed = failListNow()
      if (failed) return failed
      const rows = fake.verifications.filter((v) => v.farm_business_id === m![1]).sort((a, b) => b.created_at.localeCompare(a.created_at))
      return json(route, 200, { items: rows.map((v) => listItem(v, false)) })
    }
    if (path === '/verifications' && method === 'GET') {
      if (!platformAdmin) return denied()
      const failed = failListNow()
      if (failed) return failed
      const st = url.searchParams.get('status') ?? 'PENDING'
      return json(route, 200, { items: fake.verifications.filter((v) => v.verification_type === 'SELF_DECLARATION' && v.verification_status === st).map((v) => listItem(v, true)) })
    }

    // ---- one account
    if ((m = /^\/farm-businesses\/([^/]+)$/.exec(path))) {
      const f = farmById(m[1])
      if (!holds('ACCOUNT_MANAGE', m[1])) return denied()
      if (!f) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (method === 'GET') return json(route, 200, withStatus(f))
      if (method === 'PATCH') {
        if (typeof body.reason !== 'string' || body.reason.trim() === '') return send(route, bad('reason', 'required', '사유를 입력해 주세요'))
        if (typeof body.expected_updated_at === 'string' && body.expected_updated_at !== f.updated_at) return send(route, err(409, 'CONCURRENT_UPDATE', '다른 사용자가 먼저 수정했습니다'))
        if ('business_type' in body && body.business_type !== f.business_type && (f.business_type === 'FARM_STARTUP_PREP' || body.business_type === 'FARM_STARTUP_PREP'))
          return send(route, err(409, 'INVALID_STATE_TRANSITION', '준비 계정 유형은 PATCH로 바꿀 수 없습니다(전환은 /convert)'))
        if ('representative_user_id' in body && body.representative_user_id !== f.representative.user_id) {
          if (f.representative.user_id !== VIEWER_LOGIN) return send(route, err(403, 'PERMISSION_DENIED', '대표자 변경은 현재 대표자만 할 수 있습니다'))
          if (!owners.has(String(body.representative_user_id))) return send(route, bad('representative_user_id', 'not_active_owner', '새 대표자는 이 계정의 활성 FARM_OWNER 구성원이어야 합니다'))
          f.representative = { user_id: String(body.representative_user_id), username: '이대표', phone_number: '010-****-0000' }
        }
        if (typeof body.business_name === 'string') f.business_name = body.business_name
        f.updated_at = new Date(Date.parse(f.updated_at) + 60_000).toISOString().replace('.000Z', '+00:00')
        return json(route, 200, withStatus(f))
      }
    }
    if ((m = /^\/farm-businesses\/([^/]+)\/convert$/.exec(path)) && method === 'POST') {
      const f = farmById(m[1])
      if (!holds('ACCOUNT_CONVERT', m[1])) return denied()
      if (!f) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (!FORMAL.includes(String(body.business_type))) return send(route, bad('business_type', 'invalid', '정식 유형 중 하나여야 합니다'))
      if (f.business_type !== 'FARM_STARTUP_PREP') return send(route, err(409, 'INVALID_STATE_TRANSITION', '이미 정식 계정입니다. 전환은 준비 계정에만, 한 번만 할 수 있습니다.'))
      f.business_type = String(body.business_type)
      f.updated_at = NOW.replace('09:00', '10:00')
      return json(route, 200, withStatus(f))
    }

    // ---- verification
    if ((m = /^\/farm-businesses\/([^/]+)\/verifications$/.exec(path)) && method === 'POST') {
      const f = farmById(m[1])
      if (!holds('ACCOUNT_VERIFY', m[1])) return denied()
      if (!f) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      const t = String(body.verification_type)
      if (!VTYPES.includes(t)) return send(route, bad('verification_type', 'invalid', '허용되지 않는 검증 유형입니다'))
      if (!/^[0-9A-Za-z-]{4,30}$/.test(String(body.external_id_value ?? ''))) return send(route, bad('external_id_value', 'invalid_format', '외부식별번호 형식이 올바르지 않습니다'))
      if (t === 'SELF_DECLARATION' && f.business_type !== 'JOINT_FARMING_ORG') return send(route, bad('verification_type', 'invalid', '자기신고는 공동영농조직만 할 수 있습니다'))
      if (f.business_type === 'JOINT_FARMING_ORG' && t !== 'CORP_REG_NO' && t !== 'SELF_DECLARATION') return send(route, bad('verification_type', 'invalid', '공동영농조직은 법인등록번호 또는 자기신고로 검증합니다'))
      const v = verification({
        verification_id: uid('v'),
        farm_business_id: m[1],
        verification_type: t,
        external_id_value_masked: t === 'SELF_DECLARATION' ? null : maskOf(String(body.external_id_value), t),
        requester: VIEWER_ID,
        created_at: new Date(Date.UTC(2026, 10, 19, 9, fake.verifications.length + 1)).toISOString().replace('.000Z', '+00:00'),
      })
      fake.verifications.push(v)
      requestedByViewer.add(v.verification_id)
      return json(route, 201, publicVerification(v))
    }
    if ((m = /^\/verifications\/([^/]+)\/(approve|reject)$/.exec(path)) && method === 'POST') {
      const v = fake.verifications.find((x) => x.verification_id === m![1])
      if (!v) return denied()
      const isSelf = v.verification_type === 'SELF_DECLARATION'
      if (!(isSelf && platformAdmin) && !holds('ACCOUNT_VERIFY', v.farm_business_id)) return denied()
      if (v.requester === VIEWER_ID) return send(route, err(403, 'PERMISSION_DENIED', '요청자 본인은 검증을 승인·반려할 수 없습니다'))
      if (isSelf && !platformAdmin) return send(route, err(403, 'PERMISSION_DENIED', '비법인 조직의 자기신고는 시스템관리자(SYS_ADMIN)만 승인·반려할 수 있습니다'))
      if (v.verification_status !== 'PENDING') return send(route, err(409, 'INVALID_STATE_TRANSITION', `이미 처리된 검증입니다(${v.verification_status})`))
      if (m[2] === 'reject' && (typeof body.reason !== 'string' || body.reason.trim() === '')) return send(route, bad('reason', 'required', '반려 사유를 입력해 주세요'))
      v.verification_status = m[2] === 'approve' ? 'APPROVED' : 'REJECTED'
      v.verified_by = VIEWER_ID
      v.verified_at = NOW
      return json(route, 200, publicVerification(v))
    }
    if ((m = /^\/users\/([^/]+)\/external-id$/.exec(path)) && method === 'GET') {
      const farmIds = fake.memberships.filter((x) => holds('ACCOUNT_VERIFY', x.farm_business_id)).map((x) => x.farm_business_id)
      if (farmIds.length === 0) return denied()
      if (m[1] !== VIEWER_ID && m[1] !== MEMBER_ID && m[1] !== OWNER2_ID) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      fake.lookups += 1
      return json(route, 200, {
        app_user_id: m[1],
        user_id: m[1] === VIEWER_ID ? VIEWER_LOGIN : 'member02',
        items: fake.verifications.filter((v) => farmIds.includes(v.farm_business_id)).map((v) => ({
          verification_id: v.verification_id,
          farm_business_id: v.farm_business_id,
          verification_type: v.verification_type,
          external_id_value_masked: v.external_id_value_masked,
          verification_status: v.verification_status,
        })),
      })
    }

    // ---- temporary password (FR-AUTH-28)
    if ((m = /^\/users\/([^/]+)\/password-reset$/.exec(path)) && method === 'POST') {
      const farmIds = fake.memberships.filter((x) => holds('ACCOUNT_PASSWORD_RESET', x.farm_business_id)).map((x) => x.farm_business_id)
      if (farmIds.length === 0) return denied()
      const target = farmIds.flatMap((f) => fake.membersOf(f)).find((x) => x.app_user_id === m![1])
      if (!target) return denied()
      const active = (code: string) => target.roles.some((r) => r.role_code === code && r.status === 'ACTIVE')
      if (active('FARM_OWNER') || active('SYS_ADMIN') || (opts.otherFarmUsers ?? []).includes(target.app_user_id)) return denied()
      if (target.status !== 'ACTIVE') return send(route, err(409, 'INVALID_STATE_TRANSITION', '비활성 계정에는 임시 비밀번호를 발급할 수 없습니다'))
      fake.issued.push(target.app_user_id)
      return json(route, 200, { temporary_password: TEMP_PASSWORD })
    }

    // ---- roles
    if ((m = /^\/users\/([^/]+)\/roles$/.exec(path)) && method === 'POST') {
      const farmId = String(body.farm_business_id ?? '')
      if (!holds('AUTH_ROLE_GRANT', farmId)) return denied()
      if (!Object.keys(DATA_SCOPE).includes(String(body.role_code))) return send(route, bad('role_code', 'invalid', '허용되지 않는 역할입니다'))
      if (body.role_code === 'SYS_ADMIN' && !platformAdmin) return denied()
      const target = fake.membersOf(farmId).find((x) => x.app_user_id === m![1] && x.status === 'ACTIVE')
      if (!target) return send(route, bad('app_user_id', 'not_member', '대상 사용자가 이 계정의 활성 구성원이 아닙니다'))
      if (target.roles.some((r) => r.role_code === body.role_code && r.status === 'ACTIVE')) return send(route, err(409, 'INVALID_STATE_TRANSITION', '이미 부여된 역할입니다'))
      if (typeof body.data_scope_code === 'string' && body.data_scope_code !== DATA_SCOPE[String(body.role_code)]) return send(route, bad('data_scope_code', 'mismatch', '역할의 데이터 범위와 다릅니다'))
      const row: RoleRow = { user_farm_role_id: uid('r'), farm_business_id: farmId, app_user_id: m[1], role_code: String(body.role_code), granted_at: NOW, granted_by: VIEWER_ID, revoked_at: null, revoked_by: null }
      fake.roleRows.push(row)
      target.roles.push({ user_farm_role_id: row.user_farm_role_id, role_code: row.role_code, status: 'ACTIVE', granted_at: NOW })
      return json(route, 201, row)
    }
    if ((m = /^\/users\/([^/]+)\/roles\/([^/]+)\/revoke$/.exec(path)) && method === 'POST') {
      const found = [...memberStore.values()].flat().find((x) => x.app_user_id === m![1] && x.roles.some((r) => r.user_farm_role_id === m![2]))
      const mrole = found?.roles.find((r) => r.user_farm_role_id === m![2])
      if (!found || !mrole) return denied()
      if (!holds('AUTH_ROLE_GRANT', found.farm_business_id)) return denied()
      if (typeof body.reason !== 'string' || body.reason.trim() === '') return send(route, bad('reason', 'required', '회수 사유를 입력해 주세요'))
      if (mrole.status === 'REVOKED') return send(route, err(409, 'INVALID_STATE_TRANSITION', '이미 회수된 역할입니다'))
      mrole.status = 'REVOKED'
      const row: RoleRow = { user_farm_role_id: m![2], farm_business_id: found.farm_business_id, app_user_id: m![1], role_code: mrole.role_code, granted_at: mrole.granted_at, granted_by: VIEWER_ID, revoked_at: NOW, revoked_by: VIEWER_ID }
      fake.roleRows.push(row)
      return json(route, 200, row)
    }
    return send(route, err(404, 'NOT_FOUND', 'fake: no such endpoint'))
  })

  await page.route('**/api/v1/role-data-scopes**', async (route) => {
    fake.calls.push('GET /role-data-scopes')
    if (!holds('AUTH_ROLE_GRANT', null)) return send(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
    return json(route, 200, { items: Object.entries(DATA_SCOPE).map(([role_code, data_scope_code]) => ({ role_data_scope_id: uid('s'), role_code, data_scope_code })) })
  })
  return fake
}
