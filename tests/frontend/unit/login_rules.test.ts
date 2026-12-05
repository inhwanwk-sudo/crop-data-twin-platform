import { validateUserId, validatePassword, loginFailure } from '@/features/auth/loginRules'
import { ApiError } from '@/api/errors'

describe('SCR-COMMON-01 field rules (ADR-0090)', () => {
  it.each([
    ['abcd', true],
    ['a1b2c3d4e5f6g7h8i9j0', true],
    ['abc', false],
    ['a1b2c3d4e5f6g7h8i9j0k', false],
    ['ABCD', false],
    ['ab_cd', false],
    ['한글사용자', false],
    ['', false],
  ])('user_id %s valid=%s', (v, ok) => {
    expect(validateUserId(v) === null).toBe(ok)
  })
  it('user_id error messages: required vs format', () => {
    expect(validateUserId('')).toMatch(/입력/)
    expect(validateUserId('ab')).toMatch(/4~20/)
  })
  it.each([
    ['12345678', true],
    ['1234567', false],
    ['', false],
  ])('password %s valid=%s', (v, ok) => {
    expect(validatePassword(v) === null).toBe(ok)
  })
})

describe('login failure presentation', () => {
  const e = (status: number, code: string) => new ApiError(status, code, 'server text', [], 'c')
  it('401 uses the fixed non-revealing sentence regardless of server text', () => {
    expect(loginFailure(e(401, 'AUTH_INVALID'))).toEqual({
      kind: 'invalid',
      message: '사용자 ID 또는 비밀번호가 맞지 않습니다',
      lockInputs: false,
    })
  })
  it('423 locks inputs with the 15-minute notice', () => {
    expect(loginFailure(e(423, 'ACCOUNT_LOCKED'))).toEqual({
      kind: 'locked',
      message: '계정이 잠겼습니다. 15분 뒤 다시 시도하세요',
      lockInputs: true,
    })
  })
  it('429 asks to retry later', () => {
    expect(loginFailure(e(429, 'RATE_LIMITED')).message).toBe('잠시 후 다시 시도하세요')
  })
  it('network failure -> offline notice; other errors -> generic notice (no server detail leak)', () => {
    expect(loginFailure(e(0, 'NETWORK_ERROR')).kind).toBe('offline')
    const g = loginFailure(e(500, 'INTERNAL_ERROR'))
    expect(g.kind).toBe('error')
    expect(g.message).not.toContain('server text')
  })
  it('non-ApiError throwables become the generic notice', () => {
    expect(loginFailure(new Error('boom')).kind).toBe('error')
  })
})
