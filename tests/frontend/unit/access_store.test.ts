// @trace FR-AUTH-13 FR-AUTH-04 FR-MENU-01
// WO-010b: current user, farms and permissions come from GET /auth/me (ADR-0162), not from a probe.
import { nextTick } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import { ApiError } from '@/api'
import { parseMe } from '@/shell/me'
import { useAccessStore } from '@/shell/access'
import { useAuthStore } from '@/stores/auth'

const TOKENS = { access_token: 'a1', refresh_token: 'r1', token_type: 'Bearer' as const, expires_in: 900 }

function me(memberships: unknown[], display = '홍길동') {
  return { user: { app_user_id: 'u1', user_id: 'farmer01', display_name: display, status: 'ACTIVE' }, memberships }
}
function ms(farm: string, role: string, permissions: string[], scope = 'FARM') {
  return { farm_business_id: farm, farm_name: `농가 ${farm}`, role_code: role, data_scope: scope, permissions }
}

type Answer = unknown | Error
function setup(...answers: Answer[]) {
  setActivePinia(createPinia())
  const auth = useAuthStore()
  const calls: string[] = []
  let i = 0
  auth.bindClient({
    get: async (path: string) => {
      calls.push(path)
      const a = answers[Math.min(i++, answers.length - 1)]
      if (a instanceof Error) throw a
      return a
    },
  } as never)
  const access = useAccessStore()
  return { auth, access, calls }
}
const flush = async () => {
  for (let n = 0; n < 5; n++) await nextTick()
}

describe('parseMe (strict: anything unexpected is an error, never a guess)', () => {
  it('parses user and memberships', () => {
    const r = parseMe(me([ms('f1', 'FARM_OWNER', ['NAV_MENU_MANAGE'])]))
    expect(r.user.display_name).toBe('홍길동')
    expect(r.memberships).toEqual([
      { farm_business_id: 'f1', farm_name: '농가 f1', business_type: null, role_code: 'FARM_OWNER', data_scope: 'FARM', permissions: ['NAV_MENU_MANAGE'] }, // WO-330: business_type (ADR-0179), null when absent
    ])
  })
  it('accepts an empty memberships array (no affiliation)', () => {
    expect(parseMe(me([])).memberships).toEqual([])
  })
  it.each([
    ['null', null],
    ['no user', { memberships: [] }],
    ['memberships not an array', { user: me([]).user, memberships: {} }],
    ['membership without role_code', me([{ farm_business_id: 'f', farm_name: 'n', data_scope: 'FARM', permissions: [] }])],
    ['permissions not strings', me([ms('f', 'FARM_OWNER', [1 as never])])],
  ])('rejects a malformed body: %s', (_n, body) => {
    expect(() => parseMe(body)).toThrow()
  })
})

describe('access store (GET /auth/me)', () => {
  it('is fail-closed before anything is loaded', () => {
    const { access } = setup(me([]))
    expect(access.status).toBe('idle')
    expect(access.can('NAV_MENU_MANAGE')).toBe(false)
  })

  it('loads user, farm and permissions once and answers can() from the server list', async () => {
    const { access, calls } = setup(me([ms('f1', 'FARM_OWNER', ['NAV_MENU_MANAGE', 'FIELD_ASSIGN'])]))
    await access.ensureLoaded()
    await access.ensureLoaded()
    expect(calls).toEqual(['/auth/me']) // one call, not one per navigation
    expect(access.status).toBe('ready')
    expect(access.displayName).toBe('홍길동')
    expect(access.activeFarmId).toBe('f1')
    expect(access.can('NAV_MENU_MANAGE')).toBe(true)
    expect(access.can('SALE_PRICE_VIEW')).toBe(false)
    expect(access.hasMembership).toBe(true)
  })

  it('a role without the permission gets false even if another role/farm has it (no probe inference)', async () => {
    const { access } = setup(me([ms('f1', 'FARM_MANAGER', ['FIELD_ASSIGN'])]))
    await access.ensureLoaded()
    expect(access.can('FIELD_ASSIGN')).toBe(true)
    expect(access.can('NAV_MENU_MANAGE')).toBe(false)
    expect(access.can('AUTH_ROLE_GRANT')).toBe(false)
  })

  it('no affiliation: ready, no farm, nothing allowed', async () => {
    const { access } = setup(me([]))
    await access.ensureLoaded()
    expect(access.status).toBe('ready')
    expect(access.hasMembership).toBe(false)
    expect(access.activeFarmId).toBeNull()
    expect(access.can('NAV_MENU_MANAGE')).toBe(false)
  })

  it('several farms: first farm is active, switching changes the permissions in force', async () => {
    const { access } = setup(me([ms('f1', 'FARM_OWNER', ['NAV_MENU_MANAGE']), ms('f2', 'FIELD_WORKER', ['WORK_CREATE'])]))
    await access.ensureLoaded()
    expect(access.farms.map((f) => f.farm_business_id)).toEqual(['f1', 'f2'])
    expect(access.activeFarmId).toBe('f1')
    expect(access.can('NAV_MENU_MANAGE')).toBe(true)
    expect(access.can('WORK_CREATE')).toBe(false)
    access.setActiveFarm('f2')
    expect(access.can('NAV_MENU_MANAGE')).toBe(false)
    expect(access.can('WORK_CREATE')).toBe(true)
    expect(access.activeRoles).toEqual(['FIELD_WORKER'])
  })

  it('ignores a farm id the user does not belong to', async () => {
    const { access } = setup(me([ms('f1', 'FARM_OWNER', ['NAV_MENU_MANAGE'])]))
    await access.ensureLoaded()
    access.setActiveFarm('other-farm')
    expect(access.activeFarmId).toBe('f1')
  })

  it('two roles in one farm are two entries of one farm; the screen shows what either role allows (server stays final)', async () => {
    const { access } = setup(me([ms('f1', 'FARM_MANAGER', ['FIELD_ASSIGN']), ms('f1', 'SALES_MANAGER', ['SALE_CREATE'])]))
    await access.ensureLoaded()
    expect(access.farms).toHaveLength(1)
    expect(access.activeRoles).toEqual(['FARM_MANAGER', 'SALES_MANAGER'])
    expect(access.can('FIELD_ASSIGN')).toBe(true)
    expect(access.can('SALE_CREATE')).toBe(true)
  })

  it('/auth/me failure: status error, fail-closed, a later ensureLoaded retries and recovers', async () => {
    const { access, calls } = setup(new ApiError(0, 'NETWORK_ERROR', '', [], null), me([ms('f1', 'FARM_OWNER', ['NAV_MENU_MANAGE'])]))
    await access.ensureLoaded()
    expect(access.status).toBe('error')
    expect(access.can('NAV_MENU_MANAGE')).toBe(false)
    expect(access.hasMembership).toBe(false)
    await access.ensureLoaded()
    expect(calls).toHaveLength(2)
    expect(access.status).toBe('ready')
    expect(access.can('NAV_MENU_MANAGE')).toBe(true)
  })

  it('a 500 or a malformed body is an error too (never "no affiliation")', async () => {
    const a = setup(new ApiError(500, 'INTERNAL_ERROR', '', [], null))
    await a.access.ensureLoaded()
    expect(a.access.status).toBe('error')
    const b = setup({ unexpected: true })
    await b.access.ensureLoaded()
    expect(b.access.status).toBe('error')
    expect(b.access.hasMembership).toBe(false)
  })

  it('without a bound client the load ends as error instead of throwing into the router', async () => {
    setActivePinia(createPinia())
    const access = useAccessStore()
    await access.ensureLoaded()
    expect(access.status).toBe('error')
  })

  it('logout wipes the previous user answer', async () => {
    const { auth, access } = setup(me([ms('f1', 'FARM_OWNER', ['NAV_MENU_MANAGE'])]))
    auth.session.setTokens(TOKENS)
    auth.syncFromSession()
    await access.ensureLoaded()
    expect(access.can('NAV_MENU_MANAGE')).toBe(true)
    auth.clear()
    await flush()
    expect(access.status).toBe('idle')
    expect(access.can('NAV_MENU_MANAGE')).toBe(false)
    expect(access.displayName).toBe('')
  })

  it('a response that arrives after logout is discarded', async () => {
    setActivePinia(createPinia())
    const auth = useAuthStore()
    let release: (v: unknown) => void = () => {}
    auth.bindClient({ get: () => new Promise((r) => (release = r)) } as never)
    const access = useAccessStore()
    auth.session.setTokens(TOKENS)
    auth.syncFromSession()
    const p = access.ensureLoaded()
    auth.clear()
    await flush()
    release(me([ms('f1', 'FARM_OWNER', ['NAV_MENU_MANAGE'])]))
    await p
    expect(access.can('NAV_MENU_MANAGE')).toBe(false)
    expect(access.status).toBe('idle')
  })

  it('loads right after login (no navigation needed) and again after a token refresh, keeping the chosen farm', async () => {
    const first = me([ms('f1', 'FARM_OWNER', ['NAV_MENU_MANAGE']), ms('f2', 'FIELD_WORKER', ['WORK_CREATE'])])
    const second = me([ms('f1', 'FARM_OWNER', ['NAV_MENU_MANAGE']), ms('f2', 'FIELD_WORKER', ['WORK_CREATE', 'GROW_CREATE'])])
    const { auth, access, calls } = setup(first, second)
    auth.session.setTokens(TOKENS) // login
    auth.syncFromSession()
    await flush()
    expect(calls).toEqual(['/auth/me'])
    expect(access.status).toBe('ready')
    access.setActiveFarm('f2')
    auth.session.setTokens({ ...TOKENS, access_token: 'a2', refresh_token: 'r2' }) // silent refresh by the client
    await flush()
    expect(calls).toHaveLength(2)
    expect(access.activeFarmId).toBe('f2')
    expect(access.can('GROW_CREATE')).toBe(true)
  })

  it('if the active farm disappears after a reload, falls back to the first remaining farm', async () => {
    const { auth, access } = setup(
      me([ms('f1', 'FARM_OWNER', []), ms('f2', 'FIELD_WORKER', [])]),
      me([ms('f1', 'FARM_OWNER', ['NAV_MENU_MANAGE'])]),
    )
    await access.ensureLoaded()
    access.setActiveFarm('f2')
    await access.reload()
    expect(access.activeFarmId).toBe('f1')
    expect(auth.isAuthenticated).toBe(false)
  })
})
