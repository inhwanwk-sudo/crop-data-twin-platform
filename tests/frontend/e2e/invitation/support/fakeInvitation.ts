// Network-boundary fake of the invitation API for the MOCK-mode E2E of WO-117 (SCR-ACCOUNT-03 / SCR-ACCOUNT-04).
// It follows API spec Core v1.26 section 14 and the behaviour of the real backend recorded in RESULT-WO-106/106c:
//   * POST/GET /farm-businesses/{id}/invitations need ACCOUNT_INVITE in that farm; only FARM_OWNER/SYS_ADMIN may offer all 5
//     roles, anybody else FIELD_WORKER/CONSULTANT (403 field_errors invited_role_code, ADR-0169 #3); same number PENDING -> 409 CONFLICT
//   * accept/decline: only the invitee (verified number), PENDING only, a PENDING row past expires_at becomes EXPIRED + 409
//     "초대가 만료되었습니다" (ADR-0072), other states 409 "이미 처리된 초대입니다(STATUS)", unknown id 404
//   * cancel: sender only (403), reason required (400 field_errors reason), PENDING/EXPIRED only (409)
//   * the phone number in every response is masked.
// GET /auth/me and /nav-menu-items are served here too (memberships grow when the viewer accepts an invitation).
// MOCK: there is NO "received invitations" API and NO GET /invitations/{id} (PD-106 #3), and SYS_ADMIN has no ACCOUNT_INVITE
// seed (PD-106 #2); the supervision list is served only when `sysAdminCanList` is set (spec 0.12: "전체 조회로 확장").
import { meContract } from '../../menu/support/meContract'
import type { Page, Route } from '@playwright/test'
import { seedItems, type FakeItem, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export interface Inv {
  invitation_id: string
  farm_business_id: string
  invited_phone_number: string
  invited_role_code: string
  invited_by: string | null
  status: 'PENDING' | 'ACCEPTED' | 'DECLINED' | 'EXPIRED' | 'CANCELLED'
  invited_at: string
  expires_at: string
  responded_at: string | null
}

export const FARM_1 = 'farm-1'
export const FARM_2 = 'farm-2'
export const OWNER_ID = '00000000-0000-4000-8000-0000000000f1'
export const MANAGER_ID = '00000000-0000-4000-8000-0000000000f3'
export const INVITEE_ID = '00000000-0000-4000-8000-0000000000f2'
const FARM_NAMES: Record<string, string> = { [FARM_1]: '무안 영농조합 1농장', [FARM_2]: '무안 영농조합 2농장' }
const DATA_SCOPE: Record<RoleCode, string> = {
  FARM_OWNER: 'ALL_FARM',
  FARM_MANAGER: 'ALL_FARM',
  FIELD_WORKER: 'ASSIGNED_FIELDS',
  SALES_MANAGER: 'SALES_DATA',
  ACCOUNT_MANAGER: 'FINANCIAL_DATA',
  CONSULTANT: 'READ_ONLY',
  SYS_ADMIN: 'ALL_FARM',
}
const PHONE_RE = /^010-?(\d{4})-?(\d{4})$/
const ALL_ROLES = ['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT']

export interface Store {
  items: Inv[]
  /** Every request the fake saw: `METHOD path`. */
  calls: string[]
  /** Bodies of the write calls, keyed `METHOD path`. */
  bodies: Record<string, unknown[]>
  /** Full URLs (path + query) of every request. */
  urls: string[]
  /** Fake clock: expiry is judged against this (ISO). */
  now: string
}

let seq = 0
export function newStore(items: Inv[] = []): Store {
  return { items, calls: [], bodies: {}, urls: [], now: '2026-11-19T09:00:00+00:00' }
}

export function inv(p: Partial<Inv> = {}): Inv {
  seq += 1
  return {
    invitation_id: `1a000000-0000-4000-8000-${String(seq).padStart(12, '0')}`,
    farm_business_id: FARM_1,
    invited_phone_number: '010-****-1234',
    invited_role_code: 'FIELD_WORKER',
    invited_by: OWNER_ID,
    status: 'PENDING',
    invited_at: '2026-11-18T09:00:00+00:00',
    expires_at: '2026-11-24T09:00:00+00:00',
    responded_at: null,
    ...p,
  }
}

export interface FakeMembership {
  farm_business_id: string
  role_code: RoleCode
}

export interface FakeOptions {
  store: Store
  role?: RoleCode
  /** Overrides the single default membership (FARM_1, `role`); [] = no affiliation. */
  memberships?: FakeMembership[]
  appUserId?: string
  displayName?: string
  /** Invitee identity: false = the logged-in user's verified number is NOT the invited one (403). Default true. */
  numberMatches?: boolean
  /** SYS_ADMIN may list invitations of every account (spec 0.12). Default false = real backend today (403). */
  sysAdminCanList?: boolean
  /** Extra leaf (screen_prefix SCR-ACCOUNT-03) in the Sidebar tree: the nav_menu seed has no '초대' row yet. */
  navLeaf?: boolean
}

export interface Fake {
  /** Next invitation write fails with this answer (one shot). */
  failNext: { status: number; body: unknown } | null
  /** accept/decline abort at the network level while true. */
  networkDown: boolean
  memberships: FakeMembership[]
}

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})

function navTree(withLeaf: boolean) {
  const items: FakeItem[] = seedItems()
  if (withLeaf) {
    const group = items.find((i) => i.parent_id === null && i.menu_key === '기준정보관리')!
    items.push({
      ...items[0],
      nav_menu_id: '00000000-0000-4000-8000-00000000a003',
      parent_id: group.nav_menu_id,
      menu_key: '사용자 초대',
      icon: null,
      screen_prefix: 'SCR-ACCOUNT-03',
      sort_order: 90,
    })
  }
  const sort = (a: FakeItem, b: FakeItem) => a.sort_order - b.sort_order
  const groups = items.filter((i) => i.parent_id === null).sort(sort)
  return { items: groups.map((g) => ({ ...g, children: items.filter((c) => c.parent_id === g.nav_menu_id).sort(sort) })) }
}

export async function installFakeInvitation(page: Page, opts: FakeOptions): Promise<Fake> {
  const { store } = opts
  const role = opts.role ?? 'FARM_OWNER'
  const viewerId = opts.appUserId ?? OWNER_ID
  const fake: Fake = {
    failNext: null,
    networkDown: false,
    memberships: (opts.memberships ?? [{ farm_business_id: FARM_1, role_code: role }]).map((m) => ({ ...m })),
  }
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const holds = (farm: string, code: string) => fake.memberships.some((m) => m.farm_business_id === farm && SEED_PERMISSIONS[m.role_code].includes(code))
  const isSysAdmin = () => fake.memberships.some((m) => m.role_code === 'SYS_ADMIN')
  const roleIn = (farm: string) => fake.memberships.filter((m) => m.farm_business_id === farm).map((m) => m.role_code)
  const view = (i: Inv): Inv => {
    // a PENDING row past its expiry reads EXPIRED (nothing is written on a list)
    const expired = i.status === 'PENDING' && Date.parse(store.now) > Date.parse(i.expires_at)
    return { ...i, status: expired ? 'EXPIRED' : i.status }
  }
  const note = (method: string, path: string, body?: unknown) => {
    const key = `${method} ${path}`
    store.calls.push(key)
    if (body !== undefined) (store.bodies[key] ??= []).push(body)
  }

  await page.route('**/api/v1/auth/me', async (route) => {
    store.calls.push('GET /auth/me')
    return json(route, 200, {
      user: { app_user_id: viewerId, user_id: 'farmer01', display_name: opts.displayName ?? '김농부', status: 'ACTIVE', primary_role_code: meContract(fake.memberships.map((m) => m.role_code)).primary_role_code },
      global_permissions: meContract(fake.memberships.map((m) => m.role_code)).global_permissions,
      memberships: fake.memberships.map((m) => ({
        farm_business_id: m.farm_business_id,
        farm_name: FARM_NAMES[m.farm_business_id] ?? m.farm_business_id,
        role_code: m.role_code,
        data_scope: DATA_SCOPE[m.role_code],
        permissions: SEED_PERMISSIONS[m.role_code],
      })),
    })
  })
  await page.route('**/api/v1/nav-menu-items**', (route) => json(route, 200, navTree(opts.navLeaf !== false)))

  await page.route('**/api/v1/farm-businesses**', async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    store.urls.push(path + url.search)
    const m = /^\/farm-businesses\/([^/]+)\/invitations$/.exec(path)
    if (!m) {
      if (req.method() === 'GET' && path === '/farm-businesses') {
        note('GET', path)
        if (!isSysAdmin()) return fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
        return json(route, 200, {
          items: [FARM_1, FARM_2].map((id) => ({ farm_business_id: id, business_name: FARM_NAMES[id], business_type: 'FARM_OWNER_OPERATOR', is_active: true })),
        })
      }
      return fail(route, err(404, 'NOT_FOUND', 'fake: no such endpoint'))
    }
    const farm = m[1]
    note(req.method(), `/farm-businesses/{id}/invitations`, req.method() === 'POST' ? req.postDataJSON() : undefined)
    const allowed = holds(farm, 'ACCOUNT_INVITE') || (isSysAdmin() && opts.sysAdminCanList === true && req.method() === 'GET')
    if (!allowed) return fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
    if (req.method() === 'GET') {
      const rows = store.items.filter((i) => i.farm_business_id === farm).map(view).sort((a, b) => b.invited_at.localeCompare(a.invited_at))
      return json(route, 200, { items: rows })
    }
    if (fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    const body = (req.postDataJSON() ?? {}) as Record<string, unknown>
    const phone = typeof body.invited_phone_number === 'string' ? PHONE_RE.exec(body.invited_phone_number.trim()) : null
    if (!phone)
      return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', [{ field: 'invited_phone_number', code: 'invalid', message: '휴대폰번호는 010-XXXX-XXXX 형식이어야 합니다' }]))
    const rc = body.invited_role_code
    if (typeof rc !== 'string' || !ALL_ROLES.includes(rc))
      return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', [{ field: 'invited_role_code', code: 'invalid', message: '초대할 수 없는 역할입니다' }]))
    const full = roleIn(farm).some((r) => r === 'FARM_OWNER' || r === 'SYS_ADMIN')
    if (!full && !['FIELD_WORKER', 'CONSULTANT'].includes(rc))
      return fail(route, err(403, 'PERMISSION_DENIED', '이 역할로는 해당 역할을 초대할 수 없습니다', [{ field: 'invited_role_code', code: 'role_not_allowed_for_inviter', message: 'FIELD_WORKER·CONSULTANT만 초대할 수 있습니다' }]))
    const masked = `010-****-${phone[2]}`
    if (store.items.some((i) => i.farm_business_id === farm && i.invited_phone_number === masked && view(i).status === 'PENDING'))
      return fail(route, err(409, 'CONFLICT', '같은 번호의 대기 중인 초대가 있습니다', [{ field: 'invited_phone_number', code: 'pending_exists', message: '이미 대기 중인 초대가 있습니다' }]))
    const created = inv({ farm_business_id: farm, invited_phone_number: masked, invited_role_code: rc, invited_by: viewerId, invited_at: store.now, expires_at: new Date(Date.parse(store.now) + 6 * 86400000).toISOString() })
    store.items.push(created)
    return json(route, 201, created)
  })

  await page.route('**/api/v1/invitations/**', async (route) => {
    const req = route.request()
    const path = new URL(req.url()).pathname.replace('/api/v1', '')
    const m = /^\/invitations\/([^/]+)\/(accept|decline|cancel)$/.exec(path)
    if (!m) return fail(route, err(404, 'NOT_FOUND', 'fake: no such endpoint'))
    const [, id, action] = m
    const body = (req.postDataJSON() ?? undefined) as Record<string, unknown> | undefined
    note(req.method(), `/invitations/{id}/${action}`, body ?? {})
    if (fake.networkDown && action !== 'cancel') return route.abort('failed')
    if (fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    const row = store.items.find((i) => i.invitation_id === id)
    if (action === 'cancel') {
      if (!row) return fail(route, err(404, 'NOT_FOUND', 'resource not found'))
      if (!holds(row.farm_business_id, 'ACCOUNT_INVITE')) return fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
      if (row.invited_by !== viewerId) return fail(route, err(403, 'PERMISSION_DENIED', '초대를 발송한 사용자만 회수할 수 있습니다'))
      const reason = typeof body?.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', [{ field: 'reason', code: 'required', message: '사유는 필수입니다' }]))
      const st = view(row).status
      if (st !== 'PENDING' && st !== 'EXPIRED') return fail(route, err(409, 'INVALID_STATE_TRANSITION', `회수할 수 없는 상태입니다(${st})`))
      row.status = 'CANCELLED'
      row.responded_at = store.now
      return json(route, 200, row)
    }
    // accept / decline: the invitee only
    if (!row) return fail(route, err(404, 'NOT_FOUND', 'resource not found'))
    if (opts.numberMatches === false) return fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
    if (row.status !== 'PENDING') return fail(route, err(409, 'INVALID_STATE_TRANSITION', `이미 처리된 초대입니다(${row.status})`))
    if (Date.parse(store.now) > Date.parse(row.expires_at)) {
      row.status = 'EXPIRED'
      return fail(route, err(409, 'INVALID_STATE_TRANSITION', '초대가 만료되었습니다'))
    }
    if (action === 'decline') {
      if (body && 'reason' in body && (typeof body.reason !== 'string' || body.reason.trim() === ''))
        return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', [{ field: 'reason', code: 'invalid', message: '사유는 1~500자여야 합니다' }]))
      row.status = 'DECLINED'
      row.responded_at = store.now
      return json(route, 200, row)
    }
    row.status = 'ACCEPTED'
    row.responded_at = store.now
    fake.memberships.push({ farm_business_id: row.farm_business_id, role_code: row.invited_role_code as RoleCode })
    return json(route, 200, { ...row, user_farm_role_id: '2b000000-0000-4000-8000-000000000001', role_code: row.invited_role_code })
  })
  return fake
}
