// @trace FR-PEST-01 FR-PEST-02 FR-PEST-03 FR-PEST-04
// Pure rules of SCR-PEST-M-01 / SCR-PEST-01 / SCR-PEST-02 (WO-422): the client check of a pest-log form, the request bodies (create = every field, correction =
// changed fields + reason), the photo limits (5 in all, 3 from the PC; ADR-0150), the review rules (reviewer != requester, source_ref for REVIEWED; ADR-0103),
// the marking of unreviewed agrochemical values (FR-PEST-03) and the response parsers. The server judges every rule again; this file only gives the user the
// answer before a request is sent.
import {
  MAX_PC_PHOTOS,
  MAX_PHOTOS,
  REFERENCE_ONLY_BANNER,
  REVIEW_STATUS_LABEL,
  blankForm,
  buildReviewBody,
  clearDraft,
  loadDraft,
  saveDraft,
  formFromRecord,
  photoLimits,
  reviewAction,
  reviewBadge,
  segmentAdvice,
  toCreateBody,
  toPatchBody,
  validateForm,
  validatePhotoFile,
  validateReview,
  type FormValues,
} from '@/features/pest/rules'
import { parseAdvice, parseAdviceSummary, parsePestList, parsePestRecord } from '@/features/pest/types'

const ok = (p: Partial<FormValues> = {}): FormValues => ({ ...blankForm('2027-10-20'), pest_detail_id: '11111111-1111-4111-8111-111111111111', severity_level: 'MEDIUM', ...p })

describe('required fields and ranges of the pest form', () => {
  it('a valid form has no error', () => expect(validateForm(ok(), '2027-10-20')).toEqual({}))
  it('the pest, the date and the severity are required', () => {
    const e = validateForm({ ...blankForm('2027-10-20'), occurred_date: '' }, '2027-10-20')
    expect(Object.keys(e).sort()).toEqual(['occurred_date', 'pest_detail_id', 'severity_level'])
  })
  it('severity is one of LOW / MEDIUM / HIGH', () => {
    expect(validateForm(ok({ severity_level: 'EXTREME' as never }), '2027-10-20').severity_level).toBeTruthy()
    for (const s of ['LOW', 'MEDIUM', 'HIGH'] as const) expect(validateForm(ok({ severity_level: s }), '2027-10-20').severity_level).toBeUndefined()
  })
  for (const bad of ['-1', '-0.1', 'abc', '1e999']) it(`damaged area "${bad}" is refused`, () => expect(validateForm(ok({ damaged_area_m2: bad }), '2027-10-20').damaged_area_m2).toBeTruthy())
  for (const good of ['', '0', '0.5', '1200', '1,200']) it(`damaged area "${good}" passes`, () => expect(validateForm(ok({ damaged_area_m2: good }), '2027-10-20').damaged_area_m2).toBeUndefined())
  it('the date cannot be in the future', () => expect(validateForm(ok({ occurred_date: '2027-10-21' }), '2027-10-20').occurred_date).toBeTruthy())
  it('the date must be a real date', () => expect(validateForm(ok({ occurred_date: '2027-13-40' }), '2027-10-20').occurred_date).toBeTruthy())
})

describe('request bodies', () => {
  it('create sends the cycle and the five fields; optional blanks are left out', () => {
    expect(toCreateBody('2027-A01-RICE-KOS-TG-0001', ok())).toEqual({
      crop_cycle_id: '2027-A01-RICE-KOS-TG-0001',
      pest_detail_id: '11111111-1111-4111-8111-111111111111',
      occurred_date: '2027-10-20',
      severity_level: 'MEDIUM',
    })
  })
  it('create sends the area as a number and the action text trimmed', () => {
    const b = toCreateBody('c', ok({ damaged_area_m2: '1,200.5', action_taken: '  방제 완료  ' }))
    expect(b.damaged_area_m2).toBe(1200.5)
    expect(b.action_taken).toBe('방제 완료')
  })
  it('create never carries a field outside the approved list (no money, no free AI text)', () => {
    const keys = Object.keys(toCreateBody('c', ok({ damaged_area_m2: '3', action_taken: 'x' })))
    expect(keys.sort()).toEqual(['action_taken', 'crop_cycle_id', 'damaged_area_m2', 'occurred_date', 'pest_detail_id', 'severity_level'])
  })
  const rec = parsePestRecord({
    pest_log_id: 'p1', crop_cycle_id: 'c', field_id: 'f', pest_detail_id: '11111111-1111-4111-8111-111111111111', pest_detail_code: 'BLAST', pest_detail_name: '도열병',
    pest_category_code: 'DISEASE', pest_category_name: '병', occurred_date: '2027-10-10', severity_level: 'MEDIUM', damaged_area_m2: 120, action_taken: '살포',
    ai_response_id: null, photo_count: 0, updated_at: '2027-10-10T01:00:00+00:00', created_by: 'u', cancelled_at: null,
  })
  it('a correction sends only the changed fields, the reason and the version it read', () => {
    const f = formFromRecord(rec)
    expect(toPatchBody(rec, f, '  현장 재확인 ')).toBeNull() // nothing changed
    expect(toPatchBody(rec, { ...f, severity_level: 'HIGH' }, '  현장 재확인 ')).toEqual({ severity_level: 'HIGH', reason: '현장 재확인', expected_updated_at: '2027-10-10T01:00:00+00:00' })
  })
  it('clearing an optional field sends null', () => {
    const f = formFromRecord(rec)
    expect(toPatchBody(rec, { ...f, action_taken: '' }, 'r')).toMatchObject({ action_taken: null })
    expect(toPatchBody(rec, { ...f, damaged_area_m2: '' }, 'r')).toMatchObject({ damaged_area_m2: null })
  })
})

describe('photos (ADR-0150: 5 in all, 3 from the PC)', () => {
  const p = (ch: 'PC' | 'MOBILE', n: number) => Array.from({ length: n }, (_, i) => ({ file_id: `${ch}${i}`, upload_channel: ch }))
  it('constants', () => {
    expect(MAX_PHOTOS).toBe(5)
    expect(MAX_PC_PHOTOS).toBe(3)
  })
  it('mobile may add until 5', () => {
    expect(photoLimits(p('MOBILE', 4), 'MOBILE').canAdd).toBe(true)
    const full = photoLimits(p('MOBILE', 5), 'MOBILE')
    expect(full.canAdd).toBe(false)
    expect(full.reason).toContain('5장')
  })
  it('the PC stops at 3 of its own, even with room in the total', () => {
    const l = photoLimits([...p('PC', 3), ...p('MOBILE', 1)], 'PC')
    expect(l.canAdd).toBe(false)
    expect(l.reason).toContain('3장')
    expect(photoLimits([...p('PC', 2), ...p('MOBILE', 1)], 'PC').canAdd).toBe(true)
  })
  it('the PC also stops when the total is 5', () => expect(photoLimits([...p('PC', 1), ...p('MOBILE', 4)], 'PC').canAdd).toBe(false))
  it('file checks: type and size', () => {
    expect(validatePhotoFile({ name: 'a.jpg', size: 100, type: 'image/jpeg' })).toBe('')
    expect(validatePhotoFile({ name: 'a.gif', size: 100, type: 'image/gif' })).toBeTruthy()
    expect(validatePhotoFile({ name: 'a.jpg', size: 11 * 1024 * 1024, type: 'image/jpeg' })).toBeTruthy()
    expect(validatePhotoFile({ name: 'a.jpg', size: 0, type: 'image/jpeg' })).toBeTruthy()
  })
})

describe('review rules (ADR-0056, ADR-0103 #5)', () => {
  const base = { canApprove: true, requestedBy: 'u-other', meId: 'me', closed: false, status: 'DRAFT' }
  it('without PEST_DISEASE_APPROVE the review area is not there at all', () => expect(reviewAction({ ...base, canApprove: false }).visible).toBe(false))
  it('the requester sees the button disabled, with the reason', () => {
    const a = reviewAction({ ...base, requestedBy: 'me' })
    expect(a).toMatchObject({ visible: true, enabled: false })
    expect(a.reason).toContain('본인이 요청한')
  })
  it('a closed month disables it and points to the reopen request', () => {
    const a = reviewAction({ ...base, closed: true })
    expect(a.enabled).toBe(false)
    expect(a.reason).toContain('재오픈')
  })
  it('another permitted user may review', () => expect(reviewAction(base)).toMatchObject({ visible: true, enabled: true, reason: '' }))
  it('REVIEWED needs the three source_ref parts and a reason', () => {
    expect(validateReview({ target: 'REVIEWED', reason: '', institution: '', document_name: '', confirmed_date: '' }, '2027-10-20')).toEqual({
      reason: expect.any(String), institution: expect.any(String), document_name: expect.any(String), confirmed_date: expect.any(String),
    })
    expect(validateReview({ target: 'OFFICIAL_SOURCE_REQUIRED', reason: '확인 필요', institution: '', document_name: '', confirmed_date: '' }, '2027-10-20')).toEqual({})
    expect(validateReview({ target: 'REVIEWED', reason: 'x', institution: '농업기술센터', document_name: '병해충 방제 지침', confirmed_date: '2027-10-21' }, '2027-10-20').confirmed_date).toBeTruthy() // future
  })
  it('the body carries source_ref only for REVIEWED and sends the version read', () => {
    const rev = buildReviewBody({ target: 'REVIEWED', reason: ' 근거 확인 ', institution: ' 무안 농업기술센터 ', document_name: ' 방제 지침 ', confirmed_date: '2027-10-19' }, '2027-10-19T00:00:00+00:00')
    expect(rev).toEqual({ review_status: 'REVIEWED', reason: '근거 확인', source_ref: { institution: '무안 농업기술센터', document_name: '방제 지침', confirmed_date: '2027-10-19' }, expected_updated_at: '2027-10-19T00:00:00+00:00' })
    const other = buildReviewBody({ target: 'LOCAL_CENTER_REVIEW_REQUIRED', reason: '센터 확인', institution: 'x', document_name: 'y', confirmed_date: '2027-10-19' }, null)
    expect(other).toEqual({ review_status: 'LOCAL_CENTER_REVIEW_REQUIRED', reason: '센터 확인' })
  })
})

describe('review badges: only REVIEWED is a confirmed state', () => {
  it('labels', () => {
    expect(REVIEW_STATUS_LABEL.DRAFT).toBe('초안')
    expect(REVIEW_STATUS_LABEL.OFFICIAL_SOURCE_REQUIRED).toBe('공식 근거 필요')
    expect(REVIEW_STATUS_LABEL.LOCAL_CENTER_REVIEW_REQUIRED).toBe('농업기술센터 검토 필요')
    expect(REVIEW_STATUS_LABEL.REVIEWED).toBe('검토 완료')
  })
  it('three states are "not confirmed", REVIEWED is confirmed; every badge has an icon and text (never colour alone)', () => {
    for (const s of ['DRAFT', 'OFFICIAL_SOURCE_REQUIRED', 'LOCAL_CENTER_REVIEW_REQUIRED'] as const) expect(reviewBadge(s)).toMatchObject({ confirmed: false, label: REVIEW_STATUS_LABEL[s], icon: expect.any(String) })
    expect(reviewBadge('REVIEWED')).toMatchObject({ confirmed: true, label: '검토 완료' })
    expect(reviewBadge('REVIEWED').icon).not.toBe(reviewBadge('DRAFT').icon)
  })
  it('the fixed banner text', () => expect(REFERENCE_ONLY_BANNER).toBe('참고용 — 확정 진단·처방이 아닙니다'))
})

describe('unreviewed agrochemical values are marked inside the text (FR-PEST-03)', () => {
  const tags = [
    { code: 'UNREVIEWED_AGROCHEMICAL_VALUE', path: 'summary', kind: 'DOSE', text: '1000배', is_confirmed_value: false, label: '미검토' },
    { code: 'UNREVIEWED_AGROCHEMICAL_VALUE', path: 'summary', kind: 'FORMULATION', text: '수화제', is_confirmed_value: false, label: '미검토' },
  ]
  it('splits the text at every tagged value', () => {
    expect(segmentAdvice('수화제를 1000배로 희석하세요', tags)).toEqual([
      { text: '수화제', flagged: true }, { text: '를 ', flagged: false }, { text: '1000배', flagged: true }, { text: '로 희석하세요', flagged: false },
    ])
  })
  it('text without a tag stays whole; no tags means no marks', () => {
    expect(segmentAdvice('벼 도열병이 의심됩니다', tags)).toEqual([{ text: '벼 도열병이 의심됩니다', flagged: false }])
    expect(segmentAdvice('수화제 1000배', [])).toEqual([{ text: '수화제 1000배', flagged: false }])
  })
})

describe('response parsers (shapes of the real WO-402 / WO-403 backend)', () => {
  it('parses a pest list with total/limit/offset and keeps cancelled rows marked', () => {
    const l = parsePestList({ items: [{ pest_log_id: 'p', crop_cycle_id: 'c', pest_detail_id: 'd', pest_detail_name: '도열병', occurred_date: '2027-10-10', severity_level: 'LOW', cancelled_at: '2027-10-11T00:00:00+00:00', ai_response_id: 'r' }], total: 7, limit: 100, offset: 0 })
    expect(l.total).toBe(7)
    expect(l.items[0]).toMatchObject({ cancelled: true, has_ai: true, pest_detail_name: '도열병' })
  })
  it('rejects a body without items', () => expect(() => parsePestList({})).toThrow())
  it('parses an advice with the fields that must always be there', () => {
    const a = parseAdvice({
      response_id: 'r', pest_log_id: 'p', crop_cycle_id: 'c', advice: { summary: '요약', probable_causes: ['a'], checks: ['b'] }, confidence_level: 'B', review_status: 'DRAFT',
      status_tags: [{ code: 'X', text: '1000배', is_confirmed_value: false, label: '미검토' }], review_source: null, disclaimer: '참고용', is_reference_only: true, reused: false, requested_by: 'u', created_at: '2027-10-10T00:00:00+00:00', updated_at: '2027-10-10T00:00:00+00:00',
    })
    expect(a).toMatchObject({ summary: '요약', causes: ['a'], checks: ['b'], confidence_level: 'B', review_status: 'DRAFT', disclaimer: '참고용', is_reference_only: true })
    expect(a.tags[0]).toMatchObject({ text: '1000배', is_confirmed_value: false })
  })
  it('an unknown review status or confidence is refused instead of shown as confirmed', () => {
    expect(() => parseAdvice({ response_id: 'r', advice: {}, confidence_level: 'B', review_status: 'DONE', status_tags: [] })).toThrow()
    const a = parseAdvice({ response_id: 'r', advice: {}, confidence_level: 'Z', review_status: 'DRAFT', status_tags: [] })
    expect(a.confidence_level).toBeNull()
  })
  it('the summary of a pest-log detail becomes the same view, without detail lists', () => {
    const s = parseAdviceSummary({ response_id: 'r', summary: '요약', confidence_level: 'C', review_status: 'OFFICIAL_SOURCE_REQUIRED', has_unreviewed_values: true, disclaimer: '참고용', is_reference_only: true, created_at: '2027-10-10T00:00:00+00:00' })
    expect(s).toMatchObject({ response_id: 'r', summary: '요약', confidence_level: 'C', has_unreviewed_values: true, causes: [], checks: [] })
  })
})

describe('unsent-input draft (sessionStorage; the typed values survive a re-open of the screen)', () => {
  const mem = () => {
    const m = new Map<string, string>()
    return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) }
  }
  it('saves, loads and clears per user key', () => {
    const s = mem()
    saveDraft(s, 'u1:f1', { crop_cycle_id: 'c', form: ok({ damaged_area_m2: '5', action_taken: '메모' }) })
    expect(loadDraft(s, 'u1:f1')).toMatchObject({ crop_cycle_id: 'c', form: { damaged_area_m2: '5', action_taken: '메모', severity_level: 'MEDIUM' } })
    expect(loadDraft(s, 'u2:f1')).toBeNull()
    clearDraft(s, 'u1:f1')
    expect(loadDraft(s, 'u1:f1')).toBeNull()
  })
  it('a corrupt or foreign draft is ignored; no storage is fine', () => {
    const s = mem()
    s.setItem('pest-draft:u1:f1', '{not json')
    expect(loadDraft(s, 'u1:f1')).toBeNull()
    expect(loadDraft(null, 'u1:f1')).toBeNull()
    expect(() => saveDraft(null, 'u1:f1', { crop_cycle_id: 'c', form: ok() })).not.toThrow()
  })
})
