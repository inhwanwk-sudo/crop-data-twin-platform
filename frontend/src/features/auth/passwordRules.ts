// @trace FR-AUTH-28
// Forced password change after a temporary-password login (ADR-0165 #2, API POST /auth/password/change). The screen has no
// screen ID in the screen spec (gap reported in RESULT-WO-111); fields and messages follow ADR-0165 and the login rules.
import { ApiError } from '@/api/errors'
import { GENERIC_RETRY, OFFLINE_RETRY, fieldErrorOf, isOffline } from '@/features/account/errors'

export function validateCurrentPassword(v: string): string | null {
  return v === '' ? '현재 비밀번호를 입력해 주세요' : null
}

/** 8+ characters (no confirm field, ADR-0092 decision 9) and different from the current one (ADR-0165 #2). */
export function validateNewPassword(v: string, current: string): string | null {
  if (v === '') return '새 비밀번호를 입력해 주세요'
  if (v.length < 8) return '새 비밀번호는 8자 이상 입력해 주세요'
  if (v === current) return '새 비밀번호는 현재 비밀번호와 달라야 합니다'
  return null
}

export interface ChangeFailure {
  field?: 'current_password' | 'new_password'
  message: string
}

/** Maps a failed password change to the field it belongs to (server text is not shown, fixed sentences only). */
export function mapChangeError(e: unknown): ChangeFailure {
  if (isOffline(e)) return { message: OFFLINE_RETRY }
  if (e instanceof ApiError) {
    if (e.status === 423) return { message: '계정이 잠겼습니다. 15분 뒤 다시 시도하세요' }
    if (e.status === 429) return { message: '잠시 후 다시 시도하세요' }
    if (fieldErrorOf(e, 'current_password')) return { field: 'current_password', message: '현재 비밀번호가 맞지 않습니다' }
    if (fieldErrorOf(e, 'new_password')) return { field: 'new_password', message: '새 비밀번호는 현재 비밀번호와 달라야 합니다' }
  }
  return { message: GENERIC_RETRY }
}
