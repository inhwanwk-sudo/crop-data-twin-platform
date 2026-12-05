// Network-boundary fake of the W1 account APIs for the MOCK-mode E2E (WO-111): /auth/otp/*, /auth/signup,
// /auth/otp-provider-notice, /auth/password/change, GET /users, POST /users/{id}/password-reset,
// POST /admin/users/{id}/unlock, /admin/otp-providers, /role-permissions, /role-data-scopes.
// Shapes follow the REAL backend (backend/app/modules/{otp,signup,user_admin,authz}, ADR-0165/0169), not only the spec.
// /auth/me and /nav-menu-items come from the menu fake (installFakeBackend); login uses the in-repo mock auth adapter.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type Fake, type FakeOptions } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode } from '../../menu/support/fakeBackend'

export const GOOD_CODE = '123456'

export interface FakeUser {
  app_user_id: string
  user_id: string
  username: string
  phone_number: string // already masked, as the server returns it
  is_active: boolean
  phone_verified_at: string | null
  locked: boolean
  locked_until: string | null
  created_at: string
}

export interface FakeProvider {
  provider_id: string
  provider_name: string
  entrusted_task: string | null
  entrustment_notice: string
  notice_version: string
  effective_start_date: string
  effective_end_date: string | null
  is_active: boolean
}

export interface AccountFake {
  base: Fake
  /** `METHOD /path` of every account API request the fake saw. */
  calls: string[]
  /** Parsed JSON bodies by `METHOD /path-with-{id}`. */
  bodies: Record<string, unknown[]>
  users: FakeUser[]
  providers: FakeProvider[]
  /** Next request of this kind (`METHOD /path-with-{id}`) answers with this error once. */
  failNext: Record<string, { status: number; error_code: string; message?: string; field?: string; code?: string } | undefined>
  /** Count of wrong OTP codes seen. */
  wrongCodes: number
  /** Passwords the fake accepts as `current_password` (default: the temporary one). */
  currentPassword: string
  /** Real user ids that already exist (signup 409). */
  takenUserIds: Set<string>
}

const ISO = '2026-11-19T00:00:00+00:00'

export const U_OWNER: FakeUser = {
  app_user_id: '00000000-0000-4000-8000-0000000000a1',
  user_id: 'owner01',
  username: '박대표',
  phone_number: '010-****-1111',
  is_active: true,
  phone_verified_at: ISO,
  locked: false,
  locked_until: null,
  created_at: ISO,
}
export const U_LOCKED: FakeUser = {
  app_user_id: '00000000-0000-4000-8000-0000000000a2',
  user_id: 'locked02',
  username: '이잠김',
  phone_number: '010-****-2222',
  is_active: true,
  phone_verified_at: ISO,
  locked: true,
  locked_until: '2026-11-19T01:00:00+00:00',
  created_at: ISO,
}
export const U_INACTIVE: FakeUser = {
  app_user_id: '00000000-0000-4000-8000-0000000000a3',
  user_id: 'quit0003',
  username: '최탈퇴',
  phone_number: '010-****-3333',
  is_active: false,
  phone_verified_at: null,
  locked: false,
  locked_until: null,
  created_at: ISO,
}

export const P_ACTIVE: FakeProvider = {
  provider_id: '00000000-0000-4000-8000-0000000000b2',
  provider_name: '가나다문자',
  entrusted_task: 'OTP 문자 발송',
  entrustment_notice: '휴대폰 인증번호 발송을 위해 전화번호를 가나다문자에 위탁합니다.',
  notice_version: 'v2',
  effective_start_date: '2026-06-01',
  effective_end_date: null,
  is_active: true,
}
export const P_ENDED: FakeProvider = {
  provider_id: '00000000-0000-4000-8000-0000000000b1',
  provider_name: '라마바문자',
  entrusted_task: 'OTP 문자 발송',
  entrustment_notice: '라마바문자에 위탁합니다.',
  notice_version: 'v1',
  effective_start_date: '2026-01-01',
  effective_end_date: '2026-05-31',
  is_active: false,
}

export interface AccountFakeOptions extends FakeOptions {
  users?: FakeUser[]
  providers?: FakeProvider[]
}

const err = (status: number, error_code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code, message, field_errors: fields, correlation_id: 'fake-' + error_code.toLowerCase() },
})

const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })

export async function installAccountFake(page: Page, opts: AccountFakeOptions): Promise<AccountFake> {
  const base = await installFakeBackend(page, opts)
  const f: AccountFake = {
    base,
    calls: [],
    bodies: {},
    users: opts.users ? [...opts.users] : [{ ...U_OWNER }, { ...U_LOCKED }, { ...U_INACTIVE }],
    providers: opts.providers ? opts.providers.map((p) => ({ ...p })) : [{ ...P_ENDED }, { ...P_ACTIVE }],
    failNext: {},
    wrongCodes: 0,
    currentPassword: 'TempPass1234',
    takenUserIds: new Set(['taken01']),
  }
  let providerSeq = 100

  const take = (key: string) => {
    const e = f.failNext[key]
    if (e) f.failNext[key] = undefined
    return e
  }
  const record = (route: Route, key: string, shown: string) => {
    f.calls.push(shown)
    let body: unknown = undefined
    try {
      body = route.request().postDataJSON() ?? undefined
    } catch {
      body = undefined
    }
    if (body !== undefined || route.request().method() !== 'GET') (f.bodies[key] ??= []).push(body ?? {})
    return body as Record<string, unknown> | undefined
  }
  const failWith = (route: Route, e: NonNullable<AccountFake['failNext'][string]>) =>
    json(route, e.status, err(e.status, e.error_code, e.message ?? '오류', e.field ? [{ field: e.field, code: e.code ?? 'invalid', message: e.message ?? '오류' }] : []).body)

  // ---- public auth endpoints
  await page.route('**/api/v1/auth/otp/send', async (route) => {
    const body = record(route, 'POST /auth/otp/send', 'POST /auth/otp/send')
    const e = take('POST /auth/otp/send')
    if (e) return failWith(route, e)
    if (!/^010\d{8}$/.test(String(body?.phone_number ?? ''))) return json(route, 400, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', [{ field: 'phone_number', code: 'invalid', message: '형식 오류' }]).body)
    return json(route, 200, { expires_in_seconds: 180, resend_interval_seconds: 60 })
  })
  await page.route('**/api/v1/auth/otp/verify', async (route) => {
    const body = record(route, 'POST /auth/otp/verify', 'POST /auth/otp/verify')
    const e = take('POST /auth/otp/verify')
    if (e) return failWith(route, e)
    if (body?.code !== GOOD_CODE) {
      f.wrongCodes += 1
      return json(route, 400, err(400, 'VALIDATION_FAILED', '인증번호가 맞지 않거나 만료되었습니다', [{ field: 'code', code: 'invalid_or_expired', message: '인증번호가 맞지 않거나 만료되었습니다' }]).body)
    }
    return json(route, 200, { verified: true, signup_token: 'tok_' + 'x'.repeat(40), signup_window_seconds: 1800 })
  })
  await page.route('**/api/v1/auth/signup', async (route) => {
    const body = record(route, 'POST /auth/signup', 'POST /auth/signup')
    const e = take('POST /auth/signup')
    if (e) return failWith(route, e)
    if (!body?.signup_token) return json(route, 400, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요').body)
    if (f.takenUserIds.has(String(body.user_id))) {
      return json(route, 409, err(409, 'CONFLICT', '이미 사용 중인 사용자 ID입니다', [{ field: 'user_id', code: 'duplicate_user_id', message: '이미 사용 중인 사용자 ID입니다' }]).body)
    }
    return json(route, 201, { app_user_id: 'new-user', user_id: body.user_id, username: body.username })
  })
  await page.route('**/api/v1/auth/otp-provider-notice', async (route) => {
    f.calls.push('GET /auth/otp-provider-notice')
    const active = f.providers.find((p) => p.is_active)
    if (!active) return json(route, 404, err(404, 'NOT_FOUND', '현재 적용 중인 OTP 발송 사업자가 없습니다').body)
    return json(route, 200, {
      provider_name: active.provider_name,
      entrusted_task: active.entrusted_task,
      entrustment_notice: active.entrustment_notice,
      notice_version: active.notice_version,
    })
  })
  await page.route('**/api/v1/auth/password/change', async (route) => {
    const body = record(route, 'POST /auth/password/change', 'POST /auth/password/change')
    const e = take('POST /auth/password/change')
    if (e) return failWith(route, e)
    if (body?.current_password !== f.currentPassword) {
      return json(route, 400, err(400, 'VALIDATION_FAILED', '현재 비밀번호가 맞지 않습니다', [{ field: 'current_password', code: 'mismatch', message: '현재 비밀번호가 맞지 않습니다' }]).body)
    }
    if (body?.new_password === body?.current_password) {
      return json(route, 400, err(400, 'VALIDATION_FAILED', '새 비밀번호가 현재와 같습니다', [{ field: 'new_password', code: 'same_as_current', message: '새 비밀번호가 현재와 같습니다' }]).body)
    }
    return route.fulfill({ status: 204 })
  })

  // ---- SYS_ADMIN: users
  await page.route(/\/api\/v1\/users(\?.*)?$/, async (route) => {
    const url = new URL(route.request().url())
    record(route, 'GET /users', 'GET /users' + url.search)
    const e = take('GET /users')
    if (e) return failWith(route, e)
    const isAdmin = (opts.memberships ?? [{ role_code: opts.role }]).some((m) => m.role_code === 'SYS_ADMIN')
    if (!isAdmin) return json(route, 403, err(403, 'PERMISSION_DENIED', '권한이 없습니다').body)
    const q = (k: string) => (url.searchParams.get(k) ?? '').trim()
    const digits = (s: string) => s.replace(/\D/g, '')
    const hit = (u: FakeUser) =>
      (q('user_id') !== '' && u.user_id.includes(q('user_id'))) ||
      (q('username') !== '' && u.username.includes(q('username'))) ||
      (q('phone_number') !== '' && digits(u.phone_number).includes(digits(q('phone_number'))))
    const none = q('user_id') === '' && q('username') === '' && q('phone_number') === ''
    return json(route, 200, { items: none ? [] : f.users.filter(hit) })
  })
  await page.route(/\/api\/v1\/users\/[^/]+\/password-reset$/, async (route) => {
    const id = route.request().url().split('/users/')[1].split('/')[0]
    record(route, 'POST /users/{id}/password-reset', `POST /users/${id}/password-reset`)
    const e = take('POST /users/{id}/password-reset')
    if (e) return failWith(route, e)
    const u = f.users.find((x) => x.app_user_id === id)
    if (!u) return json(route, 404, err(404, 'NOT_FOUND', '사용자를 찾을 수 없습니다').body)
    if (!u.is_active) return json(route, 409, err(409, 'INVALID_STATE_TRANSITION', '비활성 계정에는 임시 비밀번호를 발급할 수 없습니다').body)
    return route.fulfill({ status: 200, contentType: 'application/json', headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify({ temporary_password: f.currentPassword, must_change_on_first_login: true }) })
  })
  await page.route(/\/api\/v1\/admin\/users\/[^/]+\/unlock$/, async (route) => {
    const id = route.request().url().split('/users/')[1].split('/')[0]
    record(route, 'POST /admin/users/{id}/unlock', `POST /admin/users/${id}/unlock`)
    const e = take('POST /admin/users/{id}/unlock')
    if (e) return failWith(route, e)
    const u = f.users.find((x) => x.app_user_id === id)
    if (!u) return json(route, 404, err(404, 'NOT_FOUND', '사용자를 찾을 수 없습니다').body)
    u.locked = false
    u.locked_until = null
    return json(route, 200, { app_user_id: id, failed_login_count: 0, locked_until: null })
  })

  // ---- SYS_ADMIN: OTP providers
  await page.route(/\/api\/v1\/admin\/otp-providers(\/[^/?]+)?(\?.*)?$/, async (route) => {
    const req = route.request()
    const m = /\/admin\/otp-providers(?:\/([^/?]+))?/.exec(req.url())
    const id = m?.[1]
    const key = `${req.method()} /admin/otp-providers${id ? '/{id}' : ''}`
    const body = record(route, key, `${req.method()} /admin/otp-providers${id ? '/' + id : ''}`)
    const e = take(key)
    if (e) return failWith(route, e)
    const isAdmin = (opts.memberships ?? [{ role_code: opts.role }]).some((x) => x.role_code === 'SYS_ADMIN')
    if (!isAdmin) return json(route, 403, err(403, 'PERMISSION_DENIED', '권한이 없습니다').body)
    if (req.method() === 'GET') return json(route, 200, { items: [...f.providers].sort((a, b) => a.effective_start_date.localeCompare(b.effective_start_date)) })
    if (req.method() === 'POST') {
      const latest = f.providers.reduce((mx, p) => (p.effective_start_date > mx ? p.effective_start_date : mx), '')
      if (latest && String(body?.effective_start_date) < latest) {
        return json(route, 422, err(422, 'UNPROCESSABLE', '적용시작일이 직전 사업자의 적용시작일보다 빠릅니다', [{ field: 'effective_start_date', code: 'before_previous_start', message: '적용시작일이 직전 사업자의 적용시작일보다 빠릅니다' }]).body)
      }
      for (const p of f.providers) if (p.is_active) { p.is_active = false; p.effective_end_date = '2026-11-18' }
      const row: FakeProvider = {
        provider_id: `00000000-0000-4000-8000-${String(++providerSeq).padStart(12, '0')}`,
        provider_name: String(body?.provider_name),
        entrusted_task: (body?.entrusted_task as string | undefined) ?? null,
        entrustment_notice: String(body?.entrustment_notice),
        notice_version: String(body?.notice_version),
        effective_start_date: String(body?.effective_start_date),
        effective_end_date: null,
        is_active: true,
      }
      f.providers.push(row)
      return json(route, 201, row)
    }
    if (req.method() === 'PATCH' && id) {
      const row = f.providers.find((p) => p.provider_id === id)
      if (!row) return json(route, 404, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다').body)
      if (!row.is_active) return json(route, 409, err(409, 'INVALID_STATE_TRANSITION', '이미 종료된 행은 수정할 수 없습니다').body)
      if (typeof body?.reason !== 'string' || body.reason.trim() === '') return json(route, 400, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', [{ field: 'reason', code: 'required', message: '사유는 필수입니다' }]).body)
      if (body.entrustment_notice !== undefined) row.entrustment_notice = String(body.entrustment_notice)
      if (body.notice_version !== undefined) row.notice_version = String(body.notice_version)
      if (body.effective_end_date !== undefined) {
        if (String(body.effective_end_date) < row.effective_start_date) {
          return json(route, 422, err(422, 'UNPROCESSABLE', '종료일이 적용시작일보다 빠릅니다', [{ field: 'effective_end_date', code: 'before_start', message: '종료일이 적용시작일보다 빠릅니다' }]).body)
        }
        row.effective_end_date = String(body.effective_end_date)
        row.is_active = false
      }
      return json(route, 200, row)
    }
    return json(route, 404, err(404, 'NOT_FOUND', 'fake: no such endpoint').body)
  })

  // ---- role matrix (read only)
  await page.route(/\/api\/v1\/role-permissions(\?.*)?$/, async (route) => {
    record(route, 'GET /role-permissions', 'GET /role-permissions' + new URL(route.request().url()).search)
    const e = take('GET /role-permissions')
    if (e) return failWith(route, e)
    const items = Object.entries(SEED_PERMISSIONS).flatMap(([role_code, codes]) =>
      codes.map((permission_code, i) => ({ role_permission_id: `${role_code}-${i}`, role_code, permission_id: `perm-${permission_code}`, permission_code })),
    )
    return json(route, 200, { items })
  })
  await page.route(/\/api\/v1\/role-data-scopes(\?.*)?$/, async (route) => {
    record(route, 'GET /role-data-scopes', 'GET /role-data-scopes' + new URL(route.request().url()).search)
    const e = take('GET /role-data-scopes')
    if (e) return failWith(route, e)
    const scopes: Record<string, string> = {
      FARM_OWNER: 'ALL_FARM', FARM_MANAGER: 'ALL_FARM', SYS_ADMIN: 'ALL_FARM', FIELD_WORKER: 'ASSIGNED_FIELDS',
      SALES_MANAGER: 'SALES_DATA', ACCOUNT_MANAGER: 'FINANCIAL_DATA', CONSULTANT: 'READ_ONLY',
    }
    return json(route, 200, { items: Object.entries(scopes).map(([role_code, data_scope_code]) => ({ role_data_scope_id: 'scope-' + role_code, role_code, data_scope_code })) })
  })
  return f
}
