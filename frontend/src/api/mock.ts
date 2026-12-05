// MOCK API (VITE_API_MOCK=1). Self-contained fetch adapter, no external package.
// TODO: replace mock once POST /auth/login|refresh|logout are wired to the real backend (WO-003 PASS + qa).
// Behaviour follows API spec 14 / ADR-0081 / ADR-0160 / ADR-0161 (response {access_token, refresh_token,
// token_type:"Bearer", expires_in:900}; logout 204 idempotent; unknown refresh token -> 401 AUTH_REQUIRED).
//
// Sample users (deterministic, for demos and E2E):
//   farmer01 / password1   -> success
//   temp01 / temppass1     -> success with must_change_password: true (temporary-password login, ADR-0165; WO-111)
//   locked01               -> 423 ACCOUNT_LOCKED
//   ratelimit01            -> 429 RATE_LIMITED
//   any user, 5 consecutive wrong passwords -> 423 ACCOUNT_LOCKED

import { API_BASE, CORRELATION_HEADER } from './client'

const OK_USER = 'farmer01'
const OK_PASSWORD = 'password1'
const TEMP_USER = 'temp01'
const TEMP_PASSWORD = 'temppass1'

function jsonResponse(status: number, body: unknown): Response {
  const corr = 'mock-' + Math.random().toString(16).slice(2, 12)
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json', [CORRELATION_HEADER]: corr },
  })
}

function errorResponse(status: number, errorCode: string, message: string): Response {
  return jsonResponse(status, { error_code: errorCode, message, field_errors: [], correlation_id: 'mock-' + errorCode.toLowerCase() })
}

export function createMockFetch(): typeof fetch {
  const failures = new Map<string, number>()
  const refreshTokens = new Set<string>()
  let seq = 0

  const issue = (mustChange = false) => {
    seq += 1
    const refresh = `mock-refresh-${seq}`
    refreshTokens.add(refresh)
    const tokens = { access_token: `mock-access-${seq}`, refresh_token: refresh, token_type: 'Bearer', expires_in: 900 }
    return mustChange ? { ...tokens, must_change_password: true } : tokens
  }

  const mock = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.pathname : input.url
    const method = (init?.method ?? 'GET').toUpperCase()
    const path = url.startsWith(API_BASE) ? url.slice(API_BASE.length).split('?')[0] : url
    let body: Record<string, unknown> = {}
    if (typeof init?.body === 'string') {
      try {
        body = JSON.parse(init.body) as Record<string, unknown>
      } catch {
        return errorResponse(400, 'VALIDATION_FAILED', 'invalid JSON')
      }
    }

    if (method === 'POST' && path === '/auth/login') {
      const userId = String(body.user_id ?? '')
      const password = String(body.password ?? '')
      if (userId === 'ratelimit01') return errorResponse(429, 'RATE_LIMITED', 'rate limited')
      if (userId === 'locked01' || (failures.get(userId) ?? 0) >= 5) return errorResponse(423, 'ACCOUNT_LOCKED', 'locked')
      if (userId === OK_USER && password === OK_PASSWORD) {
        failures.delete(userId)
        return jsonResponse(200, issue())
      }
      if (userId === TEMP_USER && password === TEMP_PASSWORD) return jsonResponse(200, issue(true))
      failures.set(userId, (failures.get(userId) ?? 0) + 1)
      return errorResponse(401, 'AUTH_INVALID', 'invalid credentials')
    }
    if (method === 'POST' && path === '/auth/refresh') {
      const rt = String(body.refresh_token ?? '')
      if (!refreshTokens.delete(rt)) return errorResponse(401, 'AUTH_REQUIRED', 'refresh token invalid')
      return jsonResponse(200, issue())
    }
    if (method === 'POST' && path === '/auth/logout') {
      refreshTokens.delete(String(body.refresh_token ?? ''))
      return new Response(null, { status: 204 })
    }
    return errorResponse(404, 'NOT_FOUND', 'mock: no such endpoint')
  }
  return mock as typeof fetch
}
