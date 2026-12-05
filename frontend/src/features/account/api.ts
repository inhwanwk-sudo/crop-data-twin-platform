// @trace FR-AUTH-26 FR-AUTH-27 FR-AUTH-28 FR-AUTH-29
// Account API calls (API spec Core v1.26 section 14, ADR-0165/0169). Contract confirmed by the backend WOs (WO-103/104/116 PASS).
// Public calls (no bearer): otp/send, otp/verify, signup, otp-provider-notice. SYS_ADMIN global calls name no farm.
import { useAuthStore } from '@/stores/auth'
import { searchQuery, type UserRow, type UserSearchForm } from './userRules'

const api = () => useAuthStore().api()
const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
const bad = (what: string) => new Error(`Unexpected ${what} response`)

export interface OtpSent {
  expires_in_seconds: number
  resend_interval_seconds: number
}

export async function sendOtp(phoneDigits: string): Promise<OtpSent> {
  const r = await api().post<unknown>('/auth/otp/send', { phone_number: phoneDigits }, { auth: false })
  if (!isObj(r) || typeof r.expires_in_seconds !== 'number' || typeof r.resend_interval_seconds !== 'number') throw bad('otp/send')
  return { expires_in_seconds: r.expires_in_seconds, resend_interval_seconds: r.resend_interval_seconds }
}

export interface OtpVerified {
  signup_token: string
  signup_window_seconds: number
}

/** The token is one-time and short-lived (30 minutes); callers keep it in memory only. */
export async function verifyOtp(phoneDigits: string, code: string): Promise<OtpVerified> {
  const r = await api().post<unknown>('/auth/otp/verify', { phone_number: phoneDigits, code }, { auth: false })
  if (!isObj(r) || r.verified !== true || typeof r.signup_token !== 'string' || r.signup_token === '') throw bad('otp/verify')
  return { signup_token: r.signup_token, signup_window_seconds: typeof r.signup_window_seconds === 'number' ? r.signup_window_seconds : 1800 }
}

export async function signup(body: Record<string, unknown>): Promise<void> {
  await api().post('/auth/signup', body, { auth: false })
}

export interface ProviderNotice {
  provider_name: string
  entrusted_task: string | null
  entrustment_notice: string
  notice_version: string
}

/** null = no active sender (404): the notice area is hidden. Any other failure also hides it (the form stays usable). */
export async function fetchProviderNotice(): Promise<ProviderNotice | null> {
  try {
    const r = await api().get<unknown>('/auth/otp-provider-notice', { auth: false })
    if (!isObj(r) || typeof r.provider_name !== 'string' || typeof r.entrustment_notice !== 'string' || typeof r.notice_version !== 'string') return null
    return {
      provider_name: r.provider_name,
      entrusted_task: typeof r.entrusted_task === 'string' ? r.entrusted_task : null,
      entrustment_notice: r.entrustment_notice,
      notice_version: r.notice_version,
    }
  } catch {
    return null
  }
}

function asUser(v: unknown): UserRow {
  if (!isObj(v) || typeof v.app_user_id !== 'string' || typeof v.user_id !== 'string') throw bad('users item')
  const s = (x: unknown) => (typeof x === 'string' ? x : null)
  return {
    app_user_id: v.app_user_id,
    user_id: v.user_id,
    username: typeof v.username === 'string' ? v.username : '',
    phone_number: s(v.phone_number),
    is_active: v.is_active !== false,
    phone_verified_at: s(v.phone_verified_at),
    locked: v.locked === true,
    locked_until: s(v.locked_until),
    created_at: typeof v.created_at === 'string' ? v.created_at : '',
  }
}

/** GET /users (SYS_ADMIN, no farm named). The caller checks the form first: no condition = no request. */
export async function searchUsers(form: UserSearchForm): Promise<UserRow[]> {
  const r = await api().get<unknown>('/users', { query: searchQuery(form) })
  if (!isObj(r) || !Array.isArray(r.items)) throw bad('users')
  return r.items.map(asUser)
}

/** POST /users/{id}/password-reset: the temporary password is in this response only; the caller shows it once. */
export async function issueTemporaryPassword(appUserId: string): Promise<string> {
  const r = await api().post<unknown>(`/users/${encodeURIComponent(appUserId)}/password-reset`)
  if (!isObj(r) || typeof r.temporary_password !== 'string' || r.temporary_password === '') throw bad('password-reset')
  return r.temporary_password
}

/** POST /admin/users/{id}/unlock (SYS_ADMIN). */
export async function unlockUser(appUserId: string): Promise<void> {
  await api().post(`/admin/users/${encodeURIComponent(appUserId)}/unlock`)
}
