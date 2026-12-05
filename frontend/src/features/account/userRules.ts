// @trace FR-AUTH-28 FR-AUTH-29
// SCR-ACCOUNT-06 (사용자 계정 관리, SYS_ADMIN): search rules and the reasons shown when an action is unavailable.
import { ApiError } from '@/api/errors'
import { GENERIC_RETRY, OFFLINE_RETRY, isOffline } from './errors'

export interface UserSearchForm {
  user_id: string
  username: string
  phone_number: string
}

/** Row of GET /users (backend): the phone number is already masked by the server. */
export interface UserRow {
  app_user_id: string
  user_id: string
  username: string
  phone_number: string | null
  is_active: boolean
  phone_verified_at: string | null
  locked: boolean
  locked_until: string | null
  created_at: string
}

/** The search runs only with at least one condition: everybody is never listed (spec item 10). */
export function hasSearchCondition(f: UserSearchForm): boolean {
  return [f.user_id, f.username, f.phone_number].some((v) => v.trim() !== '')
}

/** Only the filled conditions are sent (partial match, API: GET /users). */
export function searchQuery(f: UserSearchForm): Record<string, string> {
  const q: Record<string, string> = {}
  if (f.user_id.trim() !== '') q.user_id = f.user_id.trim()
  if (f.username.trim() !== '') q.username = f.username.trim()
  if (f.phone_number.trim() !== '') q.phone_number = f.phone_number.trim()
  return q
}

export const isLocked = (u: Pick<UserRow, 'locked'>): boolean => u.locked

export function unlockBlockedReason(u: Pick<UserRow, 'locked'>): string | null {
  return u.locked ? null : '잠겨 있지 않은 계정입니다'
}

export function resetBlockedReason(u: Pick<UserRow, 'is_active'>): string | null {
  return u.is_active ? null : '비활성 계정에는 임시 비밀번호를 발급할 수 없습니다'
}

/** Why a temporary password was refused (ADR-0091, ADR-0169 #1): the server decides, the screen explains. */
export function resetFailureMessage(e: unknown): string {
  if (isOffline(e)) return OFFLINE_RETRY
  if (e instanceof ApiError) {
    if (e.status === 403) {
      return '이 계정에는 임시 비밀번호를 발급할 수 없습니다. 시스템 관리자는 농가 대표자 계정에만 발급할 수 있고, 다른 농가에도 소속된 사용자나 시스템 관리자 계정은 대상이 아닙니다.'
    }
    if (e.status === 409) return '비활성 계정에는 임시 비밀번호를 발급할 수 없습니다'
    if (e.status === 404) return '사용자를 찾을 수 없습니다. 목록을 다시 조회해 주세요'
  }
  return GENERIC_RETRY
}

export function unlockFailureMessage(e: unknown): string {
  if (isOffline(e)) return OFFLINE_RETRY
  if (e instanceof ApiError) {
    if (e.status === 403) return '이 계정의 잠금을 해제할 권한이 없습니다'
    if (e.status === 404) return '사용자를 찾을 수 없습니다. 목록을 다시 조회해 주세요'
  }
  return GENERIC_RETRY
}

/** Result text of the temporary-password confirmation (the password itself never goes through this module). */
export const RESET_CONFIRM_TEXT = '임시 비밀번호를 발급하면 기존 비밀번호와 로그인 세션이 모두 무효가 되고, 대상 사용자는 다음 로그인에서 비밀번호를 변경해야 합니다.'
