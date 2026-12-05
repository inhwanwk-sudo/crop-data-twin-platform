// @trace FR-AUTH-28
// Pure rules of the temporary-password button on SCR-ACCOUNT-01 (WO-111c, QA-D-031; ADR-0169 #1, ADR-0172 #1). No TC- prefix: unit tests claim no case.
import { describe, expect, it } from 'vitest'
import { ApiError } from '@/api'
import { tempPasswordError, tempPasswordState } from '@/features/farm_business/rules'

const member = (roles: string[], status = 'ACTIVE') => ({ status, roles: roles.map((r) => ({ role_code: r, status: 'ACTIVE' })) })

describe('tempPasswordState', () => {
  it('is not shown to anybody who cannot issue (no ACCOUNT_PASSWORD_RESET here / platform administrator)', () => {
    expect(tempPasswordState({ canIssue: false, member: member(['FIELD_WORKER']) }).visible).toBe(false)
  })
  it('an ordinary active member of the farm is a target', () => {
    for (const r of ['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT']) {
      expect(tempPasswordState({ canIssue: true, member: member([r]) })).toMatchObject({ visible: true, enabled: true, reason: '' })
    }
  })
  it('another owner (representative included) is never a target: visible, disabled, with the reason', () => {
    const s = tempPasswordState({ canIssue: true, member: member(['FARM_OWNER']) })
    expect(s).toMatchObject({ visible: true, enabled: false })
    expect(s.reason).toContain('농장주')
    expect(tempPasswordState({ canIssue: true, member: member(['FIELD_WORKER', 'FARM_OWNER']) }).enabled).toBe(false)
  })
  it('a SYS_ADMIN member and a non-active member are disabled with a reason; a REVOKED owner role does not count', () => {
    expect(tempPasswordState({ canIssue: true, member: member(['SYS_ADMIN']) })).toMatchObject({ enabled: false })
    expect(tempPasswordState({ canIssue: true, member: member(['FIELD_WORKER'], 'INACTIVE') })).toMatchObject({ enabled: false })
    const revokedOwner = { status: 'ACTIVE', roles: [{ role_code: 'FARM_OWNER', status: 'REVOKED' }, { role_code: 'FARM_MANAGER', status: 'ACTIVE' }] }
    expect(tempPasswordState({ canIssue: true, member: revokedOwner }).enabled).toBe(true)
  })
})

describe('tempPasswordError', () => {
  const err = (status: number, error_code = 'X') => new ApiError(status, error_code, '서버 메시지', [], 'c')
  it('explains who can receive a temporary password instead of a bare failure', () => {
    expect(tempPasswordError(err(403)).banner).toContain('다른 농가에도 소속된')
    expect(tempPasswordError(err(409)).banner).toContain('활동 중이 아닌')
    expect(tempPasswordError(err(404)).banner).toContain('찾을 수 없습니다')
  })
  it('a temporary-password session is sent to the change screen, a network failure gets the retry text', () => {
    expect(tempPasswordError(err(403, 'PASSWORD_CHANGE_REQUIRED')).passwordChange).toBe(true)
    expect(tempPasswordError(err(0)).banner).toContain('네트워크')
  })
})
