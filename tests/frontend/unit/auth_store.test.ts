import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '@/stores/auth'
import { createMockFetch } from '@/api/mock'
import { createApiClient } from '@/api/client'

function setup() {
  setActivePinia(createPinia())
  const store = useAuthStore()
  const client = createApiClient({
    fetchImpl: createMockFetch(),
    session: store.session,
    onAuthLost: () => store.clear(),
  })
  store.bindClient(client)
  return store
}

describe('auth store', () => {
  it('starts unauthenticated', () => {
    expect(setup().isAuthenticated).toBe(false)
  })
  it('login keeps tokens in memory only (nothing written to web storage)', async () => {
    const g = globalThis as Record<string, unknown>
    const writes: string[] = []
    g.localStorage = { setItem: (k: string) => writes.push(k) }
    g.sessionStorage = { setItem: (k: string) => writes.push(k) }
    const store = setup()
    await store.login('farmer01', 'password1')
    expect(store.isAuthenticated).toBe(true)
    expect(store.session.getAccessToken()).toBeTruthy()
    expect(writes).toEqual([])
    delete g.localStorage
    delete g.sessionStorage
  })
  it('failed login leaves the store unauthenticated and rethrows ApiError', async () => {
    const store = setup()
    await expect(store.login('farmer01', 'wrongpass')).rejects.toMatchObject({ status: 401 })
    expect(store.isAuthenticated).toBe(false)
  })
  it('logout sends the refresh token without a bearer and ends the session', async () => {
    const store = setup()
    await store.login('farmer01', 'password1')
    const calls: Array<{ path: string; body: unknown; opts: unknown }> = []
    store.bindClient({
      post: async (path: string, body: unknown, opts: unknown) => {
        calls.push({ path, body, opts })
      },
    } as never)
    const rt = store.session.getRefreshToken()
    await store.logout()
    expect(calls).toEqual([{ path: '/auth/logout', body: { refresh_token: rt }, opts: { auth: false } }])
    expect(store.isAuthenticated).toBe(false)
  })
  it('login rejects an incomplete token response (no refresh_token) and stays unauthenticated', async () => {
    const store = setup()
    store.bindClient({ post: async () => ({ access_token: 'a' }) } as never)
    await expect(store.login('farmer01', 'password1')).rejects.toThrow()
    expect(store.isAuthenticated).toBe(false)
  })
  it('logout clears tokens even if the server call fails', async () => {
    const store = setup()
    await store.login('farmer01', 'password1')
    store.bindClient({
      post: async () => {
        throw new Error('net')
      },
    } as never)
    await store.logout()
    expect(store.isAuthenticated).toBe(false)
  })
})
