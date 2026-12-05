// @trace FR-AUTH-13 FR-AUTH-04 FR-MENU-01
// WO-111b (ADR-0171): /auth/me carries user.primary_role_code (ADR-0170 #3) and global_permissions. can() = active farm codes UNION global codes;
// a farm-bound code still needs an active farm. No TC- prefix: supporting evidence for the shell, claims no defined case.
import { createPinia, setActivePinia } from 'pinia'
import { ApiError } from '@/api'
import { parseMe } from '@/shell/me'
import { useAccessStore } from '@/shell/access'
import { useAuthStore } from '@/stores/auth'

const GLOBAL = ['AUTH_ROLE_GRANT', 'CODE_MASTER_VIEW', 'NAV_MENU_MANAGE', 'OTP_PROVIDER_MANAGE']

function me(opts: { primary?: string | null; global?: unknown; memberships?: unknown[] }) {
  const user: Record<string, unknown> = { app_user_id: 'u1', user_id: 'admin01', display_name: '관리자', status: 'ACTIVE' }
  if (opts.primary !== undefined) user.primary_role_code = opts.primary
  const body: Record<string, unknown> = { user, memberships: opts.memberships ?? [] }
  if (opts.global !== undefined) body.global_permissions = opts.global
  return body
}
const ms = (farm: string, role: string, permissions: string[]) => ({ farm_business_id: farm, farm_name: `농가 ${farm}`, role_code: role, data_scope: 'ALL_FARM', permissions })

function setup(answer: unknown) {
  setActivePinia(createPinia())
  const auth = useAuthStore()
  auth.bindClient({
    get: async () => {
      if (answer instanceof Error) throw answer
      return answer
    },
  } as never)
  return useAccessStore()
}

describe('parseMe: primary_role_code and global_permissions', () => {
  it('reads both; absent fields mean no role hint and no global permission (fail-closed)', () => {
    const r = parseMe(me({ primary: 'SYS_ADMIN', global: GLOBAL }))
    expect(r.user.primary_role_code).toBe('SYS_ADMIN')
    expect(r.global_permissions).toEqual(GLOBAL)
    const old = parseMe(me({}))
    expect(old.user.primary_role_code).toBeNull()
    expect(old.global_permissions).toEqual([])
  })
  it.each([
    ['not an array', 'x'],
    ['non-string entry', [1]],
  ])('global_permissions %s is an error, never "no permission"', (_n, g) => {
    expect(() => parseMe(me({ global: g }))).toThrow()
  })
})

describe('access store with global permissions (ADR-0171)', () => {
  it('SYS_ADMIN without any farm: global codes are allowed, farm-bound codes are not, no "no affiliation"', async () => {
    const access = setup(me({ primary: 'SYS_ADMIN', global: GLOBAL }))
    await access.ensureLoaded()
    expect(access.status).toBe('ready')
    expect(access.hasMembership).toBe(false)
    expect(access.noAffiliation).toBe(false)
    expect(access.hasGlobalAccess).toBe(true)
    expect(access.isPlatformAdmin).toBe(true)
    expect(access.can('NAV_MENU_MANAGE')).toBe(true)
    expect(access.can('CODE_MASTER_VIEW')).toBe(true)
    expect(access.can('FIELD_VIEW')).toBe(false) // farm-bound: needs an active farm (ADR-0163)
    expect(access.can('ACCOUNT_MANAGE')).toBe(false)
    expect(access.canInActiveFarm('NAV_MENU_MANAGE')).toBe(false)
    expect(access.activeFarm).toBeNull()
  })

  it('SYS_ADMIN with a farm: farm codes of the active farm UNION global codes', async () => {
    const access = setup(me({ primary: 'SYS_ADMIN', global: GLOBAL, memberships: [ms('f1', 'SYS_ADMIN', ['ACCOUNT_CREATE'])] }))
    await access.ensureLoaded()
    expect(access.noAffiliation).toBe(false)
    expect(access.can('ACCOUNT_CREATE')).toBe(true)
    expect(access.can('OTP_PROVIDER_MANAGE')).toBe(true)
    expect(access.canInActiveFarm('ACCOUNT_CREATE')).toBe(true)
    expect(access.can('FIELD_VIEW')).toBe(false)
  })

  it('an ordinary role (global_permissions []): unchanged; without a membership the notice stays', async () => {
    const owner = setup(me({ primary: 'FARM_OWNER', global: [], memberships: [ms('f1', 'FARM_OWNER', ['NAV_MENU_MANAGE', 'FIELD_VIEW'])] }))
    await owner.ensureLoaded()
    expect(owner.isPlatformAdmin).toBe(false)
    expect(owner.hasGlobalAccess).toBe(false)
    expect(owner.can('FIELD_VIEW')).toBe(true)
    expect(owner.can('OTP_PROVIDER_MANAGE')).toBe(false)

    const none = setup(me({ primary: 'FARM_OWNER', global: [], memberships: [] }))
    await none.ensureLoaded()
    expect(none.noAffiliation).toBe(true)
    expect(none.can('NAV_MENU_MANAGE')).toBe(false)
  })

  it('a role row alone does not make a platform administrator: only primary_role_code does', async () => {
    const access = setup(me({ primary: 'FARM_OWNER', global: [], memberships: [ms('f1', 'SYS_ADMIN', [])] }))
    await access.ensureLoaded()
    expect(access.isPlatformAdmin).toBe(false)
  })

  it('/auth/me failure: nothing is granted (fail-closed), not even the global codes', async () => {
    const access = setup(new ApiError(500, 'INTERNAL_ERROR', '서버 오류', [], 'c'))
    await access.ensureLoaded()
    expect(access.status).toBe('error')
    expect(access.can('NAV_MENU_MANAGE')).toBe(false)
    expect(access.isPlatformAdmin).toBe(false)
    expect(access.hasGlobalAccess).toBe(false)
    expect(access.noAffiliation).toBe(false) // an error is not "no affiliation": the shell shows the retry banner instead
  })
})
