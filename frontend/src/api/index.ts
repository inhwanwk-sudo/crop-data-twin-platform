import { createApiClient, type ApiClient, type Session } from './client'

export * from './errors'
export * from './idempotency'
export * from './concurrency'
export type { ApiClient, Session, Tokens, RequestOptions } from './client'

/** Builds the app-wide client. With VITE_API_MOCK=1 the in-repo mock adapter replaces fetch (dev/E2E only). */
export async function buildClient(session: Session, onAuthLost: () => void): Promise<ApiClient> {
  let fetchImpl: typeof fetch | undefined
  if (import.meta.env.VITE_API_MOCK === '1') {
    // Dynamic import keeps the mock out of production bundles.
    const mock = (await import('./mock')).createMockFetch()
    // The mock adapter only knows login/refresh/logout. Every other call goes to the real fetch so Playwright can fake
    // it at the network boundary (E2E mock mode); /auth/me included.
    fetchImpl = ((input: RequestInfo | URL, init?: RequestInit) => {
      const u = typeof input === 'string' ? input : input instanceof URL ? input.pathname : input.url
      return /^\/api\/v1\/auth\/(login|refresh|logout)(\?|$)/.test(u) ? mock(input, init) : globalThis.fetch(input, init)
    }) as typeof fetch
  }
  return createApiClient({ fetchImpl, session, onAuthLost })
}
