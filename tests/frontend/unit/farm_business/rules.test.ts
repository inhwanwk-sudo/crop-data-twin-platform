// @trace FR-AUTH-06 FR-AUTH-07 FR-AUTH-08 FR-AUTH-09 FR-AUTH-10 FR-AUTH-14 FR-AUTH-15 FR-AUTH-17 FR-AUTH-23 FR-AUTH-01
// Pure rules of SCR-ACCOUNT-01 (WO-112). No TC- prefix: the defined FE cases are E2E only (test_cases.csv); these unit
// tests claim no case. Field names are the API field names (screen spec Core v1.33 = API spec Core v1.26 section 14).
import { describe, expect, it } from 'vitest'
import { ApiError } from '@/api'
import {
  BUSINESS_TYPES,
  ROLE_CODES,
  buildCreateBody,
  buildPatchBody,
  buildTransferBody,
  businessTypeLabel,
  convertState,
  decideState,
  describeError,
  describeRevokeError,
  verificationOptions,
  grantableRoles,
  revokeState,
  roleLabel,
  transferState,
  validateBusinessName,
  validateExternalId,
  validateLoginId,
  validateReason,
  validateUserRef,
  verificationStatusLabel,
  verificationTypesFor,
} from '@/features/farm_business/rules'

describe('field validation', () => {
  it('business name is required and at most 200 characters', () => {
    expect(validateBusinessName('  ')).not.toBe('')
    expect(validateBusinessName('무안 영농조합')).toBe('')
    expect(validateBusinessName('가'.repeat(201))).not.toBe('')
  })
  it('reason is required (ADR-0019/0057) and at most 500 characters', () => {
    expect(validateReason('')).not.toBe('')
    expect(validateReason('  ')).not.toBe('')
    expect(validateReason('대표자 변경')).toBe('')
    expect(validateReason('가'.repeat(501))).not.toBe('')
  })
  it('external id: 4-30 letters, digits and hyphens (API pattern), spaces trimmed', () => {
    expect(validateExternalId('')).not.toBe('')
    expect(validateExternalId('123')).not.toBe('')
    expect(validateExternalId(' 123-45-67890 ')).toBe('')
    expect(validateExternalId('12 34 5678')).not.toBe('')
    expect(validateExternalId('가나다라마바사')).not.toBe('')
    expect(validateExternalId('1'.repeat(31))).not.toBe('')
  })
  it('login id of the new representative: a-z0-9, 4-20 (ADR-0090)', () => {
    expect(validateLoginId('farmer01')).toBe('')
    expect(validateLoginId('Farmer01')).not.toBe('')
    expect(validateLoginId('abc')).not.toBe('')
    expect(validateLoginId('')).not.toBe('')
  })
  it('target user reference is an app_user_id (uuid)', () => {
    expect(validateUserRef('00000000-0000-4000-8000-0000000000f2')).toBe('')
    expect(validateUserRef('farmer01')).not.toBe('')
    expect(validateUserRef('')).not.toBe('')
  })
})

describe('labels', () => {
  it('five account types in the spec order, then labels for every code', () => {
    expect(BUSINESS_TYPES.map((t) => t.value)).toEqual(['INDIVIDUAL_FARMER', 'INDIVIDUAL_BUSINESS_FARMER', 'CORPORATE_FARM', 'JOINT_FARMING_ORG', 'FARM_STARTUP_PREP'])
    expect(businessTypeLabel('FARM_STARTUP_PREP')).toContain('준비')
    expect(businessTypeLabel('UNKNOWN_X')).toBe('UNKNOWN_X')
    expect(ROLE_CODES).toHaveLength(7)
    expect(roleLabel('FARM_OWNER')).toBe('농장주')
    expect(verificationStatusLabel('PENDING')).toBe('검증 대기')
    expect(verificationStatusLabel(null)).toBe('검증 없음')
  })
})

describe('verification types by account type (FR-AUTH-10, BMD-0016)', () => {
  it('a joint farming organisation is verified by corporate registration (legal) or self declaration (non-legal) only', () => {
    expect(verificationTypesFor('JOINT_FARMING_ORG')).toEqual(['CORP_REG_NO', 'SELF_DECLARATION'])
  })
  it('self declaration exists for no other account type', () => {
    for (const t of ['INDIVIDUAL_FARMER', 'INDIVIDUAL_BUSINESS_FARMER', 'CORPORATE_FARM', 'FARM_STARTUP_PREP']) {
      expect(verificationTypesFor(t)).not.toContain('SELF_DECLARATION')
      expect(verificationTypesFor(t)).toContain('FARM_BUSINESS_REG_NO')
    }
  })
})

describe('request bodies', () => {
  it('create sends the two spec fields only (no role, no representative: the creator is the representative)', () => {
    expect(buildCreateBody({ business_name: ' 무안농장 ', business_type: 'INDIVIDUAL_FARMER' })).toEqual({ business_name: '무안농장', business_type: 'INDIVIDUAL_FARMER' })
  })
  it('patch carries only what changed + reason + the optimistic-lock stamp; unchanged = null', () => {
    const farm = { business_name: '가농장', updated_at: '2026-11-19T09:00:00+00:00' }
    expect(buildPatchBody(farm, { business_name: '가농장', reason: 'x' })).toBeNull()
    expect(buildPatchBody(farm, { business_name: '나농장', reason: ' 상호 변경 ' })).toEqual({
      business_name: '나농장',
      reason: '상호 변경',
      expected_updated_at: '2026-11-19T09:00:00+00:00',
    })
  })
  it('owner transfer is a patch of representative_user_id with a reason', () => {
    expect(buildTransferBody('owner02', ' 대표자 이양 ', '2026-11-19T09:00:00+00:00')).toEqual({
      representative_user_id: 'owner02',
      reason: '대표자 이양',
      expected_updated_at: '2026-11-19T09:00:00+00:00',
    })
  })
})

describe('action states (ADR-0057/0061: visible but disabled with a reason, hidden without the permission)', () => {
  it('convert: hidden without ACCOUNT_CONVERT, disabled with reason for a formal account, enabled for a prep account', () => {
    expect(convertState('FARM_STARTUP_PREP', false).visible).toBe(false)
    const formal = convertState('INDIVIDUAL_FARMER', true)
    expect(formal).toMatchObject({ visible: true, enabled: false })
    expect(formal.reason).toContain('준비 계정')
    expect(convertState('FARM_STARTUP_PREP', true)).toMatchObject({ visible: true, enabled: true })
  })
  it('owner transfer: only the current representative may hand over (ADR-0094)', () => {
    expect(transferState({ canManage: false, isRepresentative: true }).visible).toBe(false)
    const other = transferState({ canManage: true, isRepresentative: false })
    expect(other).toMatchObject({ visible: true, enabled: false })
    expect(other.reason).toContain('대표자')
    expect(transferState({ canManage: true, isRepresentative: true })).toMatchObject({ visible: true, enabled: true })
  })
  it('verification decision: requester cannot decide (AF-03); a self declaration only by the system administrator; PENDING only', () => {
    const base = { type: 'CORP_REG_NO', status: 'PENDING', requestedByMe: false, canVerify: true, platformAdmin: false }
    expect(decideState(base)).toMatchObject({ visible: true, allowed: true })
    expect(decideState({ ...base, canVerify: false }).visible).toBe(false)
    expect(decideState({ ...base, requestedByMe: true })).toMatchObject({ visible: true, allowed: false })
    expect(decideState({ ...base, requestedByMe: true }).reason).toContain('본인')
    expect(decideState({ ...base, status: 'APPROVED' })).toMatchObject({ allowed: false })
    const self = { ...base, type: 'SELF_DECLARATION' }
    expect(decideState(self)).toMatchObject({ visible: true, allowed: false })
    expect(decideState(self).reason).toContain('시스템 관리자')
    expect(decideState({ ...self, platformAdmin: true, canVerify: false })).toMatchObject({ visible: true, allowed: true })
  })
  it('role revoke: reason needed; a revoked row has no revoke action', () => {
    expect(revokeState({ revoked: false, canGrant: true })).toMatchObject({ visible: true, enabled: true })
    expect(revokeState({ revoked: true, canGrant: true })).toMatchObject({ visible: true, enabled: false })
    expect(revokeState({ revoked: false, canGrant: false }).visible).toBe(false)
  })
})

describe('roles', () => {
  it('SYS_ADMIN may be granted only by a system administrator (API); other six roles are offered to the owner', () => {
    expect(grantableRoles(false)).toHaveLength(6)
    expect(grantableRoles(false)).not.toContain('SYS_ADMIN')
    expect(grantableRoles(true)).toHaveLength(7)
  })
})

describe('error text (standard error model, never a bare "save failed")', () => {
  const api = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => new ApiError(status, code, message, fields, 'c1')
  it('field errors go to their field, the rest to the banner', () => {
    const v = describeError(api(400, 'VALIDATION_FAILED', '입력값 오류', [{ field: 'reason', code: 'required', message: '사유를 입력해 주세요' }]), ['reason'])
    expect(v.fields.reason).toBe('사유를 입력해 주세요')
    expect(v.banner).toBe('')
  })
  it('409 optimistic lock tells the user to reload; 409 duplicate role says so', () => {
    expect(describeError(api(409, 'CONFLICT', ''), []).banner).toContain('다시 불러')
    expect(describeError(api(409, 'INVALID_STATE_TRANSITION', '이미 부여된 역할입니다'), []).banner).toContain('이미 부여된 역할입니다')
  })
  it('403 without text says there is no permission; network error says retry', () => {
    expect(describeError(api(403, 'PERMISSION_DENIED', ''), []).banner).toContain('권한')
    expect(describeError(new Error('x'), []).banner).toContain('네트워크')
  })
  it('PASSWORD_CHANGE_REQUIRED is a redirect, not an error text', () => {
    const v = describeError(api(403, 'PASSWORD_CHANGE_REQUIRED', ''), [])
    expect(v.passwordChange).toBe(true)
    expect(v.banner).toBe('')
  })
})

describe('revoke error and verification options', () => {
  it('a 409 about the FARM_OWNER role tells the owner to hand over first', () => {
    const e = new ApiError(409, 'INVALID_STATE_TRANSITION', '대표자의 FARM_OWNER 역할은 회수할 수 없습니다', [], 'c1')
    expect(describeRevokeError(e).banner).toContain('대표자 이양')
    expect(describeRevokeError(new ApiError(409, 'INVALID_STATE_TRANSITION', '이미 회수된 역할입니다', [], 'c1')).banner).toBe('이미 회수된 역할입니다')
  })
  it('joint organisation options carry the legal / non-legal wording, no placeholder', () => {
    expect(verificationOptions('JOINT_FARMING_ORG').map((o) => o.label)).toEqual(['법인등록번호(법인격 보유)', '대표자 자기신고(비법인)'])
    expect(verificationOptions('INDIVIDUAL_FARMER').map((o) => o.value)).toEqual(['FARM_BUSINESS_REG_NO', 'BUSINESS_REG_NO', 'CORP_REG_NO', 'RESIDENT_ID'])
  })
})
