// Network-boundary fake of the nav-menu API for the MOCK-mode E2E (WO-010).
// It follows API spec Core v1.26 section 14.2 (GET open to every login; POST/PATCH/deactivate need NAV_MENU_MANAGE)
// and GET /auth/me (ADR-0162) answering with the DDL 18 seed permission sets of the chosen role(s) (support/seedPermissions.ts). The real backend run is a separate spec set
// (menu/real, see RESULT-WO-010). Login itself still uses the in-repo mock auth adapter (VITE_API_MOCK=1).
import { meContract } from './meContract'
import type { Page, Route } from '@playwright/test'
import { SEED_PERMISSIONS } from './seedPermissions'

export type RoleCode =
  | 'FARM_OWNER'
  | 'SYS_ADMIN'
  | 'FARM_MANAGER'
  | 'FIELD_WORKER'
  | 'SALES_MANAGER'
  | 'ACCOUNT_MANAGER'
  | 'CONSULTANT'

export interface FakeItem {
  nav_menu_id: string
  parent_id: string | null
  menu_key: string
  icon: string | null
  screen_prefix: string | null
  sort_order: number
  is_active: boolean
  permission_code: string | null
  created_at: string
  updated_at: string
  deactivated_at: string | null
  deactivated_by: string | null
  deactivate_reason: string | null
}

/** DDL 12 seed (7 groups, 25 children) + DDL 17 row (SCR-MASTER-05) = 26 children. */
const GROUPS: Array<[string, string, Array<[string, string]>]> = [
  ['홈', '🏠', [['SCR-HOME', '홈'], ['SCR-NOTIF', '알림']]],
  ['영농관리', '🌱', [['SCR-FIELD', '필지 관리'], ['SCR-CYCLE', '작형 관리'], ['SCR-PLAN', '영농계획'], ['SCR-WORK', '작업 관리'], ['SCR-GROW', '생육 관리'], ['SCR-PEST', '병해충 관리'], ['SCR-DISASTER', '재해 관리']]],
  ['생산관리', '📦', [['SCR-MATERIAL', '자재 관리'], ['SCR-LABOR', '인력 관리'], ['SCR-EQUIP', '장비 관리'], ['SCR-HARV', '수확 관리'], ['SCR-QUAL', '품질 관리'], ['SCR-STORE', '저장 관리']]],
  ['판매·정산', '💰', [['SCR-SALE', '판매 관리'], ['SCR-SETTLE', '정산 관리'], ['SCR-RISK', '시장위험']]],
  ['경영관리', '📈', [['SCR-COST', '비용 관리'], ['SCR-PROFIT', '손익 분석']]],
  ['기준정보관리', '📋', [['SCR-MASTER', '기준정보 코드 관리'], ['SCR-ACCOUNT', '계정/권한 관리'], ['SCR-AUTHROLE', '사용자·권한'], ['SCR-CLOSE', '마감 관리'], ['SCR-MASTER-05', 'OTP 발송 사업자']]],
  ['설정', '⚙', [['SCR-MENU', '메뉴 관리']]],
]

const NOW = '2026-11-19T00:00:00+00:00'
let counter = 0
const newId = () => `00000000-0000-4000-8000-${String(++counter).padStart(12, '0')}`

export function seedItems(): FakeItem[] {
  const out: FakeItem[] = []
  GROUPS.forEach(([name, icon, kids], gi) => {
    const gid = newId()
    out.push(row({ nav_menu_id: gid, parent_id: null, menu_key: name, icon, sort_order: gi + 1 }))
    kids.forEach(([prefix, label], ci) =>
      out.push(row({ nav_menu_id: newId(), parent_id: gid, menu_key: label, screen_prefix: prefix, sort_order: ci + 1 })),
    )
  })
  return out
}

function row(p: Partial<FakeItem>): FakeItem {
  return {
    nav_menu_id: '',
    parent_id: null,
    menu_key: '',
    icon: null,
    screen_prefix: null,
    sort_order: 0,
    is_active: true,
    permission_code: null,
    created_at: NOW,
    updated_at: NOW,
    deactivated_at: null,
    deactivated_by: null,
    deactivate_reason: null,
    ...p,
  }
}

/** role_data_scope seed values as the backend returns them. */
const DATA_SCOPE: Record<RoleCode, string> = {
  FARM_OWNER: 'ALL_FARM',
  FARM_MANAGER: 'ALL_FARM',
  FIELD_WORKER: 'ASSIGNED_FIELDS',
  SALES_MANAGER: 'SALES_DATA',
  ACCOUNT_MANAGER: 'FINANCIAL_DATA',
  CONSULTANT: 'READ_ONLY',
  SYS_ADMIN: 'ALL_FARM',
}

const MANAGERS: RoleCode[] = ['FARM_OWNER', 'SYS_ADMIN']

export interface Fake {
  items: FakeItem[]
  /** Every request the fake saw: `METHOD path`. */
  calls: string[]
  /** Next write of this kind fails with the given status/body (one shot). */
  failNext: { status: number; body: unknown } | null
  /** GET /auth/me fails: 'network' aborts the request, 500 answers with the standard error body; null = healthy. */
  meFails: 'network' | 500 | null
}

export interface FakeMembership {
  farm_business_id: string
  farm_name: string
  role_code: RoleCode
}

export interface FakeOptions {
  role: RoleCode
  items?: FakeItem[]
  /** Overrides the single default farm (`role`): several farms, two roles in one farm, or [] for no affiliation. */
  memberships?: FakeMembership[]
  /** Initial value of `fake.meFails`. */
  meFails?: 'network' | 500
  displayName?: string
  /** The user is the platform SYS_ADMIN (primary_role_code); default: any membership (or `role` when there is none) is SYS_ADMIN. */
  platformAdmin?: boolean
  /** ADR-0179 decision 2: the account type every membership of /auth/me carries (default INDIVIDUAL_FARMER; FARM_STARTUP_PREP = preparation account). */
  businessType?: string
}

function err(status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) {
  return { status, body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() } }
}

function tree(items: FakeItem[]) {
  const active = items.filter((i) => i.is_active && !i.deactivated_at)
  const sort = (a: FakeItem, b: FakeItem) => a.sort_order - b.sort_order || a.menu_key.localeCompare(b.menu_key)
  const groups = active.filter((i) => i.parent_id === null).sort(sort)
  return { items: groups.map((g) => ({ ...g, children: active.filter((c) => c.parent_id === g.nav_menu_id).sort(sort) })) }
}

export async function installFakeBackend(page: Page, opts: FakeOptions): Promise<Fake> {
  const fake: Fake = { items: opts.items ?? seedItems(), calls: [], failNext: null, meFails: opts.meFails ?? null }
  const can = MANAGERS.includes(opts.role)

  const json = (route: Route, status: number, body: unknown) =>
    route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)

  const memberships: FakeMembership[] = opts.memberships ?? [{ farm_business_id: 'farm-1', farm_name: '무안 영농조합 1농장', role_code: opts.role }]
  await page.route('**/api/v1/auth/me', async (route) => {
    fake.calls.push('GET /auth/me')
    if (fake.meFails === 'network') return route.abort('failed')
    if (fake.meFails === 500) return fail(route, err(500, 'INTERNAL_ERROR', '서버 오류'))
    return json(route, 200, {
      user: { app_user_id: '00000000-0000-4000-8000-0000000000f1', user_id: 'farmer01', display_name: opts.displayName ?? '김농부', status: 'ACTIVE', primary_role_code: meContract([...memberships.map((m) => m.role_code), ...(memberships.length === 0 ? [opts.role] : [])], opts.platformAdmin).primary_role_code },
      global_permissions: meContract([...memberships.map((m) => m.role_code), ...(memberships.length === 0 ? [opts.role] : [])], opts.platformAdmin).global_permissions,
      memberships: memberships.map((m) => ({
        farm_business_id: m.farm_business_id,
        farm_name: m.farm_name,
        business_type: opts.businessType ?? 'INDIVIDUAL_FARMER',
        role_code: m.role_code,
        data_scope: DATA_SCOPE[m.role_code],
        permissions: SEED_PERMISSIONS[m.role_code],
      })),
    })
  })

  await page.route('**/api/v1/nav-menu-items**', async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    fake.calls.push(`${req.method()} ${path}`)
    if (req.method() === 'GET') return json(route, 200, tree(fake.items))
    if (!can) return fail(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))
    if (fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    const body = (req.postDataJSON() ?? {}) as Record<string, unknown>
    const m = /^\/nav-menu-items\/([^/]+)(\/deactivate)?$/.exec(path)

    if (req.method() === 'POST' && path === '/nav-menu-items') {
      const parent = (body.parent_id as string | null | undefined) ?? null
      if (typeof body.menu_key !== 'string' || body.menu_key.trim() === '')
        return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', [{ field: 'menu_key', code: 'required', message: '필수 입력입니다' }]))
      const dup = fake.items.some((i) => i.is_active && i.parent_id === parent && i.menu_key === body.menu_key)
      if (dup)
        return fail(route, err(400, 'VALIDATION_FAILED', '같은 위치에 같은 이름의 활성 메뉴가 이미 있습니다', [{ field: 'menu_key', code: 'duplicate', message: '같은 위치에 같은 이름의 활성 메뉴가 이미 있습니다' }]))
      const created = row({
        nav_menu_id: newId(),
        parent_id: parent,
        menu_key: body.menu_key,
        icon: (body.icon as string | undefined) ?? null,
        screen_prefix: (body.screen_prefix as string | undefined) ?? null,
        sort_order: Number(body.sort_order),
        permission_code: (body.permission_code as string | undefined) ?? null,
      })
      fake.items.push(created)
      return json(route, 201, created)
    }
    if (req.method() === 'PATCH' && m) {
      const target = fake.items.find((i) => i.nav_menu_id === m[1])
      if (!target) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (!target.is_active) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 사용중지된 메뉴입니다'))
      if (m[2]) {
        const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
        if (!reason) return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', [{ field: 'reason', code: 'required', message: '사유는 필수입니다' }]))
        target.is_active = false
        target.deactivated_at = NOW
        target.deactivate_reason = reason
        return json(route, 200, target)
      }
      if ('parent_id' in body) return fail(route, err(400, 'VALIDATION_FAILED', 'parent_id는 수정할 수 없습니다', [{ field: 'parent_id', code: 'not_editable', message: 'parent_id는 수정할 수 없습니다' }]))
      Object.assign(target, body)
      return json(route, 200, target)
    }
    return fail(route, err(404, 'NOT_FOUND', 'fake: no such endpoint'))
  })
  return fake
}
