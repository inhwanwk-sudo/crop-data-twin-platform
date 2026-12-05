// @trace FR-AUTH-28 FR-AUTH-29
// Pure rules: forced password change (ADR-0165), user search (SCR-ACCOUNT-06), temporary password errors, the must-change
// flag in the auth store and the route guard that confines such a session to the change screen.
import { createMemoryHistory } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'
import { ApiError } from '@/api/errors'
import { collectRoutes, createAppRouter } from '@/app/router'
import { useAuthStore } from '@/stores/auth'
import { createMockFetch } from '@/api/mock'
import { createApiClient } from '@/api/client'
import { mapChangeError, validateCurrentPassword, validateNewPassword } from '@/features/auth/passwordRules'
import { hasSearchCondition, searchQuery, resetFailureMessage, unlockBlockedReason, resetBlockedReason, isLocked } from '@/features/account/userRules'

const err = (status: number, code: string, fields: Array<{ field: string; code: string; message: string }> = []) => new ApiError(status, code, '', fields, null)

describe('password change rules', () => {
  it('new password needs 8+ chars and must differ from the current one', () => {
    expect(validateCurrentPassword('')).toMatch(/입력/)
    expect(validateCurrentPassword('x')).toBeNull()
    expect(validateNewPassword('short', 'abc')).toBe('새 비밀번호는 8자 이상 입력해 주세요')
    expect(validateNewPassword('samepassword', 'samepassword')).toBe('새 비밀번호는 현재 비밀번호와 달라야 합니다')
    expect(validateNewPassword('different-one', 'samepassword')).toBeNull()
    expect(validateNewPassword('', 'x')).toMatch(/입력/)
  })
  it('server errors land on the right field', () => {
    expect(mapChangeError(err(400, 'VALIDATION_FAILED', [{ field: 'current_password', code: 'mismatch', message: 'x' }]))).toMatchObject({ field: 'current_password', message: '현재 비밀번호가 맞지 않습니다' })
    expect(mapChangeError(err(400, 'VALIDATION_FAILED', [{ field: 'new_password', code: 'same_as_current', message: 'x' }]))).toMatchObject({ field: 'new_password' })
    expect(mapChangeError(err(423, 'ACCOUNT_LOCKED'))).toMatchObject({ message: '계정이 잠겼습니다. 15분 뒤 다시 시도하세요' })
    expect(mapChangeError(err(0, 'NETWORK_ERROR')).message).toBe('인터넷 연결 후 다시 시도해 주세요')
  })
})

describe('user search rules (SCR-ACCOUNT-06)', () => {
  it('needs at least one non-blank condition; only filled conditions are sent', () => {
    expect(hasSearchCondition({ user_id: '', username: ' ', phone_number: '' })).toBe(false)
    expect(hasSearchCondition({ user_id: 'a', username: '', phone_number: '' })).toBe(true)
    expect(searchQuery({ user_id: ' abc ', username: '', phone_number: '010-1' })).toEqual({ user_id: 'abc', phone_number: '010-1' })
  })
  it('unavailable actions carry a reason', () => {
    expect(isLocked({ locked: true })).toBe(true)
    expect(unlockBlockedReason({ locked: false })).toBe('잠겨 있지 않은 계정입니다')
    expect(unlockBlockedReason({ locked: true })).toBeNull()
    expect(resetBlockedReason({ is_active: false })).toBe('비활성 계정에는 임시 비밀번호를 발급할 수 없습니다')
    expect(resetBlockedReason({ is_active: true })).toBeNull()
  })
  it('a refused temporary password explains who can receive one', () => {
    const m = resetFailureMessage(err(403, 'PERMISSION_DENIED'))
    expect(m).toMatch(/이 계정에는 임시 비밀번호를 발급할 수 없습니다/)
    expect(m).toMatch(/농가 대표자/)
    expect(resetFailureMessage(err(409, 'INVALID_STATE_TRANSITION'))).toMatch(/비활성/)
    expect(resetFailureMessage(err(0, 'NETWORK_ERROR'))).toBe('인터넷 연결 후 다시 시도해 주세요')
  })
})

describe('must_change_password (ADR-0165): store flag and route confinement', () => {
  function setup(fetchImpl?: typeof fetch) {
    setActivePinia(createPinia())
    const store = useAuthStore()
    store.bindClient(createApiClient({ fetchImpl: fetchImpl ?? createMockFetch(), session: store.session, onAuthLost: () => store.clear() }))
    return store
  }
  it('the flag comes from the login response and ends with the session', async () => {
    const store = setup()
    expect(store.mustChangePassword).toBe(false)
    await store.login('temp01', 'temppass1')
    expect(store.isAuthenticated).toBe(true)
    expect(store.mustChangePassword).toBe(true)
    store.clear()
    expect(store.mustChangePassword).toBe(false)
    await store.login('farmer01', 'password1')
    expect(store.mustChangePassword).toBe(false)
  })
  it('a flagged session can only reach the password change screen', async () => {
    const store = setup()
    await store.login('temp01', 'temppass1')
    const router = createAppRouter(createMemoryHistory(), collectRoutes(), store)
    for (const target of ['/', '/login', '/settings/menu', '/admin/users']) {
      await router.push(target)
      expect(router.currentRoute.value.name).toBe('password-change')
    }
  })
  it('an unflagged session is not confined, and anonymous users never see the change screen', async () => {
    const store = setup()
    await store.login('farmer01', 'password1')
    const router = createAppRouter(createMemoryHistory(), collectRoutes(), store)
    await router.push('/')
    expect(router.currentRoute.value.name).not.toBe('password-change')
    store.clear()
    const r2 = createAppRouter(createMemoryHistory(), collectRoutes(), store)
    await r2.push('/password-change')
    expect(r2.currentRoute.value.name).toBe('login')
  })
})
