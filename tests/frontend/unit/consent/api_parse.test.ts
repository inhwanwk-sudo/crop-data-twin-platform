// @trace FR-CONSENT-01 FR-CONSENT-02 FR-CONSENT-03 FR-CONSENT-04
// Boundary parsing of the consent API bodies (WO-115): an unexpected shape throws instead of half-filling the screen.
import { describe, expect, it } from 'vitest'
import { parseConsentItem, parseConsentList, parsePolicy } from '@/features/consent/types'

const row = { consent_id: 'c1', consent_type: 'ANONYMOUS_STATISTICS', action: 'GRANT', granted_at: '2026-11-19T09:00:00+00:00', revoked_at: null, processed_at: '2026-11-19T09:00:00+00:00', processed_by: 'farmer01', reason: null, terms_version: null, data_category: null, scope_type: 'FARM', scope_ref_id: null }

describe('parsePolicy', () => {
  it('reads the default answer of a farm without a policy row', () => {
    expect(parsePolicy({ data_use_scope: 'FARM_ONLY', updated_at: null, updated_by: null })).toEqual({ data_use_scope: 'FARM_ONLY', updated_at: null, updated_by: null })
  })
  it('rejects an unknown scope and a non-object', () => {
    expect(() => parsePolicy({ data_use_scope: 'EVERYONE' })).toThrow()
    expect(() => parsePolicy(null)).toThrow()
    expect(() => parsePolicy([])).toThrow()
  })
})

describe('parseConsentItem / parseConsentList', () => {
  it('keeps only what the screen shows (no scope/terms/category hooks)', () => {
    expect(parseConsentItem(row)).toEqual({ consent_id: 'c1', consent_type: 'ANONYMOUS_STATISTICS', action: 'GRANT', processed_at: '2026-11-19T09:00:00+00:00', processed_by: 'farmer01', reason: null })
  })
  it('rejects PHYSICAL_AI as a consent type (BMD-0021) and unknown actions', () => {
    expect(() => parseConsentItem({ ...row, consent_type: 'PHYSICAL_AI' })).toThrow()
    expect(() => parseConsentItem({ ...row, action: 'UPDATE' })).toThrow()
    expect(() => parseConsentItem({ ...row, processed_at: null })).toThrow()
  })
  it('parses items oldest first + current per type', () => {
    const l = parseConsentList({ items: [row], current: [{ consent_type: 'ANONYMOUS_STATISTICS', status: 'GRANTED', consent_id: 'c1' }, { consent_type: 'AI_TRAINING', status: 'NONE', consent_id: null }] })
    expect(l.items).toHaveLength(1)
    expect(l.current.map((c) => c.status)).toEqual(['GRANTED', 'NONE'])
    expect(() => parseConsentList({ items: [] })).toThrow()
    expect(() => parseConsentList({ items: [], current: [{ consent_type: 'AI_TRAINING', status: 'MAYBE' }] })).toThrow()
  })
})
