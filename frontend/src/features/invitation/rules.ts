// @trace FR-AUTH-11 FR-AUTH-24
// Pure rules of SCR-ACCOUNT-03/04 (screen spec Core v1.33, API spec Core v1.26 section 14, ADR-0071/0072/0117/0169).
// Everything here is UI guidance; the API is the final judge of every rule.
import type { Invitation, InvitationStatus } from './types'

export const STATUS_LABEL: Record<InvitationStatus, string> = {
  PENDING: '대기',
  ACCEPTED: '수락',
  DECLINED: '거절',
  EXPIRED: '만료',
  CANCELLED: '초대 취소',
}

export const ROLE_LABEL: Record<string, string> = {
  SYS_ADMIN: '시스템관리자',
  FARM_OWNER: '농장주',
  FARM_MANAGER: '농장관리자',
  FIELD_WORKER: '현장작업자',
  SALES_MANAGER: '판매담당자',
  ACCOUNT_MANAGER: '회계담당자',
  CONSULTANT: '컨설턴트',
}
export const roleLabel = (code: string) => ROLE_LABEL[code] ?? code

/** Roles an invitation can offer (API: never SYS_ADMIN, never FARM_OWNER; those come from other paths). */
const INVITABLE = ['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT']
/** ADR-0169 #3: any other holder of ACCOUNT_INVITE may offer these two only. */
const LIMITED = ['FIELD_WORKER', 'CONSULTANT']

/** Role choices of the send form by the inviter's roles in the active farm (the server decides again). */
export function invitableRoles(inviterRoles: readonly string[]): string[] {
  return inviterRoles.includes('FARM_OWNER') || inviterRoles.includes('SYS_ADMIN') ? [...INVITABLE] : [...LIMITED]
}

export const isSysAdmin = (roles: readonly string[]) => roles.includes('SYS_ADMIN')

const PHONE = /^010-?\d{4}-?\d{4}$/
export function validatePhone(v: string): string {
  const t = v.trim()
  if (t === '') return '휴대폰번호를 입력해 주세요.'
  return PHONE.test(t) ? '' : '휴대폰번호는 010-XXXX-XXXX 형식으로 입력해 주세요.'
}

export const REASON_MAX = 500
export function validateReason(v: string): string {
  const t = v.trim()
  if (t === '') return '사유를 입력해 주세요.'
  return t.length > REASON_MAX ? `사유는 ${REASON_MAX}자 이내로 입력해 주세요.` : ''
}

export function buildSendBody(phone: string, role: string) {
  return { invited_phone_number: phone.trim(), invited_role_code: role }
}

/** Decline reason is optional (ADR-0071 #1): blank sends no reason at all. */
export function buildDeclineBody(reason: string): { reason?: string } {
  const t = reason.trim()
  return t === '' ? {} : { reason: t }
}

export interface Allowed {
  allowed: boolean
  reason: string
}
/** 초대 취소: 대기 상태만 (screen spec); only the sender (API: 403 otherwise). Disabled actions carry their reason. */
export function canCancel(inv: Pick<Invitation, 'status' | 'invited_by'>, myAppUserId: string | null): Allowed {
  if (inv.status !== 'PENDING') return { allowed: false, reason: '대기 상태의 초대만 취소할 수 있습니다.' }
  if (inv.invited_by === null || inv.invited_by !== myAppUserId) return { allowed: false, reason: '초대를 보낸 사용자만 취소할 수 있습니다.' }
  return { allowed: true, reason: '' }
}

export interface SupervisedRow extends Invitation {
  business_name: string
}
const digits = (v: string) => v.replace(/\D/g, '')
/** SCR-ACCOUNT-04 PC filter: 영농경영계정명 (substring) and 휴대폰번호 (digits; the list shows the masked number). */
export function filterSupervision(rows: SupervisedRow[], f: { name: string; phone: string }): SupervisedRow[] {
  const name = f.name.trim().toLowerCase()
  const phone = digits(f.phone)
  return rows.filter((r) => (name === '' || r.business_name.toLowerCase().includes(name)) && (phone === '' || digits(r.invited_phone_number).includes(phone)))
}

export function formatDateTime(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}
