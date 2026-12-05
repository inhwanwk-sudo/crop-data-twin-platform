import { createApiClient, type Session } from '@/api/client'
import { ApiError } from '@/api/errors'

function memorySession(access: string | null = 'A1', refresh: string | null = 'R1') {
  const s = {
    access,
    refresh,
    getAccessToken: () => s.access,
    getRefreshToken: () => s.refresh,
    setTokens: (t: { access_token: string; refresh_token?: string }) => {
      s.access = t.access_token
      if (t.refresh_token) s.refresh = t.refresh_token
    },
    clear: () => {
      s.access = null
      s.refresh = null
    },
  }
  return s satisfies Session & { access: string | null; refresh: string | null }
}

type Call = { url: string; init: RequestInit }
function scripted(responses: Array<() => Response | Promise<Response>>) {
  const calls: Call[] = []
  const fetchImpl = (async (url: string, init: RequestInit) => {
    calls.push({ url, init })
    const next = responses[calls.length - 1]
    if (!next) throw new Error('unexpected extra fetch call to ' + url)
    return next()
  }) as unknown as typeof fetch
  return { calls, fetchImpl }
}
const json = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json', ...headers } })
const TOK = (a: string, r: string) => ({ access_token: a, refresh_token: r, token_type: 'Bearer', expires_in: 900 })
const hdr = (c: Call, name: string) => new Headers(c.init.headers).get(name)

describe('api client', () => {
  it('prefixes /api/v1, sends bearer, JSON body and parses JSON', async () => {
    const { calls, fetchImpl } = scripted([() => json(200, { ok: true })])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    const out = await client.post('/things', { x: 1 })
    expect(out).toEqual({ ok: true })
    expect(calls[0].url).toBe('/api/v1/things')
    expect(hdr(calls[0], 'authorization')).toBe('Bearer A1')
    expect(hdr(calls[0], 'content-type')).toBe('application/json')
    expect(calls[0].init.body).toBe('{"x":1}')
  })

  it('converts standard error bodies into ApiError with correlation id', async () => {
    const { fetchImpl } = scripted([
      () => json(409, { error_code: 'CLOSED_PERIOD', message: 'closed', field_errors: [], correlation_id: 'c-1234567' }),
    ])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    await expect(client.post('/x', {})).rejects.toMatchObject({
      status: 409,
      errorCode: 'CLOSED_PERIOD',
      correlationId: 'c-1234567',
    })
  })

  it('maps a network failure to ApiError(status 0, NETWORK_ERROR)', async () => {
    const fetchImpl = (async () => {
      throw new TypeError('Failed to fetch')
    }) as unknown as typeof fetch
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    const err = await client.get('/x').catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err).toMatchObject({ status: 0, errorCode: 'NETWORK_ERROR' })
  })

  it('on 401 refreshes once and retries once, reusing the same Idempotency-Key', async () => {
    const session = memorySession()
    const { calls, fetchImpl } = scripted([
      () => json(401, { error_code: 'TOKEN_EXPIRED', message: 'exp' }),
      () => json(200, TOK('A2', 'R2')),
      () => json(200, { done: 1 }),
    ])
    const client = createApiClient({ fetchImpl, session, onAuthLost: () => {} })
    const out = await client.post('/sales', { q: 1 }, { idempotent: true })
    expect(out).toEqual({ done: 1 })
    expect(calls.map((c) => c.url)).toEqual(['/api/v1/sales', '/api/v1/auth/refresh', '/api/v1/sales'])
    expect(JSON.parse(String(calls[1].init.body))).toEqual({ refresh_token: 'R1' })
    expect(hdr(calls[2], 'authorization')).toBe('Bearer A2')
    const k1 = hdr(calls[0], 'idempotency-key')
    expect(k1).toBeTruthy()
    expect(hdr(calls[2], 'idempotency-key')).toBe(k1)
    expect(session.refresh).toBe('R2')
  })

  it('does not loop: a second 401 after refresh surfaces the error and ends the session', async () => {
    const lost = vi.fn()
    const { calls, fetchImpl } = scripted([
      () => json(401, { error_code: 'TOKEN_EXPIRED', message: 'x' }),
      () => json(200, TOK('A2', 'R2')),
      () => json(401, { error_code: 'TOKEN_EXPIRED', message: 'x' }),
    ])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: lost })
    await expect(client.get('/me')).rejects.toMatchObject({ status: 401 })
    expect(calls).toHaveLength(3)
    expect(lost).toHaveBeenCalledTimes(1)
  })

  it('refresh failure ends the session and rejects with the original 401', async () => {
    const session = memorySession()
    const lost = vi.fn()
    const { fetchImpl } = scripted([
      () => json(401, { error_code: 'TOKEN_EXPIRED', message: 'x' }),
      () => json(401, { error_code: 'AUTH_REQUIRED', message: 'x' }),
    ])
    const client = createApiClient({ fetchImpl, session, onAuthLost: lost })
    await expect(client.get('/me')).rejects.toMatchObject({ status: 401 })
    expect(lost).toHaveBeenCalledTimes(1)
    expect(session.access).toBeNull()
  })

  it('concurrent 401s share a single refresh call (single-flight)', async () => {
    const session = memorySession()
    let refreshCalls = 0
    const fetchImpl = (async (url: string, init: RequestInit) => {
      if (url.endsWith('/auth/refresh')) {
        refreshCalls++
        return json(200, TOK('A2', 'R2'))
      }
      return new Headers(init.headers).get('authorization') === 'Bearer A2'
        ? json(200, { ok: 1 })
        : json(401, { error_code: 'TOKEN_EXPIRED', message: 'x' })
    }) as unknown as typeof fetch
    const client = createApiClient({ fetchImpl, session, onAuthLost: () => {} })
    await Promise.all([client.get('/a'), client.get('/b'), client.get('/c')])
    expect(refreshCalls).toBe(1)
  })

  it('a wrong-credentials 401 on /auth/login never triggers refresh', async () => {
    const { calls, fetchImpl } = scripted([() => json(401, { error_code: 'AUTH_INVALID', message: 'x' })])
    const client = createApiClient({ fetchImpl, session: memorySession(null, null), onAuthLost: () => {} })
    await expect(client.post('/auth/login', { user_id: 'a', password: 'b' }, { auth: false })).rejects.toMatchObject({
      errorCode: 'AUTH_INVALID',
    })
    expect(calls).toHaveLength(1)
    expect(hdr(calls[0], 'authorization')).toBeNull()
  })

  // ADR-0160/0161: only 401 TOKEN_EXPIRED triggers a refresh.
  it('401 AUTH_REQUIRED (missing/tampered token) never refreshes: ends the session and rejects', async () => {
    const session = memorySession()
    const lost = vi.fn()
    const { calls, fetchImpl } = scripted([() => json(401, { error_code: 'AUTH_REQUIRED', message: 'x' })])
    const client = createApiClient({ fetchImpl, session, onAuthLost: lost })
    await expect(client.get('/me')).rejects.toMatchObject({ status: 401, errorCode: 'AUTH_REQUIRED' })
    expect(calls).toHaveLength(1)
    expect(lost).toHaveBeenCalledTimes(1)
    expect(session.access).toBeNull()
  })

  it('a 401 with a non-standard body is treated as AUTH_REQUIRED (no refresh)', async () => {
    const lost = vi.fn()
    const { calls, fetchImpl } = scripted([() => new Response('<html>', { status: 401 })])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: lost })
    await expect(client.get('/me')).rejects.toMatchObject({ status: 401 })
    expect(calls).toHaveLength(1)
    expect(lost).toHaveBeenCalledTimes(1)
  })

  it('TOKEN_EXPIRED without a refresh token ends the session without calling /auth/refresh', async () => {
    const lost = vi.fn()
    const { calls, fetchImpl } = scripted([() => json(401, { error_code: 'TOKEN_EXPIRED', message: 'x' })])
    const client = createApiClient({ fetchImpl, session: memorySession('A1', null), onAuthLost: lost })
    await expect(client.get('/me')).rejects.toMatchObject({ status: 401 })
    expect(calls).toHaveLength(1)
    expect(lost).toHaveBeenCalledTimes(1)
  })

  it('a malformed refresh response (no refresh_token) counts as refresh failure', async () => {
    const lost = vi.fn()
    const { fetchImpl } = scripted([
      () => json(401, { error_code: 'TOKEN_EXPIRED', message: 'x' }),
      () => json(200, { access_token: 'A2' }),
    ])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: lost })
    await expect(client.get('/me')).rejects.toMatchObject({ status: 401 })
    expect(lost).toHaveBeenCalledTimes(1)
  })

  it('a network failure during refresh keeps the session (offline is not an auth failure)', async () => {
    const session = memorySession()
    const lost = vi.fn()
    let n = 0
    const fetchImpl = (async () => {
      n++
      if (n === 1) return json(401, { error_code: 'TOKEN_EXPIRED', message: 'x' })
      throw new TypeError('Failed to fetch')
    }) as unknown as typeof fetch
    const client = createApiClient({ fetchImpl, session, onAuthLost: lost })
    await expect(client.get('/me')).rejects.toMatchObject({ status: 0, errorCode: 'NETWORK_ERROR' })
    expect(lost).not.toHaveBeenCalled()
    expect(session.refresh).toBe('R1')
  })

  it('after a failed refresh the session is cleared, so later requests do not refresh again (no loop)', async () => {
    const session = memorySession()
    let refreshCalls = 0
    const fetchImpl = (async (url: string) => {
      if (url.endsWith('/auth/refresh')) {
        refreshCalls++
        return json(401, { error_code: 'AUTH_REQUIRED', message: 'x' })
      }
      return json(401, { error_code: 'TOKEN_EXPIRED', message: 'x' })
    }) as unknown as typeof fetch
    const client = createApiClient({ fetchImpl, session, onAuthLost: () => {} })
    await expect(client.get('/a')).rejects.toMatchObject({ status: 401 })
    await expect(client.get('/b')).rejects.toMatchObject({ status: 401 })
    expect(refreshCalls).toBe(1)
  })

  it('logout posts the refresh token in the body without a bearer header and gets 204', async () => {
    const { calls, fetchImpl } = scripted([() => new Response(null, { status: 204 })])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    await client.post('/auth/logout', { refresh_token: 'R1' }, { auth: false })
    expect(hdr(calls[0], 'authorization')).toBeNull()
    expect(JSON.parse(String(calls[0].init.body))).toEqual({ refresh_token: 'R1' })
  })

  it('PATCH with updatedAt option sends updated_at in the body', async () => {
    const { calls, fetchImpl } = scripted([() => json(200, {})])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    await client.patch('/f/1', { name: 'n' }, { updatedAt: '2026-01-01T00:00:00Z' })
    expect(JSON.parse(String(calls[0].init.body))).toEqual({ name: 'n', updated_at: '2026-01-01T00:00:00Z' })
  })

  it('handles 204 / empty body', async () => {
    const { fetchImpl } = scripted([() => new Response(null, { status: 204 })])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    await expect(client.post('/auth/logout', { refresh_token: 'R1' })).resolves.toBeUndefined()
  })
})
