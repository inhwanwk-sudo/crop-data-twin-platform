// @trace FR-AUTH-26 FR-AUTH-27
// Pure rules of SCR-ACCOUNT-05 (sign-up) and the OTP timers/messages; kept in .ts so they are type-checked (README).
import { ApiError } from '@/api/errors'
import {
  canSubmitSignup,
  formatMmSs,
  mapSendOtpError,
  mapSignupError,
  mapVerifyOtpError,
  normalizePhone,
  secondsLeft,
  signupBody,
  validateCode,
  validateEmail,
  validatePhone,
  validateSignupPassword,
  validateUsername,
} from '@/features/account/signupRules'

const err = (status: number, code: string, message = '', fields: Array<{ field: string; code: string; message: string }> = []) => new ApiError(status, code, message, fields, null)

describe('field rules (screen spec SCR-ACCOUNT-05 field table)', () => {
  it('phone: 010-XXXX-XXXX with optional hyphens, sent as digits only', () => {
    expect(validatePhone('010-1234-5678')).toBeNull()
    expect(validatePhone('01012345678')).toBeNull()
    expect(validatePhone('')).toMatch(/입력/)
    expect(validatePhone('011-1234-5678')).toMatch(/010/)
    expect(validatePhone('010-123-5678')).toMatch(/010/)
    expect(normalizePhone(' 010-1234-5678 ')).toBe('01012345678')
  })
  it('username 1~20 chars after trimming', () => {
    expect(validateUsername('홍길동')).toBeNull()
    expect(validateUsername('   ')).toMatch(/입력/)
    expect(validateUsername('가'.repeat(21))).toMatch(/20자/)
    expect(validateUsername('가'.repeat(20))).toBeNull()
  })
  it('OTP code is exactly six digits', () => {
    expect(validateCode('123456')).toBeNull()
    expect(validateCode('12345')).toMatch(/6자리/)
    expect(validateCode('12345a')).toMatch(/6자리/)
  })
  it('password 8+ chars with no confirm field; e-mail optional but well-formed when given', () => {
    expect(validateSignupPassword('1234567')).toMatch(/8자/)
    expect(validateSignupPassword('12345678')).toBeNull()
    expect(validateEmail('')).toBeNull()
    expect(validateEmail('a@b.co')).toBeNull()
    expect(validateEmail('a@b')).toMatch(/이메일/)
  })
})

describe('timers', () => {
  it('secondsLeft never goes below zero and rounds up', () => {
    expect(secondsLeft(10_000, 0)).toBe(10)
    expect(secondsLeft(10_000, 9_500)).toBe(1)
    expect(secondsLeft(10_000, 20_000)).toBe(0)
  })
  it('formatMmSs', () => {
    expect(formatMmSs(180)).toBe('3:00')
    expect(formatMmSs(59)).toBe('0:59')
    expect(formatMmSs(0)).toBe('0:00')
  })
})

describe('primary action (가입하기: all nine items met)', () => {
  const ok = { userIdOk: true, usernameOk: true, phoneVerified: true, passwordOk: true, emailOk: true, termsAgreed: true, privacyAgreed: true, submitting: false }
  it('is enabled only when everything required is met', () => {
    expect(canSubmitSignup(ok)).toBe(true)
    for (const k of ['userIdOk', 'usernameOk', 'phoneVerified', 'passwordOk', 'emailOk', 'termsAgreed', 'privacyAgreed'] as const) {
      expect(canSubmitSignup({ ...ok, [k]: false })).toBe(false)
    }
    expect(canSubmitSignup({ ...ok, submitting: true })).toBe(false)
  })
})

describe('request body', () => {
  it('has exactly the defined fields, no role/farm, optional parts omitted when empty', () => {
    const b = signupBody({ userId: 'abcd', username: ' 홍 ', phone: '010-1234-5678', token: 'tok', password: 'password1', email: '', terms: true, privacy: true, marketing: false })
    expect(b).toEqual({ user_id: 'abcd', username: '홍', phone_number: '01012345678', signup_token: 'tok', password: 'password1', terms_agreed: true, privacy_agreed: true, marketing_agreed: false })
    expect(Object.keys(signupBody({ userId: 'abcd', username: 'x', phone: '01012345678', token: 't', password: 'password1', email: 'a@b.co', terms: true, privacy: true, marketing: true }))).toContain('email')
  })
})

describe('error mapping', () => {
  it('OTP send: 429 keeps the server guidance, network = connect notice, 503 = could not send', () => {
    expect(mapSendOtpError(err(429, 'RATE_LIMITED', '하루 인증번호 요청 횟수를 초과했습니다'))).toMatchObject({ kind: 'rate', message: '하루 인증번호 요청 횟수를 초과했습니다' })
    expect(mapSendOtpError(err(429, 'RATE_LIMITED', ''))).toMatchObject({ kind: 'rate', message: expect.stringMatching(/잠시 후/) })
    expect(mapSendOtpError(err(0, 'NETWORK_ERROR'))).toMatchObject({ kind: 'offline', message: '인터넷 연결 후 다시 시도해 주세요' })
    expect(mapSendOtpError(err(503, 'INTERNAL_ERROR', '인증번호를 보내지 못했습니다. 잠시 후 다시 시도하세요')).kind).toBe('error')
    expect(mapSendOtpError(err(400, 'VALIDATION_FAILED', '', [{ field: 'phone_number', code: 'invalid', message: 'x' }])).kind).toBe('invalid')
  })
  it('OTP verify: the 5th wrong code voids the number; other failures count up', () => {
    const wrong = err(400, 'VALIDATION_FAILED', '', [{ field: 'code', code: 'invalid_or_expired', message: 'x' }])
    expect(mapVerifyOtpError(wrong, 1)).toMatchObject({ kind: 'wrong', voided: false, message: '인증번호가 맞지 않거나 만료되었습니다' })
    expect(mapVerifyOtpError(wrong, 5)).toMatchObject({ kind: 'wrong', voided: true, message: '인증번호를 5회 잘못 입력해 인증번호가 무효가 되었습니다. 인증번호를 다시 받아 주세요' })
    expect(mapVerifyOtpError(err(0, 'NETWORK_ERROR'), 0).kind).toBe('offline')
  })
  it('sign-up: 409 names the duplicated field, 422 resets the verification, 400 unknown field is a generic error', () => {
    expect(mapSignupError(err(409, 'CONFLICT', '', [{ field: 'user_id', code: 'duplicate_user_id', message: 'x' }]))).toMatchObject({ field: 'user_id', message: '이미 사용 중인 사용자 ID입니다', resetVerification: false })
    expect(mapSignupError(err(409, 'CONFLICT', '', [{ field: 'phone_number', code: 'duplicate_phone', message: 'x' }]))).toMatchObject({ field: 'phone_number', message: '이미 가입된 휴대폰번호입니다', resetVerification: false })
    expect(mapSignupError(err(422, 'UNPROCESSABLE'))).toMatchObject({ resetVerification: true, message: '휴대폰 인증이 만료되었거나 유효하지 않습니다. 다시 인증해 주세요' })
    expect(mapSignupError(err(0, 'NETWORK_ERROR'))).toMatchObject({ message: '인터넷 연결 후 다시 시도해 주세요', resetVerification: false })
    expect(mapSignupError(err(400, 'VALIDATION_FAILED')).resetVerification).toBe(false)
  })
})
