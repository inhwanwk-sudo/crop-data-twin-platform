// @trace FR-AUTH-26 FR-AUTH-27
// SCR-ACCOUNT-05 (사용자 회원가입): field rules, OTP timers, primary-action state and error mapping. Pure functions (type-checked).
// Field table of the screen spec: user_id (lowercase letters+digits 4~20, ADR-0090), username 1~20, phone_number (010-XXXX-XXXX,
// sent as digits only), code (6 digits, 3 minutes), password (8+, no confirm), email (optional), terms/privacy (required),
// marketing (optional). Contract: ADR-0092/0093/0169 (send -> verify -> sign-up with the one-time signup_token).
import { ApiError } from '@/api/errors'
import { validatePassword, validateUserId } from '@/features/auth/loginRules'
import { GENERIC_RETRY, OFFLINE_RETRY, fieldErrorOf, isOffline } from './errors'

export { validateUserId }
export const validateSignupPassword = validatePassword

const PHONE = /^010-?\d{4}-?\d{4}$/

/** Digits-only form of the number (stored form, ADR-0165 #5). */
export function normalizePhone(v: string): string {
  return v.trim().replace(/-/g, '')
}

export function validatePhone(v: string): string | null {
  const t = v.trim()
  if (t === '') return '휴대폰번호를 입력해 주세요'
  if (!PHONE.test(t)) return '휴대폰번호는 010-XXXX-XXXX 형식으로 입력해 주세요'
  return null
}

export function validateUsername(v: string): string | null {
  const t = v.trim()
  if (t === '') return '사용자 이름을 입력해 주세요'
  if (t.length > 20) return '사용자 이름은 20자 이내로 입력해 주세요'
  return null
}

export function validateCode(v: string): string | null {
  return /^\d{6}$/.test(v.trim()) ? null : '인증번호는 6자리 숫자로 입력해 주세요'
}

export function validateEmail(v: string): string | null {
  const t = v.trim()
  if (t === '') return null // optional
  return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(t) ? null : '이메일 형식이 맞지 않습니다'
}

/** Whole seconds left until `deadlineMs` (rounded up, never negative). */
export function secondsLeft(deadlineMs: number, nowMs: number): number {
  return Math.max(0, Math.ceil((deadlineMs - nowMs) / 1000))
}

export function formatMmSs(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

export interface SubmitState {
  userIdOk: boolean
  usernameOk: boolean
  phoneVerified: boolean
  passwordOk: boolean
  emailOk: boolean
  termsAgreed: boolean
  privacyAgreed: boolean
  submitting: boolean
}

/** 가입하기 is active when the required items are met; marketing consent never matters (spec item 9). */
export function canSubmitSignup(s: SubmitState): boolean {
  return s.userIdOk && s.usernameOk && s.phoneVerified && s.passwordOk && s.emailOk && s.termsAgreed && s.privacyAgreed && !s.submitting
}

export interface SignupInput {
  userId: string
  username: string
  phone: string
  token: string
  password: string
  email: string
  terms: boolean
  privacy: boolean
  marketing: boolean
}

/** Exactly the fields POST /auth/signup defines (anything else is a 400); never a role or farm. */
export function signupBody(i: SignupInput): Record<string, unknown> {
  const body: Record<string, unknown> = {
    user_id: i.userId,
    username: i.username.trim(),
    phone_number: normalizePhone(i.phone),
    signup_token: i.token,
    password: i.password,
    terms_agreed: i.terms,
    privacy_agreed: i.privacy,
    marketing_agreed: i.marketing,
  }
  if (i.email.trim() !== '') body.email = i.email.trim()
  return body
}

export type OtpFailureKind = 'rate' | 'offline' | 'invalid' | 'error'
export interface SendFailure {
  kind: OtpFailureKind
  message: string
}

/** POST /auth/otp/send failures. 429 carries the server's own guidance (1-minute interval / daily limit / IP limit). */
export function mapSendOtpError(e: unknown): SendFailure {
  if (isOffline(e)) return { kind: 'offline', message: OFFLINE_RETRY }
  if (e instanceof ApiError) {
    if (e.status === 429) return { kind: 'rate', message: e.message.trim() !== '' ? e.message : '요청이 많습니다. 잠시 후 다시 시도해 주세요' }
    if (fieldErrorOf(e, 'phone_number')) return { kind: 'invalid', message: '휴대폰번호는 010-XXXX-XXXX 형식으로 입력해 주세요' }
    if (e.status === 503 && e.message.trim() !== '') return { kind: 'error', message: e.message }
  }
  return { kind: 'error', message: GENERIC_RETRY }
}

export interface VerifyFailure {
  kind: 'wrong' | 'offline' | 'rate' | 'error'
  message: string
  /** The 5th failure voids the number's code: the user must request a new one (ADR-0093). */
  voided: boolean
}

export const MAX_OTP_FAILURES = 5

/** POST /auth/otp/verify failures; `failures` counts this one (the server answers every wrong/expired code the same way). */
export function mapVerifyOtpError(e: unknown, failures: number): VerifyFailure {
  if (isOffline(e)) return { kind: 'offline', message: OFFLINE_RETRY, voided: false }
  if (e instanceof ApiError) {
    if (e.status === 429) return { kind: 'rate', message: '잠시 후 다시 시도해 주세요', voided: false }
    if (e.status === 400) {
      if (failures >= MAX_OTP_FAILURES) {
        return { kind: 'wrong', message: '인증번호를 5회 잘못 입력해 인증번호가 무효가 되었습니다. 인증번호를 다시 받아 주세요', voided: true }
      }
      return { kind: 'wrong', message: '인증번호가 맞지 않거나 만료되었습니다', voided: false }
    }
  }
  return { kind: 'error', message: GENERIC_RETRY, voided: false }
}

export interface SignupFailure {
  field?: 'user_id' | 'phone_number'
  message: string
  /** 422: the phone confirmation was refused (expired, used, not matching): confirm the phone again. */
  resetVerification: boolean
}

/** POST /auth/signup failures: 409 names the duplicate right under the field (no pre-check API exists, ADR-0169 #6). */
export function mapSignupError(e: unknown): SignupFailure {
  if (isOffline(e)) return { message: OFFLINE_RETRY, resetVerification: false }
  if (e instanceof ApiError) {
    if (e.status === 409) {
      if (fieldErrorOf(e, 'user_id')) return { field: 'user_id', message: '이미 사용 중인 사용자 ID입니다', resetVerification: false }
      if (fieldErrorOf(e, 'phone_number')) return { field: 'phone_number', message: '이미 가입된 휴대폰번호입니다', resetVerification: false }
    }
    if (e.status === 422) return { message: '휴대폰 인증이 만료되었거나 유효하지 않습니다. 다시 인증해 주세요', resetVerification: true }
  }
  return { message: GENERIC_RETRY, resetVerification: false }
}
