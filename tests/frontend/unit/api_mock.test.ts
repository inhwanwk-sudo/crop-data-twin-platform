import { createMockFetch } from '@/api/mock'

const post = (f: typeof fetch, path: string, body: unknown) =>
  f('/api/v1' + path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })

describe('mock fetch adapter (VITE_API_MOCK=1) mirrors API spec 14 / 0.5.2', () => {
  it('login success returns access/refresh tokens', async () => {
    const f = createMockFetch()
    const r = await post(f, '/auth/login', { user_id: 'farmer01', password: 'password1' })
    expect(r.status).toBe(200)
    const b = await r.json()
    expect(typeof b.access_token).toBe('string')
    expect(typeof b.refresh_token).toBe('string')
    expect(b.token_type).toBe('Bearer')
    expect(b.expires_in).toBe(900)
  })
  it('refresh rotates tokens; reused/unknown refresh token -> 401 AUTH_REQUIRED (ADR-0161 item 6)', async () => {
    const f = createMockFetch()
    const login = await (await post(f, '/auth/login', { user_id: 'farmer01', password: 'password1' })).json()
    const r1 = await post(f, '/auth/refresh', { refresh_token: login.refresh_token })
    expect(r1.status).toBe(200)
    expect((await r1.json()).token_type).toBe('Bearer')
    const r2 = await post(f, '/auth/refresh', { refresh_token: login.refresh_token })
    expect(r2.status).toBe(401)
    expect((await r2.json()).error_code).toBe('AUTH_REQUIRED')
  })
  it('logout is an idempotent 204 even for unknown tokens', async () => {
    expect((await post(createMockFetch(), '/auth/logout', { refresh_token: 'nope' })).status).toBe(204)
  })
  it('wrong credentials -> 401 AUTH_INVALID in the standard error body', async () => {
    const r = await post(createMockFetch(), '/auth/login', { user_id: 'farmer01', password: 'wrongpass' })
    expect(r.status).toBe(401)
    const b = await r.json()
    expect(Object.keys(b).sort()).toEqual(['correlation_id', 'error_code', 'field_errors', 'message'])
    expect(b.error_code).toBe('AUTH_INVALID')
  })
  it('locked sample user -> 423 ACCOUNT_LOCKED; rate-limited sample user -> 429 RATE_LIMITED', async () => {
    const f = createMockFetch()
    expect((await post(f, '/auth/login', { user_id: 'locked01', password: 'password1' })).status).toBe(423)
    const r = await post(f, '/auth/login', { user_id: 'ratelimit01', password: 'password1' })
    expect(r.status).toBe(429)
    expect((await r.json()).error_code).toBe('RATE_LIMITED')
  })
  it('five consecutive failures lock the account (423) like ADR-0081', async () => {
    const f = createMockFetch()
    for (let i = 0; i < 5; i++) {
      expect((await post(f, '/auth/login', { user_id: 'farmer01', password: 'badbadbad' })).status).toBe(401)
    }
    expect((await post(f, '/auth/login', { user_id: 'farmer01', password: 'password1' })).status).toBe(423)
  })
  it('unknown path -> 404 NOT_FOUND standard body', async () => {
    const r = await createMockFetch()('/api/v1/nope', { method: 'GET' })
    expect(r.status).toBe(404)
    expect((await r.json()).error_code).toBe('NOT_FOUND')
  })
})
