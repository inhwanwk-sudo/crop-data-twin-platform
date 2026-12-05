// @trace FR-CONSENT-01 FR-CONSENT-02 FR-CONSENT-03 FR-CONSENT-04
// Pure rules of the consent tab (screen spec Core v1.33 SCR-ACCOUNT-01 "데이터 이용 동의", ADR-0074/0154, BMD-0019/0021).
import { isApiError } from '@/api'
import { describeError, validateReason } from '@/features/farm_business/rules'
import type { ConsentAction, ConsentCurrent, ConsentItem, ConsentStatus, ConsentType, DataUseScope } from './types'

export { validateReason }

export const SCOPE_OPTIONS: Array<{ value: DataUseScope; label: string }> = [
  { value: 'FARM_ONLY', label: '자가 전용 (기본값)' },
  { value: 'ANONYMOUS_STATISTICS_OPT_IN', label: '익명통계 참여' },
]
export const scopeLabel = (v: string): string => SCOPE_OPTIONS.find((o) => o.value === v)?.label ?? v

/** The two consent types are separate items (FR-CONSENT-04): anonymous statistics never implies AI training. */
export const CONSENT_SECTIONS: Array<{ type: ConsentType; title: string; description: string }> = [
  {
    type: 'ANONYMOUS_STATISTICS',
    title: '익명통계 활용 동의',
    description: '농가 간 비교·익명 통계 활용에 동의하는지 기록합니다. AI 학습 활용 동의와는 별도 항목입니다.',
  },
  {
    type: 'AI_TRAINING',
    title: 'AI 학습 활용 동의',
    description: 'AI 모델 학습에 농가 데이터를 활용하는 데 동의하는지 기록합니다. 동의하지 않은 농가의 데이터는 학습 데이터셋에서 제외됩니다. 익명통계 동의와는 별도 항목입니다.',
  },
]
export const consentTypeLabel = (t: string): string => CONSENT_SECTIONS.find((s) => s.type === t)?.title ?? t

const STATUS_LABEL: Record<ConsentStatus, string> = { NONE: '미동의', GRANTED: '동의함', REVOKED: '철회함' }
export const statusLabel = (s: ConsentStatus): string => STATUS_LABEL[s]
export const actionLabel = (a: ConsentAction): string => (a === 'GRANT' ? '동의 부여' : '동의 철회')

export function statusOf(current: readonly ConsentCurrent[], type: ConsentType): ConsentStatus {
  return current.find((c) => c.consent_type === type)?.status ?? 'NONE'
}

/** History table: newest first (the API answers oldest first). Never mutates the input. */
export function historyNewestFirst(items: readonly ConsentItem[]): ConsentItem[] {
  return [...items].reverse()
}

/** Display time in Korea standard time, independent of the browser's zone: `2026-11-19 18:00`. */
export function formatKst(iso: string | null): string {
  if (iso === null) return '-'
  const t = Date.parse(iso)
  if (Number.isNaN(t)) return iso
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Seoul',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(t)
  const g = (k: string) => parts.find((x) => x.type === k)?.value ?? ''
  return `${g('year')}-${g('month')}-${g('day')} ${g('hour')}:${g('minute')}`
}

// ---- action states (ADR-0057/0061: no permission = hidden; unavailable in this state = visible, disabled, with the reason) ----
export interface ActionState {
  visible: boolean
  enabled: boolean
  reason: string
}
export function grantState(status: ConsentStatus, canManage: boolean): ActionState {
  if (!canManage) return { visible: false, enabled: false, reason: '' }
  if (status === 'GRANTED') return { visible: true, enabled: false, reason: '이미 동의한 상태입니다. 동의를 바꾸려면 먼저 철회해 주세요.' }
  return { visible: true, enabled: true, reason: '' }
}
export function revokeState(status: ConsentStatus, canManage: boolean): ActionState {
  if (!canManage) return { visible: false, enabled: false, reason: '' }
  if (status !== 'GRANTED') return { visible: true, enabled: false, reason: '동의한 상태에서만 철회할 수 있습니다.' }
  return { visible: true, enabled: true, reason: '' }
}

export const READ_ONLY_NOTE = '조회만 가능합니다. 데이터 이용 범위와 동의 변경은 대표자(농장주)만 할 수 있습니다.'

// ---- errors ----------------------------------------------------------------------------------------------------------
export interface ConsentErrorView {
  banner: string
  reason: string
  /** true: the state on screen is stale; reload it. */
  reload: boolean
}

/** Standard error model -> text (never a bare "save failed"). 409 = the state changed meanwhile. */
export function describeConsentError(e: unknown, action: ConsentAction | 'POLICY'): ConsentErrorView {
  if (isApiError(e) && e.status === 409) {
    const banner =
      action === 'GRANT'
        ? '이미 동의한 상태입니다. 최신 상태를 다시 불러왔습니다.'
        : action === 'REVOKE'
          ? '동의한 상태가 아니어서 철회할 수 없습니다. 최신 상태를 다시 불러왔습니다.'
          : '다른 사용자가 먼저 변경했습니다. 최신 상태를 다시 불러왔습니다.'
    return { banner, reason: '', reload: true }
  }
  const v = describeError(e, ['reason'])
  return { banner: v.banner, reason: v.fields.reason ?? '', reload: false }
}
