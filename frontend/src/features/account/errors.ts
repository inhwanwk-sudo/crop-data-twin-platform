// @trace FR-AUTH-26 FR-AUTH-27 FR-AUTH-28 FR-AUTH-29
import { ApiError } from '@/api/errors'

/** Sign-up screen offline text (spec SCR-ACCOUNT-05 item 10, A-24); reused for every account call that fails to reach the server. */
export const OFFLINE_RETRY = '인터넷 연결 후 다시 시도해 주세요'
export const GENERIC_RETRY = '일시적인 오류로 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요'

export const isOffline = (e: unknown): boolean => e instanceof ApiError && e.status === 0

/** First field error of a standard error body for the given field, if any. */
export function fieldErrorOf(e: unknown, field: string): { code: string; message: string } | null {
  if (!(e instanceof ApiError)) return null
  const hit = e.fieldErrors.find((f) => f.field === field)
  return hit ? { code: hit.code, message: hit.message } : null
}
