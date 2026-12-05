// Network-boundary fake of the data-use policy / consent API for the MOCK-mode E2E of WO-115 (SCR-ACCOUNT-01 consent tab).
// It follows the real backend as recorded in RESULT-WO-108 (API spec Core v1.26 section 14.1):
//   * GET data-policy / GET consents need CONSENT_VIEW (FARM_OWNER, ACCOUNT_MANAGER), PATCH data-policy / POST consents /
//     consents/revoke need CONSENT_MANAGE (FARM_OWNER) in THAT account; else 403.
//   * No policy row = the default FARM_ONLY. PATCH needs a reason (400 field_errors[reason]).
//   * POST consents / revoke: body is exactly {consent_type, reason?} (anything else, PHYSICAL_AI included, is 400); granting
//     an already GRANTED type or revoking a not GRANTED type is 409 INVALID_STATE_TRANSITION. Both answer 201 with the NEW row.
//   * The history is append-only: GET consents answers every row oldest first + `current` per type; rows are never changed.
// It sits on top of the farm-business fake (GET /auth/me, nav menu, account list), which must be installed first.
import type { Page, Route } from '@playwright/test'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'
import type { Fake } from '../../farm_business/support/fakeFarmBusiness'

export type ConsentTypeCode = 'ANONYMOUS_STATISTICS' | 'AI_TRAINING'
export interface LogRow {
  consent_id: string
  consent_type: ConsentTypeCode
  action: 'GRANT' | 'REVOKE'
  granted_at: string | null
  revoked_at: string | null
  processed_at: string
  processed_by: string | null
  reason: string | null
  terms_version: null
  data_category: null
  scope_type: 'FARM'
  scope_ref_id: null
}
export interface Policy {
  data_use_scope: 'FARM_ONLY' | 'ANONYMOUS_STATISTICS_OPT_IN'
  updated_at: string | null
  updated_by: string | null
}
export interface FakeConsent {
  policy: Record<string, Policy>
  rows: Record<string, LogRow[]>
  /** `METHOD path` of every request this fake answered. */
  calls: string[]
  writes: Array<{ call: string; body: Record<string, unknown> }>
  /** Next write fails with this answer (one shot). */
  failNext: { status: number; body: unknown } | null
  /** Next GET consents fails with this answer (one shot). */
  failNextRead: { status: number; body: unknown } | null
}

const ACTOR = 'farmer01'
let seq = 0
const cid = () => `c0000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`
const clock = () => new Date(Date.UTC(2026, 10, 19, 9, seq)).toISOString().replace('.000Z', '+00:00')

export function logRow(p: Partial<LogRow> & { consent_type: ConsentTypeCode; action: 'GRANT' | 'REVOKE' }): LogRow {
  const at = p.processed_at ?? clock()
  return {
    consent_id: cid(),
    granted_at: p.action === 'GRANT' ? at : null,
    revoked_at: p.action === 'REVOKE' ? at : null,
    processed_at: at,
    processed_by: 'owner02',
    reason: null,
    terms_version: null,
    data_category: null,
    scope_type: 'FARM',
    scope_ref_id: null,
    ...p,
  }
}

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})

export interface ConsentSeed {
  policy?: Record<string, Policy>
  rows?: Record<string, LogRow[]>
}

export async function installFakeConsent(page: Page, fb: Fake, seed: ConsentSeed = {}): Promise<FakeConsent> {
  const fake: FakeConsent = { policy: { ...(seed.policy ?? {}) }, rows: { ...(seed.rows ?? {}) }, calls: [], writes: [], failNext: null, failNextRead: null }
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const send = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const holds = (code: string, farmId: string) =>
    fb.memberships.some((m) => m.farm_business_id === farmId && (SEED_PERMISSIONS[m.role_code] ?? []).includes(code))
  const rowsOf = (farmId: string) => (fake.rows[farmId] ??= [])
  const current = (farmId: string) =>
    (['ANONYMOUS_STATISTICS', 'AI_TRAINING'] as const).map((t) => {
      const last = [...rowsOf(farmId)].reverse().find((r) => r.consent_type === t)
      return { consent_type: t, status: !last ? 'NONE' : last.action === 'GRANT' ? 'GRANTED' : 'REVOKED', consent_id: last?.consent_id ?? null }
    })

  await page.route(/\/api\/v1\/farm-businesses\/[^/]+\/(data-policy|consents(\/revoke)?)(\?.*)?$/, async (route) => {
    const req = route.request()
    const path = new URL(req.url()).pathname.replace('/api/v1', '')
    const method = req.method()
    fake.calls.push(`${method} ${path}`)
    const m = /^\/farm-businesses\/([^/]+)\/(data-policy|consents|consents\/revoke)$/.exec(path)
    if (!m) return send(route, err(404, 'NOT_FOUND', 'fake: no such endpoint'))
    const [, farmId, what] = m
    const body = (method === 'GET' ? {} : (req.postDataJSON() ?? {})) as Record<string, unknown>
    const denied = () => send(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))

    if (method === 'GET') {
      if (!holds('CONSENT_VIEW', farmId)) return denied()
      if (what === 'consents' && fake.failNextRead) {
        const f = fake.failNextRead
        fake.failNextRead = null
        return send(route, f)
      }
      if (what === 'data-policy') return json(route, 200, fake.policy[farmId] ?? { data_use_scope: 'FARM_ONLY', updated_at: null, updated_by: null })
      return json(route, 200, { items: rowsOf(farmId), current: current(farmId) })
    }

    fake.writes.push({ call: `${method} ${path}`, body })
    if (!holds('CONSENT_MANAGE', farmId)) return denied()
    if (fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return send(route, f)
    }
    const bad = (field: string, code: string, message: string) => send(route, err(400, 'VALIDATION_FAILED', message, [{ field, code, message }]))

    if (what === 'data-policy' && method === 'PATCH') {
      for (const k of Object.keys(body)) if (!['data_use_scope', 'reason'].includes(k)) return bad(k, 'extra_forbidden', 'unknown field')
      if (body.data_use_scope !== 'FARM_ONLY' && body.data_use_scope !== 'ANONYMOUS_STATISTICS_OPT_IN') return bad('data_use_scope', 'invalid', '허용되지 않는 이용 범위입니다')
      if (typeof body.reason !== 'string' || body.reason.trim() === '') return bad('reason', 'required', '사유를 입력해 주세요')
      fake.policy[farmId] = { data_use_scope: body.data_use_scope, updated_at: clock(), updated_by: ACTOR }
      return json(route, 200, fake.policy[farmId])
    }
    if (method === 'POST' && (what === 'consents' || what === 'consents/revoke')) {
      for (const k of Object.keys(body)) if (!['consent_type', 'reason'].includes(k)) return bad(k, 'extra_forbidden', 'unknown field')
      if (body.consent_type !== 'ANONYMOUS_STATISTICS' && body.consent_type !== 'AI_TRAINING') return bad('consent_type', 'invalid', '허용되지 않는 동의 유형입니다')
      if (body.reason !== undefined && typeof body.reason !== 'string') return bad('reason', 'invalid', '사유는 문자열이어야 합니다')
      const type = body.consent_type
      const status = current(farmId).find((c) => c.consent_type === type)?.status
      const grant = what === 'consents'
      if (grant ? status === 'GRANTED' : status !== 'GRANTED') return send(route, err(409, 'INVALID_STATE_TRANSITION', `${type} is ${status}; cannot ${grant ? 'grant' : 'revoke'}`))
      const row = logRow({ consent_type: type, action: grant ? 'GRANT' : 'REVOKE', processed_by: ACTOR, reason: typeof body.reason === 'string' ? body.reason : null })
      rowsOf(farmId).push(row)
      return json(route, 201, row)
    }
    return send(route, err(404, 'NOT_FOUND', 'fake: no such endpoint'))
  })
  return fake
}
