import { createMemoryHistory } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'
import { collectRoutes, createAppRouter } from '@/app/router'
import { useAuthStore } from '@/stores/auth'

describe('router auto-registration (import.meta.glob features/*/routes.ts)', () => {
  it('registers the auth feature routes without editing the router file', () => {
    const names = collectRoutes().map((r) => String(r.name))
    expect(names).toContain('login')
  })
  it('flattens several feature modules in one list', () => {
    const routes = collectRoutes({
      './features/a/routes.ts': { default: [{ path: '/a', name: 'a', component: {} }] },
      './features/b/routes.ts': { default: [{ path: '/b', name: 'b', component: {} }] },
    })
    expect(routes.map((r) => r.path)).toEqual(['/a', '/b'])
  })
  it('rejects a feature module that has no default export array', () => {
    expect(() => collectRoutes({ './features/x/routes.ts': { default: undefined } })).toThrow(/features\/x/)
  })
})

describe('route guard', () => {
  function setup() {
    setActivePinia(createPinia())
    const auth = useAuthStore()
    const router = createAppRouter(createMemoryHistory(), collectRoutes(), auth)
    return { auth, router }
  }
  it('sends anonymous users to /login keeping the target in ?redirect', async () => {
    const { router } = setup()
    await router.push('/')
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.redirect).toBe('/')
  })
  it('lets anonymous users open public routes', async () => {
    const { router } = setup()
    await router.push('/login')
    expect(router.currentRoute.value.name).toBe('login')
  })
  it('an authenticated user visiting /login is sent home', async () => {
    const { auth, router } = setup()
    auth.session.setTokens({ access_token: 'x', refresh_token: 'y', token_type: 'Bearer', expires_in: 900 })
    auth.syncFromSession()
    await router.push('/login')
    expect(router.currentRoute.value.path).toBe('/')
  })
  it('safeRedirect only accepts same-origin absolute paths (open-redirect guard)', async () => {
    const { safeRedirect } = await import('@/app/router')
    expect(safeRedirect('/fields?x=1')).toBe('/fields?x=1')
    expect(safeRedirect('https://evil.example')).toBe('/')
    expect(safeRedirect('//evil.example')).toBe('/')
    expect(safeRedirect('/\\evil.example')).toBe('/')
    expect(safeRedirect(undefined)).toBe('/')
    expect(safeRedirect(['/a'])).toBe('/')
  })
})
