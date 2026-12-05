import { ApiError } from '@/api/errors'

// SCR-COMMON-01 (screen spec Core v1.33): user_id = lowercase letters + digits, 4~20 chars (ADR-0090);
// password = 8 chars or more (no confirm field, ADR-0092 decision 9).

export function validateUserId(v: string): string | null {
  if (v === '') return '사용자 ID를 입력해 주세요'
  if (!/^[a-z0-9]{4,20}$/.test(v)) return '사용자 ID는 영문 소문자·숫자 4~20자로 입력해 주세요'
  return null
}

export function validatePassword(v: string): string | null {
  if (v === '') return '비밀번호를 입력해 주세요'
  if (v.length < 8) return '비밀번호는 8자 이상 입력해 주세요'
  return null
}

export type LoginFailureKind = 'invalid' | 'locked' | 'rate' | 'offline' | 'error'

export interface LoginFailure {
  kind: LoginFailureKind
  message: string
  lockInputs: boolean
}

/** Maps a failed POST /auth/login to the fixed sentences of the screen spec (server text is never shown). */
export function loginFailure(e: unknown): LoginFailure {
  if (e instanceof ApiError) {
    if (e.status === 401) return { kind: 'invalid', message: '사용자 ID 또는 비밀번호가 맞지 않습니다', lockInputs: false }
    if (e.status === 423) return { kind: 'locked', message: '계정이 잠겼습니다. 15분 뒤 다시 시도하세요', lockInputs: true }
    if (e.status === 429) return { kind: 'rate', message: '잠시 후 다시 시도하세요', lockInputs: false }
    // Offline notice text is not given by the spec (it only says "로그인 불가 안내"); wording is provisional.
    if (e.status === 0) return { kind: 'offline', message: '네트워크에 연결되어 있지 않아 로그인할 수 없습니다. 연결을 확인한 뒤 다시 시도하세요', lockInputs: false }
  }
  return { kind: 'error', message: '일시적인 오류로 로그인하지 못했습니다. 잠시 후 다시 시도하세요', lockInputs: false }
}
