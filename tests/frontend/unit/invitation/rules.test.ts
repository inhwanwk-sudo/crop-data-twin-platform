// @trace FR-AUTH-11 FR-AUTH-24
// Pure rules of SCR-ACCOUNT-03/04 (WO-117). No TC- prefix: the defined FE cases are E2E only (test_cases.csv); these unit
// tests claim no case. Field names are the API field names (screen spec = API spec Core v1.26 section 14).
import { describe, expect, it } from 'vitest'
import { ApiError } from '@/api'
import { describeCancelError, describeRespondError, describeSendError } from '@/features/invitation/errors'
import {
  buildDeclineBody,
  buildSendBody,
  canCancel,
  filterSupervision,
  invitableRoles,
  isSysAdmin,
  validatePhone,
  validateReason,
  ROLE_LABEL,
  STATUS_LABEL,
} from '@/features/invitation/rules'
import { parseInvitation, parseInvitationList, type Invitation } from '@/features/invitation/types'

const raw = (p: Record<string, unknown> = {}) => ({
  invitation_id: 'i1',
  farm_business_id: 'farm-1',
  invited_phone_number: '010-****-1234',
  invited_role_code: 'FIELD_WORKER',
  invited_by: 'u1',
  status: 'PENDING',
  invited_at: '2026-11-18T09:00:00+00:00',
  expires_at: '2026-11-24T09:00:00+00:00',
  responded_at: null,
  ...p,
})
const apiErr = (status: number, code: string, message = '', fields: Array<{ field: string; code: string; message: string }> = []) =>
  new ApiError(status, code, message, fields, null)

describe('labels', () => {
  it('names the 5 statuses of the spec and every invitable role', () => {
    expect(STATUS_LABEL).toEqual({ PENDING: '대기', ACCEPTED: '수락', DECLINED: '거절', EXPIRED: '만료', CANCELLED: '초대 취소' })
    for (const r of ['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT']) expect(ROLE_LABEL[r]).toBeTruthy()
  })
})

describe('invitableRoles (ADR-0169 #3: the inviter caps the offered roles; the server decides)', () => {
  it('FARM_OWNER and SYS_ADMIN may offer the five roles', () => {
    const all = ['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT']
    expect(invitableRoles(['FARM_OWNER'])).toEqual(all)
    expect(invitableRoles(['SYS_ADMIN'])).toEqual(all)
    expect(invitableRoles(['ACCOUNT_MANAGER', 'FARM_OWNER'])).toEqual(all)
  })
  it('anybody else (ACCOUNT_MANAGER) only FIELD_WORKER and CONSULTANT; never SYS_ADMIN or FARM_OWNER', () => {
    expect(invitableRoles(['ACCOUNT_MANAGER'])).toEqual(['FIELD_WORKER', 'CONSULTANT'])
    expect(invitableRoles([])).toEqual(['FIELD_WORKER', 'CONSULTANT'])
    for (const roles of [['FARM_OWNER'], ['ACCOUNT_MANAGER']]) {
      expect(invitableRoles(roles)).not.toContain('SYS_ADMIN')
      expect(invitableRoles(roles)).not.toContain('FARM_OWNER')
    }
  })
})

describe('validatePhone', () => {
  it('accepts 010-XXXX-XXXX with or without hyphens', () => {
    expect(validatePhone('010-1234-5678')).toBe('')
    expect(validatePhone('01012345678')).toBe('')
    expect(validatePhone(' 010-1234-5678 ')).toBe('')
  })
  it('rejects empty, short, other prefixes and letters with a message', () => {
    expect(validatePhone('')).toMatch(/입력/)
    for (const v of ['010-12', '011-1234-5678', '010-1234-567a', '010-12345-678', '01012345']) expect(validatePhone(v)).toMatch(/010-XXXX-XXXX/)
  })
})

describe('validateReason', () => {
  it('requires real text up to 500 characters', () => {
    expect(validateReason('')).toBe('사유를 입력해 주세요.')
    expect(validateReason('   ')).toBe('사유를 입력해 주세요.')
    expect(validateReason('a'.repeat(501))).toMatch(/500/)
    expect(validateReason('a'.repeat(500))).toBe('')
    expect(validateReason('번호 오입력')).toBe('')
  })
})

describe('request bodies', () => {
  it('send body has exactly the two API fields', () => {
    expect(buildSendBody(' 010-1234-5678 ', 'CONSULTANT')).toEqual({ invited_phone_number: '010-1234-5678', invited_role_code: 'CONSULTANT' })
  })
  it('decline reason is optional: blank sends no reason, text is trimmed', () => {
    expect(buildDeclineBody('')).toEqual({})
    expect(buildDeclineBody('   ')).toEqual({})
    expect(buildDeclineBody(' 관심 없음 ')).toEqual({ reason: '관심 없음' })
  })
})

describe('parse (strict: a body that does not match is an error, never an empty list)', () => {
  it('reads an invitation and a list', () => {
    const i = parseInvitation(raw())
    expect(i.status).toBe('PENDING')
    expect(parseInvitationList({ items: [raw(), raw({ invitation_id: 'i2', status: 'EXPIRED', responded_at: '2026-11-19T00:00:00+00:00' })] })).toHaveLength(2)
  })
  it('rejects unknown statuses and malformed bodies', () => {
    expect(() => parseInvitation(raw({ status: 'WEIRD' }))).toThrow()
    expect(() => parseInvitation(raw({ invitation_id: 5 }))).toThrow()
    expect(() => parseInvitationList({ nope: [] })).toThrow()
    expect(() => parseInvitationList(null)).toThrow()
  })
})

describe('canCancel (spec: 대기 상태만, 사유 필수; the sender only, API 403 otherwise)', () => {
  const pending = parseInvitation(raw()) as Invitation
  it('allows the sender on a PENDING invitation', () => {
    expect(canCancel(pending, 'u1')).toEqual({ allowed: true, reason: '' })
  })
  it('disables with a reason for other senders and for non-pending states', () => {
    expect(canCancel(pending, 'u2')).toEqual({ allowed: false, reason: '초대를 보낸 사용자만 취소할 수 있습니다.' })
    for (const status of ['ACCEPTED', 'DECLINED', 'EXPIRED', 'CANCELLED']) {
      expect(canCancel(parseInvitation(raw({ status })), 'u1')).toEqual({ allowed: false, reason: '대기 상태의 초대만 취소할 수 있습니다.' })
    }
  })
})

describe('isSysAdmin / filterSupervision', () => {
  it('SYS_ADMIN is decided by role, not by a permission code', () => {
    expect(isSysAdmin(['FARM_OWNER'])).toBe(false)
    expect(isSysAdmin(['FARM_OWNER', 'SYS_ADMIN'])).toBe(true)
  })
  const rows = [
    { ...parseInvitation(raw()), business_name: '무안 1농장' },
    { ...parseInvitation(raw({ invitation_id: 'i2', invited_phone_number: '010-****-9999' })), business_name: '영암 2농장' },
  ]
  it('filters by account name and by phone digits, both optional', () => {
    expect(filterSupervision(rows, { name: '', phone: '' })).toHaveLength(2)
    expect(filterSupervision(rows, { name: '영암', phone: '' }).map((r) => r.invitation_id)).toEqual(['i2'])
    expect(filterSupervision(rows, { name: '', phone: '9999' }).map((r) => r.invitation_id)).toEqual(['i2'])
    expect(filterSupervision(rows, { name: '무안', phone: '9999' })).toEqual([])
  })
})

describe('error mapping (standard error model, API spec 0.5.2)', () => {
  it('send: field errors go under their field, role-cap 403 keeps the server reason, others in a banner', () => {
    const dup = describeSendError(apiErr(409, 'CONFLICT', '같은 번호', [{ field: 'invited_phone_number', code: 'pending_exists', message: '이미 대기 중인 초대가 있습니다' }]))
    expect(dup.fields.invited_phone_number).toBe('이미 대기 중인 초대가 있습니다')
    expect(dup.banner).toBe('')
    const cap = describeSendError(apiErr(403, 'PERMISSION_DENIED', 'x', [{ field: 'invited_role_code', code: 'role_not_allowed_for_inviter', message: 'FIELD_WORKER·CONSULTANT만 초대할 수 있습니다' }]))
    expect(cap.fields.invited_role_code).toContain('FIELD_WORKER')
    expect(describeSendError(apiErr(500, 'INTERNAL_ERROR', '서버에서 요청을 처리하지 못했습니다')).banner).toBe('서버에서 요청을 처리하지 못했습니다')
    expect(describeSendError(new Error('boom')).banner).toMatch(/네트워크/)
  })
  it('cancel: reason field error stays on the reason, 409 shows the server message', () => {
    expect(describeCancelError(apiErr(400, 'VALIDATION_FAILED', '', [{ field: 'reason', code: 'required', message: '사유는 필수입니다' }])).fields.reason).toBe('사유는 필수입니다')
    expect(describeCancelError(apiErr(409, 'INVALID_STATE_TRANSITION', '회수할 수 없는 상태입니다(ACCEPTED)')).banner).toContain('회수할 수 없는 상태')
    expect(describeCancelError(apiErr(403, 'PERMISSION_DENIED', '초대를 발송한 사용자만 회수할 수 있습니다')).banner).toContain('발송')
  })
  it('respond: every dead end has its own message and is terminal; network is retryable', () => {
    const k = (e: unknown) => describeRespondError(e)
    expect(k(apiErr(409, 'INVALID_STATE_TRANSITION', '초대가 만료되었습니다'))).toMatchObject({ kind: 'expired', terminal: true })
    expect(k(apiErr(409, 'INVALID_STATE_TRANSITION', '초대가 만료되었습니다')).message).toContain('만료되었습니다')
    expect(k(apiErr(409, 'INVALID_STATE_TRANSITION', '이미 처리된 초대입니다(CANCELLED)'))).toMatchObject({ kind: 'cancelled', terminal: true, message: '발송자가 초대를 취소했습니다.' })
    expect(k(apiErr(409, 'INVALID_STATE_TRANSITION', '이미 처리된 초대입니다(ACCEPTED)')).message).toBe('이미 수락한 초대입니다.')
    expect(k(apiErr(409, 'INVALID_STATE_TRANSITION', '이미 처리된 초대입니다(DECLINED)')).message).toBe('이미 거절한 초대입니다.')
    expect(k(apiErr(409, 'INVALID_STATE_TRANSITION', '영농경영계정이 사용 중지되어 수락할 수 없습니다'))).toMatchObject({ kind: 'other', terminal: true, message: '영농경영계정이 사용 중지되어 수락할 수 없습니다' })
    expect(k(apiErr(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))).toMatchObject({ kind: 'forbidden', terminal: false })
    expect(k(apiErr(403, 'PERMISSION_DENIED', '')).message).toContain('본인')
    expect(k(apiErr(404, 'NOT_FOUND', 'resource not found'))).toMatchObject({ kind: 'notfound', terminal: true })
    expect(k(apiErr(0, 'NETWORK_ERROR', ''))).toMatchObject({ kind: 'network', terminal: false })
    expect(k(new Error('x'))).toMatchObject({ kind: 'network', terminal: false })
  })
  it('respond: PASSWORD_CHANGE_REQUIRED 403 is routed to the password change screen (WO-103b/111), not shown as an error', () => {
    expect(describeRespondError(apiErr(403, 'PASSWORD_CHANGE_REQUIRED', '비밀번호를 변경해야 합니다'))).toMatchObject({ kind: 'password_change', terminal: false })
  })
  it('send/cancel: PASSWORD_CHANGE_REQUIRED also needs the password change screen', () => {
    expect(describeSendError(apiErr(403, 'PASSWORD_CHANGE_REQUIRED', 'x')).passwordChange).toBe(true)
    expect(describeCancelError(apiErr(403, 'PASSWORD_CHANGE_REQUIRED', 'x')).passwordChange).toBe(true)
    expect(describeSendError(apiErr(500, 'INTERNAL_ERROR', 'x')).passwordChange).toBe(false)
  })
})
