// @trace FR-CONSENT-01 FR-CONSENT-02 FR-CONSENT-03 FR-CONSENT-04
// Pure rules of the consent tab (WO-115). No TC- prefix: the defined FE cases are E2E only (test_cases.csv); these unit tests claim
// no case. Written after rules.ts (the first-run record of this WO covers the E2E specs, see RESULT-WO-115 section 3).
import { describe, expect, it } from 'vitest'
import { ApiError } from '@/api'
import {
  CONSENT_SECTIONS,
  SCOPE_OPTIONS,
  actionLabel,
  consentTypeLabel,
  describeConsentError,
  formatKst,
  grantState,
  historyNewestFirst,
  revokeState,
  scopeLabel,
  statusLabel,
  statusOf,
  validateReason,
} from '@/features/consent/rules'
import type { ConsentItem } from '@/features/consent/types'

const item = (id: string, over: Partial<ConsentItem> = {}): ConsentItem => ({ consent_id: id, consent_type: 'AI_TRAINING', action: 'GRANT', processed_at: '2026-11-19T09:00:00+00:00', processed_by: 'u', reason: null, ...over })

describe('labels', () => {
  it('has exactly the two consent types, separate (FR-CONSENT-04); physical AI is not a consent type (BMD-0021)', () => {
    expect(CONSENT_SECTIONS.map((s) => s.type)).toEqual(['ANONYMOUS_STATISTICS', 'AI_TRAINING'])
    expect(consentTypeLabel('AI_TRAINING')).toBe('AI 학습 활용 동의')
    expect(consentTypeLabel('ANONYMOUS_STATISTICS')).toBe('익명통계 활용 동의')
  })
  it('scope options are the two data_use_scope values, FARM_ONLY first (default, opt-in)', () => {
    expect(SCOPE_OPTIONS.map((o) => o.value)).toEqual(['FARM_ONLY', 'ANONYMOUS_STATISTICS_OPT_IN'])
    expect(scopeLabel('ANONYMOUS_STATISTICS_OPT_IN')).toBe('익명통계 참여')
  })
  it('status and action texts', () => {
    expect([statusLabel('NONE'), statusLabel('GRANTED'), statusLabel('REVOKED')]).toEqual(['미동의', '동의함', '철회함'])
    expect([actionLabel('GRANT'), actionLabel('REVOKE')]).toEqual(['동의 부여', '동의 철회'])
  })
  it('statusOf: a type without any answer is NONE', () => {
    expect(statusOf([{ consent_type: 'AI_TRAINING', status: 'GRANTED' }], 'AI_TRAINING')).toBe('GRANTED')
    expect(statusOf([{ consent_type: 'AI_TRAINING', status: 'GRANTED' }], 'ANONYMOUS_STATISTICS')).toBe('NONE')
  })
})

describe('history', () => {
  it('is shown newest first and the input is not mutated', () => {
    const rows = [item('1'), item('2'), item('3')]
    expect(historyNewestFirst(rows).map((r) => r.consent_id)).toEqual(['3', '2', '1'])
    expect(rows.map((r) => r.consent_id)).toEqual(['1', '2', '3'])
  })
  it('formats the time in Korea standard time regardless of the browser zone', () => {
    expect(formatKst('2026-11-19T09:05:00+00:00')).toBe('2026-11-19 18:05')
    expect(formatKst('2026-12-31T15:30:00Z')).toBe('2027-01-01 00:30')
    expect(formatKst(null)).toBe('-')
    expect(formatKst('not a date')).toBe('not a date')
  })
})

describe('action states (ADR-0057/0061)', () => {
  it('no CONSENT_MANAGE = hidden', () => {
    for (const s of ['NONE', 'GRANTED', 'REVOKED'] as const) {
      expect(grantState(s, false).visible).toBe(false)
      expect(revokeState(s, false).visible).toBe(false)
    }
  })
  it('grant: enabled unless already granted (disabled with the reason)', () => {
    expect(grantState('NONE', true)).toEqual({ visible: true, enabled: true, reason: '' })
    expect(grantState('REVOKED', true).enabled).toBe(true)
    const g = grantState('GRANTED', true)
    expect(g.visible && !g.enabled).toBe(true)
    expect(g.reason).toContain('이미 동의한 상태')
  })
  it('revoke: only from GRANTED (disabled with the reason otherwise)', () => {
    expect(revokeState('GRANTED', true)).toEqual({ visible: true, enabled: true, reason: '' })
    for (const s of ['NONE', 'REVOKED'] as const) {
      const r = revokeState(s, true)
      expect(r.visible && !r.enabled).toBe(true)
      expect(r.reason).toContain('동의한 상태에서만')
    }
  })
})

describe('reason and errors', () => {
  it('a reason is required, 500 characters at most', () => {
    expect(validateReason('', '철회 사유')).toBe('철회 사유를 입력해 주세요.')
    expect(validateReason('   ', '변경 사유')).toBe('변경 사유를 입력해 주세요.')
    expect(validateReason('x'.repeat(501), '변경 사유')).toContain('500자')
    expect(validateReason('사유', '변경 사유')).toBe('')
  })
  it('409 tells that the state changed and asks for a reload (grant / revoke / policy)', () => {
    const e = new ApiError(409, 'INVALID_STATE_TRANSITION', 'x is GRANTED', [], null)
    expect(describeConsentError(e, 'GRANT')).toMatchObject({ reload: true, banner: expect.stringContaining('이미 동의한 상태') })
    expect(describeConsentError(e, 'REVOKE')).toMatchObject({ reload: true, banner: expect.stringContaining('철회할 수 없습니다') })
    expect(describeConsentError(e, 'POLICY').reload).toBe(true)
  })
  it('a reason field error stays on the reason field; other errors pass the server text on', () => {
    const v = describeConsentError(new ApiError(400, 'VALIDATION_FAILED', 'bad', [{ field: 'reason', code: 'required', message: '사유 필요' }], null), 'REVOKE')
    expect(v).toEqual({ banner: '', reason: '사유 필요', reload: false })
    expect(describeConsentError(new ApiError(403, 'PERMISSION_DENIED', '접근 권한이 없습니다', [], null), 'GRANT').banner).toBe('접근 권한이 없습니다')
    expect(describeConsentError(new TypeError('network'), 'GRANT').banner).toContain('네트워크')
  })
})
