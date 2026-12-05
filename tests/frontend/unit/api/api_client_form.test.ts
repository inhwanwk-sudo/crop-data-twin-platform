// @trace FR-WORK-10 FR-WORK-04
// QA-D-054 (WO-231): ApiClient.postForm (multipart) and ApiClient.getBlob (binary response) share bearer, 401 refresh-once-retry, the standard error body
// and the timeout with the JSON methods, so no feature needs its own fetch.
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
function scripted(responses: Array<(init: RequestInit) => Response | Promise<Response>>) {
  const calls: Call[] = []
  const fetchImpl = (async (url: string, init: RequestInit) => {
    calls.push({ url, init })
    const next = responses[calls.length - 1]
    if (!next) throw new Error('unexpected extra fetch call to ' + url)
    return next(init)
  }) as unknown as typeof fetch
  return { calls, fetchImpl }
}
const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } })
const TOK = (a: string, r: string) => ({ access_token: a, refresh_token: r, token_type: 'Bearer', expires_in: 900 })
const hdr = (c: Call, name: string) => new Headers(c.init.headers).get(name)
const form = () => {
  const f = new FormData()
  f.append('file', new Blob(['x'], { type: 'image/jpeg' }), 'a.jpg')
  f.append('channel', 'MOBILE')
  return f
}

describe('ApiClient.postForm', () => {
  it('sends the FormData as is (no JSON content type), with bearer and the Idempotency-Key', async () => {
    const { calls, fetchImpl } = scripted([() => json(201, { file_id: 'f1' })])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    const f = form()
    const out = await client.postForm('/work-logs/w1/photos', f, { idempotencyKey: 'photo-1', query: { farm_business_id: 'farm-1' } })
    expect(out).toEqual({ file_id: 'f1' })
    expect(calls[0].url).toBe('/api/v1/work-logs/w1/photos?farm_business_id=farm-1')
    expect(calls[0].init.method).toBe('POST')
    expect(calls[0].init.body).toBe(f)
    expect(hdr(calls[0], 'authorization')).toBe('Bearer A1')
    expect(hdr(calls[0], 'content-type')).toBeNull() // the browser adds the multipart boundary
    expect(hdr(calls[0], 'idempotency-key')).toBe('photo-1')
  })

  it('refreshes an expired token once and resends the same form with the same key', async () => {
    const session = memorySession()
    const { calls, fetchImpl } = scripted([
      () => json(401, { error_code: 'TOKEN_EXPIRED', message: 'expired', field_errors: [] }),
      () => json(200, TOK('A2', 'R2')),
      () => json(201, { file_id: 'f2' }),
    ])
    const client = createApiClient({ fetchImpl, session, onAuthLost: () => {} })
    const f = form()
    await expect(client.postForm('/work-logs/w1/photos', f, { idempotencyKey: 'k-9' })).resolves.toEqual({ file_id: 'f2' })
    expect(calls).toHaveLength(3)
    expect(calls[1].url).toBe('/api/v1/auth/refresh')
    expect(hdr(calls[2], 'authorization')).toBe('Bearer A2')
    expect(hdr(calls[2], 'idempotency-key')).toBe('k-9')
    expect(calls[2].init.body).toBe(f)
  })

  it('ends the session when the refresh is denied', async () => {
    let lost = 0
    const { fetchImpl } = scripted([() => json(401, { error_code: 'TOKEN_EXPIRED', message: '', field_errors: [] }), () => json(401, { error_code: 'AUTH_REQUIRED', message: '', field_errors: [] })])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => (lost += 1) })
    await expect(client.postForm('/x', form())).rejects.toMatchObject({ status: 401 })
    expect(lost).toBe(1)
  })

  it('turns the standard error body into ApiError (413, 415, 409 with field code)', async () => {
    const { fetchImpl } = scripted([() => json(409, { error_code: 'CONFLICT', message: '사진은 최대 5장', field_errors: [{ field: 'file', code: 'PHOTO_LIMIT', message: '5장 초과' }], correlation_id: 'c-12345678' })])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    await expect(client.postForm('/x', form())).rejects.toMatchObject({ status: 409, errorCode: 'CONFLICT', correlationId: 'c-12345678', fieldErrors: [{ field: 'file', code: 'PHOTO_LIMIT' }] })
  })

  it('a dead network is ApiError status 0 NETWORK_ERROR', async () => {
    const fetchImpl = (async () => {
      throw new TypeError('Failed to fetch')
    }) as unknown as typeof fetch
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    const e = await client.postForm('/x', form()).catch((x: unknown) => x)
    expect(e).toBeInstanceOf(ApiError)
    expect(e).toMatchObject({ status: 0, errorCode: 'NETWORK_ERROR' })
  })

  it('timeoutMs aborts a request that never answers and reports it as a network error', async () => {
    const fetchImpl = ((_url: string, init: RequestInit) =>
      new Promise((_res, rej) => {
        init.signal?.addEventListener('abort', () => rej(new DOMException('aborted', 'AbortError')))
      })) as unknown as typeof fetch
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    await expect(client.postForm('/x', form(), { timeoutMs: 20 })).rejects.toMatchObject({ status: 0, errorCode: 'NETWORK_ERROR' })
  })
})

describe('ApiClient.getBlob', () => {
  it('returns the Blob with its content type and sends bearer, Accept for any type', async () => {
    const { calls, fetchImpl } = scripted([() => new Response(new Blob(['png-bytes'], { type: 'image/png' }), { status: 200, headers: { 'content-type': 'image/png' } })])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    const b = await client.getBlob('/files/abc')
    expect(b).toBeInstanceOf(Blob)
    expect(b.type).toBe('image/png')
    expect(await b.text()).toBe('png-bytes')
    expect(calls[0].url).toBe('/api/v1/files/abc')
    expect(calls[0].init.method).toBe('GET')
    expect(hdr(calls[0], 'authorization')).toBe('Bearer A1')
    expect(hdr(calls[0], 'accept')).toBe('*/*')
  })

  it('401 TOKEN_EXPIRED: refresh then one retry', async () => {
    const { calls, fetchImpl } = scripted([
      () => json(401, { error_code: 'TOKEN_EXPIRED', message: '', field_errors: [] }),
      () => json(200, TOK('A2', 'R2')),
      () => new Response(new Blob(['ok'], { type: 'image/jpeg' }), { status: 200 }),
    ])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    const b = await client.getBlob('/files/abc')
    expect(await b.text()).toBe('ok')
    expect(hdr(calls[2], 'authorization')).toBe('Bearer A2')
  })

  it('error status becomes ApiError from the JSON error body (404 / 403)', async () => {
    const { fetchImpl } = scripted([() => json(404, { error_code: 'NOT_FOUND', message: '파일 없음', field_errors: [], correlation_id: 'c-7654321' })])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    await expect(client.getBlob('/files/none')).rejects.toMatchObject({ status: 404, errorCode: 'NOT_FOUND', correlationId: 'c-7654321' })
  })

  it('a non-JSON error body still yields a usable ApiError', async () => {
    const { fetchImpl } = scripted([() => new Response('<html>bad gateway</html>', { status: 502 })])
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    await expect(client.getBlob('/files/x')).rejects.toMatchObject({ status: 502, errorCode: 'HTTP_ERROR' })
  })

  it('timeoutMs applies to downloads', async () => {
    const fetchImpl = ((_url: string, init: RequestInit) =>
      new Promise((_res, rej) => {
        init.signal?.addEventListener('abort', () => rej(new DOMException('aborted', 'AbortError')))
      })) as unknown as typeof fetch
    const client = createApiClient({ fetchImpl, session: memorySession(), onAuthLost: () => {} })
    await expect(client.getBlob('/files/x', { timeoutMs: 20 })).rejects.toMatchObject({ status: 0, errorCode: 'NETWORK_ERROR' })
  })
})
