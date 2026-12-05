// @trace FR-AUTH-01 FR-AUTH-06 FR-AUTH-07 FR-AUTH-08 FR-AUTH-09 FR-AUTH-10 FR-AUTH-14 FR-AUTH-15 FR-AUTH-17 FR-AUTH-23
// Pure rules of SCR-ACCOUNT-01 (screen spec Core v1.33, API spec Core v1.26 section 14, ADR-0030/0032/0044/0094/0117, BMD-0016).
// Everything here is UI guidance (labels, validation, which action is shown / disabled and why). The API is the final judge.
import { isApiError } from '@/api'

export const BUSINESS_TYPES = [
  { value: 'INDIVIDUAL_FARMER', label: '개인 농업인' },
  { value: 'INDIVIDUAL_BUSINESS_FARMER', label: '개인사업자 농업인' },
  { value: 'CORPORATE_FARM', label: '농업법인' },
  { value: 'JOINT_FARMING_ORG', label: '공동영농조직' },
  { value: 'FARM_STARTUP_PREP', label: '귀농·창농 준비자' },
] as const
/** The four formal types a prep account can be converted to (ADR-0032, API: FARM_STARTUP_PREP is refused). */
export const FORMAL_TYPES = BUSINESS_TYPES.filter((t) => t.value !== 'FARM_STARTUP_PREP')
export const PREP_TYPE = 'FARM_STARTUP_PREP'
export const JOINT_TYPE = 'JOINT_FARMING_ORG'
export const businessTypeLabel = (code: string): string => BUSINESS_TYPES.find((t) => t.value === code)?.label ?? code

export const ROLE_CODES = ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'SYS_ADMIN'] as const
const ROLE_LABEL: Record<string, string> = {
  SYS_ADMIN: '시스템관리자',
  FARM_OWNER: '농장주',
  FARM_MANAGER: '농장관리자',
  FIELD_WORKER: '현장작업자',
  SALES_MANAGER: '판매담당자',
  ACCOUNT_MANAGER: '회계담당자',
  CONSULTANT: '컨설턴트',
}
/** Member status of GET /farm-businesses/{id}/members (ADR-0170 #1). */
export const memberStatusLabel = (code: string): string => ({ ACTIVE: '활동', INVITED: '초대 중', REMOVED: '제외됨', INACTIVE: '비활성' })[code] ?? code
export const roleLabel =(code: string): string => ROLE_LABEL[code] ?? code
/** Roles an owner may grant here: SYS_ADMIN only by a platform administrator (API), so the owner is offered the other six. */
export const grantableRoles = (platformAdmin: boolean): string[] => ROLE_CODES.filter((r) => r !== 'SYS_ADMIN' || platformAdmin)

const VERIFICATION_TYPE_LABEL: Record<string, string> = {
  FARM_BUSINESS_REG_NO: '농업경영체 등록번호',
  BUSINESS_REG_NO: '사업자등록번호',
  CORP_REG_NO: '법인등록번호',
  RESIDENT_ID: '주민등록정보',
  SELF_DECLARATION: '대표자 자기신고',
}
export const verificationTypeLabel = (code: string): string => VERIFICATION_TYPE_LABEL[code] ?? code
const STATUS_LABEL: Record<string, string> = { PENDING: '검증 대기', APPROVED: '승인', REJECTED: '반려' }
export const verificationStatusLabel = (code: string | null): string => (code === null ? '검증 없음' : (STATUS_LABEL[code] ?? code))

/**
 * Verification types by account type (FR-AUTH-10, BMD-0016; the backend enforces the same minimal rules): a joint farming
 * organisation is verified by corporate registration number (legal personality) or by self declaration (none); self declaration
 * exists for no other type.
 */
export function verificationTypesFor(businessType: string): string[] {
  if (businessType === JOINT_TYPE) return ['CORP_REG_NO', 'SELF_DECLARATION']
  return ['FARM_BUSINESS_REG_NO', 'BUSINESS_REG_NO', 'CORP_REG_NO', 'RESIDENT_ID']
}
export function verificationOptions(businessType: string): Array<{ value: string; label: string }> {
  return verificationTypesFor(businessType).map((value) => ({
    value,
    label: businessType === JOINT_TYPE ? (value === 'CORP_REG_NO' ? '법인등록번호(법인격 보유)' : '대표자 자기신고(비법인)') : verificationTypeLabel(value),
  }))
}

// ---- validation ---------------------------------------------------------------------------------------------------------
export const validateBusinessName = (v: string): string => {
  const t = v.trim()
  if (t === '') return '영농경영체명을 입력해 주세요.'
  return t.length > 200 ? '영농경영체명은 200자 이내로 입력해 주세요.' : ''
}
export const REASON_MAX = 500
/** `label` is a noun ending in 사유 ('변경 사유', '이양 사유', ...). */
export const validateReason = (v: string, label = '사유'): string => {
  const t = v.trim()
  if (t === '') return `${label}를 입력해 주세요.`
  return t.length > REASON_MAX ? `${label}는 ${REASON_MAX}자 이내로 입력해 주세요.` : ''
}
const EXTERNAL_ID = /^[0-9A-Za-z-]{4,30}$/
export const validateExternalId = (v: string): string => (EXTERNAL_ID.test(v.trim()) ? '' : '외부식별번호는 영문·숫자·하이픈 4~30자로 입력해 주세요.')
const LOGIN_ID = /^[a-z0-9]{4,20}$/
export const validateLoginId = (v: string): string => (LOGIN_ID.test(v.trim()) ? '' : '대표자 ID는 영문 소문자·숫자 4~20자로 입력해 주세요.')
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
export const validateUserRef = (v: string): string => (UUID.test(v.trim()) ? '' : '대상 사용자 ID는 app_user_id(UUID) 형식입니다.')

// ---- request bodies -----------------------------------------------------------------------------------------------------
/** Only the two spec fields: the creator is the representative and gets FARM_OWNER by rule (ADR-0044/0094), never by the body. */
export const buildCreateBody = (f: { business_name: string; business_type: string }): { business_name: string; business_type: string } => ({
  business_name: f.business_name.trim(),
  business_type: f.business_type,
})

/** PATCH body with what changed + the reason + the optimistic-lock stamp; null when nothing changed. */
export function buildPatchBody(
  farm: { business_name: string; updated_at: string },
  form: { business_name: string; reason: string },
): { business_name: string; reason: string; expected_updated_at: string } | null {
  const name = form.business_name.trim()
  if (name === farm.business_name) return null
  return { business_name: name, reason: form.reason.trim(), expected_updated_at: farm.updated_at }
}
export const buildTransferBody = (loginId: string, reason: string, updatedAt: string): { representative_user_id: string; reason: string; expected_updated_at: string } => ({
  representative_user_id: loginId.trim(),
  reason: reason.trim(),
  expected_updated_at: updatedAt,
})

// ---- action states (ADR-0057/0061: no permission = hidden; unavailable in this state = visible, disabled, with the reason) ----
export interface ActionState {
  visible: boolean
  enabled: boolean
  reason: string
}
export function convertState(businessType: string, canConvert: boolean): ActionState {
  if (!canConvert) return { visible: false, enabled: false, reason: '' }
  if (businessType !== PREP_TYPE) return { visible: true, enabled: false, reason: '준비 계정만 전환할 수 있습니다. 이 계정은 이미 정식 계정이며 되돌릴 수 없습니다.' }
  return { visible: true, enabled: true, reason: '' }
}
export function transferState(a: { canManage: boolean; isRepresentative: boolean }): ActionState {
  if (!a.canManage) return { visible: false, enabled: false, reason: '' }
  if (!a.isRepresentative) return { visible: true, enabled: false, reason: '현재 대표자만 대표자를 이양할 수 있습니다.' }
  return { visible: true, enabled: true, reason: '' }
}
export function decideState(a: { type: string; status: string; requestedByMe: boolean; canVerify: boolean; platformAdmin: boolean }): { visible: boolean; allowed: boolean; reason: string } {
  const self = a.type === 'SELF_DECLARATION'
  // the platform administrator decides self declarations (BMD-0016) without holding ACCOUNT_VERIFY; everybody else needs it
  if (!(a.canVerify || (self && a.platformAdmin))) return { visible: false, allowed: false, reason: '' }
  if (a.status !== 'PENDING') return { visible: true, allowed: false, reason: '이미 처리된 검증입니다.' }
  if (self && !a.platformAdmin) return { visible: true, allowed: false, reason: '비법인 조직의 자기신고는 시스템 관리자만 승인·반려할 수 있습니다.' }
  if (a.requestedByMe) return { visible: true, allowed: false, reason: '요청자 본인은 승인·반려할 수 없습니다.' }
  return { visible: true, allowed: true, reason: '' }
}
export function revokeState(a: { revoked: boolean; canGrant: boolean }): ActionState {
  if (!a.canGrant) return { visible: false, enabled: false, reason: '' }
  if (a.revoked) return { visible: true, enabled: false, reason: '이미 회수된 역할입니다.' }
  return { visible: true, enabled: true, reason: '' }
}

/**
 * 임시 비밀번호 발급 (SCR-ACCOUNT-01 구성원·역할 탭, FR-AUTH-28, QA-D-031, ADR-0091 #3 / ADR-0169 #1 / ADR-0172 #1). The farm representative issues it to
 * ORDINARY members of the same farm only: an owner (FARM_OWNER, representative included) is never a target (that path is the platform
 * SYS_ADMIN or the person's own OTP flow). `canIssue` = ACCOUNT_PASSWORD_RESET in THIS farm and not the platform administrator (who issues on
 * SCR-ACCOUNT-06). A member who also belongs to another farm cannot be told apart here: the server answers 403 and the text explains.
 */
export function tempPasswordState(a: { canIssue: boolean; member: { status: string; roles: Array<{ role_code: string; status: string }> } }): ActionState {
  if (!a.canIssue) return { visible: false, enabled: false, reason: '' }
  if (a.member.roles.some((r) => r.role_code === 'FARM_OWNER' && r.status === 'ACTIVE')) {
    return { visible: true, enabled: false, reason: '농장주(대표자 포함)에게는 발급할 수 없습니다. 시스템 관리자에게 요청하거나 본인 OTP 재설정을 이용하세요.' }
  }
  if (a.member.roles.some((r) => r.role_code === 'SYS_ADMIN' && r.status === 'ACTIVE')) {
    return { visible: true, enabled: false, reason: '시스템 관리자 계정에는 발급할 수 없습니다. 일반 구성원에게만 발급합니다.' }
  }
  if (a.member.status !== 'ACTIVE') return { visible: true, enabled: false, reason: '활동 중인 구성원에게만 발급할 수 있습니다.' }
  return { visible: true, enabled: true, reason: '' }
}

export const TEMP_PASSWORD_CONFIRM = '임시 비밀번호를 발급하면 기존 비밀번호와 로그인 세션이 모두 무효가 되고, 대상 구성원은 다음 로그인에서 비밀번호를 변경해야 합니다.'

/** Why the server refused (the server is the final judge, ADR-0172 #1): say who can receive one instead of a bare failure. */
export function tempPasswordError(e: unknown): ErrorView {
  if (isApiError(e) && e.status !== 0) {
    if (e.errorCode === 'PASSWORD_CHANGE_REQUIRED') return { fields: {}, banner: '', passwordChange: true }
    if (e.status === 403) return { fields: {}, banner: '이 구성원에게는 임시 비밀번호를 발급할 수 없습니다. 같은 농가의 일반 구성원에게만 발급할 수 있고, 다른 농가에도 소속된 구성원이나 농장주 계정은 대상이 아닙니다.', passwordChange: false }
    if (e.status === 409) return { fields: {}, banner: '활동 중이 아닌 계정에는 임시 비밀번호를 발급할 수 없습니다. 목록을 다시 불러온 뒤 확인해 주세요.', passwordChange: false }
    if (e.status === 404) return { fields: {}, banner: '구성원을 찾을 수 없습니다. 목록을 다시 불러온 뒤 시도해 주세요.', passwordChange: false }
  }
  return describeError(e, [])
}

// ---- errors -------------------------------------------------------------------------------------------------------------
export const PASSWORD_CHANGE_PATH = '/auth/password/change'
const NETWORK = '요청을 처리하지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요.'
const STALE = '다른 사용자가 먼저 수정했습니다. 화면을 다시 불러온 뒤 시도해 주세요.'

export interface ErrorView {
  fields: Record<string, string>
  banner: string
  /** true: send the user to the password change screen (PASSWORD_CHANGE_REQUIRED, WO-103b). */
  passwordChange: boolean
}

/** Standard error model (API spec 0.5.2) -> text. Never a bare "save failed": the server's message is passed on. */
export function describeError(e: unknown, knownFields: readonly string[]): ErrorView {
  if (!isApiError(e) || e.status === 0) return { fields: {}, banner: NETWORK, passwordChange: false }
  if (e.errorCode === 'PASSWORD_CHANGE_REQUIRED') return { fields: {}, banner: '', passwordChange: true }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (knownFields.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '', passwordChange: false }
  if (e.errorCode === 'CONCURRENT_UPDATE' || (e.status === 409 && e.message === '' && stray.length === 0)) return { fields, banner: STALE, passwordChange: false }
  const banner = stray.length > 0 ? stray.join(' ') : e.message || (e.status === 403 ? '이 작업을 할 권한이 없습니다.' : NETWORK)
  return { fields, banner, passwordChange: false }
}

/** Revoke: the server refuses the representative's FARM_OWNER role (ADR-0094); say what to do instead. */
export function describeRevokeError(e: unknown): ErrorView {
  const v = describeError(e, ['reason'])
  if (isApiError(e) && e.status === 409 && /FARM_OWNER/.test(e.message)) {
    return { ...v, banner: `${e.message}. 대표자의 FARM_OWNER 역할은 먼저 계정 정보 탭에서 대표자 이양을 한 뒤에 회수할 수 있습니다.` }
  }
  return v
}
