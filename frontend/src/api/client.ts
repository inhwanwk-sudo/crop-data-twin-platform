import { ApiError, parseApiError } from './errors'
import { IDEMPOTENCY_HEADER, newIdempotencyKey } from './idempotency'
import { withUpdatedAt } from './concurrency'

export const API_BASE = '/api/v1'
export const CORRELATION_HEADER = 'X-Correlation-ID'

/** Login/refresh response body, ADR-0161 item 1. */
export interface Tokens {
  access_token: string
  refresh_token: string
  token_type: 'Bearer'
  expires_in: number
}

/** Only a 401 with this code triggers a refresh (ADR-0160). Every other 401 means "log in again". */
export const TOKEN_EXPIRED = 'TOKEN_EXPIRED'

export function isTokens(v: unknown): v is Tokens {
  if (typeof v !== 'object' || v === null) return false
  const t = v as Record<string, unknown>
  return typeof t.access_token === 'string' && t.access_token !== '' && typeof t.refresh_token === 'string' && t.refresh_token !== ''
}

/** Where tokens live. Implemented in memory by the auth store (nothing is persisted to web storage). */
export interface Session {
  getAccessToken(): string | null
  getRefreshToken(): string | null
  setTokens(t: Tokens): void
  clear(): void
}

export interface RequestOptions {
  /** false for public endpoints (login, signup...): no bearer header and no refresh-retry. Default true. */
  auth?: boolean
  /** true: send an Idempotency-Key (money/approval APIs only, API spec 0.5.3). */
  idempotent?: boolean
  /** Use a key the caller already created for this intent (e.g. kept across a form re-submit). */
  idempotencyKey?: string
  /** PATCH/PUT: updated_at read with the resource; added to the body. */
  updatedAt?: string
  query?: Record<string, string | number | boolean | undefined>
  signal?: AbortSignal
  /** Give up on a request whose response headers have not arrived after this many ms: reported as ApiError 0 NETWORK_ERROR. Default: none. */
  timeoutMs?: number
}

export interface ApiClientOptions {
  fetchImpl?: typeof fetch
  session: Session
  /** Called once when the session can no longer be refreshed; the app routes to /login. */
  onAuthLost: () => void
  baseUrl?: string
}

type Method = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'

export interface ApiClient {
  request<T = unknown>(method: Method, path: string, body?: unknown, opts?: RequestOptions): Promise<T>
  get<T = unknown>(path: string, opts?: RequestOptions): Promise<T>
  post<T = unknown>(path: string, body?: unknown, opts?: RequestOptions): Promise<T>
  put<T = unknown>(path: string, body?: unknown, opts?: RequestOptions): Promise<T>
  patch<T = unknown>(path: string, body?: unknown, opts?: RequestOptions): Promise<T>
  /** POST multipart/form-data (the browser sets the boundary). Bearer, 401 refresh-once-retry, standard errors and timeout as the JSON methods. */
  postForm<T = unknown>(path: string, form: FormData, opts?: RequestOptions): Promise<T>
  /** GET a binary body (image, file). Same auth, refresh, error and timeout handling; resolves with the Blob. */
  getBlob(path: string, opts?: RequestOptions): Promise<Blob>
}

/** Non-JSON request/response shapes of postForm and getBlob. */
interface RawMode {
  /** FormData body: no Content-Type is set (the browser adds the multipart boundary). */
  form?: FormData
  accept: string
}

export function createApiClient(options: ApiClientOptions): ApiClient {
  const base = options.baseUrl ?? API_BASE
  const { session } = options
  const doFetch = (url: string, init: RequestInit) => (options.fetchImpl ?? globalThis.fetch.bind(globalThis))(url, init)
  let refreshing: Promise<'ok' | 'denied' | 'network'> | null = null

  function buildUrl(path: string, query?: RequestOptions['query']) {
    let url = base + path
    if (query) {
      const qs = new URLSearchParams()
      for (const [k, v] of Object.entries(query)) if (v !== undefined) qs.set(k, String(v))
      const s = qs.toString()
      if (s) url += '?' + s
    }
    return url
  }

  async function send(method: Method, path: string, body: unknown, opts: RequestOptions, key: string | null, raw?: RawMode) {
    const headers = new Headers({ Accept: raw?.accept ?? 'application/json' })
    if (raw === undefined && body !== undefined) headers.set('Content-Type', 'application/json')
    if (opts.auth !== false) {
      const token = session.getAccessToken()
      if (token) headers.set('Authorization', `Bearer ${token}`)
    }
    if (key) headers.set(IDEMPOTENCY_HEADER, key)
    let payload = body
    if (opts.updatedAt !== undefined) payload = withUpdatedAt((body ?? {}) as Record<string, unknown>, opts.updatedAt)
    let signal = opts.signal
    let timedOut = false
    let timer: ReturnType<typeof setTimeout> | undefined
    if (opts.timeoutMs !== undefined && opts.timeoutMs > 0) {
      const ctl = new AbortController()
      timer = setTimeout(() => {
        timedOut = true
        ctl.abort()
      }, opts.timeoutMs)
      if (opts.signal) {
        if (opts.signal.aborted) ctl.abort()
        else opts.signal.addEventListener('abort', () => ctl.abort(), { once: true })
      }
      signal = ctl.signal
    }
    try {
      return await doFetch(buildUrl(path, opts.query), {
        method,
        headers,
        body: raw?.form ?? (payload === undefined ? undefined : JSON.stringify(payload)),
        signal,
      })
    } catch (e) {
      if (e instanceof DOMException && e.name === 'AbortError' && !timedOut) throw e
      throw new ApiError(0, 'NETWORK_ERROR', '', [], null)
    } finally {
      if (timer !== undefined) clearTimeout(timer)
    }
  }

  async function toResult<T>(res: Response): Promise<T> {
    const text = res.status === 204 ? '' : await res.text()
    let parsed: unknown = undefined
    if (text) {
      try {
        parsed = JSON.parse(text)
      } catch {
        parsed = undefined
      }
    }
    if (!res.ok) throw parseApiError(res.status, parsed, res.headers.get(CORRELATION_HEADER))
    return parsed as T
  }

  type RefreshOutcome = 'ok' | 'denied' | 'network'

  /** Single-flight: simultaneous TOKEN_EXPIRED responses share one refresh call. */
  function refreshOnce(): Promise<RefreshOutcome> {
    if (!refreshing) {
      refreshing = (async (): Promise<RefreshOutcome> => {
        const rt = session.getRefreshToken()
        if (!rt) return 'denied'
        let res: Response
        try {
          res = await send('POST', '/auth/refresh', { refresh_token: rt }, { auth: false }, null)
        } catch {
          return 'network' // offline is not an auth failure: keep the session
        }
        if (!res.ok) return 'denied'
        let t: unknown
        try {
          t = await res.json()
        } catch {
          return 'denied'
        }
        if (!isTokens(t)) return 'denied'
        session.setTokens(t)
        return 'ok'
      })().finally(() => {
        refreshing = null
      })
    }
    return refreshing
  }

  async function errorCodeOf(res: Response): Promise<string | null> {
    try {
      const b = (await res.clone().json()) as unknown
      if (typeof b === 'object' && b !== null && typeof (b as Record<string, unknown>).error_code === 'string') {
        return (b as Record<string, string>).error_code
      }
    } catch {
      /* non-JSON body */
    }
    return null
  }

  function endSession() {
    session.clear()
    options.onAuthLost()
  }

  /** Sends, and on a 401 TOKEN_EXPIRED refreshes once and resends; shared by every method. */
  async function execute(method: Method, path: string, body: unknown, opts: RequestOptions, raw?: RawMode): Promise<Response> {
    // One key per user intent: reused for the post-refresh retry so the server sees the same request.
    const key = opts.idempotent || opts.idempotencyKey ? (opts.idempotencyKey ?? newIdempotencyKey()) : null
    let res = await send(method, path, body, opts, key, raw)
    if (res.status === 401 && opts.auth !== false) {
      if ((await errorCodeOf(res)) !== TOKEN_EXPIRED) {
        // AUTH_REQUIRED (missing/tampered) or anything unrecognised: no refresh attempt.
        endSession()
      } else {
        const outcome = await refreshOnce()
        if (outcome === 'network') {
          throw new ApiError(0, 'NETWORK_ERROR', '', [], null)
        }
        if (outcome === 'denied') {
          endSession()
        } else {
          // Retried exactly once; a second 401 ends the session (no loop).
          res = await send(method, path, body, opts, key, raw)
          if (res.status === 401) endSession()
        }
      }
    }
    return res
  }

  async function request<T>(method: Method, path: string, body?: unknown, opts: RequestOptions = {}): Promise<T> {
    return toResult<T>(await execute(method, path, body, opts))
  }

  async function postForm<T>(path: string, form: FormData, opts: RequestOptions = {}): Promise<T> {
    return toResult<T>(await execute('POST', path, undefined, opts, { form, accept: 'application/json' }))
  }

  async function getBlob(path: string, opts: RequestOptions = {}): Promise<Blob> {
    const res = await execute('GET', path, undefined, opts, { accept: '*/*' })
    if (!res.ok) return toResult<Blob>(res) // always throws: the error body is JSON in the standard model
    return res.blob()
  }

  return {
    request,
    get: (path, opts) => request('GET', path, undefined, opts),
    post: (path, body, opts) => request('POST', path, body, opts),
    put: (path, body, opts) => request('PUT', path, body, opts),
    patch: (path, body, opts) => request('PATCH', path, body, opts),
    postForm,
    getBlob,
  }
}
