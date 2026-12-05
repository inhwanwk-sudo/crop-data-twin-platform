// @trace FR-AUTH-11 FR-AUTH-24
// Standard error model (API spec 0.5.2) -> what the screens show. Never a bare "save failed": the server's message is
// passed on. PASSWORD_CHANGE_REQUIRED (403) means "go to /auth/password/change" (WO-103b), not an error to display.
import { isApiError } from '@/api'

export const PASSWORD_CHANGE_PATH = '/auth/password/change'
const PASSWORD_CHANGE_REQUIRED = 'PASSWORD_CHANGE_REQUIRED'
const NETWORK = '요청을 처리하지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요.'

export interface FormErrorView {
  fields: Record<string, string>
  banner: string
  /** true: send the user to the password change screen. */
  passwordChange: boolean
}

function describe(e: unknown, known: readonly string[]): FormErrorView {
  if (!isApiError(e) || e.status === 0) return { fields: {}, banner: NETWORK, passwordChange: false }
  if (e.errorCode === PASSWORD_CHANGE_REQUIRED) return { fields: {}, banner: '', passwordChange: true }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    if (known.includes(f.field)) fields[f.field] = f.message
    else stray.push(f.message)
  }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '', passwordChange: false }
  const banner = stray.length > 0 ? stray.join(' ') : e.message || (e.status === 403 ? '이 작업을 할 권한이 없습니다.' : NETWORK)
  return { fields, banner, passwordChange: false }
}

export const describeSendError = (e: unknown) => describe(e, ['invited_phone_number', 'invited_role_code'])
export const describeCancelError = (e: unknown) => describe(e, ['reason'])

export type RespondKind = 'expired' | 'cancelled' | 'accepted' | 'declined' | 'forbidden' | 'notfound' | 'network' | 'password_change' | 'other'
export interface RespondErrorView {
  kind: RespondKind
  message: string
  /** true: nothing more can be done with this invitation (buttons go away); false: the user may retry. */
  terminal: boolean
}

const EXPIRED_MSG = '초대가 만료되었습니다. 초대한 분께 다시 초대를 요청해 주세요.'

/** accept / decline answers (API spec section 14; ADR-0071/0072). The state comes from the server message "(STATUS)". */
export function describeRespondError(e: unknown): RespondErrorView {
  if (!isApiError(e) || e.status === 0) return { kind: 'network', message: NETWORK, terminal: false }
  if (e.errorCode === PASSWORD_CHANGE_REQUIRED) return { kind: 'password_change', message: '', terminal: false }
  if (e.status === 403)
    return { kind: 'forbidden', message: '이 초대는 초대받은 분 본인(인증된 휴대폰번호로 로그인한 경우)만 처리할 수 있습니다.', terminal: false }
  if (e.status === 404) return { kind: 'notfound', message: '초대를 찾을 수 없습니다. 초대 링크를 다시 확인해 주세요.', terminal: true }
  if (e.status === 409) {
    if (e.message.includes('만료')) return { kind: 'expired', message: EXPIRED_MSG, terminal: true }
    const m = /\((PENDING|ACCEPTED|DECLINED|EXPIRED|CANCELLED)\)/.exec(e.message)
    switch (m?.[1]) {
      case 'CANCELLED':
        return { kind: 'cancelled', message: '발송자가 초대를 취소했습니다.', terminal: true }
      case 'ACCEPTED':
        return { kind: 'accepted', message: '이미 수락한 초대입니다.', terminal: true }
      case 'DECLINED':
        return { kind: 'declined', message: '이미 거절한 초대입니다.', terminal: true }
      case 'EXPIRED':
        return { kind: 'expired', message: EXPIRED_MSG, terminal: true }
      default:
        return { kind: 'other', message: e.message || '처리할 수 없는 초대입니다.', terminal: true }
    }
  }
  return { kind: 'other', message: e.message || NETWORK, terminal: false }
}
